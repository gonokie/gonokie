"""Rewrite the live terminal block in README.md from public GitHub data.

Run with GH_TOKEN set. Queries GitHub's GraphQL API for commit count, merged
PRs, total stars, contributions, active/longest streak, and language breakdown
across public owned repositories. If nothing changed since the last run,
README.md is left untouched so scheduled runs do not create empty commits.
"""

from __future__ import annotations

import argparse
import datetime as dt
import html
import json
import os
import textwrap
import urllib.request
from collections import Counter

USER = "gonokie"
README = "README.md"
API_GRAPHQL = "https://api.github.com/graphql"

START = "<!-- live:start -->"
END = "<!-- live:end -->"
RULE_WIDTH = 78
BAR_WIDTH = 30
LANG_LIMIT = 6
SPARK_WEEKS = 26
SPARK_BLOCKS = "▁▂▃▄▅▆▇█"

LINKS = (
    '<a href="https://gonokie.dev">gonokie.dev</a>  ·  '
    '<a href="https://www.linkedin.com/in/gonokie">linkedin</a>  ·  '
    '<a href="mailto:punith.p@icloud.com">email</a>'
)

PROFILE_QUERY = """
query($login: String!) {
  user(login: $login) {
    name
    login
    bio
    createdAt
    repositories(
      first: 100
      ownerAffiliations: OWNER
      isFork: false
      privacy: PUBLIC
    ) {
      totalCount
      nodes {
        name
        stargazerCount
        isArchived
        languages(first: 10, orderBy: { field: SIZE, direction: DESC }) {
          edges {
            size
            node { name }
          }
        }
      }
    }
    contributionsCollection {
      totalCommitContributions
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
    pullRequests(states: MERGED) {
      totalCount
    }
  }
}
"""


def fetch_profile() -> dict:
    token = os.environ["GH_TOKEN"]
    payload = json.dumps({"query": PROFILE_QUERY, "variables": {"login": USER}}).encode()
    request = urllib.request.Request(
        API_GRAPHQL,
        data=payload,
        headers={
            "Authorization": f"Bearer {token}",
            "Content-Type": "application/json",
            "User-Agent": f"{USER}-profile-readme",
        },
    )
    with urllib.request.urlopen(request, timeout=30) as response:
        body = json.load(response)
    if "errors" in body:
        raise RuntimeError(f"GitHub GraphQL error: {body['errors']}")
    return body["data"]["user"]


def compute_streaks(weeks: list[dict]) -> tuple[int, int]:
    """Return (current_streak_days, longest_streak_days) across the calendar."""
    days = [day for week in weeks for day in week["contributionDays"]]
    if not days:
        return 0, 0

    longest = 0
    run = 0
    for day in days:
        if day["contributionCount"] > 0:
            run += 1
            longest = max(longest, run)
        else:
            run = 0

    idx = len(days) - 1
    if days[idx]["contributionCount"] == 0 and idx > 0:
        idx -= 1
    current = 0
    while idx >= 0 and days[idx]["contributionCount"] > 0:
        current += 1
        idx -= 1
    return current, longest


def sparkline(weeks: list[dict]) -> str:
    totals = [
        sum(day["contributionCount"] for day in week["contributionDays"])
        for week in weeks[-SPARK_WEEKS:]
    ]
    if not totals:
        return ""
    peak = max(totals) or 1
    scale = len(SPARK_BLOCKS) - 1
    return "".join(
        SPARK_BLOCKS[0 if count == 0 else max(1, round(count / peak * scale))]
        for count in totals
    )


def language_shares(repos: list[dict]) -> list[tuple[str, float]]:
    totals: Counter[str] = Counter()
    for repo in repos:
        if repo["name"].lower() == USER.lower() or repo.get("isArchived"):
            continue
        for edge in repo["languages"]["edges"]:
            totals[edge["node"]["name"]] += edge["size"]
    grand = sum(totals.values())
    if not grand:
        return []
    return [(name, size / grand * 100) for name, size in totals.most_common(LANG_LIMIT)]


def rule(left: str = "", right: str = "") -> str:
    head = f"── {left} " if left else ""
    tail = f" {right} ──" if right else ""
    fill = "─" * max(0, RULE_WIDTH - len(head) - len(tail))
    return (f"<b>{html.escape(head)}</b>" if head else "") + fill + html.escape(tail)


def bar(pct: float) -> str:
    filled = max(1, round(pct / 100 * BAR_WIDTH)) if pct > 0 else 0
    filled = min(BAR_WIDTH, filled)
    return "█" * filled + "░" * (BAR_WIDTH - filled)


def plural(count: int, word: str) -> str:
    return f"{count:,} {word}" + ("" if count == 1 else "s")


def uptime(created_at: str, today: dt.date) -> tuple[str, str]:
    created = dt.date.fromisoformat(created_at[:10])
    months = max(0, (today.year - created.year) * 12 + today.month - created.month)
    return f"{months // 12}y {months % 12}m", f"since {created:%b %Y}"


def render(user: dict, today: dt.date) -> str:
    repos = user["repositories"]["nodes"]
    repo_count = user["repositories"]["totalCount"]
    stars = sum(repo["stargazerCount"] for repo in repos)
    cc = user["contributionsCollection"]
    commits = cc["totalCommitContributions"]
    cal = cc["contributionCalendar"]
    contributions = cal["totalContributions"]
    merged = user["pullRequests"]["totalCount"]
    current_streak, longest_streak = compute_streaks(cal["weeks"])
    spark = sparkline(cal["weeks"])
    langs = language_shares(repos)
    tenure, joined = uptime(user["createdAt"], today)

    name = (user.get("name") or USER).strip()
    bio = (user.get("bio") or "").strip()

    lines = [
        f"<b>{html.escape(USER)}@github:~$</b> whoami",
        "",
        f"  <b>{html.escape(name)}</b>",
    ]
    if bio:
        for bio_line in textwrap.wrap(bio, width=64):
            lines.append(f"  {html.escape(bio_line)}")

    lines.extend(
        [
            "",
            rule("stats", "github"),
            "",
            f"  {'commits':<16}{commits:<14,}past year",
            f"  {'merged prs':<16}{merged:<14,}all time",
            f"  {'total stars':<16}{stars:<14,}{plural(repo_count, 'public repo')}",
            f"  {'contributions':<16}{contributions:<14,}{spark} ({SPARK_WEEKS}w)",
            f"  {'streak':<16}{plural(current_streak, 'day'):<14}longest {plural(longest_streak, 'day')}",
            f"  {'uptime':<16}{tenure:<14}{joined}",
            "",
            rule("languages", "public repos"),
            "",
        ]
    )

    if langs:
        for lang, pct in langs:
            lines.append(f"  {html.escape(lang):<16}{bar(pct)}  {pct:5.1f}%")
    else:
        lines.append("  no language data yet")

    lines.extend(
        [
            "",
            rule("links", "say hi"),
            "",
            f"  {LINKS}",
            "",
            f"<b>{html.escape(USER)}@github:~$</b> █",
        ]
    )
    return "\n".join(lines)


def main() -> None:
    parser = argparse.ArgumentParser(description="Refresh the live terminal stats in README.md.")
    parser.add_argument("--snapshot", help="Load GraphQL user JSON from a local file instead of GitHub.")
    args = parser.parse_args()

    if args.snapshot:
        with open(args.snapshot, encoding="utf-8") as file:
            raw = json.load(file)
        user = raw["data"]["user"] if "data" in raw else raw
    else:
        user = fetch_profile()

    with open(README, encoding="utf-8") as file:
        readme = file.read()

    start_idx = readme.find(START)
    if start_idx == -1:
        raise SystemExit(f"{README} is missing marker {START}")
    end_idx = readme.find(END, start_idx + len(START))
    if end_idx == -1:
        raise SystemExit(f"{README} is missing marker {END}")

    inner = readme[start_idx + len(START) : end_idx].strip("\n")
    head, gap, last = inner.rpartition("\n\n")
    current = head if gap and " updated " in last and last.endswith(" UTC ──") else inner

    now = dt.datetime.now(dt.timezone.utc)
    rendered = render(user, now.date())
    if rendered == current:
        print("no changes")
        return

    footer = rule(right=f"updated {now:%Y-%m-%d %H:%M} UTC")
    replacement = f"{START}\n{rendered}\n\n{footer}\n{END}"
    updated = readme[:start_idx] + replacement + readme[end_idx + len(END) :]
    with open(README, "w", encoding="utf-8") as file:
        file.write(updated)
    print("updated README.md")


if __name__ == "__main__":
    main()
