#!/usr/bin/env python3
"""Fetch live LeetCode streak and problem stats for yunuzcodes and update stats cache."""

from __future__ import annotations

import datetime as dt
import json
from pathlib import Path
import requests

LEETCODE_USERNAME = "yunuzcodes"
ROOT = Path(__file__).resolve().parent
README_PATH = ROOT / "README.md"
CACHE_PATH = ROOT / ".github" / "stats_cache.json"
START = "<!-- LEETCODE-STREAK-START -->"
END = "<!-- LEETCODE-STREAK-END -->"


def compute_leetcode_stats() -> dict | None:
    year = dt.date.today().year
    query = {
        "operationName": "userProfileCalendar",
        "variables": {"username": LEETCODE_USERNAME, "year": year},
        "query": """
          query userProfileCalendar($username: String!, $year: Int) {
            matchedUser(username: $username) {
              username
              profile {
                ranking
              }
              submitStatsGlobal {
                acSubmissionNum {
                  difficulty
                  count
                  submissions
                }
              }
              userCalendar(year: $year) {
                streak
                totalActiveDays
                submissionCalendar
              }
            }
          }
        """,
    }

    res = requests.post(
        "https://leetcode.com/graphql",
        json=query,
        headers={
            "Content-Type": "application/json",
            "Referer": f"https://leetcode.com/{LEETCODE_USERNAME}/",
            "User-Agent": "itsyunus-profile-updater",
        },
        timeout=20,
    )
    data = res.json()
    matched = data.get("data", {}).get("matchedUser") or {}
    cal = matched.get("userCalendar")
    if not cal:
        return None

    raw_cal = json.loads(cal.get("submissionCalendar") or "{}")
    by_date = {
        dt.datetime.fromtimestamp(int(ts), dt.timezone.utc).date(): int(cnt)
        for ts, cnt in raw_cal.items()
    }
    dates = sorted(by_date)

    longest_streak = 0
    cur = 0
    prev = None
    for d in dates:
        if by_date[d] > 0:
            cur = cur + 1 if (prev is not None and (d - prev).days == 1) else 1
            longest_streak = max(longest_streak, cur)
            prev = d

    today = dt.datetime.now(dt.timezone.utc).date()
    recent_30 = [
        {
            "date": (today - dt.timedelta(days=offset)).isoformat(),
            "count": by_date.get(today - dt.timedelta(days=offset), 0),
        }
        for offset in range(29, -1, -1)
    ]

    ac_map = {
        item["difficulty"]: item
        for item in (matched.get("submitStatsGlobal") or {}).get("acSubmissionNum", [])
    }

    current_streak = int(cal.get("streak") or 0)
    return {
        "username": LEETCODE_USERNAME,
        "current_streak": current_streak,
        "longest_streak": max(longest_streak, current_streak),
        "total_active_days": int(cal.get("totalActiveDays") or 0),
        "ranking": int((matched.get("profile") or {}).get("ranking") or 0),
        "all_solved": int((ac_map.get("All") or {}).get("count") or 0),
        "total_submissions": int((ac_map.get("All") or {}).get("submissions") or 0),
        "easy": int((ac_map.get("Easy") or {}).get("count") or 0),
        "medium": int((ac_map.get("Medium") or {}).get("count") or 0),
        "hard": int((ac_map.get("Hard") or {}).get("count") or 0),
        "recent_30": recent_30,
    }


def main() -> None:
    lc = compute_leetcode_stats()
    if not lc:
        print("Failed to fetch LeetCode userCalendar; keeping cached values.")
        return

    cache = {}
    if CACHE_PATH.exists():
        try:
            cache = json.loads(CACHE_PATH.read_text(encoding="utf-8"))
        except Exception:
            cache = {}
    cache["leetcode"] = lc
    CACHE_PATH.parent.mkdir(parents=True, exist_ok=True)
    CACHE_PATH.write_text(json.dumps(cache, indent=2), encoding="utf-8")

    if README_PATH.exists():
        content = README_PATH.read_text(encoding="utf-8")
        if START in content and END in content:
            new_section = (
                f"{START}\n"
                f'<p align="center">Current LeetCode streak: <strong>{lc["current_streak"]}</strong> days</p>\n'
                f"{END}"
            )
            updated = content.split(START, 1)[0] + new_section + content.split(END, 1)[1]
            README_PATH.write_text(updated, encoding="utf-8")

    print(
        f"Updated LeetCode cache: streak={lc['current_streak']}d, "
        f"solved={lc['all_solved']} (E:{lc['easy']}/M:{lc['medium']}/H:{lc['hard']})"
    )


if __name__ == "__main__":
    main()
