#!/usr/bin/env python3
"""Generate matte warm-white editorial banner, 3D Isometric Contribution City, and repos button SVGs.

Produces:
  - assets/banner.svg
  - assets/city.svg
  - assets/repos-btn-dark.svg
  - assets/repos-btn-light.svg

Uses only the Python standard library.
"""

from __future__ import annotations

import datetime as dt
import html
import json
import os
import re
import time
import urllib.request
from pathlib import Path
from typing import Any

USERNAME = os.environ.get("GITHUB_USER", "Anish1441")
GITHUB_TOKEN = os.environ.get("GITHUB_TOKEN", "").strip()
ROOT = Path(__file__).resolve().parent.parent
ASSETS = ROOT / "assets"

FONT_SANS = "-apple-system, BlinkMacSystemFont, 'Segoe UI', Helvetica, Arial, sans-serif"
FONT_MONO = "ui-monospace, SFMono-Regular, SF Mono, Menlo, Consolas, monospace"

# Matte Swiss-paper palette: warm chalk white, matte charcoal ink, stone grey, matte terracotta.
# Zero green, zero gold/black, zero purple, zero blue, zero glassy or metallic gradients.
PALETTE = {
    "paper": "#F5F3EE",
    "paper_alt": "#ECE9E1",
    "border": "#D7D2C7",
    "grid": "#E5E1D7",
    "ink": "#1A1B1D",
    "muted": "#66686D",
    "subtle": "#94969B",
    "accent": "#C84B31",      # Matte Terracotta / Brick
    "slab_top": "#EAE6DC",
    "slab_left": "#CFC9BC",
    "slab_right": "#DCD6CA",
    "slab_stroke": "#BCB5A6",
    "slab_grid": "#DFDBD0",
    "tiers": {
        1: ("#D1CDC3", "#B7B2A7", "#A09B90"),  # Warm Dove Stone
        2: ("#7A7B7E", "#5E5F62", "#47484B"),  # Matte Slate Grey
        3: ("#343538", "#232426", "#18191B"),  # Matte Charcoal Ink
        4: ("#C84B31", "#A33A24", "#7F2B1A"),  # Matte Terracotta Peak
    },
}


def _http_get(url: str, retries: int = 3) -> str:
    headers = {"User-Agent": "Anish1441-Contribution-City/2.0"}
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
            "User-Agent": "Anish1441-Contribution-City/2.0",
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
    cell_matches = re.findall(
        r'id="(contribution-day-component-\d+-\d+)"[^>]*data-date="(\d{4}-\d{2}-\d{2})"[^>]*data-level="(\d)"',
        raw,
    )
    fallback_counts = {0: 0, 1: 1, 2: 3, 3: 6, 4: 10}
    if not cell_matches:
        date_level = re.findall(
            r'data-date="(\d{4}-\d{2}-\d{2})"[^>]*data-level="(\d)"',
            raw,
        )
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


def render_banner() -> str:
    p = PALETTE
    w, h = 860, 196
    return f'''<svg xmlns="http://www.w3.org/2000/svg" width="{w}" height="{h}" viewBox="0 0 {w} {h}" role="img" aria-label="Anish Apparaju">
  <defs>
    <pattern id="paper-dots" width="18" height="18" patternUnits="userSpaceOnUse">
      <circle cx="1.5" cy="1.5" r="0.85" fill="{p["grid"]}"/>
    </pattern>
  </defs>

  <rect x="0.5" y="0.5" width="{w-1}" height="{h-1}" rx="10" fill="{p["paper"]}" stroke="{p["border"]}"/>
  <rect x="1" y="1" width="{w-2}" height="{h-2}" rx="9.5" fill="url(#paper-dots)"/>

  <!-- Corner registration ticks -->
  <path d="M18 16 V24 M14 20 H22" stroke="{p["subtle"]}" stroke-width="1"/>
  <path d="M842 16 V24 M838 20 H846" stroke="{p["subtle"]}" stroke-width="1"/>
  <path d="M18 172 V180 M14 176 H22" stroke="{p["subtle"]}" stroke-width="1"/>
  <path d="M842 172 V180 M838 176 H846" stroke="{p["subtle"]}" stroke-width="1"/>

  <!-- Header metadata -->
  <circle cx="42" cy="36" r="4" fill="{p["accent"]}"/>
  <text x="54" y="40" font-family="{FONT_MONO}" font-size="11" font-weight="600" letter-spacing="1.2" fill="{p["muted"]}">ANISH1441  /  CSE 2ND YEAR · AI &amp; DATA SCIENCE</text>

  <!-- Name -->
  <text x="40" y="96" font-family="{FONT_SANS}" font-size="40" font-weight="800" letter-spacing="-1" fill="{p["ink"]}">Anish Apparaju</text>

  <!-- Techie Quote -->
  <line x1="40" y1="122" x2="820" y2="122" stroke="{p["border"]}" stroke-width="1"/>
  <rect x="40" y="121" width="44" height="2" fill="{p["accent"]}"/>

  <text x="40" y="152" font-family="{FONT_SANS}" font-size="15" font-weight="500" fill="{p["ink"]}">“Simple things should be simple, complex things should be possible.”</text>
  <text x="820" y="152" text-anchor="end" font-family="{FONT_MONO}" font-size="11.5" fill="{p["muted"]}">— Alan Kay</text>
</svg>'''


def render_city(days: list[tuple[str, int, int]], total_contribs: int) -> str:
    p = PALETTE
    w, h = 860, 410
    peak, best_streak = compute_metrics(days)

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

    # Isometric projection centered cleanly inside 860x410
    tile_dx = 10.0
    tile_dy = 4.5
    ox = 205.0
    oy = 118.0

    def iso(gx: float, gy: float, gz: float = 0.0) -> tuple[float, float]:
        sx = ox + (gx - gy) * tile_dx
        sy = oy + (gx + gy) * tile_dy - gz
        return sx, sy

    def pts_str(pts: list[tuple[float, float]]) -> str:
        return " ".join(f"{x:.1f},{y:.1f}" for x, y in pts)

    parts: list[str] = []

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

    parts.append(f'<polygon points="{pts_str([t_bl, t_br, b_br, b_bl])}" fill="{p["slab_left"]}" stroke="{p["slab_stroke"]}" stroke-width="0.9"/>')
    parts.append(f'<polygon points="{pts_str([t_tr, t_br, b_br, b_tr])}" fill="{p["slab_right"]}" stroke="{p["slab_stroke"]}" stroke-width="0.9"/>')
    parts.append(f'<polygon points="{pts_str([t_tl, t_tr, t_br, t_bl])}" fill="{p["slab_top"]}" stroke="{p["slab_stroke"]}" stroke-width="1"/>')

    for gx in range(4, n_weeks, 4):
        p1, p2 = iso(gx, 0, 0), iso(gx, slab_d, 0)
        parts.append(f'<line x1="{p1[0]:.1f}" y1="{p1[1]:.1f}" x2="{p2[0]:.1f}" y2="{p2[1]:.1f}" stroke="{p["slab_grid"]}" stroke-width="0.7"/>')
    for gy in range(1, 7):
        p1, p2 = iso(0, gy, 0), iso(n_weeks, gy, 0)
        parts.append(f'<line x1="{p1[0]:.1f}" y1="{p1[1]:.1f}" x2="{p2[0]:.1f}" y2="{p2[1]:.1f}" stroke="{p["slab_grid"]}" stroke-width="0.7"/>')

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
            norm = min(1.0, (cnt / max_cnt) ** 0.72) if cnt > 0 else tier / 4.0
            height = 7.0 + norm * 80.0 + (tier - 1) * 3.0

            top_col, left_col, right_col = p["tiers"][tier]
            x0, x1 = wi + pad, wi + 1.0 - pad
            y0, y1 = dow + pad, dow + 1.0 - pad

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

    body = "\n  ".join(parts)

    return f'''<svg xmlns="http://www.w3.org/2000/svg" width="{w}" height="{h}" viewBox="0 0 {w} {h}" role="img" aria-label="Contribution City for {html.escape(USERNAME)}">
  <defs>
    <pattern id="city-dots" width="18" height="18" patternUnits="userSpaceOnUse">
      <circle cx="1.5" cy="1.5" r="0.8" fill="{p["grid"]}"/>
    </pattern>
  </defs>

  <rect x="0.5" y="0.5" width="{w-1}" height="{h-1}" rx="10" fill="{p["paper"]}" stroke="{p["border"]}"/>
  <rect x="1" y="1" width="{w-2}" height="{h-2}" rx="9.5" fill="url(#city-dots)"/>

  <!-- Header -->
  <circle cx="34" cy="30" r="4" fill="{p["accent"]}"/>
  <text x="46" y="34" font-family="{FONT_MONO}" font-size="12" font-weight="700" letter-spacing="1.4" fill="{p["ink"]}">CONTRIBUTION CITY</text>
  <text x="34" y="54" font-family="{FONT_MONO}" font-size="10.5" fill="{p["muted"]}">@{html.escape(USERNAME)}  |  {html.escape(start_date)} -&gt; {html.escape(end_date)}</text>

  <!-- Right metrics -->
  <text x="728" y="28" text-anchor="end" font-family="{FONT_MONO}" font-size="9.5" letter-spacing="0.8" fill="{p["muted"]}">CONTRIBUTIONS</text>
  <text x="728" y="48" text-anchor="end" font-family="{FONT_MONO}" font-size="16" font-weight="700" fill="{p["accent"]}">{total_contribs:,}</text>

  <text x="826" y="28" text-anchor="end" font-family="{FONT_MONO}" font-size="9.5" letter-spacing="0.8" fill="{p["muted"]}">PEAK / STREAK</text>
  <text x="826" y="48" text-anchor="end" font-family="{FONT_MONO}" font-size="15" font-weight="700" fill="{p["ink"]}">{peak} / {best_streak}d</text>

  <!-- Isometric Diorama -->
  {body}
</svg>'''


def render_repos_button(mode: str) -> str:
    if mode == "dark":
        bg, border, text = "#21262d", "#3d444d", "#e6edf3"
    else:
        bg, border, text = "#f6f8fa", "#d1d9e0", "#1f2328"
    w, h = 208, 34
    return f'''<svg xmlns="http://www.w3.org/2000/svg" width="{w}" height="{h}" viewBox="0 0 {w} {h}" role="img" aria-label="See all repositories">
  <rect x="0.5" y="0.5" width="{w-1}" height="{h-1}" rx="6" fill="{bg}" stroke="{border}"/>
  <text x="104" y="21" text-anchor="middle" font-family="{FONT_SANS}" font-size="12.5" font-weight="600" fill="{text}">See all repositories →</text>
</svg>'''


def main() -> None:
    ASSETS.mkdir(parents=True, exist_ok=True)
    days, total_contribs = fetch_contributions()
    peak, streak = compute_metrics(days)

    (ASSETS / "banner.svg").write_text(render_banner(), encoding="utf-8")
    (ASSETS / "city.svg").write_text(render_city(days, total_contribs), encoding="utf-8")
    for mode in ("dark", "light"):
        (ASSETS / f"repos-btn-{mode}.svg").write_text(render_repos_button(mode), encoding="utf-8")

    print(f"Generated white editorial banner & Contribution City for {USERNAME}: {total_contribs} contributions, peak={peak}, best_streak={streak}d")


if __name__ == "__main__":
    main()
