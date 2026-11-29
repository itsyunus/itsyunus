#!/usr/bin/env python3
"""Generate monochrome editorial SVG assets for the itsyunus GitHub profile README."""

from __future__ import annotations

import datetime as dt
import html
import json
import os
import re
import urllib.request
from collections import Counter
from pathlib import Path

USERNAME = "itsyunus"
ROOT = Path(__file__).resolve().parent
ASSETS = ROOT / "assets"
DARK_ASSETS = ASSETS / "dark"
CACHE_PATH = ROOT / ".github" / "stats_cache.json"

FALLBACK_STATS = {
    "total_stars": 1,
    "commits_2026": 301,
    "total_prs": 24,
    "total_issues": 3,
    "contributed_to": 20,
    "total_repos": 63,
    "public_repos": 52,
    "languages_by_repo": [
        ("Python", 9),
        ("JavaScript", 7),
        ("TypeScript", 7),
        ("HTML", 5),
        ("C++", 4),
    ],
    "all_repo_languages": [
        ("Python", 9),
        ("JavaScript", 7),
        ("TypeScript", 7),
        ("HTML", 5),
        ("C++", 4),
        ("Rust", 1),
        ("Dart", 1),
        ("Kotlin", 1),
        ("Java", 1),
        ("Jupyter Notebook", 1),
    ],
    "total_contributions": 433,
    "active_days": 95,
    "recent_contributions": [
        {"date": "2026-10-30", "count": 1}, {"date": "2026-10-31", "count": 0},
        {"date": "2026-11-01", "count": 0}, {"date": "2026-11-02", "count": 1},
        {"date": "2026-11-03", "count": 0}, {"date": "2026-11-04", "count": 0},
        {"date": "2026-11-05", "count": 0}, {"date": "2026-11-06", "count": 10},
        {"date": "2026-11-07", "count": 2}, {"date": "2026-11-08", "count": 10},
        {"date": "2026-11-09", "count": 85}, {"date": "2026-11-10", "count": 37},
        {"date": "2026-11-11", "count": 16}, {"date": "2026-11-12", "count": 9},
        {"date": "2026-11-13", "count": 58}, {"date": "2026-11-14", "count": 6},
        {"date": "2026-11-15", "count": 10}, {"date": "2026-11-16", "count": 5},
        {"date": "2026-11-17", "count": 5}, {"date": "2026-11-18", "count": 5},
        {"date": "2026-11-19", "count": 5}, {"date": "2026-11-20", "count": 5},
        {"date": "2026-11-21", "count": 6}, {"date": "2026-11-22", "count": 5},
        {"date": "2026-11-23", "count": 4}, {"date": "2026-11-24", "count": 19},
        {"date": "2026-11-25", "count": 8}, {"date": "2026-11-26", "count": 27},
        {"date": "2026-11-27", "count": 1}, {"date": "2026-11-28", "count": 0},
        {"date": "2026-11-29", "count": 2},
    ],
    "leetcode": {
        "username": "yunuzcodes",
        "current_streak": 11,
        "longest_streak": 11,
        "total_active_days": 45,
        "ranking": 1012913,
        "all_solved": 177,
        "total_submissions": 185,
        "easy": 47,
        "medium": 94,
        "hard": 36,
        "recent_30": [],
    },
}

THEMES = {
    "light": {
        "bone": "#000000",
        "muted": "#000000",
        "dim": "#000000",
        "rule": "#000000",
        "accent": "#000000",
        "ghost": "#000000",
        "ink": "#000000",
        "paper": "#FFFFFF",
    },
    "dark": {
        "bone": "#FFFFFF",
        "muted": "#FFFFFF",
        "dim": "#FFFFFF",
        "rule": "#FFFFFF",
        "accent": "#FFFFFF",
        "ghost": "#FFFFFF",
        "ink": "#FFFFFF",
        "paper": "#000000",
    },
}

MONO_FONT = 'ui-monospace, "SFMono-Regular", "SF Mono", Menlo, Consolas, "Liberation Mono", monospace'


def esc(value: object) -> str:
    return html.escape(str(value), quote=False)


def theme_vars(theme: str) -> str:
    t = THEMES[theme]
    return (
        f':root {{ --bone:{t["bone"]}; --muted:{t["muted"]}; --dim:{t["dim"]}; '
        f'--rule:{t["rule"]}; --accent:{t["accent"]}; --ghost:{t["ghost"]}; '
        f'--ink:{t["ink"]}; --paper:{t["paper"]}; }}'
    )


def wrap_svg(view_box: str, aria_label: str, style: str, body: str, theme: str) -> str:
    return (
        f'<svg viewBox="{view_box}" fill="none" xmlns="http://www.w3.org/2000/svg" '
        f'role="img" aria-label="{esc(aria_label)}">\n'
        f'  <style>\n'
        f'    .mono {{ font-family: {MONO_FONT}; }}\n'
        f'{style}\n'
        f'    {theme_vars(theme)}\n'
        f'  </style>\n'
        f'{body}\n'
        f'</svg>\n'
    )


def write_dual(filename: str, view_box: str, aria_label: str, style: str, body: str) -> None:
    ASSETS.mkdir(parents=True, exist_ok=True)
    DARK_ASSETS.mkdir(parents=True, exist_ok=True)
    (ASSETS / filename).write_text(wrap_svg(view_box, aria_label, style, body, "light"), encoding="utf-8")
    (DARK_ASSETS / filename).write_text(wrap_svg(view_box, aria_label, style, body, "dark"), encoding="utf-8")


def _request_json(url: str, *, headers: dict[str, str], body: dict | None = None) -> dict | list:
    data = json.dumps(body).encode("utf-8") if body is not None else None
    req = urllib.request.Request(url, data=data, headers=headers)
    with urllib.request.urlopen(req, timeout=20) as resp:
        return json.loads(resp.read().decode("utf-8"))


def _scrape_public_contributions() -> tuple[int | None, list[dict]]:
    req = urllib.request.Request(
        f"https://github.com/users/{USERNAME}/contributions",
        headers={"User-Agent": "itsyunus-profile-updater"},
    )
    with urllib.request.urlopen(req, timeout=20) as resp:
        raw = resp.read().decode("utf-8")

    counts_by_id: dict[str, int] = {}
    for m in re.finditer(r'<tool-tip[^>]*for="(contribution-day-component-[^"]+)"[^>]*>(.*?)</tool-tip>', raw, re.S):
        tip = re.sub(r"<[^>]+>", "", m.group(2)).strip()
        hit = re.match(r"(\d+)\s+contributions?", tip)
        counts_by_id[m.group(1)] = int(hit.group(1)) if hit else 0

    days = []
    for m in re.finditer(r"<td\b([^>]*)>", raw):
        attrs = m.group(1)
        dm = re.search(r'data-date="(\d{4}-\d{2}-\d{2})"', attrs)
        if not dm:
            continue
        im = re.search(r'id="(contribution-day-component-[^"]+)"', attrs)
        lm = re.search(r'data-level="(\d)"', attrs)
        cnt = counts_by_id.get(im.group(1), int(lm.group(1)) if lm else 0) if im else (int(lm.group(1)) if lm else 0)
        days.append({"date": dm.group(1), "count": cnt})

    days.sort(key=lambda d: d["date"])
    hm = re.search(r"(\d[\d,]*)\s+contributions?\s+in\s+the\s+last\s+year", raw)
    total = int(hm.group(1).replace(",", "")) if hm else (sum(d["count"] for d in days) if days else None)
    return total, days


def fetch_leetcode_stats(fallback: dict) -> dict:
    lc = dict(fallback)
    try:
        year = dt.date.today().year
        res = _request_json(
            "https://leetcode.com/graphql",
            headers={
                "Content-Type": "application/json",
                "Referer": "https://leetcode.com/yunuzcodes/",
                "User-Agent": "itsyunus-profile-updater",
            },
            body={
                "operationName": "userProfileCalendar",
                "variables": {"username": "yunuzcodes", "year": year},
                "query": """
                  query userProfileCalendar($username: String!, $year: Int) {
                    matchedUser(username: $username) {
                      profile { ranking }
                      submitStatsGlobal { acSubmissionNum { difficulty count submissions } }
                      userCalendar(year: $year) { streak totalActiveDays submissionCalendar }
                    }
                  }
                """,
            },
        )
        matched = (res.get("data") or {}).get("matchedUser") or {}
        cal = matched.get("userCalendar")
        if not cal:
            return lc

        raw_cal = json.loads(cal.get("submissionCalendar") or "{}")
        by_date = {
            dt.datetime.fromtimestamp(int(ts), dt.timezone.utc).date(): int(cnt)
            for ts, cnt in raw_cal.items()
        }
        dates = sorted(by_date)
        longest = cur = 0
        prev = None
        for d in dates:
            if by_date[d] > 0:
                cur = cur + 1 if (prev is not None and (d - prev).days == 1) else 1
                longest = max(longest, cur)
                prev = d
        today = dt.datetime.now(dt.timezone.utc).date()
        recent_30 = [
            {"date": (today - dt.timedelta(days=offset)).isoformat(), "count": by_date.get(today - dt.timedelta(days=offset), 0)}
            for offset in range(29, -1, -1)
        ]
        ac_map = {item["difficulty"]: item for item in (matched.get("submitStatsGlobal") or {}).get("acSubmissionNum", [])}
        current_streak = int(cal.get("streak") or 0)
        lc.update(
            {
                "username": "yunuzcodes",
                "current_streak": current_streak,
                "longest_streak": max(longest, current_streak),
                "total_active_days": int(cal.get("totalActiveDays") or 0),
                "ranking": int((matched.get("profile") or {}).get("ranking") or 0),
                "all_solved": int((ac_map.get("All") or {}).get("count") or 0),
                "total_submissions": int((ac_map.get("All") or {}).get("submissions") or 0),
                "easy": int((ac_map.get("Easy") or {}).get("count") or 0),
                "medium": int((ac_map.get("Medium") or {}).get("count") or 0),
                "hard": int((ac_map.get("Hard") or {}).get("count") or 0),
                "recent_30": recent_30,
            }
        )
    except Exception:
        pass
    return lc


def fetch_github_stats() -> dict:
    stats = dict(FALLBACK_STATS)
    if CACHE_PATH.exists():
        try:
            cached = json.loads(CACHE_PATH.read_text(encoding="utf-8"))
            stats.update(cached)
        except Exception:
            pass

    stats["leetcode"] = fetch_leetcode_stats(stats.get("leetcode") or FALLBACK_STATS["leetcode"])

    token = os.environ.get("GITHUB_TOKEN") or os.environ.get("GH_TOKEN") or ""
    year = dt.date.today().year
    from_iso = f"{year}-01-01T00:00:00Z"
    to_iso = f"{year}-12-31T23:59:59Z"

    if token:
        query = """
        query($login: String!, $from: DateTime!, $to: DateTime!) {
          user(login: $login) {
            repositories(first: 100, ownerAffiliations: OWNER, isFork: false) {
              totalCount
              nodes {
                isPrivate
                stargazerCount
                primaryLanguage { name }
              }
            }
            allRepos: repositories(first: 1, ownerAffiliations: OWNER) { totalCount }
            pullRequests(first: 1) { totalCount }
            issues(first: 1) { totalCount }
            contributionsCollection(from: $from, to: $to) {
              totalCommitContributions
              commitContributionsByRepository(maxRepositories: 100) {
                repository { nameWithOwner }
              }
              contributionCalendar {
                totalContributions
                weeks {
                  contributionDays {
                    date
                    contributionCount
                  }
                }
              }
            }
          }
        }
        """
        try:
            res = _request_json(
                "https://api.github.com/graphql",
                headers={
                    "Authorization": f"bearer {token}",
                    "Content-Type": "application/json",
                    "User-Agent": "itsyunus-profile-updater",
                },
                body={"query": query, "variables": {"login": USERNAME, "from": from_iso, "to": to_iso}},
            )
            user = res.get("data", {}).get("user")
            if user:
                nodes = user["repositories"]["nodes"]
                lang_counts: Counter[str] = Counter()
                public_repos = 0
                stars = 0
                for node in nodes:
                    stars += int(node.get("stargazerCount") or 0)
                    if not node.get("isPrivate"):
                        public_repos += 1
                        lang = (node.get("primaryLanguage") or {}).get("name")
                        if lang:
                            lang_counts[lang] += 1
                cc = user["contributionsCollection"]
                cal = cc.get("contributionCalendar") or {}
                days = [
                    {"date": d["date"], "count": int(d["contributionCount"])}
                    for w in cal.get("weeks", [])
                    for d in w.get("contributionDays", [])
                ]
                stats.update(
                    {
                        "total_stars": stars,
                        "commits_2026": int(cc.get("totalCommitContributions") or 0),
                        "total_prs": int(user["pullRequests"]["totalCount"]),
                        "total_issues": int(user["issues"]["totalCount"]),
                        "contributed_to": len(cc.get("commitContributionsByRepository") or []),
                        "total_repos": int(user["allRepos"]["totalCount"]),
                        "public_repos": public_repos,
                        "languages_by_repo": lang_counts.most_common(5),
                        "all_repo_languages": lang_counts.most_common(),
                        "total_contributions": int(cal.get("totalContributions") or stats["total_contributions"]),
                        "active_days": sum(1 for d in days if d["count"] > 0) or stats["active_days"],
                        "recent_contributions": days[-31:] if days else stats["recent_contributions"],
                    }
                )
                CACHE_PATH.parent.mkdir(parents=True, exist_ok=True)
                CACHE_PATH.write_text(json.dumps(stats, indent=2), encoding="utf-8")
                return stats
        except Exception:
            pass

    # Public REST + calendar fallback
    try:
        headers = {
            "User-Agent": "itsyunus-profile-updater",
            "Accept": "application/vnd.github+json",
        }
        user_info = _request_json(f"https://api.github.com/users/{USERNAME}", headers=headers)
        repos = _request_json(
            f"https://api.github.com/users/{USERNAME}/repos?per_page=100&type=owner",
            headers=headers,
        )
        lang_counts: Counter[str] = Counter()
        stars = 0
        for r in repos:
            stars += int(r.get("stargazers_count") or 0)
            if not r.get("fork") and r.get("language"):
                lang_counts[r["language"]] += 1
        stats["public_repos"] = int(user_info.get("public_repos") or stats["public_repos"])
        stats["total_stars"] = stars
        if lang_counts:
            stats["languages_by_repo"] = lang_counts.most_common(5)
            stats["all_repo_languages"] = lang_counts.most_common()
    except Exception:
        pass

    try:
        total, days = _scrape_public_contributions()
        if days:
            stats["recent_contributions"] = days[-31:]
            stats["active_days"] = sum(1 for d in days if d["count"] > 0)
        if total is not None:
            stats["total_contributions"] = total
    except Exception:
        pass

    CACHE_PATH.parent.mkdir(parents=True, exist_ok=True)
    CACHE_PATH.write_text(json.dumps(stats, indent=2), encoding="utf-8")
    return stats


def build_header() -> None:
    style = """    .draw { stroke-dasharray: 1000; stroke-dashoffset: 1000; animation: draw 1.4s cubic-bezier(.6,0,.2,1) forwards; }
    @keyframes draw { to { stroke-dashoffset: 0; } }
    .rise { opacity: 0; animation: rise .9s cubic-bezier(.2,.7,.2,1) forwards; }
    @keyframes rise { from { opacity:0;transform:translateY(12px); } to { opacity:1;transform:translateY(0); } }
    .fade { opacity: 0; animation: fade .7s ease forwards; }
    @keyframes fade { to { opacity: 1; } }
    .a1{animation-delay:.2s} .a2{animation-delay:.5s} .a3{animation-delay:.9s} .a4{animation-delay:1.2s} .a5{animation-delay:1.4s} .a6{animation-delay:1.7s}
    @media (prefers-reduced-motion: reduce) {
      .draw,.rise,.fade { animation: none; }
      .draw{stroke-dashoffset:0} .rise,.fade{opacity:1}
    }"""
    body = """  <line class="draw a1" x1="48" y1="58" x2="952" y2="58" stroke="var(--rule)" stroke-width="1"/>
  <g class="fade a1">
    <text class="mono" fill="var(--muted)" x="48" y="44" font-size="11" letter-spacing="3.5">PORTFOLIO — INDEX Nº 001</text>
    <text class="mono" fill="var(--muted)" x="952" y="44" font-size="11" letter-spacing="3.5" text-anchor="end">BENGALURU, IN — 12.97° N</text>
  </g>

  <g class="rise a2">
    <text fill="var(--bone)" class="mono" x="46" y="176" font-size="66" letter-spacing="-2">Shaik Mohammad Yunus</text>
  </g>
  <g class="fade a3">
    <text fill="var(--muted)" class="mono" x="48" y="214" font-size="19">Data Specialist &amp; ML Builder — Bengaluru, India.</text>
  </g>

  <g class="fade a4">
    <text fill="var(--dim)" class="mono" x="48" y="274" font-size="12.5" letter-spacing="1">focus  ▸</text>
    <text fill="var(--accent)" class="mono" x="128" y="274" font-size="12.5" letter-spacing="1">GPU telemetry · ETL pipelines · applied ML · full-stack systems</text>
  </g>
  <g class="fade a5">
    <text fill="var(--dim)" class="mono" x="48" y="300" font-size="12.5" letter-spacing="1">NVIDIA · formerly Cautio · Azure AI-900 &amp; Oracle Cloud certified</text>
  </g>

  <line class="draw a5" x1="48" y1="342" x2="952" y2="342" stroke="var(--rule)" stroke-width="1"/>
  <g class="fade a6">
    <text fill="var(--muted)" class="mono" x="48" y="374" font-size="11.5" letter-spacing="3">DATA &amp; TELEMETRY</text>
    <text fill="var(--accent)" class="mono" x="242" y="374" font-size="11.5">·</text>
    <text fill="var(--muted)" class="mono" x="270" y="374" font-size="11.5" letter-spacing="3">APPLIED ML</text>
    <text fill="var(--accent)" class="mono" x="412" y="374" font-size="11.5">·</text>
    <text fill="var(--muted)" class="mono" x="440" y="374" font-size="11.5" letter-spacing="3">FULL-STACK SYSTEMS</text>
    <text fill="var(--muted)" class="mono" x="952" y="374" font-size="11.5" letter-spacing="3" text-anchor="end">LPU — AUG 2026</text>
  </g>"""
    write_dual("header-v1.svg", "0 0 1000 400", "Shaik Mohammad Yunus — Data Specialist and ML Builder", style, body)


def build_sections() -> None:
    sections = [
        ("01", "WHOAMI", "~/01-whoami", 248, 831),
        ("02", "SYSTEM MAP", "~/02-ecosystem", 308, 807),
        ("03", "PROJECTS", "~/03-projects", 278, 823),
        ("04", "TELEMETRY", "~/04-telemetry", 278, 815),
        ("05", "THE ROUTE", "~/05-journey", 278, 840),
        ("06", "STACK", "~/06-stack", 233, 857),
    ]
    style = """    .draw { stroke: var(--rule); stroke-width: 1; stroke-dasharray: 760; stroke-dashoffset: 760; animation: d 1.3s cubic-bezier(.6,0,.2,1) .2s forwards; }
    @keyframes d { to { stroke-dashoffset: 0; } }
    .f { opacity: 0; animation: f .8s ease .1s forwards; }
    @keyframes f { to { opacity: 1; } }
    @media (prefers-reduced-motion: reduce) {
      .draw,.f { animation: none; } .draw { stroke-dashoffset: 0; } .f { opacity: 1; }
    }"""
    for num, label, slug, x1, x2 in sections:
        body = f"""  <g class="f">
    <text class="mono" x="48" y="68" font-size="52" fill="var(--ghost)">{num}</text>
    <text class="mono" x="128" y="58" font-size="14" fill="var(--accent)" letter-spacing="6">{label}</text>
    <text class="mono" x="952" y="58" font-size="11" fill="var(--muted)" letter-spacing="2" text-anchor="end">{slug}</text>
  </g>
  <line class="draw" x1="{x1}" y1="53" x2="{x2}" y2="53"/>"""
        write_dual(f"s{num}.svg", "0 0 1000 92", f"Section {num} — {label}", style, body)


def build_whoami() -> None:
    style = """    .rise { opacity: 0; animation: rise .7s cubic-bezier(.2,.7,.2,1) forwards; }
    @keyframes rise { from { opacity:0;transform:translateY(8px); } to { opacity:1;transform:translateY(0); } }
    .a1{animation-delay:.1s} .a2{animation-delay:.2s} .a3{animation-delay:.35s} .a4{animation-delay:.5s} .a5{animation-delay:.65s} .a6{animation-delay:.8s}
    @media (prefers-reduced-motion: reduce) { .rise { animation: none; opacity: 1; } }"""
    body = """  <text class="mono rise a1" x="48" y="32" font-size="16" fill="var(--bone)">Data Specialist at NVIDIA in Bengaluru; B.Tech (Hons.) CS graduate from LPU.</text>
  <text class="mono rise a2" x="48" y="60" font-size="16" fill="var(--bone)">building across data &amp; code — Python · SQL · PyTorch · Power BI · React · TypeScript.</text>
  <text class="mono rise a3" x="48" y="88" font-size="15" fill="var(--muted)">turning noisy telemetry and operational signals into clear decisions and shipped tools.</text>

  <line class="rise a4" x1="48" y1="116" x2="952" y2="116" stroke="var(--rule)" stroke-width="1" opacity=".5"/>

  <text class="mono rise a4" x="48"  y="148" font-size="11" fill="var(--muted)" letter-spacing="2.5">FOCUS</text>
  <text class="mono rise a4" x="154" y="148" font-size="15" fill="var(--bone)">GPU Telemetry · ETL Automation · Applied ML · Full-Stack Systems</text>

  <text class="mono rise a5" x="48"  y="182" font-size="11" fill="var(--muted)" letter-spacing="2.5">STATUS</text>
  <text class="mono rise a5" x="154" y="182" font-size="15" fill="var(--accent)">building at NVIDIA · open to impactful collaborations &amp; applied ML</text>

  <text class="mono rise a6" x="48"  y="216" font-size="11" fill="var(--muted)" letter-spacing="2.5">CERTS</text>
  <text class="mono rise a6" x="154" y="216" font-size="15" fill="var(--bone)">Microsoft Azure AI-900 · Oracle Cloud (OCI) · IJSREM 2026 Published</text>"""
    write_dual("whoami.svg", "0 0 1000 236", "whoami — bio, focus, status, certifications", style, body)


def build_ecosystem() -> None:
    style = """    .node { fill: none; stroke: var(--rule); stroke-width: 1; }
    .nodeC { fill: none; stroke: var(--rule); stroke-width: 1; }
    .wire { stroke: var(--rule); stroke-width: 1; stroke-dasharray: 500; stroke-dashoffset: 500; animation: draw 1.6s cubic-bezier(.6,0,.2,1) forwards; }
    @keyframes draw { to { stroke-dashoffset: 0; } }
    .w1{animation-delay:.2s}.w2{animation-delay:.32s}.w3{animation-delay:.44s}.w4{animation-delay:.56s}.w5{animation-delay:.68s}.w6{animation-delay:.8s}.w7{animation-delay:.92s}.w8{animation-delay:1.04s}.w9{animation-delay:1.16s}
    .flow { stroke: var(--muted); stroke-width: 1; opacity: .2; stroke-dasharray: 3 9; animation: march 1.4s linear infinite; }
    @keyframes march { to { stroke-dashoffset: -12; } }
    .pop { opacity: 0; animation: pop .7s cubic-bezier(.2,.7,.2,1) forwards; }
    @keyframes pop { from{opacity:0;transform:translateY(10px)} to{opacity:1;transform:translateY(0)} }
    .p0{animation-delay:.1s}.p1{animation-delay:.9s}.p2{animation-delay:1.0s}.p3{animation-delay:1.1s}.p4{animation-delay:1.2s}.p5{animation-delay:1.3s}.p6{animation-delay:1.4s}.p7{animation-delay:1.5s}.p8{animation-delay:1.6s}.p9{animation-delay:1.7s}.p10{animation-delay:1.9s}.p11{animation-delay:2.0s}.p12{animation-delay:2.1s}.p13{animation-delay:2.2s}
    @media (prefers-reduced-motion: reduce) {
      .wire,.flow,.pop { animation: none; }
      .wire{stroke-dashoffset:0} .pop{opacity:1} .flow{opacity:.1}
    }"""

    nodes = [
        ("p1", 75, 138, "leetcode autosol", "GH Actions · daily sync"),
        ("p2", 30, 268, "autotyper", "Python · PyQt5 · tray"),
        ("p3", 85, 388, "cookie pusher", "Chrome ext · WebCrypto"),
        ("p4", 300, 76, "gpu telemetry", "NVIDIA · 500K+ records"),
        ("p5", 545, 83, "fleet heatmap", "Cautio · geospatial BI"),
        ("p6", 755, 158, "char-aware lm", "PyTorch · -3% perplexity"),
        ("p7", 760, 293, "time-llm trader", "Sentiment · Go · AWS"),
        ("p8", 270, 438, "scheme rag", "Streamlit · PDF Q&A"),
        ("p9", 630, 393, "air bharat", "Flight ops · RAG · JS"),
        ("p11", 100, 554, "neighborfit", "React · TS · ranking"),
        ("p12", 410, 525, "rustome oem", "Rust · multi-SQL ORM"),
        ("p13", 720, 554, "meraki policy", "LaunchED · Rails · Redux"),
    ]
    wires = [
        ("w1", 419, 252, 244, 192),
        ("w2", 405, 284, 210, 291),
        ("w3", 433, 308, 240, 388),
        ("w4", 483, 252, 407, 130),
        ("w5", 522, 252, 614, 137),
        ("w6", 595, 254, 755, 210),
        ("w7", 595, 291, 760, 310),
        ("w8", 479, 308, 380, 438),
        ("w9", 550, 308, 678, 393),
        ("w9", 471, 308, 218, 554),
        ("w9", 500, 308, 500, 525),
        ("w9", 529, 308, 782, 554),
    ]

    cutout_rects = ['      <rect x="405" y="252" width="190" height="56" fill="black"/>']
    for _, x, y, _, _ in nodes:
        cutout_rects.append(f'      <rect x="{x}" y="{y}" width="180" height="54" fill="black"/>')

    wire_lines = [
        f'    <line class="wire {cls}" x1="{x1}" y1="{y1}" x2="{x2}" y2="{y2}"/>'
        for cls, x1, y1, x2, y2 in wires
    ]
    flow_lines = [
        f'    <line class="flow" x1="{x1}" y1="{y1}" x2="{x2}" y2="{y2}"/>'
        for _, x1, y1, x2, y2 in wires
    ]
    node_blocks = []
    for cls, x, y, title, sub in nodes:
        cx = x + 90
        node_blocks.append(
            f'  <g class="pop {cls}"><rect class="node" x="{x}" y="{y}" width="180" height="54" rx="2"/>'
            f'<text fill="var(--bone)" class="mono" x="{cx}" y="{y+23}" font-size="12" letter-spacing="1" text-anchor="middle">{esc(title)}</text>'
            f'<text fill="var(--muted)" class="mono" x="{cx}" y="{y+42}" font-size="9" letter-spacing="1" text-anchor="middle">{esc(sub)}</text></g>'
        )

    body = "\n".join(
        [
            "  <defs>",
            '    <mask id="node-cutouts" maskUnits="userSpaceOnUse" x="0" y="0" width="1000" height="680">',
            '      <rect x="0" y="0" width="1000" height="680" fill="white"/>',
            *cutout_rects,
            "    </mask>",
            "  </defs>",
            "",
            '  <line x1="48" y1="40" x2="952" y2="40" stroke="var(--rule)"/>',
            '  <text fill="var(--muted)" class="mono" x="48" y="28" font-size="11" letter-spacing="3.5">SYSTEM MAP — EVERYTHING FROM ONE PIPELINE</text>',
            '  <text fill="var(--muted)" class="mono" x="952" y="28" font-size="11" letter-spacing="3.5" text-anchor="end">FIG. 01</text>',
            "",
            '  <g mask="url(#node-cutouts)">',
            *wire_lines,
            "  </g>",
            '  <g mask="url(#node-cutouts)">',
            *flow_lines,
            "  </g>",
            "",
            '  <text fill="var(--accent)" class="mono pop p10" x="165" y="118" font-size="10" letter-spacing="3" text-anchor="middle">AUTOMATION</text>',
            '  <text fill="var(--accent)" class="mono pop p10" x="512" y="60" font-size="10" letter-spacing="3" text-anchor="middle">DATA &amp; TELEMETRY</text>',
            '  <text fill="var(--accent)" class="mono pop p10" x="845" y="142" font-size="10" letter-spacing="3" text-anchor="middle">APPLIED ML</text>',
            '  <text fill="var(--accent)" class="mono pop p10" x="500" y="603" font-size="10" letter-spacing="3" text-anchor="middle">FULL-STACK</text>',
            '  <text fill="var(--accent)" class="mono pop p10" x="500" y="625" font-size="10" letter-spacing="3" text-anchor="middle">RESEARCH &amp; CLIENT WORK</text>',
            "",
            '  <g class="pop p0">',
            '    <rect class="nodeC" x="405" y="252" width="190" height="56" rx="2"/>',
            '    <text fill="var(--bone)" class="mono" x="500" y="276" font-size="13" letter-spacing="2" text-anchor="middle">YUNUS.SYS</text>',
            '    <text fill="var(--muted)" class="mono" x="500" y="294" font-size="8.5" letter-spacing="0.5" text-anchor="middle">data · ml · build pipeline</text>',
            "  </g>",
            "",
            *node_blocks,
            "",
            '  <line x1="48" y1="650" x2="952" y2="650" stroke="var(--rule)"/>',
            '  <text fill="var(--dim)" class="mono" x="952" y="672" font-size="10" letter-spacing="2" text-anchor="end">DASHED LINES — DATA IN MOTION</text>',
        ]
    )
    write_dual(
        "ecosystem.svg",
        "0 0 1000 680",
        "System map: automation tools, data and telemetry pipelines, applied ML, full-stack systems",
        style,
        body,
    )


def build_projects() -> None:
    items = [
        (
            "01 / CHARACTER-AWARE LANGUAGE MODEL",
            "Character-level neural language model combining Highway and convolutional blocks, evaluated on UD EWT.",
            "Lowered perplexity on unseen words by 3% compared with same-size state-of-the-art baselines.",
            "PYTORCH · NLP · CONVOLUTIONAL · HIGHWAY NETWORKS · UD EWT",
        ),
        (
            "02 / TIME-LLM & SENTIMENT TRADING",
            "Algorithmic trading research pairing Time-LLM sequence models with financial news sentiment analysis.",
            "Back-tested strategies in R, served via Flask and Go APIs to React, and hosted on AWS SageMaker.",
            "PYTORCH · R · FLASK · GO · REACT · AWS SAGEMAKER",
        ),
        (
            "03 / GPU TELEMETRY & ETL SUITE",
            "Telemetry analysis across 500K+ GPU performance records at NVIDIA using Python, SQL, and Power BI.",
            "Lifted resource allocation efficiency by 40%, cut reporting turnaround 38%, and reached 99.4% accuracy.",
            "PYTHON · SQL · POWER BI · ETL AUTOMATION · DATA QUALITY",
        ),
        (
            "04 / FLEET INCIDENT HEATMAP",
            "Geospatial fleet-safety analytics platform visualizing incident hot zones and vehicle diagnostics in India.",
            "Built around Cautio operational telemetry to turn 250K+ records into fast hotspot investigation views.",
            "JAVASCRIPT · GEOSPATIAL · TELEMETRY · POWER BI · VERCEL",
        ),
        (
            "05 / AIR BHARAT (FLIGHT-OPS RAG)",
            "Flight-operations and passenger-assistance application combining retrieval-augmented generation with LLMs.",
            "Surfaces structured operational procedures and travel support responses through a deployed web interface.",
            "JAVASCRIPT · RAG · HOSTED LLMS · FLIGHT OPS · VERCEL",
        ),
        (
            "06 / NEIGHBORFIT",
            "Neighborhood matching platform that scores and ranks localities against weighted lifestyle preferences.",
            "Built in React and TypeScript to compare affordability, commute priorities, and neighborhood fit scores.",
            "REACT · TYPESCRIPT · TAILWIND · RANKING MODEL · VERCEL",
        ),
        (
            "07 / SCHEME RESEARCH ASSISTANT",
            "Streamlit RAG workspace for asking natural-language questions across uploaded public-scheme PDFs.",
            "Indexes institutional documents into searchable chunks for rapid policy lookup and citation-backed Q&A.",
            "PYTHON · STREAMLIT · RAG · PDF PARSING · NLP",
        ),
        (
            "08 / RUSTOME OEM",
            "Lightweight Rust ORM and query-generation engine supporting PostgreSQL, MySQL, and SQLite backends.",
            "Provides typed query builders and schema-aware execution paths with zero heavyweight runtime overhead.",
            "RUST · POSTGRESQL · MYSQL · SQLITE · ORM",
        ),
        (
            "09 / MERAKI POLICY MANAGEMENT",
            "Dashboard policy-management features built at LaunchED Global across React, Redux, and Ruby on Rails.",
            "Partnered across 20+ business requirements while automating SQL and Excel operational reporting.",
            "REACT · REDUX · RUBY ON RAILS · SQL · POWER BI",
        ),
        (
            "10 / LEETCODE AUTOSOL",
            "Automated GitHub Actions workflow that fetches, organizes, and commits daily LeetCode challenge solutions.",
            "Includes a Telegram daemon and notification pipeline to track daily problem status automatically.",
            "PYTHON · GITHUB ACTIONS · GRAPHQL · TELEGRAM BOT · AUTOMATION",
        ),
        (
            "11 / LEETCODE COOKIE PUSHER",
            "Chrome extension that captures a LeetCode session token and pushes it encrypted to a GitHub repository.",
            "Uses public-key encryption so automated problem-sync workflows stay authenticated without manual copy.",
            "JAVASCRIPT · CHROME EXTENSION · WEBCRYPTO · GITHUB API",
        ),
        (
            "12 / BRITISH AUCTION RFQ SYSTEM",
            "Reverse-auction procurement platform for managing supplier quotations and time-boxed competitive bidding.",
            "Streamlines vendor comparison, quote validation, and transparent price discovery across RFQ rounds.",
            "JAVASCRIPT · PROCUREMENT · RFQ · REVERSE AUCTION · VERCEL",
        ),
        (
            "13 / SHAMIR'S SECRET SHARING (C++)",
            "Arbitrary-precision polynomial interpolation solver in C++ for threshold secret reconstruction.",
            "Handles multi-base encoded shares and large integer arithmetic without precision loss.",
            "C++ · BIG-INT ARITHMETIC · POLYNOMIAL INTERPOLATION · CRYPTOGRAPHY",
        ),
        (
            "14 / SQL KPI & FUNNEL ANALYTICS",
            "Analytical SQL and Python suite for e-commerce funnel conversion tracking and Power BI KPI modeling.",
            "Structures product-view, cart, and sales cohorts into reproducible SQL views and executive measures.",
            "SQL · PYTHON · MYSQL · POWER BI · FUNNEL ANALYTICS",
        ),
        (
            "15 / NEWSLY & EXPENSE TRACKER",
            "Mobile utility suite built in Flutter: an offline-first student budget tracker and AI news reader.",
            "Pairs local persistence and category summaries with NewsAPI headlines, AI briefs, and text-to-speech.",
            "FLUTTER · DART · NEWSAPI · TTS · OFFLINE STORAGE",
        ),
    ]

    delays = "\n".join(f"    .r{i}{{animation-delay:{i*0.05:.2f}s}}" for i in range(1, 16))
    style = f"""    .row {{ opacity:0; animation:reveal .55s cubic-bezier(.2,.7,.2,1) forwards; }}
    .rule {{ stroke:var(--ink); stroke-width:1; }}
    .title {{ fill:var(--ink); font-size:17px; font-weight:700; letter-spacing:.8px; }}
    .copy {{ fill:var(--ink); font-size:12px; }}
    .meta {{ fill:var(--ink); font-size:11px; letter-spacing:.4px; }}
    @keyframes reveal {{ from {{ opacity:0; }} to {{ opacity:1; }} }}
{delays}
    @media (prefers-reduced-motion:reduce) {{ .row {{ animation:none; opacity:1; }} }}"""

    blocks = ['  <g class="mono">']
    for idx, (title, line1, line2, meta) in enumerate(items):
        y = 20 + idx * 110
        blocks.append(
            f'    <g class="row r{idx+1}" transform="translate(0 {y})">\n'
            f'      <text class="title" x="48" y="24">{esc(title)}</text>\n'
            f'      <text class="copy" x="48" y="49">{esc(line1)}</text>\n'
            f'      <text class="copy" x="48" y="68">{esc(line2)}</text>\n'
            f'      <text class="meta" x="48" y="87">{esc(meta)}</text>\n'
            f'      <line class="rule" x1="48" y1="104" x2="952" y2="104"/>\n'
            f'    </g>'
        )
    blocks.append("  </g>")
    write_dual("projects.svg", "0 0 1000 1690", "Fifteen projects by Shaik Mohammad Yunus", style, "\n".join(blocks))


def build_telemetry(stats: dict) -> None:
    lang_pairs = stats.get("all_repo_languages") or FALLBACK_STATS["all_repo_languages"]
    total_lang_repos = sum(c for _, c in lang_pairs) or 1
    top5 = lang_pairs[:5]
    other_count = max(0, total_lang_repos - sum(c for _, c in top5))
    rows = [(name.lower(), count) for name, count in top5]
    if other_count > 0:
        rows.append(("rust · dart · other", other_count))

    # Normalize percentages to sum cleanly to 100
    pcts = [round(c * 100 / total_lang_repos) for _, c in rows]
    if pcts and sum(pcts) != 100:
        pcts[0] += 100 - sum(pcts)
    max_pct = max(pcts) or 1

    bar_rows = []
    for idx, ((label, _), pct) in enumerate(zip(rows, pcts), start=1):
        y_text = 108 + (idx - 1) * 38
        y_bar = y_text + 8
        width = max(18, round((pct / max_pct) * 230))
        fill = "var(--accent)" if idx == 1 else "var(--bone)"
        bar_rows.append(
            f'    <text fill="var(--bone)" x="48" y="{y_text}">{esc(label)}</text>'
            f'<rect class="bar g{idx}" x="48" y="{y_bar}" width="{width}" height="6" fill="{fill}"/>'
            f'<text fill="var(--muted)" x="{48 + width + 10}" y="{y_bar + 7}" font-size="10">{pct}%</text>'
        )

    style = """    .bar { transform: scaleX(0); transform-box: fill-box; transform-origin: left center; animation: grow 1.2s cubic-bezier(.2,.7,.2,1) forwards; }
    @keyframes grow { to { transform: scaleX(1); } }
    .g1{animation-delay:.3s}.g2{animation-delay:.45s}.g3{animation-delay:.6s}.g4{animation-delay:.75s}.g5{animation-delay:.9s}.g6{animation-delay:1.05s}
    .spark { stroke-dasharray: 700; stroke-dashoffset: 700; animation: draw 2.2s cubic-bezier(.6,0,.2,1) .5s forwards; }
    @keyframes draw { to { stroke-dashoffset: 0; } }
    .dot { opacity: 0; animation: fade .4s ease forwards; }
    .d1{animation-delay:1.0s}.d2{animation-delay:1.3s}.d3{animation-delay:1.6s}.d4{animation-delay:1.9s}.d5{animation-delay:2.2s}.d6{animation-delay:2.5s}
    @keyframes fade { to { opacity: 1; } }
    .rise { opacity: 0; animation: rise .8s cubic-bezier(.2,.7,.2,1) forwards; }
    @keyframes rise { from{opacity:0;transform:translateY(10px)} to{opacity:1;transform:translateY(0)} }
    .n1{animation-delay:.5s}.n2{animation-delay:.7s}.n3{animation-delay:.9s}.n4{animation-delay:1.1s}
    .ping { transform-box: fill-box; transform-origin: center; animation: ping 2.2s ease-out infinite; }
    @keyframes ping { 0%{transform:scale(.4);opacity:.9} 80%,100%{transform:scale(2.8);opacity:0} }
    @media (prefers-reduced-motion: reduce) {
      .bar,.spark,.dot,.rise,.ping { animation: none; }
      .bar{transform:scaleX(1)} .spark{stroke-dashoffset:0} .dot,.rise{opacity:1} .ping{opacity:0}
    }"""

    total_repos = stats.get("total_repos") or stats.get("public_repos") or 63
    body = "\n".join(
        [
            '  <line x1="48" y1="40" x2="952" y2="40" stroke="var(--rule)"/>',
            '  <text fill="var(--muted)" class="mono" x="48" y="28" font-size="11" letter-spacing="3.5">TELEMETRY — WHAT THE HANDS ARE DOING</text>',
            '  <text fill="var(--muted)" class="mono" x="952" y="28" font-size="11" letter-spacing="3.5" text-anchor="end">FIG. 02</text>',
            '  <line x1="360" y1="64" x2="360" y2="296" stroke="var(--rule)" opacity=".4"/>',
            '  <line x1="688" y1="64" x2="688" y2="296" stroke="var(--rule)" opacity=".4"/>',
            "",
            '  <text fill="var(--dim)" class="mono" x="48" y="78" font-size="10" letter-spacing="2.5">LANGUAGE DISTRIBUTION · REPOS</text>',
            '  <g class="mono" font-size="11">',
            *bar_rows,
            "  </g>",
            "",
            '  <text fill="var(--dim)" class="mono" x="392" y="78" font-size="10" letter-spacing="2.5">SHIPPING VELOCITY · 2022 → 2026</text>',
            "  <g>",
            '    <line x1="392" y1="252" x2="656" y2="252" stroke="var(--rule)"/>',
            '    <polyline class="spark" points="392,240 440,234 488,216 536,192 584,154 622,114 656,92" stroke="var(--accent)" stroke-width="1.5" fill="none"/>',
            '    <circle class="dot d1" cx="440" cy="234" r="2.5" fill="var(--bone)"/>',
            '    <circle class="dot d2" cx="488" cy="216" r="2.5" fill="var(--bone)"/>',
            '    <circle class="dot d3" cx="536" cy="192" r="2.5" fill="var(--bone)"/>',
            '    <circle class="dot d4" cx="584" cy="154" r="2.5" fill="var(--bone)"/>',
            '    <circle class="ping" cx="622" cy="114" r="4" stroke="var(--accent)" fill="none"/>',
            '    <circle class="dot d5" cx="622" cy="114" r="3" fill="var(--accent)"/>',
            '    <text fill="var(--dim)" class="mono" x="392" y="272" font-size="9.5" letter-spacing="1.5">\'22</text>',
            '    <text fill="var(--dim)" class="mono" x="524" y="272" font-size="9.5" letter-spacing="1.5">\'24</text>',
            '    <text fill="var(--dim)" class="mono" x="640" y="272" font-size="9.5" letter-spacing="1.5">\'26</text>',
            '    <text fill="var(--muted)" class="mono dot d6" x="392" y="300" font-size="10" letter-spacing="1.5">trend — <tspan fill="var(--accent)">accelerating</tspan></text>',
            "  </g>",
            "",
            "  <g>",
            f'    <g class="rise n1"><text fill="var(--bone)" class="mono" x="716" y="118" font-size="42">{total_repos}</text><text fill="var(--muted)" class="mono" x="786" y="112" font-size="9.5" letter-spacing="2">REPOSITORIES</text></g>',
            '    <g class="rise n2"><text fill="var(--bone)" class="mono" x="716" y="178" font-size="42">15</text><text fill="var(--muted)" class="mono" x="786" y="172" font-size="9.5" letter-spacing="2">PROJECTS DOCUMENTED</text></g>',
            '    <g class="rise n3"><text fill="var(--bone)" class="mono" x="716" y="238" font-size="42">4</text><text fill="var(--muted)" class="mono" x="786" y="232" font-size="9.5" letter-spacing="2">DOMAINS · DATA/ML/WEB/CLI</text></g>',
            '    <g class="rise n4"><text fill="var(--accent)" class="mono" x="714" y="298" font-size="42">∞</text><text fill="var(--muted)" class="mono" x="786" y="292" font-size="9.5" letter-spacing="2">PIPELINES &amp; QUERIES TUNED</text></g>',
            "  </g>",
        ]
    )
    write_dual(
        "telemetry.svg",
        "0 0 1000 330",
        "Telemetry: language distribution, shipping velocity 2022 to 2026, repository and domain counters",
        style,
        body,
    )


PANEL_STYLE = """    .mono { font-family: ui-monospace, "SFMono-Regular", "SF Mono", Menlo, Consolas, "Liberation Mono", monospace; fill:var(--ink); }
    .panel,.rule,.bar { fill:none; stroke:var(--ink); stroke-width:1; }
    .fill { fill:var(--ink); }
    .grow { transform:scaleX(0); transform-box:fill-box; transform-origin:left center; animation:grow .8s cubic-bezier(.2,.7,.2,1) forwards; }
    .g2{animation-delay:.1s}.g3{animation-delay:.2s}.g4{animation-delay:.3s}.g5{animation-delay:.4s}
    @keyframes grow { to { transform:scaleX(1); } }
    @media (prefers-reduced-motion:reduce) { .grow { animation:none; transform:scaleX(1); } }"""


def build_github_stats(stats: dict) -> None:
    langs = stats.get("languages_by_repo") or FALLBACK_STATS["languages_by_repo"]
    max_lang = max((c for _, c in langs), default=1) or 1
    lang_rows = []
    for idx, (lang, count) in enumerate(langs[:5]):
        y_text = 105 + idx * 36
        y_bar = 94 + idx * 36
        fill_w = max(14, round((count / max_lang) * 215))
        cls = "fill grow" if idx == 0 else f"fill grow g{idx+1}"
        lang_rows.append(
            f'    <text x="548" y="{y_text}" font-size="10">{esc(lang.upper())}</text>'
            f'<rect class="bar" x="660" y="{y_bar}" width="270" height="12"/>'
            f'<rect class="{cls}" x="660" y="{y_bar}" width="{fill_w}" height="12"/>'
        )

    year = dt.date.today().year
    left_rows = [
        ("TOTAL STARS", stats["total_stars"]),
        (f"{year} COMMITS", stats["commits_2026"]),
        ("TOTAL PULL REQUESTS", stats["total_prs"]),
        ("TOTAL ISSUES", stats["total_issues"]),
        ("CONTRIBUTED TO", stats["contributed_to"]),
    ]
    stat_lines = [
        f'    <text x="52" y="{110 + idx * 36}" font-size="11" letter-spacing="1">{label}</text>'
        f'<text x="436" y="{110 + idx * 36}" font-size="13" text-anchor="end">{val}</text>'
        for idx, (label, val) in enumerate(left_rows)
    ]

    body = "\n".join(
        [
            '  <rect class="panel" x="24" y="20" width="456" height="270" rx="2"/>',
            '  <rect class="panel" x="520" y="20" width="456" height="270" rx="2"/>',
            "",
            '  <g class="mono">',
            '    <text x="52" y="58" font-size="15" font-weight="700" letter-spacing="2">GITHUB STATS</text>',
            '    <line class="rule" x1="52" y1="72" x2="452" y2="72"/>',
            *stat_lines,
            "",
            '    <text x="548" y="58" font-size="15" font-weight="700" letter-spacing="2">LANGUAGES BY REPOSITORY</text>',
            '    <line class="rule" x1="548" y1="72" x2="948" y2="72"/>',
            *lang_rows,
            "  </g>",
        ]
    )
    write_dual("github-stats.svg", "0 0 1000 310", "GitHub statistics and repository languages", PANEL_STYLE, body)


def build_activity(stats: dict) -> None:
    style = PANEL_STYLE + """
    .grid { stroke:var(--ink); stroke-width:1; opacity:.18; stroke-dasharray:3 5; }
    .line { stroke:var(--ink); stroke-width:1.8; fill:none; stroke-dasharray:1800; stroke-dashoffset:1800; animation:draw 1.8s cubic-bezier(.4,0,.2,1) forwards; }
    .area { fill:var(--ink); opacity:.11; }
    .pt { fill:var(--ink); opacity:0; animation:fade .4s ease 1.1s forwards; }
    .pulse { animation:pulse 2.2s ease-in-out infinite; }
    .ring { transform-box:fill-box; transform-origin:center; animation:ring 2.2s ease-out infinite; }
    @keyframes draw { to { stroke-dashoffset:0; } }
    @keyframes fade { to { opacity:1; } }
    @keyframes pulse { 0%,100%{opacity:1} 50%{opacity:.4} }
    @keyframes ring { 0%{transform:scale(.4);opacity:.85} 80%,100%{transform:scale(2.8);opacity:0} }
    @media (prefers-reduced-motion:reduce) {
      .line,.pt,.pulse,.ring { animation:none; }
      .line{stroke-dashoffset:0} .pt{opacity:1} .ring{opacity:0}
    }"""

    days = (stats.get("recent_contributions") or FALLBACK_STATS["recent_contributions"])[-31:]
    max_val = max((d["count"] for d in days), default=1) or 1
    # Round ceiling to clean multiple of 5 or 10 for tidy y-axis ticks
    y_max = max(5, ((max_val + 4) // 5) * 5)
    y_mid = y_max // 2

    x0, x1 = 88.0, 936.0
    y_top, y_bot = 98.0, 214.0
    step = (x1 - x0) / max(1, len(days) - 1)
    pts = []
    for idx, d in enumerate(days):
        x = x0 + idx * step
        y = y_bot - (d["count"] / y_max) * (y_bot - y_top)
        pts.append((x, y, d))

    line_d = "M " + " L ".join(f"{x:.1f} {y:.1f}" for x, y, _ in pts)
    area_d = f"{line_d} L {pts[-1][0]:.1f} {y_bot:.1f} L {pts[0][0]:.1f} {y_bot:.1f} Z"
    dots = "\n".join(
        f'    <circle class="pt" cx="{x:.1f}" cy="{y:.1f}" r="2.2"/>'
        for x, y, d in pts[:-1]
        if d["count"] > 0
    )
    lx, ly, _ = pts[-1]
    tick_indices = sorted({0, len(days) // 4, len(days) // 2, (3 * len(days)) // 4, len(days) - 1})
    x_ticks = []
    for i in tick_indices:
        anchor = "start" if i == 0 else ("end" if i == len(days) - 1 else "middle")
        label = "TODAY" if i == len(days) - 1 else days[i]["date"][5:]
        x_ticks.append(
            f'    <text x="{pts[i][0]:.1f}" y="238" font-size="9.5" letter-spacing="1" text-anchor="{anchor}" opacity=".75">{esc(label)}</text>'
        )

    total_c = stats.get("total_contributions", 433)
    active_d = stats.get("active_days", 95)
    body = "\n".join(
        [
            '  <rect class="panel" x="24" y="20" width="952" height="245" rx="2"/>',
            '  <g class="mono">',
            '    <text x="52" y="56" font-size="15" font-weight="700" letter-spacing="2">CONTRIBUTION TELEMETRY</text>',
            f'    <text x="948" y="56" font-size="10.5" letter-spacing="1.5" text-anchor="end" opacity=".8">{total_c} CONTRIBUTIONS · {active_d} ACTIVE DAYS</text>',
            '    <line class="rule" x1="52" y1="70" x2="948" y2="70"/>',
            f'    <line class="grid" x1="88" y1="{y_top:.1f}" x2="936" y2="{y_top:.1f}"/>',
            f'    <line class="grid" x1="88" y1="{(y_top + y_bot) / 2:.1f}" x2="936" y2="{(y_top + y_bot) / 2:.1f}"/>',
            f'    <line class="rule" x1="88" y1="{y_bot:.1f}" x2="936" y2="{y_bot:.1f}" opacity=".6"/>',
            f'    <text x="76" y="{y_top + 4:.1f}" font-size="9.5" text-anchor="end" opacity=".7">{y_max}</text>',
            f'    <text x="76" y="{(y_top + y_bot) / 2 + 4:.1f}" font-size="9.5" text-anchor="end" opacity=".7">{y_mid}</text>',
            f'    <text x="76" y="{y_bot + 4:.1f}" font-size="9.5" text-anchor="end" opacity=".7">0</text>',
            f'    <path class="area" d="{area_d}"/>',
            f'    <path class="line" d="{line_d}"/>',
            dots,
            f'    <circle class="ring" cx="{lx:.1f}" cy="{ly:.1f}" r="4.5" stroke="var(--ink)" fill="none"/>',
            f'    <circle class="pulse" cx="{lx:.1f}" cy="{ly:.1f}" r="3.5" fill="var(--ink)"/>',
            *x_ticks,
            "  </g>",
        ]
    )
    write_dual("activity.svg", "0 0 1000 285", "GitHub contribution activity over the last 31 days", style, body)


def build_leetcode(stats: dict) -> None:
    style = PANEL_STYLE + """
    .pulse { animation:pulse 2.2s ease-in-out infinite; }
    .ring { transform-box:fill-box; transform-origin:center; animation:ring 2.2s ease-out infinite; }
    @keyframes pulse { 0%,100%{opacity:1} 50%{opacity:.4} }
    @keyframes ring { 0%{transform:scale(.4);opacity:.8} 80%,100%{transform:scale(2.6);opacity:0} }
    @media (prefers-reduced-motion:reduce) { .pulse,.ring{animation:none} .ring{opacity:0} }"""

    lc = stats.get("leetcode") or FALLBACK_STATS["leetcode"]
    rank_str = f"#{lc['ranking']:,}" if lc.get("ranking") else "—"
    left_rows = [
        ("CURRENT STREAK", f"{lc['current_streak']} DAYS"),
        ("LONGEST STREAK", f"{lc['longest_streak']} DAYS"),
        ("ACTIVE DAYS", str(lc["total_active_days"])),
        ("TOTAL SOLVED", str(lc["all_solved"])),
        ("GLOBAL RANKING", rank_str),
    ]
    stat_lines = [
        f'    <text x="52" y="{110 + idx * 36}" font-size="11" letter-spacing="1">{label}</text>'
        f'<text x="436" y="{110 + idx * 36}" font-size="13" text-anchor="end">{esc(val)}</text>'
        for idx, (label, val) in enumerate(left_rows)
    ]

    diff_rows = [
        ("EASY", lc["easy"]),
        ("MEDIUM", lc["medium"]),
        ("HARD", lc["hard"]),
    ]
    total_solved = max(1, int(lc.get("all_solved") or 1))
    diff_lines = []
    for idx, (label, count) in enumerate(diff_rows):
        y_text = 105 + idx * 36
        y_bar = 94 + idx * 36
        fill_w = max(12, round((count / total_solved) * 230))
        cls = "fill grow" if idx == 0 else f"fill grow g{idx+1}"
        diff_lines.append(
            f'    <text x="548" y="{y_text}" font-size="10">{label}</text>'
            f'<rect class="bar" x="635" y="{y_bar}" width="230" height="12"/>'
            f'<rect class="{cls}" x="635" y="{y_bar}" width="{fill_w}" height="12"/>'
            f'<text x="948" y="{y_text}" font-size="12" text-anchor="end">{count}</text>'
        )

    # 30-day submission bar strip inside right panel bottom
    recent = lc.get("recent_30") or []
    if len(recent) < 30:
        recent = ([{"date": "", "count": 0}] * (30 - len(recent))) + recent
    max_sub = max((d["count"] for d in recent), default=1) or 1
    strip_bars = []
    for idx, item in enumerate(recent[-30:]):
        x = 548 + idx * 13.4
        c = item["count"]
        h = 4 if c == 0 else max(7, round((c / max_sub) * 24))
        opacity = ".22" if c == 0 else "1"
        strip_bars.append(
            f'    <rect x="{x:.1f}" y="{266 - h}" width="9" height="{h}" fill="var(--ink)" opacity="{opacity}"/>'
        )

    body = "\n".join(
        [
            '  <rect class="panel" x="24" y="20" width="456" height="270" rx="2"/>',
            '  <rect class="panel" x="520" y="20" width="456" height="270" rx="2"/>',
            "",
            '  <g class="mono">',
            '    <text x="52" y="58" font-size="15" font-weight="700" letter-spacing="2">LEETCODE STREAK</text>',
            '    <circle class="ring" cx="430" cy="53" r="4" stroke="var(--ink)" fill="none"/>',
            '    <circle class="pulse" cx="430" cy="53" r="3" fill="var(--ink)"/>',
            '    <line class="rule" x1="52" y1="72" x2="452" y2="72"/>',
            *stat_lines,
            "",
            '    <text x="548" y="58" font-size="15" font-weight="700" letter-spacing="2">PROBLEMS BY DIFFICULTY</text>',
            '    <line class="rule" x1="548" y1="72" x2="948" y2="72"/>',
            *diff_lines,
            '    <line class="rule" x1="548" y1="202" x2="948" y2="202" opacity=".45"/>',
            f'    <text x="548" y="224" font-size="9.5" letter-spacing="1.5" opacity=".75">LAST 30 DAYS · DAILY SUBMISSIONS ({lc["total_submissions"]} TOTAL)</text>',
            *strip_bars,
            "  </g>",
        ]
    )
    write_dual("leetcode.svg", "0 0 1000 310", "LeetCode streak, solved problems, and 30-day activity", style, body)


def build_timeline() -> None:
    style = """    .axis { stroke: var(--rule); stroke-width: 1; stroke-dasharray: 1110; stroke-dashoffset: 1110; animation: draw 2.4s cubic-bezier(.6,0,.2,1) forwards; }
    @keyframes draw { to { stroke-dashoffset: 0; } }
    .m { opacity: 0; animation: rise .7s cubic-bezier(.2,.7,.2,1) forwards; }
    @keyframes rise { from{opacity:0;transform:translateY(8px)} to{opacity:1;transform:translateY(0)} }
    .m1{animation-delay:.4s}.m2{animation-delay:.85s}.m3{animation-delay:1.3s}.m4{animation-delay:1.65s}.m5{animation-delay:2.0s}.m6{animation-delay:2.35s}.m7{animation-delay:2.65s}
    .pulse { animation: pulse 2.6s ease-in-out infinite; }
    @keyframes pulse { 0%,100%{opacity:1} 50%{opacity:.35} }
    .ring { transform-box: fill-box; transform-origin: center; animation: ring 2.6s ease-out infinite; }
    @keyframes ring { 0%{transform:scale(.4);opacity:.8} 80%,100%{transform:scale(3);opacity:0} }
    @media (prefers-reduced-motion: reduce) {
      .axis,.m,.pulse,.ring { animation: none; } .axis{stroke-dashoffset:0} .m{opacity:1} .ring{opacity:0}
    }"""

    milestones = [
        ("m1", 100, "up", "2022", "Time-LLM trading prototype", False),
        ("m2", 290, "down", "2023", "Char-aware NLP · PyTorch", False),
        ("m3", 480, "up", "2024", "Board Infinity · SWE Intern", False),
        ("m4", 665, "down", "MAR 2026", "LaunchED Global · BA Intern", False),
        ("m5", 850, "up", "JUN–AUG 2026", "Cautio · LPU B.Tech (Hons.)", False),
        ("m6", 1020, "down", "NOW", "NVIDIA · Data Specialist", True),
    ]

    nodes = []
    for cls, x, pos, when, label, is_now in milestones:
        if pos == "up":
            line = f'<line x1="{x}" y1="121" x2="{x}" y2="96" stroke="var(--rule)"/>'
            y_when, y_label = 74, 90
        else:
            line = f'<line x1="{x}" y1="129" x2="{x}" y2="154" stroke="var(--rule)"/>'
            y_when, y_label = 172, 188

        if is_now:
            dot = (
                f'<circle class="ring" cx="{x}" cy="125" r="4" stroke="var(--accent)" fill="none"/>'
                f'<circle class="pulse" cx="{x}" cy="125" r="4.5" fill="var(--accent)"/>'
            )
        else:
            dot = f'<circle cx="{x}" cy="125" r="4" fill="var(--bone)"/>'

        nodes.append(
            f'  <g class="m {cls}">\n'
            f'    {dot}\n'
            f'    {line}\n'
            f'    <text fill="var(--accent)" class="mono" x="{x}" y="{y_when}" font-size="11" letter-spacing="2" text-anchor="middle">{esc(when)}</text>\n'
            f'    <text fill="var(--bone)" class="mono" x="{x}" y="{y_label}" font-size="10.5" letter-spacing="1" text-anchor="middle">{esc(label)}</text>\n'
            f'  </g>'
        )

    body = "\n".join(
        [
            '  <line x1="48" y1="40" x2="1152" y2="40" stroke="var(--rule)"/>',
            '  <text fill="var(--muted)" class="mono" x="48" y="28" font-size="11" letter-spacing="3.5">THE ROUTE SO FAR</text>',
            '  <text fill="var(--muted)" class="mono" x="1152" y="28" font-size="11" letter-spacing="3.5" text-anchor="end">FIG. 03</text>',
            '  <line class="axis" x1="48" y1="125" x2="1158" y2="125"/>',
            *nodes,
            '  <g class="m m7">',
            '    <circle cx="1152" cy="125" r="3" fill="var(--dim)"/>',
            '    <text fill="var(--dim)" class="mono" x="1152" y="105" font-size="10" letter-spacing="2" text-anchor="end">NEXT →</text>',
            '    <text fill="var(--dim)" class="mono" x="1152" y="150" font-size="13" text-anchor="end">scale &amp; impact</text>',
            "  </g>",
        ]
    )
    write_dual(
        "timeline.svg",
        "0 0 1200 250",
        "Timeline: 2022 Time-LLM trading, 2023 character-aware NLP, 2024 Board Infinity, 2026 LaunchED Global, Cautio, LPU graduation, and NVIDIA Data Specialist",
        style,
        body,
    )


def build_experience() -> None:
    style = """    .rise { opacity: 0; animation: rise .7s cubic-bezier(.2,.7,.2,1) forwards; }
    @keyframes rise { from { opacity:0;transform:translateY(8px); } to { opacity:1;transform:translateY(0); } }
    .a1{animation-delay:.15s} .a2{animation-delay:.35s} .a3{animation-delay:.55s} .a4{animation-delay:.75s}
    @media (prefers-reduced-motion: reduce) { .rise { animation: none; opacity: 1; } }"""

    roles = [
        (
            "a1",
            42,
            "OCT 2026–",
            "NVIDIA · Data Specialist · Bengaluru",
            "analyzed 500K+ GPU telemetry records with Python & SQL · +40% allocation efficiency",
            "built 10+ executive Power BI KPI dashboards · automated ETL validation to 99.4% accuracy",
        ),
        (
            "a2",
            138,
            "JUN–OCT '26",
            "Cautio · Data Analyst · Bengaluru",
            "analyzed 250K+ operational records · 8+ KPI dashboards · 45% less manual reporting",
            "partnered across 5+ teams · root-cause bottleneck analysis lifted efficiency by 25%",
        ),
        (
            "a3",
            234,
            "MAR–MAY '26",
            "LaunchED Global · Business Analyst Intern · Bengaluru",
            "built Meraki policy-management UI in React/Redux & Rails · 20+ product requirements",
            "analyzed 50K+ records & automated SQL/Excel reports · cut manual report time by 40%",
        ),
        (
            "a4",
            330,
            "2022 – 2026",
            "LPU · B.Tech (Hons.) CS · Board Infinity SWE Intern ('24)",
            "Data Science & ML focus, DevOps minor · Board Infinity C++ / DSA intern (150+ problems)",
            "published IJSREM (2026) · JCTSA submitted · Microsoft AI-900 & Oracle OCI certified",
        ),
    ]

    blocks = ['  <line x1="142" y1="10" x2="142" y2="386" stroke="var(--rule)" stroke-width="1" opacity=".4"/>']
    for cls, y, when, head, line1, line2 in roles:
        blocks.append(
            f'  <g class="rise {cls}">\n'
            f'    <text class="mono" x="48"  y="{y}"    font-size="11.5" fill="var(--accent)" letter-spacing="1.5">{esc(when)}</text>\n'
            f'    <text class="mono" x="158" y="{y}"    font-size="15"   fill="var(--bone)">{esc(head)}</text>\n'
            f'    <text class="mono" x="158" y="{y+26}" font-size="13.5" fill="var(--muted)">{esc(line1)}</text>\n'
            f'    <text class="mono" x="158" y="{y+48}" font-size="13.5" fill="var(--muted)">{esc(line2)}</text>\n'
            f'  </g>'
        )
    write_dual(
        "experience.svg",
        "0 0 1000 396",
        "Experience — NVIDIA, Cautio, LaunchED Global, Board Infinity, and LPU",
        style,
        "\n".join(blocks),
    )


def build_stack() -> None:
    style = """    .rise { opacity: 0; animation: rise .6s cubic-bezier(.2,.7,.2,1) forwards; }
    @keyframes rise { from { opacity:0;transform:translateY(6px); } to { opacity:1;transform:translateY(0); } }
    .a1{animation-delay:.1s} .a2{animation-delay:.2s} .a3{animation-delay:.3s} .a4{animation-delay:.4s} .a5{animation-delay:.5s} .a6{animation-delay:.6s} .a7{animation-delay:.7s}
    @media (prefers-reduced-motion: reduce) { .rise { animation: none; opacity: 1; } }"""

    rows = [
        ("a1", 32, "LANGUAGES", "Python · SQL · C++ · R · Go · TypeScript · JavaScript · Rust"),
        ("a2", 64, "ANALYTICS", "Power BI · Tableau · Excel · MySQL · ETL Pipelines · KPI Design"),
        ("a3", 96, "ML / AI", "PyTorch · Transformers · NLP · NumPy · scikit-learn · RAG · LLMs"),
        ("a4", 128, "WEB", "React · Redux · Next.js · Ruby on Rails · Flask · Tailwind"),
        ("a5", 160, "MOBILE", "Flutter · Dart · Kotlin · Android · Offline Storage"),
        ("a6", 192, "CLOUD", "AWS (EC2, SageMaker) · Azure (AI-900) · Oracle Cloud (OCI) · Docker"),
        ("a7", 224, "TOOLING", "Git · GitHub Actions · Streamlit · PostgreSQL · Linux · VS Code"),
    ]
    lines = ['  <line x1="138" y1="8" x2="138" y2="230" stroke="var(--rule)" stroke-width="1" opacity=".4"/>']
    for cls, y, label, val in rows:
        lines.append(
            f'  <text class="mono rise {cls}" x="48"  y="{y}" font-size="12" fill="var(--muted)" letter-spacing="2">{esc(label)}</text>\n'
            f'  <text class="mono rise {cls}" x="154" y="{y}" font-size="15" fill="var(--bone)">{esc(val)}</text>'
        )
    write_dual(
        "stack.svg",
        "0 0 1000 238",
        "Stack — languages, analytics, ml/ai, web, mobile, cloud, tooling",
        style,
        "\n".join(lines),
    )


def build_footer() -> None:
    style = """    .draw { stroke: var(--rule); stroke-width: 1; stroke-dasharray: 1000; stroke-dashoffset: 1000; animation: d 1.6s cubic-bezier(.6,0,.2,1) forwards; }
    @keyframes d { to { stroke-dashoffset: 0; } }
    .dot { animation: p 2.4s ease-in-out infinite; }
    .ring { transform-box: fill-box; transform-origin: center; animation: r 2.4s ease-out infinite; }
    @keyframes p { 0%,100%{opacity:1} 50%{opacity:.35} }
    @keyframes r { 0%{transform:scale(.4);opacity:.8} 80%,100%{transform:scale(2.6);opacity:0} }
    @media (prefers-reduced-motion: reduce) { .draw,.dot,.ring{animation:none} .draw{stroke-dashoffset:0} .ring{opacity:0} }"""
    body = """  <line class="draw" x1="48" y1="24" x2="952" y2="24"/>
  <circle class="ring" cx="60" cy="64" r="5" stroke="var(--accent)" stroke-width="1" fill="none"/>
  <circle class="dot" cx="60" cy="64" r="4" fill="var(--accent)"/>
  <text class="mono" x="82" y="62" font-size="12" letter-spacing="3" fill="var(--bone)">STATUS &#8212; BUILDING</text>
  <text class="mono" x="82" y="82" font-size="11" letter-spacing="2" fill="var(--muted)">turning telemetry, pipelines, and models into shipped systems</text>
  <text class="mono" x="952" y="66" font-size="15" text-anchor="end" fill="var(--muted)">yunuz.codes&#160;&#160;&#183;&#160;&#160;Bengaluru, IN&#160;&#160;&#183;&#160;&#160;&#169; 2026</text>"""
    write_dual("footer.svg", "0 0 1000 110", "Status: building. Bengaluru, India. yunuz.codes", style, body)


def main() -> None:
    stats = fetch_github_stats()
    build_header()
    build_sections()
    build_whoami()
    build_ecosystem()
    build_projects()
    build_telemetry(stats)
    build_github_stats(stats)
    build_activity(stats)
    build_leetcode(stats)
    build_timeline()
    build_experience()
    build_stack()
    build_footer()
    print(
        f"Generated light/dark SVGs for @{USERNAME} "
        f"(stars={stats['total_stars']}, commits={stats['commits_2026']}, "
        f"prs={stats['total_prs']}, repos={stats['total_repos']})"
    )


if __name__ == "__main__":
    main()
