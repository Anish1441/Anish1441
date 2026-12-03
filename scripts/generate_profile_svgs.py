#!/usr/bin/env python3
"""Generate dual-theme (dark & light) SVGs for Anish1441's GitHub profile README.

Produces:
  - assets/hero-{dark,light}.svg
  - assets/bento-{dark,light}.svg
  - assets/repos-btn-{dark,light}.svg
  - assets/covers/{spark,velvet,reimbursement,tareekh,wallet,sim}-{dark,light}.svg

Uses only the Python standard library so it runs both locally and in GitHub Actions.
"""

from __future__ import annotations

import datetime as dt
import html
import json
import os
import re
import urllib.error
import urllib.request
from pathlib import Path
from typing import Any

USERNAME = os.environ.get("GITHUB_USER", "Anish1441")
GITHUB_TOKEN = os.environ.get("GITHUB_TOKEN", "").strip()
ROOT = Path(__file__).resolve().parent.parent
ASSETS = ROOT / "assets"
COVERS = ASSETS / "covers"

THEMES: dict[str, dict[str, Any]] = {
    "dark": {
        "bg": "#0D1114",
        "card": "#14191E",
        "card_alt": "#1A2128",
        "border": "#263038",
        "border_soft": "#1E262C",
        "grid": "#1C2329",
        "text": "#ECEFF1",
        "muted": "#8B97A2",
        "subtle": "#5B6773",
        "accent": "#3FB97D",        # Natural Pine / Sage Green
        "accent_soft": "#163326",
        "warm": "#D49B54",          # Brushed Amber / Sand
        "warm_soft": "#302414",
        "heat": ["#1B2228", "#17422D", "#226846", "#2E9261", "#44C484"],
        "lang_colors": ["#3FB97D", "#D49B54", "#6DA4B8", "#B58D67", "#7D8C99"],
    },
    "light": {
        "bg": "#FAF8F4",
        "card": "#FFFFFF",
        "card_alt": "#F3EFE8",
        "border": "#DFDAD0",
        "border_soft": "#ECE7DF",
        "grid": "#ECE8E0",
        "text": "#181C20",
        "muted": "#58626D",
        "subtle": "#86909A",
        "accent": "#1F6E48",        # Deep Forest Pine
        "accent_soft": "#E3F1EA",
        "warm": "#A9631C",          # Warm Ochre / Copper
        "warm_soft": "#F6EBDC",
        "heat": ["#EAE6DE", "#B9DFC9", "#74BE96", "#359162", "#1B633F"],
        "lang_colors": ["#1F6E48", "#A9631C", "#3A6F85", "#7B6147", "#6B7682"],
    },
}

FONT_SANS = "-apple-system, BlinkMacSystemFont, 'Segoe UI', Helvetica, Arial, sans-serif"
FONT_MONO = "ui-monospace, SFMono-Regular, SF Mono, Menlo, Consolas, monospace"


import time


def _http_get(url: str, headers: dict[str, str] | None = None, retries: int = 3) -> str:
    req_headers = {"User-Agent": "Anish1441-Profile-Generator/1.0"}
    if GITHUB_TOKEN:
        req_headers["Authorization"] = f"Bearer {GITHUB_TOKEN}"
    if headers:
        req_headers.update(headers)
    last_err: Exception | None = None
    for attempt in range(retries):
        try:
            req = urllib.request.Request(url, headers=req_headers)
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
            "User-Agent": "Anish1441-Profile-Generator/1.0",
            "Authorization": f"Bearer {GITHUB_TOKEN}",
            "Content-Type": "application/json",
        },
    )
    with urllib.request.urlopen(req, timeout=25) as resp:
        return json.loads(resp.read().decode("utf-8"))


def fetch_contributions() -> tuple[list[tuple[str, int, int]], int]:
    """Return list of (date_str, count_or_level, level_0_to_4) and total_year_contributions."""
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

    # Fallback: public contributions endpoint (no token required)
    raw = _http_get(f"https://github.com/users/{USERNAME}/contributions")
    matches = re.findall(
        r'data-date="(\d{4}-\d{2}-\d{2})"[^>]*data-level="(\d)"',
        raw,
    )
    # Match tooltip counts when present: e.g. >3 contributions on ...
    days_dict: dict[str, int] = {d: int(lvl) for d, lvl in matches}
    sorted_dates = sorted(days_dict.keys())
    total_match = re.search(r"([\d,]+)\s+contributions?\s+in\s+the\s+last\s+year", raw)
    total = int(total_match.group(1).replace(",", "")) if total_match else sum(
        1 for lvl in days_dict.values() if lvl > 0
    )
    return [(d, days_dict[d], days_dict[d]) for d in sorted_dates], total


def fetch_repo_stats() -> dict[str, Any]:
    """Fetch public non-fork repo counts, stars, and language byte distribution."""
    try:
        repos = json.loads(
            _http_get(f"https://api.github.com/users/{USERNAME}/repos?per_page=100")
        )
    except Exception:
        repos = []

    own_repos = [r for r in repos if not r.get("fork") and r.get("name") != USERNAME]
    stars = sum(int(r.get("stargazers_count", 0)) for r in repos)
    lang_bytes: dict[str, int] = {}

    ignored_langs = {"Jupyter Notebook", "Batchfile"}
    for r in own_repos:
        lang_url = r.get("languages_url")
        if not lang_url:
            continue
        try:
            langs = json.loads(_http_get(lang_url))
            for k, v in langs.items():
                if k in ignored_langs:
                    continue
                lang_bytes[k] = lang_bytes.get(k, 0) + int(v)
        except Exception:
            if r.get("language") and r["language"] not in ignored_langs:
                lang = r["language"]
                lang_bytes[lang] = lang_bytes.get(lang, 0) + 1000

    # Clean up tiny noise & rank top 4 for crisp legend fit
    total_bytes = sum(lang_bytes.values()) or 1
    top_langs = sorted(lang_bytes.items(), key=lambda x: x[1], reverse=True)[:4]
    lang_pcts = [(name, round(val * 100 / total_bytes, 1)) for name, val in top_langs]

    return {
        "own_repos": len(own_repos) or 10,
        "total_repos": len(repos) or 12,
        "stars": stars,
        "langs": lang_pcts or [("Python", 58.0), ("TypeScript", 24.0), ("C", 11.0), ("HTML", 7.0)],
    }


def compute_streaks(days: list[tuple[str, int, int]]) -> tuple[int, int, int]:
    """Return (active_days, current_streak, longest_streak)."""
    if not days:
        return 0, 0, 0
    active = sum(1 for _, val, lvl in days if lvl > 0 or val > 0)
    longest = 0
    run = 0
    for _, val, lvl in days:
        if lvl > 0 or val > 0:
            run += 1
            longest = max(longest, run)
        else:
            run = 0

    # Current streak: walk backwards from today (allow today=0 if yesterday>0)
    current = 0
    idx = len(days) - 1
    if idx >= 0 and days[idx][2] == 0 and days[idx][1] == 0:
        idx -= 1
    while idx >= 0 and (days[idx][2] > 0 or days[idx][1] > 0):
        current += 1
        idx -= 1
    return active, current, longest


def esc(text: str) -> str:
    return html.escape(str(text), quote=True)


def render_hero(mode: str, repo_stats: dict[str, Any]) -> str:
    c = THEMES[mode]
    w, h = 860, 218
    return f'''<svg xmlns="http://www.w3.org/2000/svg" width="{w}" height="{h}" viewBox="0 0 {w} {h}" role="img" aria-label="Anish Apparaju — Profile Header">
  <defs>
    <pattern id="dots-{mode}" width="24" height="24" patternUnits="userSpaceOnUse">
      <circle cx="2" cy="2" r="1" fill="{c["grid"]}"/>
    </pattern>
    <linearGradient id="accent-line-{mode}" x1="0%" y1="0%" x2="100%" y2="0%">
      <stop offset="0%" stop-color="{c["accent"]}"/>
      <stop offset="60%" stop-color="{c["warm"]}"/>
      <stop offset="100%" stop-color="{c["border"]}" stop-opacity="0"/>
    </linearGradient>
  </defs>

  <rect x="0.5" y="0.5" width="{w-1}" height="{h-1}" rx="12" fill="{c["bg"]}" stroke="{c["border"]}"/>
  <rect x="1" y="1" width="{w-2}" height="{h-2}" rx="11.5" fill="url(#dots-{mode})"/>

  <!-- Top editorial bar -->
  <rect x="28" y="24" width="8" height="8" rx="2" fill="{c["accent"]}"/>
  <text x="44" y="32" font-family="{FONT_MONO}" font-size="11.5" font-weight="600" letter-spacing="1.2" fill="{c["muted"]}">ANISH1441 // CSE YEAR 02 · AI &amp; SYSTEMS</text>

  <!-- Right status pill -->
  <rect x="652" y="18" width="180" height="24" rx="12" fill="{c["card"]}" stroke="{c["border"]}"/>
  <circle cx="668" cy="30" r="4" fill="{c["accent"]}"/>
  <text x="680" y="34" font-family="{FONT_MONO}" font-size="11" font-weight="600" fill="{c["text"]}">{repo_stats["own_repos"]} BUILDS · ONLINE</text>

  <!-- Main identity -->
  <text x="28" y="88" font-family="{FONT_SANS}" font-size="38" font-weight="800" letter-spacing="-0.8" fill="{c["text"]}">Anish Apparaju</text>

  <!-- Bold gamer-human tagline -->
  <text x="28" y="122" font-family="{FONT_SANS}" font-size="15.5" font-weight="600" fill="{c["accent"]}">Every system is a boss fight — learn the mechanics, respect the edge cases, ship clean.</text>

  <text x="28" y="150" font-family="{FONT_SANS}" font-size="13.5" fill="{c["muted"]}">2nd-year Computer Science (AI &amp; DS) undergrad building deterministic AI guardrails, local-first apps, and things worth playing.</text>

  <!-- Divider accent -->
  <rect x="28" y="170" width="{w-56}" height="1.5" fill="url(#accent-line-{mode})"/>

  <!-- Bottom HUD strip -->
  <text x="28" y="196" font-family="{FONT_MONO}" font-size="11.5" fill="{c["muted"]}">FOCUS</text>
  <text x="76" y="196" font-family="{FONT_MONO}" font-size="11.5" font-weight="600" fill="{c["text"]}">Deterministic AI · Reliability · Full-Stack Systems</text>

  <text x="616" y="196" font-family="{FONT_MONO}" font-size="11.5" fill="{c["muted"]}">MODE</text>
  <text x="658" y="196" font-family="{FONT_MONO}" font-size="11.5" font-weight="600" fill="{c["warm"]}">BUILD · PLAY · ITERATE</text>
</svg>'''


def render_repos_button(mode: str) -> str:
    c = THEMES[mode]
    w, h = 216, 36
    return f'''<svg xmlns="http://www.w3.org/2000/svg" width="{w}" height="{h}" viewBox="0 0 {w} {h}" role="img" aria-label="Browse all repositories">
  <rect x="0.5" y="0.5" width="{w-1}" height="{h-1}" rx="8" fill="{c["card"]}" stroke="{c["border"]}"/>
  <circle cx="20" cy="18" r="3.5" fill="{c["accent"]}"/>
  <text x="33" y="22" font-family="{FONT_MONO}" font-size="12" font-weight="600" fill="{c["text"]}">Explore All Repositories</text>
  <path d="M196 14 L201 18 L196 22" fill="none" stroke="{c["muted"]}" stroke-width="1.6" stroke-linecap="round" stroke-linejoin="round"/>
</svg>'''


def render_bento(
    mode: str,
    days: list[tuple[str, int, int]],
    total_contribs: int,
    repo_stats: dict[str, Any],
) -> str:
    c = THEMES[mode]
    w, h = 860, 268
    active_days, cur_streak, best_streak = compute_streaks(days)

    # Take last 52 weeks (up to 52 * 7 = 364 days, aligned by Sunday)
    grid_days = days[-364:] if len(days) > 364 else days
    weeks: list[list[tuple[str, int, int]]] = []
    current_week: list[tuple[str, int, int]] = []
    for item in grid_days:
        d_obj = dt.date.fromisoformat(item[0])
        # GitHub weeks run Sunday (weekday=6 in Python) -> Saturday (weekday=5)
        gh_dow = (d_obj.weekday() + 1) % 7
        if gh_dow == 0 and current_week:
            weeks.append(current_week)
            current_week = []
        current_week.append(item)
    if current_week:
        weeks.append(current_week)
    weeks = weeks[-52:]

    # Heatmap geometry: 52 weeks aligned flush with x=28..832 (width=804)
    cell = 12.2
    gap = 3.3
    step = cell + gap
    hm_x = 28
    hm_y = 60

    month_labels: list[str] = []
    last_month = ""
    cells_svg: list[str] = []
    for wi, week in enumerate(weeks):
        x = hm_x + wi * step
        first_date = dt.date.fromisoformat(week[0][0])
        m_name = first_date.strftime("%b")
        if m_name != last_month and wi < len(weeks) - 1:
            month_labels.append(
                f'<text x="{x:.1f}" y="{hm_y - 8}" font-family="{FONT_MONO}" font-size="10" fill="{c["subtle"]}">{m_name}</text>'
            )
            last_month = m_name
        for d_str, _, lvl in week:
            d_obj = dt.date.fromisoformat(d_str)
            gh_dow = (d_obj.weekday() + 1) % 7
            y = hm_y + gh_dow * step
            fill = c["heat"][min(max(lvl, 0), 4)]
            cells_svg.append(
                f'<rect x="{x:.1f}" y="{y:.1f}" width="{cell}" height="{cell}" rx="2.5" fill="{fill}"/>'
            )

    # Stats cards row at bottom (y=176 to 244)
    stat_items = [
        ("CONTRIBUTIONS (1Y)", f"{total_contribs:,}", c["accent"]),
        ("ACTIVE DAYS", f"{active_days}", c["text"]),
        ("BEST STREAK", f"{best_streak}d", c["warm"]),
        ("OWN BUILDS", f"{repo_stats['own_repos']}", c["text"]),
    ]
    stat_cards: list[str] = []
    card_w = 112
    card_gap = 10
    start_x = 28
    for idx, (label, val, val_color) in enumerate(stat_items):
        cx = start_x + idx * (card_w + card_gap)
        stat_cards.append(
            f'<rect x="{cx}" y="178" width="{card_w}" height="64" rx="8" fill="{c["card"]}" stroke="{c["border_soft"]}"/>'
            f'<text x="{cx + 12}" y="199" font-family="{FONT_MONO}" font-size="9.5" font-weight="600" fill="{c["subtle"]}">{label}</text>'
            f'<text x="{cx + 12}" y="227" font-family="{FONT_SANS}" font-size="22" font-weight="700" fill="{val_color}">{esc(val)}</text>'
        )

    # Language breakdown card on bottom-right (x=518, width=314)
    lx, ly, lw, lh = 518, 178, 314, 64
    bar_x = lx + 14
    bar_w = lw - 28
    bar_y = ly + 28
    langs = repo_stats["langs"]
    bar_rects: list[str] = []
    legend_items: list[str] = []
    cur_bx = bar_x
    cur_leg_x = bar_x
    display_names = {
        "TypeScript": "TS",
        "JavaScript": "JS",
        "Python": "Python",
    }
    for i, (lname, pct) in enumerate(langs):
        seg_w = max(4.0, bar_w * (pct / 100.0))
        if i == len(langs) - 1:
            seg_w = max(4.0, (bar_x + bar_w) - cur_bx)
        col = c["lang_colors"][i % len(c["lang_colors"])]
        bar_rects.append(
            f'<rect x="{cur_bx:.1f}" y="{bar_y}" width="{seg_w:.1f}" height="7" rx="1.5" fill="{col}"/>'
        )
        cur_bx += seg_w
        if i < 4:
            short_name = display_names.get(lname, lname if len(lname) <= 7 else lname[:6] + ".")
            pct_label = f"{int(pct + 0.5)}%" if pct >= 0.5 else "&lt;1%"
            legend_items.append(
                f'<circle cx="{cur_leg_x + 4}" cy="{ly + 50}" r="3.2" fill="{col}"/>'
                f'<text x="{cur_leg_x + 11}" y="{ly + 53.5}" font-family="{FONT_MONO}" font-size="9.5" fill="{c["muted"]}">{esc(short_name)} {pct_label}</text>'
            )
            cur_leg_x += 72

    # Legend squares top-right
    legend_sq = "".join(
        f'<rect x="{748 + i * 14}" y="24" width="10" height="10" rx="2" fill="{c["heat"][i]}"/>'
        for i in range(5)
    )

    return f'''<svg xmlns="http://www.w3.org/2000/svg" width="{w}" height="{h}" viewBox="0 0 {w} {h}" role="img" aria-label="GitHub Activity and Languages">
  <rect x="0.5" y="0.5" width="{w-1}" height="{h-1}" rx="12" fill="{c["bg"]}" stroke="{c["border"]}"/>

  <!-- Header -->
  <text x="28" y="33" font-family="{FONT_MONO}" font-size="11.5" font-weight="600" letter-spacing="1" fill="{c["text"]}">ACTIVITY TELEMETRY</text>
  <text x="172" y="33" font-family="{FONT_MONO}" font-size="11" fill="{c["subtle"]}">· 52-WEEK CADENCE</text>

  <text x="714" y="33" font-family="{FONT_MONO}" font-size="10" fill="{c["subtle"]}">Less</text>
  {legend_sq}
  <text x="820" y="33" font-family="{FONT_MONO}" font-size="10" fill="{c["subtle"]}">More</text>

  <!-- Heatmap -->
  {"".join(month_labels)}
  {"".join(cells_svg)}

  <!-- Bottom stat cards -->
  {"".join(stat_cards)}

  <!-- Language breakdown card -->
  <rect x="{lx}" y="{ly}" width="{lw}" height="{lh}" rx="8" fill="{c["card"]}" stroke="{c["border_soft"]}"/>
  <text x="{bar_x}" y="{ly + 19}" font-family="{FONT_MONO}" font-size="9.5" font-weight="600" fill="{c["subtle"]}">LANGUAGE MIX (OWN REPOS)</text>
  {"".join(bar_rects)}
  {"".join(legend_items)}
</svg>'''


def render_cover(slug: str, mode: str) -> str:
    """Render bespoke architectural cover SVGs (640x280) for each featured project."""
    c = THEMES[mode]
    w, h = 640, 280

    if slug == "spark":
        eyebrow = "FLAGSHIP // RELIABILITY INTELLIGENCE"
        title = "S.P.A.R.K."
        subtitle = "168h Burn-In Drift &amp; Anomaly Screening"
        pill = "LIVE ON RENDER"
        artwork = f'''
        <!-- Drift waveform & threshold bands -->
        <rect x="330" y="54" width="278" height="172" rx="8" fill="{c["card"]}" stroke="{c["border_soft"]}"/>
        <line x1="348" y1="96" x2="590" y2="96" stroke="{c["warm"]}" stroke-width="1" stroke-dasharray="4 4"/>
        <text x="348" y="88" font-family="{FONT_MONO}" font-size="9" font-weight="600" fill="{c["warm"]}">DRIFT THRESHOLD</text>
        <line x1="348" y1="196" x2="590" y2="196" stroke="{c["border"]}" stroke-width="1"/>
        <path d="M348 176 C375 170, 392 162, 418 158 C446 154, 464 138, 488 124 C510 112, 535 120, 560 88 L590 78"
              fill="none" stroke="{c["accent"]}" stroke-width="2.6" stroke-linecap="round"/>
        <circle cx="560" cy="88" r="4.5" fill="{c["warm"]}"/>
        <circle cx="560" cy="88" r="9" fill="none" stroke="{c["warm"]}" stroke-opacity="0.45"/>
        <text x="348" y="214" font-family="{FONT_MONO}" font-size="9.5" fill="{c["muted"]}">t = 0h</text>
        <text x="454" y="214" font-family="{FONT_MONO}" font-size="9.5" fill="{c["muted"]}">84h</text>
        <text x="556" y="214" font-family="{FONT_MONO}" font-size="9.5" fill="{c["warm"]}">168h</text>
        '''
    elif slug == "velvet":
        eyebrow = "GAME + AI SECURITY // 2.5D HEIST"
        title = "Velvet Protocol"
        subtitle = "Outsmart C.O.R.V.U.S. in an 8-Room Heist"
        pill = "NEXT.JS · FASTAPI"
        artwork = f'''
        <!-- 8-room heist node map -->
        <rect x="330" y="54" width="278" height="172" rx="8" fill="{c["card"]}" stroke="{c["border_soft"]}"/>
        <line x1="378" y1="108" x2="458" y2="90" stroke="{c["border"]}" stroke-width="1.6"/>
        <line x1="378" y1="108" x2="444" y2="162" stroke="{c["border"]}" stroke-width="1.6"/>
        <line x1="458" y1="90" x2="548" y2="118" stroke="{c["accent"]}" stroke-width="2" stroke-dasharray="4 3"/>
        <line x1="444" y1="162" x2="548" y2="118" stroke="{c["border"]}" stroke-width="1.6"/>
        <circle cx="378" cy="108" r="11" fill="{c["card_alt"]}" stroke="{c["accent"]}" stroke-width="2"/>
        <circle cx="458" cy="90" r="10" fill="{c["card_alt"]}" stroke="{c["border"]}" stroke-width="1.6"/>
        <circle cx="444" cy="162" r="10" fill="{c["card_alt"]}" stroke="{c["border"]}" stroke-width="1.6"/>
        <rect x="534" y="104" width="28" height="28" rx="6" fill="{c["warm_soft"]}" stroke="{c["warm"]}" stroke-width="1.8"/>
        <text x="364" y="138" font-family="{FONT_MONO}" font-size="9" fill="{c["muted"]}">ENTRY</text>
        <text x="514" y="150" font-family="{FONT_MONO}" font-size="9" fill="{c["warm"]}">LAZARUS CORE</text>
        <text x="348" y="206" font-family="{FONT_MONO}" font-size="9.5" fill="{c["accent"]}">HEAT: 24% · GUARDRAILS: ACTIVE</text>
        '''
    elif slug == "reimbursement":
        eyebrow = "SAFETY-FIRST AGENT // FINOPS"
        title = "AI Reimbursement"
        subtitle = "Isolated OCR + Python Safety Gate"
        pill = "FASTAPI · REACT"
        artwork = f'''
        <!-- 3-stage deterministic gate diagram -->
        <rect x="330" y="54" width="278" height="172" rx="8" fill="{c["card"]}" stroke="{c["border_soft"]}"/>
        <rect x="352" y="80" width="234" height="30" rx="5" fill="{c["card_alt"]}" stroke="{c["border"]}"/>
        <text x="366" y="99" font-family="{FONT_MONO}" font-size="10" fill="{c["text"]}">01  CANDIDATE OCR ISOLATION</text>
        <rect x="352" y="124" width="234" height="30" rx="5" fill="{c["card_alt"]}" stroke="{c["border"]}"/>
        <text x="366" y="143" font-family="{FONT_MONO}" font-size="10" fill="{c["text"]}">02  STRUCTURED AI EXTRACTION</text>
        <rect x="352" y="168" width="234" height="32" rx="5" fill="{c["accent_soft"]}" stroke="{c["accent"]}"/>
        <text x="366" y="188" font-family="{FONT_MONO}" font-size="10" font-weight="600" fill="{c["accent"]}">03  PYTHON SAFETY GATE [PASS]</text>
        '''
    elif slug == "tareekh":
        eyebrow = "LEGAL TECH // SARVAM AI"
        title = "Tareekh (तारीख)"
        subtitle = "Court Order Audits &amp; Voice Briefs"
        pill = "LIVE STREAMLIT"
        artwork = f'''
        <!-- Dual-column diff + audio cadence -->
        <rect x="330" y="54" width="278" height="172" rx="8" fill="{c["card"]}" stroke="{c["border_soft"]}"/>
        <rect x="348" y="74" width="114" height="76" rx="5" fill="{c["card_alt"]}" stroke="{c["border"]}"/>
        <text x="358" y="92" font-family="{FONT_MONO}" font-size="8.5" fill="{c["muted"]}">ORDER SHEET</text>
        <rect x="358" y="102" width="84" height="5" rx="2" fill="{c["border"]}"/>
        <rect x="358" y="114" width="72" height="5" rx="2" fill="{c["accent"]}"/>
        <rect x="358" y="126" width="90" height="5" rx="2" fill="{c["border"]}"/>
        <rect x="476" y="74" width="114" height="76" rx="5" fill="{c["card_alt"]}" stroke="{c["border"]}"/>
        <text x="486" y="92" font-family="{FONT_MONO}" font-size="8.5" fill="{c["muted"]}">CLAIM AUDIT</text>
        <rect x="486" y="102" width="82" height="5" rx="2" fill="{c["border"]}"/>
        <rect x="486" y="114" width="66" height="5" rx="2" fill="{c["warm"]}"/>
        <rect x="486" y="126" width="88" height="5" rx="2" fill="{c["border"]}"/>
        <!-- Voice waveform bars -->
        <rect x="348" y="166" width="242" height="40" rx="5" fill="{c["card_alt"]}"/>
        <rect x="364" y="180" width="4" height="12" rx="2" fill="{c["accent"]}"/>
        <rect x="374" y="174" width="4" height="24" rx="2" fill="{c["accent"]}"/>
        <rect x="384" y="178" width="4" height="16" rx="2" fill="{c["accent"]}"/>
        <rect x="394" y="172" width="4" height="28" rx="2" fill="{c["accent"]}"/>
        <rect x="404" y="179" width="4" height="14" rx="2" fill="{c["accent"]}"/>
        <text x="424" y="190" font-family="{FONT_MONO}" font-size="9.5" fill="{c["text"]}">VOICE SUMMARY READY</text>
        '''
    elif slug == "wallet":
        eyebrow = "DATABASE SYSTEMS // HYBRID SQL"
        title = "Digital Wallet"
        subtitle = "Hybrid MySQL 8.0 &amp; SQLite Mirror"
        pill = "13 TABLES · SQL"
        artwork = f'''
        <!-- Schema / dual-engine nodes -->
        <rect x="330" y="54" width="278" height="172" rx="8" fill="{c["card"]}" stroke="{c["border_soft"]}"/>
        <rect x="352" y="76" width="102" height="54" rx="6" fill="{c["card_alt"]}" stroke="{c["accent"]}"/>
        <text x="364" y="96" font-family="{FONT_MONO}" font-size="9.5" font-weight="600" fill="{c["accent"]}">MYSQL 8.0</text>
        <text x="364" y="114" font-family="{FONT_MONO}" font-size="8.5" fill="{c["muted"]}">LIVE LEDGER</text>
        <rect x="484" y="76" width="102" height="54" rx="6" fill="{c["card_alt"]}" stroke="{c["warm"]}"/>
        <text x="496" y="96" font-family="{FONT_MONO}" font-size="9.5" font-weight="600" fill="{c["warm"]}">SQLITE MIRROR</text>
        <text x="496" y="114" font-family="{FONT_MONO}" font-size="8.5" fill="{c["muted"]}">CLOUD FALLBACK</text>
        <line x1="454" y1="103" x2="484" y2="103" stroke="{c["text"]}" stroke-width="1.6" stroke-dasharray="3 3"/>
        <rect x="352" y="148" width="234" height="56" rx="6" fill="{c["card_alt"]}" stroke="{c["border"]}"/>
        <text x="366" y="170" font-family="{FONT_MONO}" font-size="9.5" fill="{c["text"]}">13 TABLES · 3 VIEWS · 3 TRIGGERS</text>
        <text x="366" y="190" font-family="{FONT_MONO}" font-size="9.5" fill="{c["muted"]}">4 STORED PROCS · 60+ TXNS</text>
        '''
    else:  # sim
        eyebrow = "SYSTEMS &amp; GAME LOGIC // C"
        title = "Campus Week Sim"
        subtitle = "5-Day Turn-Based Survival Engine in C"
        pill = "PURE C · CLI"
        artwork = f'''
        <!-- Terminal state bars -->
        <rect x="330" y="54" width="278" height="172" rx="8" fill="{c["card"]}" stroke="{c["border_soft"]}"/>
        <text x="350" y="82" font-family="{FONT_MONO}" font-size="10" font-weight="600" fill="{c["accent"]}">$ ./campus-sim --day=3</text>
        <text x="350" y="112" font-family="{FONT_MONO}" font-size="9.5" fill="{c["muted"]}">ENERGY</text>
        <rect x="424" y="103" width="160" height="8" rx="3" fill="{c["border_soft"]}"/>
        <rect x="424" y="103" width="116" height="8" rx="3" fill="{c["accent"]}"/>
        <text x="350" y="140" font-family="{FONT_MONO}" font-size="9.5" fill="{c["muted"]}">GRADES</text>
        <rect x="424" y="131" width="160" height="8" rx="3" fill="{c["border_soft"]}"/>
        <rect x="424" y="131" width="132" height="8" rx="3" fill="{c["accent"]}"/>
        <text x="350" y="168" font-family="{FONT_MONO}" font-size="9.5" fill="{c["muted"]}">STRESS</text>
        <rect x="424" y="159" width="160" height="8" rx="3" fill="{c["border_soft"]}"/>
        <rect x="424" y="159" width="84" height="8" rx="3" fill="{c["warm"]}"/>
        <text x="350" y="202" font-family="{FONT_MONO}" font-size="9.5" fill="{c["text"]}">&gt; CHOOSE ACTION [1-5]: _</text>
        '''

    return f'''<svg xmlns="http://www.w3.org/2000/svg" width="{w}" height="{h}" viewBox="0 0 {w} {h}" role="img" aria-label="{title}">
  <defs>
    <pattern id="cgrid-{slug}-{mode}" width="20" height="20" patternUnits="userSpaceOnUse">
      <circle cx="2" cy="2" r="0.9" fill="{c["grid"]}"/>
    </pattern>
  </defs>
  <rect x="0.5" y="0.5" width="{w-1}" height="{h-1}" rx="12" fill="{c["bg"]}" stroke="{c["border"]}"/>
  <rect x="1" y="1" width="{w-2}" height="{h-2}" rx="11.5" fill="url(#cgrid-{slug}-{mode})"/>

  <!-- Left typography column -->
  <text x="28" y="54" font-family="{FONT_MONO}" font-size="10.5" font-weight="600" letter-spacing="1" fill="{c["accent"]}">{eyebrow}</text>
  <text x="28" y="106" font-family="{FONT_SANS}" font-size="30" font-weight="800" letter-spacing="-0.6" fill="{c["text"]}">{title}</text>
  <text x="28" y="136" font-family="{FONT_SANS}" font-size="13.5" fill="{c["muted"]}">{subtitle}</text>

  <!-- Pill -->
  <rect x="28" y="198" width="144" height="26" rx="6" fill="{c["card"]}" stroke="{c["border"]}"/>
  <circle cx="42" cy="211" r="3.5" fill="{c["warm"]}"/>
  <text x="53" y="215" font-family="{FONT_MONO}" font-size="10" font-weight="600" fill="{c["text"]}">{pill}</text>

  <!-- Right architectural diagram -->
  {artwork}
</svg>'''


def main() -> None:
    ASSETS.mkdir(parents=True, exist_ok=True)
    COVERS.mkdir(parents=True, exist_ok=True)

    days, total_contribs = fetch_contributions()
    repo_stats = fetch_repo_stats()

    for mode in ("dark", "light"):
        (ASSETS / f"hero-{mode}.svg").write_text(render_hero(mode, repo_stats), encoding="utf-8")
        (ASSETS / f"bento-{mode}.svg").write_text(
            render_bento(mode, days, total_contribs, repo_stats), encoding="utf-8"
        )
        (ASSETS / f"repos-btn-{mode}.svg").write_text(render_repos_button(mode), encoding="utf-8")
        for slug in ("spark", "velvet", "reimbursement", "tareekh", "wallet", "sim"):
            (COVERS / f"{slug}-{mode}.svg").write_text(render_cover(slug, mode), encoding="utf-8")

    print(
        f"Generated SVGs for {USERNAME}: "
        f"{total_contribs} contributions, {repo_stats['own_repos']} own repos, "
        f"{repo_stats['stars']} stars, langs={repo_stats['langs']}"
    )


if __name__ == "__main__":
    main()
