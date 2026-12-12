"""Rewrite the live parts of the profile from public GitHub data.

Run with GH_TOKEN set. This draws the stats card (assets/terminal.svg) and
rewrites the text between the live markers in README.md. The "updated" line is
only refreshed when the rest of the section changes, so a run with no new
activity leaves both files untouched.
"""

import datetime as dt
import html
import json
import os
import re
import urllib.parse
import urllib.request
from collections import Counter

from card import render_card

USER = "gonokie"
README = "README.md"
CARD = "assets/terminal.svg"
BIO = {
    "user": USER,
    "name": "punith reddy",
    "role": "research engineer · dublin",
    "focus": "systems · ai tooling · open-source infrastructure",
}
START = "<!-- live:start -->"
END = "<!-- live:end -->"
API = "https://api.github.com"

BOT_REPO = "gonokie/gonokiebot"
STATE = re.compile(r"<!-- gonokie-bot-state (.*?) -->", re.DOTALL)
BAR_WIDTH = 15
PR_LIMIT = 6
ACTIVITY_LIMIT = 6
TITLE_WIDTH = 44
RULE_WIDTH = 82
INDENT = "  "
# The connect badges, kept here so the whole panel is drawn to one width.
CONNECT = (
    '<a href="https://gonokie.dev"><img src="https://img.shields.io/badge/website-gonokie.dev-b4befe?style=for-the-badge&labelColor=383e60&logoColor=cdd6f4&logo=googlechrome" alt="website: gonokie.dev"></a> <a href="https://www.linkedin.com/in/gonokie"><img src="https://img.shields.io/badge/linkedin-gonokie-89b4fa?style=for-the-badge&labelColor=383e60&logo=data%3Aimage%2Fsvg%2Bxml%3Bbase64%2CPHN2ZyB4bWxucz0iaHR0cDovL3d3dy53My5vcmcvMjAwMC9zdmciIHZpZXdCb3g9IjAgMCAyNCAyNCI%2BPHJlY3QgeD0iMiIgeT0iMiIgd2lkdGg9IjIwIiBoZWlnaHQ9IjIwIiByeD0iNCIgZmlsbD0iI2NkZDZmNCIvPjxyZWN0IHg9IjYiIHk9IjEwIiB3aWR0aD0iMyIgaGVpZ2h0PSI4IiBmaWxsPSIjMzgzZTYwIi8%2BPGNpcmNsZSBjeD0iNy41IiBjeT0iNi44IiByPSIxLjgiIGZpbGw9IiMzODNlNjAiLz48cGF0aCBkPSJNMTEgMTBoM3YxLjNjLjYtMSAxLjctMS42IDMtMS42IDIuMiAwIDMgMS40IDMgMy44VjE4aC0zdi00LjZjMC0xLjEtLjMtMS44LTEuMy0xLjhzLTEuNy44LTEuNyAxLjlWMThoLTN6IiBmaWxsPSIjMzgzZTYwIi8%2BPC9zdmc%2B" alt="linkedin: gonokie"></a> <a href="mailto:punith.p@icloud.com"><img src="https://img.shields.io/badge/email-say%20hi-f5c2e7?style=for-the-badge&labelColor=383e60&logoColor=cdd6f4&logo=icloud" alt="email"></a>'
)


SEGMENT = re.compile(r"[\w.-]+")


def get(path, **params):
    """GET an API path. Paths are built from values in earlier API answers, such
    as repository names, so each segment must be a plain name: anything that
    could step to another endpoint ("..", "?", "%2F") is refused."""
    segments = path.strip("/").split("/")
    if not all(SEGMENT.fullmatch(part) and part not in (".", "..") for part in segments):
        raise ValueError(f"unexpected API path: {path!r}")
    url = API + "/" + "/".join(urllib.parse.quote(part, safe="") for part in segments)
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


def pr_summary(prs):
    counts = Counter(pr_state(item) for item in prs)
    order = ["open", "draft", "merged", "closed"]
    return " · ".join(f"{counts[state]} {state}" for state in order if counts[state])


def now_line(prs):
    open_prs = [item for item in prs if item["state"] == "open"]
    if not open_prs:
        return "nothing open right now"
    newest = max(open_prs, key=lambda item: item["created_at"])
    ref = f"{repo_of(newest)}#{newest['number']}"
    title = html.escape(shorten(newest["title"], TITLE_WIDTH + 10))
    return f"{link(newest['html_url'], ref)}  {title}"


WEEKS = 12


def uptime(today):
    created = dt.date.fromisoformat(get(f"/users/{USER}")["created_at"][:10])
    months = (today.year - created.year) * 12 + today.month - created.month
    return f"{months // 12}y {months % 12}m"


def collect_stats(today):
    month_start = today.replace(day=1).isoformat()
    since = (today - dt.timedelta(days=90)).isoformat()
    recent = search_prs(f"created:>={since}")["items"]
    repos = sorted({repo_of(item) for item in recent})
    languages = Counter()
    for repo in repos:
        language = get(f"/repos/{repo}").get("language")
        if language:
            languages[language.lower()] += 1
    return {
        "opened": search_prs(f"created:>={month_start}", per_page=1)["total_count"],
        "merged": search_prs(f"is:merged merged:>={month_start}", per_page=1)["total_count"],
        "repos": len(repos),
        "weekly": weekly_contributions(),
        "uptime": uptime(today),
        "languages": languages.most_common(4),
    }


def describe(event):
    """Summarise a public event as an (action, target) pair, or None to skip it.

    Event payloads are trimmed: pull requests carry only their number, and pushes
    carry no commit list, so links are rebuilt from the repository, the number and
    the pushed head commit.
    """
    payload = event["payload"]
    kind = event["type"]
    repo = event["repo"]["name"]
    if kind == "PushEvent":
        branch = payload.get("ref", "").removeprefix("refs/heads/")
        text = f"{repo}:{shorten(branch, 30)}"
        head = payload.get("head")
        if not head:
            return "pushed", html.escape(text)
        return "pushed", link(f"https://github.com/{repo}/commit/{head}", text)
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
    # The events feed is not strictly newest first: late events arrive out of order.
    events = sorted(
        (
            event
            for event in get(f"/users/{USER}/events/public", per_page=60)
            if event["repo"]["name"] != f"{USER}/{USER}"
        ),
        key=lambda event: event["created_at"],
        reverse=True,
    )
    lines = []
    seen = set()
    for event in events:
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


def bot_summary():
    """The counts from the bot's dashboard issue, as (summary, url), or None if it can't be read."""
    try:
        issues = get(f"/repos/{BOT_REPO}/issues", labels="dashboard", state="open")
        match = STATE.search(issues[0]["body"] or "") if issues else None
        summary = json.loads(match.group(1))["summary"] if match else None
    except (OSError, ValueError, KeyError):
        return None
    return (summary, issues[0]["html_url"]) if summary else None


def bot_lines(summary, url):
    healthy, repos = summary["healthy"], summary["repos"]
    filled = round(BAR_WIDTH * healthy / repos) if repos else 0
    bar = "█" * filled + "░" * (BAR_WIDTH - filled)
    drafts = f" · {summary['drafts']} draft" if summary["drafts"] else ""
    flagged = summary["needs_you"]
    return [
        f"{'open prs':<12} {summary['open_prs']} upstream{drafts}",
        f"{'repos':<12} {bar}  {healthy} of {repos} healthy",
        f"{'on my list':<12} " + (f"{flagged} item{'s' * (flagged != 1)} flagged" if flagged else "all clear"),
        "",
        f"{link(url, 'open the dashboard →')}",
    ]


def rule(left="", right=""):
    """A full-width rule with an optional bold label on the left and a note on the right.

    Every rule is RULE_WIDTH characters wide, so the panel's right edge lines up.
    """
    head = f"── {left} " if left else ""
    tail = f" {right} ──" if right else ""
    fill = "─" * (RULE_WIDTH - len(head) - len(tail))
    return (f"<b>{head}</b>" if head else "") + fill + tail


def section(number, title, body, note=""):
    """A numbered section: its rule, a blank line, then its lines indented."""
    lines = "\n".join(INDENT + line for line in body)
    return f"{rule(f'{number:02} {title}', note)}\n\n{lines}"


def render():
    prs = search_prs("", per_page=30)["items"]
    shown = prs[:PR_LIMIT]
    open_prs = [item for item in prs if item["state"] == "open"]
    latest_note = ""
    if open_prs:
        newest = max(open_prs, key=lambda item: item["created_at"])
        latest_note = f"opened {newest['created_at'][5:10]}"
    sections = [
        section(1, "latest", [now_line(prs)], latest_note),
        section(2, "pull requests", pr_lines(shown), pr_summary(shown)),
        section(3, "recent activity", activity_lines(), "public events"),
    ]
    bot = bot_summary()
    if bot:
        sections.append(section(len(sections) + 1, "bot", bot_lines(*bot), "via gonokiebot"))
    sections.append(section(len(sections) + 1, "connect", [CONNECT], "say hi"))
    return "\n\n\n".join(sections)


def write_card(today):
    svg = render_card(collect_stats(today), BIO)
    try:
        with open(CARD, encoding="utf-8") as file:
            if file.read() == svg:
                return
    except FileNotFoundError:
        pass
    os.makedirs(os.path.dirname(CARD), exist_ok=True)
    with open(CARD, "w", encoding="utf-8") as file:
        file.write(svg)
    print("card updated")


def main():
    now = dt.datetime.now(dt.timezone.utc)
    write_card(now.date())
    with open(README, encoding="utf-8") as file:
        readme = file.read()
    pattern = re.compile(re.escape(START) + r"\n?(.*?)\n?" + re.escape(END), re.DOTALL)
    match = pattern.search(readme)
    if match is None:
        raise SystemExit(f"{README} is missing the {START} / {END} markers")

    rendered = render()
    # The section without its footer ("── updated … utc ──"), to compare with a fresh render.
    head, gap, last = match.group(1).rpartition("\n\n")
    current = head if gap and " updated " in last and last.endswith(" utc ──") else match.group(1)
    if rendered == current:
        print("no changes")
        return

    footer = rule(right=f"updated {now:%Y-%m-%d %H:%M} utc")
    updated = f"{START}\n{rendered}\n\n{footer}\n{END}"
    readme = readme[: match.start()] + updated + readme[match.end() :]
    with open(README, "w", encoding="utf-8") as file:
        file.write(readme)
    print("updated")


if __name__ == "__main__":
    main()
