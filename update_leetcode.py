import datetime
import json
from pathlib import Path
import requests

LEETCODE_USERNAME = "yunuzcodes"
README_PATH = Path(__file__).resolve().parent / "README.md"
START = "<!-- LEETCODE-STREAK-START -->"
END = "<!-- LEETCODE-STREAK-END -->"


def main() -> None:
    year = datetime.date.today().year
    query = {
        "operationName": "userProfileCalendar",
        "variables": {"username": LEETCODE_USERNAME, "year": year},
        "query": """
          query userProfileCalendar($username: String!, $year: Int) {
            matchedUser(username: $username) {
              userCalendar(year: $year) {
                streak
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
        },
        timeout=20,
    )
    data = res.json()
    cal = data.get("data", {}).get("matchedUser", {}).get("userCalendar")
    if not cal:
        print("Failed to fetch LeetCode userCalendar; skipping streak update.")
        return

    current_streak = cal.get("streak", 0)
    content = README_PATH.read_text(encoding="utf-8")
    if START in content and END in content:
        new_section = (
            f"{START}\n"
            f'<p align="center">Current LeetCode streak: <strong>{current_streak}</strong> days</p>\n'
            f"{END}"
        )
        updated = content.split(START, 1)[0] + new_section + content.split(END, 1)[1]
        README_PATH.write_text(updated, encoding="utf-8")
        print(f"Updated README streak: {current_streak}")
    else:
        print(f"Fetched LeetCode streak ({current_streak}); no streak markers in README.md.")


if __name__ == "__main__":
    main()
