"""Rewrite the live section of README.md from public GitHub data.

Run with GH_TOKEN set. Only the text between the live markers changes, and the
"updated" line is only refreshed when the rest of the section changes, so a run
with no new activity leaves the file untouched.
"""

import datetime as dt
import html
import json
import os
import re
import urllib.parse
import urllib.request
from collections import Counter

USER = "gonokie"
README = "README.md"
START = "<!-- live:start -->"
END = "<!-- live:end -->"
API = "https://api.github.com"

PR_LIMIT = 6
ACTIVITY_LIMIT = 6
TITLE_WIDTH = 44
RULE_WIDTH = 72


def get(path, **params):
    url = f"{API}{path}"
    if params:
        url += "?" + urllib.parse.urlencode(params)
    request = urllib.request.Request(
        url,
        headers={
            "Accept": "application/vnd.github+json",
            "Authorization": f"Bearer {os.environ['GH_TOKEN']}",
            "X-GitHub-Api-Version": "2022-11-28",
        },
    )
    with urllib.request.urlopen(request, timeout=30) as response:
        return json.load(response)


def graphql(query, **variables):
    request = urllib.request.Request(
        f"{API}/graphql",
        data=json.dumps({"query": query, "variables": variables}).encode(),
        headers={"Authorization": f"Bearer {os.environ['GH_TOKEN']}"},
    )
    with urllib.request.urlopen(request, timeout=30) as response:
        return json.load(response)["data"]


def weekly_contributions():
    """Public contributions per week for the last WEEKS weeks, oldest first."""
    data = graphql(
        """
        query($login: String!) {
          user(login: $login) {
            contributionsCollection {
              contributionCalendar {
                weeks { contributionDays { contributionCount } }
              }
            }
          }
        }
        """,
        login=USER,
    )
    weeks = data["user"]["contributionsCollection"]["contributionCalendar"]["weeks"]
    return [
        sum(day["contributionCount"] for day in week["contributionDays"])
        for week in weeks[-WEEKS:]
    ]


def search_prs(query, per_page=100):
    return get(
        "/search/issues",
        q=f"author:{USER} type:pr -user:{USER} {query}",
        sort="updated",
        order="desc",
        per_page=per_page,
    )


def repo_of(item):
    return item["repository_url"].removeprefix(f"{API}/repos/")


def link(url, text):
    return f'<a href="{html.escape(url)}">{html.escape(text)}</a>'


def shorten(text, width):
    return text if len(text) <= width else text[: width - 1] + "…"


def pr_state(item):
    if item["pull_request"].get("merged_at"):
        return "merged"
    if item["state"] == "closed":
        return "closed"
    return "draft" if item.get("draft") else "open"


def pr_lines(prs):
    marks = {"open": "●", "draft": "○", "merged": "✔", "closed": "✖"}
    rows = []
    for item in prs:
        state = pr_state(item)
        ref = f"{repo_of(item)}#{item['number']}"
        title = html.escape(shorten(item["title"], TITLE_WIDTH))
        rows.append((marks[state], state, ref, item["html_url"], title))
    ref_width = max((len(row[2]) for row in rows), default=0)
    return [
        f"{mark} {state:<7} {link(url, ref)}{' ' * (ref_width - len(ref))}  {title}"
        for mark, state, ref, url, title in rows
    ]


def now_line(prs):
    open_prs = [item for item in prs if item["state"] == "open"]
    if not open_prs:
        return "nothing open right now"
    newest = max(open_prs, key=lambda item: item["created_at"])
    ref = f"{repo_of(newest)}#{newest['number']}"
    title = html.escape(shorten(newest["title"], TITLE_WIDTH + 10))
    return f"{link(newest['html_url'], ref)}  {title}"


SPARKS = "▁▂▃▄▅▆▇█"
WEEKS = 12
BAR_WIDTH = 24


def sparkline(counts):
    """Draw counts as block characters scaled to the largest, with a dot for zero."""
    peak = max(counts, default=0)
    if peak == 0:
        return "·" * len(counts)
    return "".join(
        SPARKS[round(count / peak * (len(SPARKS) - 1))] if count else "·"
        for count in counts
    )


def bar(value, total):
    filled = round(value / total * BAR_WIDTH) if total else 0
    return "█" * filled + "░" * (BAR_WIDTH - filled)


def uptime(today):
    created = dt.date.fromisoformat(get(f"/users/{USER}")["created_at"][:10])
    months = (today.year - created.year) * 12 + today.month - created.month
    return f"{months // 12}y {months % 12}m"


def stats_line(today):
    month_start = today.replace(day=1).isoformat()
    since = (today - dt.timedelta(days=90)).isoformat()
    merged = search_prs(f"is:merged merged:>={month_start}", per_page=1)["total_count"]
    opened = search_prs(f"created:>={month_start}", per_page=1)["total_count"]
    recent = search_prs(f"created:>={since}")["items"]
    repos = sorted({repo_of(item) for item in recent})
    weekly = weekly_contributions()

    languages = Counter()
    for repo in repos:
        language = get(f"/repos/{repo}").get("language")
        if language:
            languages[language] += 1
    total = sum(languages.values())
    language_lines = [
        f"{name.lower():<11}{bar(count, total)} {count}"
        for name, count in languages.most_common(4)
    ]

    return "\n".join(
        [
            f"{opened} prs opened · {merged} merged · {len(repos)} repos in 90 days",
            f"{'activity':<11}{sparkline(weekly)}  {sum(weekly)} contributions in {WEEKS} weeks",
            f"{'uptime':<11}{uptime(today)} on github",
            "",
            *language_lines,
        ]
    )


def describe(event):
    """Summarise a public event as an (action, target) pair, or None to skip it.

    Event payloads are trimmed: pull requests carry only their number, and pushes
    carry no commit list, so links are rebuilt from the repository and number.
    """
    payload = event["payload"]
    kind = event["type"]
    repo = event["repo"]["name"]
    if kind == "PushEvent":
        branch = payload.get("ref", "").removeprefix("refs/heads/")
        return "pushed", html.escape(f"{repo}:{shorten(branch, 30)}")
    if kind == "PullRequestEvent":
        number = payload["number"]
        action = payload["action"]
        if action == "closed":
            merged = get(f"/repos/{repo}/pulls/{number}").get("merged_at")
            action = "merged" if merged else "closed"
        if action not in {"opened", "merged", "closed", "reopened"}:
            return None
        url = f"https://github.com/{repo}/pull/{number}"
        return f"{action} pr", link(url, f"{repo}#{number}")
    if kind == "IssueCommentEvent":
        issue = payload["issue"]
        return "commented", link(issue["html_url"], f"{repo}#{issue['number']}")
    if kind == "IssuesEvent" and payload.get("action") in {"opened", "closed"}:
        issue = payload["issue"]
        return (
            f"{payload['action']} issue",
            link(issue["html_url"], f"{repo}#{issue['number']}"),
        )
    return None


def activity_lines():
    lines = []
    seen = set()
    for event in get(f"/users/{USER}/events/public", per_page=60):
        if event["repo"]["name"] == f"{USER}/{USER}":
            continue
        described = describe(event)
        if described is None or described in seen:
            continue
        seen.add(described)
        when = dt.datetime.fromisoformat(event["created_at"].replace("Z", "+00:00"))
        action, target = described
        lines.append(f"{when:%m-%d %H:%M}  {action:<13} {target}")
        if len(lines) == ACTIVITY_LIMIT:
            break
    return lines or ["no recent public activity"]


def section(title, body):
    """A section label drawn as a rule, followed by its lines."""
    return f"<b>── {title} </b>{'─' * (RULE_WIDTH - len(title) - 4)}\n{body}"


def render(today):
    prs = search_prs("", per_page=30)["items"]
    return "\n\n".join(
        [
            section("now", now_line(prs)),
            section("pull requests", "\n".join(pr_lines(prs[:PR_LIMIT]))),
            section("stats", stats_line(today)),
            section("activity", "\n".join(activity_lines())),
        ]
    )


def main():
    now = dt.datetime.now(dt.timezone.utc)
    with open(README, encoding="utf-8") as file:
        readme = file.read()
    pattern = re.compile(re.escape(START) + r"\n?(.*?)\n?" + re.escape(END), re.DOTALL)
    match = pattern.search(readme)
    if match is None:
        raise SystemExit(f"{README} is missing the {START} / {END} markers")

    rendered = render(now.date())
    current = re.sub(r"\n\nupdated .*? utc$", "", match.group(1))
    if rendered == current:
        print("no changes")
        return

    updated = f"{START}\n{rendered}\n\nupdated {now:%Y-%m-%d %H:%M} utc\n{END}"
    readme = readme[: match.start()] + updated + readme[match.end() :]
    with open(README, "w", encoding="utf-8") as file:
        file.write(readme)
    print("updated")


if __name__ == "__main__":
    main()
