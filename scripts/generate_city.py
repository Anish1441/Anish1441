#!/usr/bin/env python3
"""Generate dual-theme 3D Isometric Contribution City & native repos button SVGs.

Produces:
  - assets/city-dark.svg
  - assets/city-light.svg
  - assets/repos-btn-dark.svg
  - assets/repos-btn-light.svg

Uses only the Python standard library so it works locally and in GitHub Actions.
"""

from __future__ import annotations

import datetime as dt
import html
import json
import os
import random
import re
import time
import urllib.request
from pathlib import Path
from typing import Any

USERNAME = os.environ.get("GITHUB_USER", "Anish1441")
GITHUB_TOKEN = os.environ.get("GITHUB_TOKEN", "").strip()
ROOT = Path(__file__).resolve().parent.parent
ASSETS = ROOT / "assets"

FONT_MONO = "ui-monospace, SFMono-Regular, SF Mono, Menlo, Consolas, monospace"

CITY_THEMES: dict[str, dict[str, Any]] = {
    "dark": {
        "sky_top": "#090D12",
        "sky_bot": "#111822",
        "border": "#222C38",
        "stars": True,
        "text": "#E6EDF3",
        "muted": "#7E8B99",
        "accent": "#E8B86B",      # Warm Architectural Amber
        "accent_cool": "#6E94B8", # Brushed Steel Blue
        "slab_top": "#121923",
        "slab_left": "#0C1118",
        "slab_right": "#17202D",
        "slab_stroke": "#283546",
        "grid_line": "#1B2532",
        "tiers": {
            1: ("#35475B", "#263444", "#1B2632", None),
            2: ("#547799", "#3D5873", "#2B4055", "#A6C4DF"),
            3: ("#C98E47", "#9E6C32", "#754E22", "#F5D29A"),
            4: ("#ECC072", "#BD9146", "#8C682B", "#FFF0C7"),
        },
        "beacon": "#FFE6A8",
    },
    "light": {
        "sky_top": "#F9F8F5",
        "sky_bot": "#F0EDE6",
        "border": "#DDD7CC",
        "stars": False,
        "text": "#181D23",
        "muted": "#5E6873",
        "accent": "#B36A22",      # Warm Copper / Ochre
        "accent_cool": "#3A648C", # Architectural Steel Blue
        "slab_top": "#E9E4DA",
        "slab_left": "#CFC8BA",
        "slab_right": "#DCD6CA",
        "slab_stroke": "#BDB5A5",
        "grid_line": "#DFD9CE",
        "tiers": {
            1: ("#C2CCD6", "#9DAAB8", "#8392A2", None),
            2: ("#5E83A6", "#466582", "#344D65", "#D7E6F5"),
            3: ("#C98642", "#A1682E", "#7B4D20", "#FCE3C2"),
            4: ("#E0A253", "#B57D38", "#8A5C24", "#FFF1D6"),
        },
        "beacon": "#B36A22",
    },
}

BTN_THEMES = {
    "dark": {"bg": "#21262d", "border": "#3d444d", "text": "#e6edf3", "muted": "#8b949e"},
    "light": {"bg": "#f6f8fa", "border": "#d1d9e0", "text": "#1f2328", "muted": "#59636e"},
}


def _http_get(url: str, retries: int = 3) -> str:
    headers = {"User-Agent": "Anish1441-Contribution-City/1.0"}
    if GITHUB_TOKEN:
        headers["Authorization"] = f"Bearer {GITHUB_TOKEN}"
    last_err: Exception | None = None
    for attempt in range(retries):
        try:
            req = urllib.request.Request(url, headers=headers)
            with urllib.request.urlopen(req, timeout=25) as resp:
                return resp.read().decode("utf-8", errors="replace")
        except Exception as err:
            last_err = err
            if attempt < retries - 1:
                time.sleep(0.8 * (attempt + 1))
    raise last_err if last_err else RuntimeError(f"Failed GET {url}")


def _http_graphql(query: str, variables: dict[str, Any]) -> dict[str, Any]:
    body = json.dumps({"query": query, "variables": variables}).encode("utf-8")
    req = urllib.request.Request(
        "https://api.github.com/graphql",
        data=body,
        headers={
            "User-Agent": "Anish1441-Contribution-City/1.0",
            "Authorization": f"Bearer {GITHUB_TOKEN}",
            "Content-Type": "application/json",
        },
    )
    with urllib.request.urlopen(req, timeout=25) as resp:
        return json.loads(resp.read().decode("utf-8"))


def fetch_contributions() -> tuple[list[tuple[str, int, int]], int]:
    """Return list of (YYYY-MM-DD, count, level_0_to_4) and total year contributions."""
    if GITHUB_TOKEN:
        query = """
        query($login: String!) {
          user(login: $login) {
            contributionsCollection {
              contributionCalendar {
                totalContributions
                weeks {
                  contributionDays {
                    date
                    contributionCount
                    contributionLevel
                  }
                }
              }
            }
          }
        }
        """
        level_map = {
            "NONE": 0,
            "FIRST_QUARTILE": 1,
            "SECOND_QUARTILE": 2,
            "THIRD_QUARTILE": 3,
            "FOURTH_QUARTILE": 4,
        }
        try:
            res = _http_graphql(query, {"login": USERNAME})
            cal = res["data"]["user"]["contributionsCollection"]["contributionCalendar"]
            days: list[tuple[str, int, int]] = []
            for week in cal["weeks"]:
                for d in week["contributionDays"]:
                    days.append((
                        d["date"],
                        int(d["contributionCount"]),
                        level_map.get(d["contributionLevel"], 0),
                    ))
            return days, int(cal["totalContributions"])
        except Exception:
            pass

    raw = _http_get(f"https://github.com/users/{USERNAME}/contributions")

    # Map element id -> (date, level)
    cell_matches = re.findall(
        r'id="(contribution-day-component-\d+-\d+)"[^>]*data-date="(\d{4}-\d{2}-\d{2})"[^>]*data-level="(\d)"',
        raw,
    )
    if not cell_matches:
        # Alternate attribute order fallback
        date_level = re.findall(
            r'data-date="(\d{4}-\d{2}-\d{2})"[^>]*data-level="(\d)"',
            raw,
        )
        fallback_counts = {0: 0, 1: 1, 2: 3, 3: 6, 4: 10}
        days = sorted(
            [(d, fallback_counts.get(int(lvl), 1), int(lvl)) for d, lvl in date_level],
            key=lambda x: x[0],
        )
    else:
        tip_matches = re.findall(
            r'for="(contribution-day-component-\d+-\d+)"[^>]*>([^<]+)</tool-tip>',
            raw,
        )
        tip_map: dict[str, int] = {}
        for cid, txt in tip_matches:
            m_num = re.search(r"(\d+)\s+contributions?", txt)
            tip_map[cid] = int(m_num.group(1)) if m_num else 0

        fallback_counts = {0: 0, 1: 1, 2: 3, 3: 6, 4: 10}
        days = []
        for cid, d_str, lvl_str in cell_matches:
            lvl = int(lvl_str)
            cnt = tip_map.get(cid, fallback_counts.get(lvl, 1))
            if lvl > 0 and cnt == 0:
                cnt = fallback_counts.get(lvl, 1)
            days.append((d_str, cnt, lvl))
        days.sort(key=lambda x: x[0])

    total_match = re.search(r"([\d,]+)\s+contributions?\s+in\s+the\s+last\s+year", raw)
    total = (
        int(total_match.group(1).replace(",", ""))
        if total_match
        else sum(cnt for _, cnt, _ in days)
    )
    return days, total


def compute_metrics(days: list[tuple[str, int, int]]) -> tuple[int, int]:
    """Return (peak_single_day, best_streak_days)."""
    peak = max((cnt for _, cnt, _ in days), default=0)
    best = 0
    run = 0
    for _, cnt, lvl in days:
        if cnt > 0 or lvl > 0:
            run += 1
            best = max(best, run)
        else:
            run = 0
    return peak, best


def render_city(mode: str, days: list[tuple[str, int, int]], total_contribs: int) -> str:
    c = CITY_THEMES[mode]
    w, h = 860, 420
    peak, best_streak = compute_metrics(days)

    # Group into up to 52 weeks (Sun..Sat)
    weeks: list[list[tuple[str, int, int]]] = []
    cur_week: list[tuple[str, int, int]] = []
    for item in days:
        d_obj = dt.date.fromisoformat(item[0])
        gh_dow = (d_obj.weekday() + 1) % 7
        if gh_dow == 0 and cur_week:
            weeks.append(cur_week)
            cur_week = []
        cur_week.append(item)
    if cur_week:
        weeks.append(cur_week)
    weeks = weeks[-52:]

    start_date = weeks[0][0][0] if weeks and weeks[0] else ""
    end_date = weeks[-1][-1][0] if weeks and weeks[-1] else ""

    # Isometric projection helpers
    tile_dx = 10.2
    tile_dy = 4.6
    ox = 200.0
    oy = 122.0

    def iso(gx: float, gy: float, gz: float = 0.0) -> tuple[float, float]:
        sx = ox + (gx - gy) * tile_dx
        sy = oy + (gx + gy) * tile_dy - gz
        return sx, sy

    def pts_str(pts: list[tuple[float, float]]) -> str:
        return " ".join(f"{x:.1f},{y:.1f}" for x, y in pts)

    parts: list[str] = []

    # Subtle background starfield (deterministic) or daylight blueprint dots
    if c["stars"]:
        rng = random.Random(1441)
        for _ in range(52):
            sx = rng.uniform(22, w - 22)
            sy = rng.uniform(48, h - 42)
            r = rng.choice([0.6, 0.8, 1.0, 1.3])
            op = rng.uniform(0.18, 0.65)
            col = c["accent"] if rng.random() < 0.16 else "#D8E2EC"
            parts.append(f'<circle cx="{sx:.1f}" cy="{sy:.1f}" r="{r}" fill="{col}" opacity="{op:.2f}"/>')

    # Slab geometry (W weeks x 7 days, thickness 11px)
    n_weeks = max(len(weeks), 52)
    slab_d = 7.0
    slab_t = 11.0
    t_tl = iso(0, 0, 0)
    t_tr = iso(n_weeks, 0, 0)
    t_br = iso(n_weeks, slab_d, 0)
    t_bl = iso(0, slab_d, 0)

    b_bl = iso(0, slab_d, -slab_t)
    b_br = iso(n_weeks, slab_d, -slab_t)
    b_tr = iso(n_weeks, 0, -slab_t)

    # Left-front thickness wall, Right-front thickness wall, Top slab
    parts.append(f'<polygon points="{pts_str([t_bl, t_br, b_br, b_bl])}" fill="{c["slab_left"]}" stroke="{c["slab_stroke"]}" stroke-width="0.9"/>')
    parts.append(f'<polygon points="{pts_str([t_tr, t_br, b_br, b_tr])}" fill="{c["slab_right"]}" stroke="{c["slab_stroke"]}" stroke-width="0.9"/>')
    parts.append(f'<polygon points="{pts_str([t_tl, t_tr, t_br, t_bl])}" fill="{c["slab_top"]}" stroke="{c["slab_stroke"]}" stroke-width="1"/>')

    # Subtle architectural grid lines on slab
    for gx in range(4, n_weeks, 4):
        p1, p2 = iso(gx, 0, 0), iso(gx, slab_d, 0)
        parts.append(f'<line x1="{p1[0]:.1f}" y1="{p1[1]:.1f}" x2="{p2[0]:.1f}" y2="{p2[1]:.1f}" stroke="{c["grid_line"]}" stroke-width="0.6"/>')
    for gy in range(1, 7):
        p1, p2 = iso(0, gy, 0), iso(n_weeks, gy, 0)
        parts.append(f'<line x1="{p1[0]:.1f}" y1="{p1[1]:.1f}" x2="{p2[0]:.1f}" y2="{p2[1]:.1f}" stroke="{c["grid_line"]}" stroke-width="0.6"/>')

    # Build lookup by (wi, gh_dow) and draw back-to-front
    max_cnt = max(peak, 8)
    pad = 0.16

    for wi, week in enumerate(weeks):
        day_by_dow: dict[int, tuple[str, int, int]] = {}
        for item in week:
            dow = (dt.date.fromisoformat(item[0]).weekday() + 1) % 7
            day_by_dow[dow] = item

        for dow in range(7):
            if dow not in day_by_dow:
                continue
            _, cnt, lvl = day_by_dow[dow]
            if lvl <= 0 and cnt <= 0:
                continue

            tier = min(max(lvl, 1), 4)
            # Height scales nonlinearly with count so high days form dramatic skyline spires
            norm = min(1.0, (cnt / max_cnt) ** 0.72) if cnt > 0 else tier / 4.0
            height = 7.0 + norm * 82.0 + (tier - 1) * 3.5

            top_col, left_col, right_col, win_col = c["tiers"][tier]
            x0, x1 = wi + pad, wi + 1.0 - pad
            y0, y1 = dow + pad, dow + 1.0 - pad

            # Base & Top corners
            b01 = iso(x0, y1, 0)
            b11 = iso(x1, y1, 0)
            b10 = iso(x1, y0, 0)

            t00 = iso(x0, y0, height)
            t10 = iso(x1, y0, height)
            t11 = iso(x1, y1, height)
            t01 = iso(x0, y1, height)

            parts.append(f'<polygon points="{pts_str([b01, b11, t11, t01])}" fill="{left_col}"/>')
            parts.append(f'<polygon points="{pts_str([b11, b10, t10, t11])}" fill="{right_col}"/>')
            parts.append(f'<polygon points="{pts_str([t00, t10, t11, t01])}" fill="{top_col}"/>')

            # Subtle lit architectural windows on taller towers
            if win_col and height >= 26:
                rows = min(5, int((height - 10) // 13))
                for r_idx in range(rows):
                    wz = 8.0 + r_idx * 12.0
                    # Left facade tiny window
                    w_l = iso(x0 + 0.34, y1, wz)
                    parts.append(f'<circle cx="{w_l[0]:.1f}" cy="{w_l[1]:.1f}" r="0.95" fill="{win_col}" opacity="0.78"/>')
                    # Right facade tiny window
                    w_r = iso(x1, y0 + 0.34, wz)
                    parts.append(f'<circle cx="{w_r[0]:.1f}" cy="{w_r[1]:.1f}" r="0.95" fill="{win_col}" opacity="0.58"/>')

            # Peak beacon dot
            if tier == 4 and height >= 52:
                cap = iso(wi + 0.5, dow + 0.5, height + 5.0)
                parts.append(f'<circle cx="{cap[0]:.1f}" cy="{cap[1]:.1f}" r="1.4" fill="{c["beacon"]}"/>')

    body = "\n  ".join(parts)

    return f'''<svg xmlns="http://www.w3.org/2000/svg" width="{w}" height="{h}" viewBox="0 0 {w} {h}" role="img" aria-label="Contribution City for {html.escape(USERNAME)}">
  <defs>
    <linearGradient id="sky-{mode}" x1="0%" y1="0%" x2="0%" y2="100%">
      <stop offset="0%" stop-color="{c["sky_top"]}"/>
      <stop offset="100%" stop-color="{c["sky_bot"]}"/>
    </linearGradient>
  </defs>

  <rect x="0.5" y="0.5" width="{w-1}" height="{h-1}" rx="12" fill="url(#sky-{mode})" stroke="{c["border"]}"/>

  <!-- Header -->
  <circle cx="34" cy="30" r="4" fill="{c["accent"]}"/>
  <text x="46" y="34" font-family="{FONT_MONO}" font-size="12" font-weight="700" letter-spacing="1.4" fill="{c["text"]}">CONTRIBUTION CITY</text>
  <text x="34" y="54" font-family="{FONT_MONO}" font-size="10.5" fill="{c["muted"]}">@{html.escape(USERNAME)}  |  {html.escape(start_date)} -&gt; {html.escape(end_date)}</text>

  <!-- Right metrics -->
  <text x="734" y="28" text-anchor="end" font-family="{FONT_MONO}" font-size="9.5" letter-spacing="0.8" fill="{c["muted"]}">CONTRIBUTIONS</text>
  <text x="734" y="48" text-anchor="end" font-family="{FONT_MONO}" font-size="16" font-weight="700" fill="{c["accent"]}">{total_contribs:,}</text>

  <text x="832" y="28" text-anchor="end" font-family="{FONT_MONO}" font-size="9.5" letter-spacing="0.8" fill="{c["muted"]}">PEAK / STREAK</text>
  <text x="832" y="48" text-anchor="end" font-family="{FONT_MONO}" font-size="15" font-weight="700" fill="{c["text"]}">{peak} / {best_streak}d</text>

  <!-- Isometric Diorama -->
  {body}
</svg>'''


def render_repos_button(mode: str) -> str:
    c = BTN_THEMES[mode]
    w, h = 208, 34
    return f'''<svg xmlns="http://www.w3.org/2000/svg" width="{w}" height="{h}" viewBox="0 0 {w} {h}" role="img" aria-label="See all repositories">
  <rect x="0.5" y="0.5" width="{w-1}" height="{h-1}" rx="6" fill="{c["bg"]}" stroke="{c["border"]}"/>
  <text x="104" y="21" text-anchor="middle" font-family="-apple-system, BlinkMacSystemFont, 'Segoe UI', Helvetica, Arial, sans-serif" font-size="12.5" font-weight="600" fill="{c["text"]}">See all repositories →</text>
</svg>'''


def main() -> None:
    ASSETS.mkdir(parents=True, exist_ok=True)
    days, total_contribs = fetch_contributions()
    peak, streak = compute_metrics(days)

    for mode in ("dark", "light"):
        (ASSETS / f"city-{mode}.svg").write_text(render_city(mode, days, total_contribs), encoding="utf-8")
        (ASSETS / f"repos-btn-{mode}.svg").write_text(render_repos_button(mode), encoding="utf-8")

    print(f"Generated Contribution City for {USERNAME}: {total_contribs} contributions, peak={peak}, best_streak={streak}d")


if __name__ == "__main__":
    main()
