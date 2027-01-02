"""Refresh the self-hosted Atlas SVGs and live sections of README.md.

Run with GH_TOKEN set. Queries GitHub's GraphQL API for public repositories,
profile metadata, and the 52-week contribution calendar, then regenerates the
light and dark SVGs under assets/ and updates the featured cards and timestamp
in README.md. If nothing changed, both assets/ and README.md are left untouched.
"""

from __future__ import annotations

import argparse
import base64
import datetime as dt
import html
import json
import os
import urllib.parse
import urllib.request

from atlas import (
    render_about_card,
    render_log_card,
    render_map_graph,
    render_map_legend,
    render_project_card,
)

USER = "gonokie"
README = "README.md"
ASSETS = "assets"
API_GRAPHQL = "https://api.github.com/graphql"
ALLOWED_AVATAR_HOSTS = {"avatars.githubusercontent.com"}

# Featured repositories rendered under "Up close", in display order.
FEATURED_REPOS = ("budwood", "linden", "derv")

CARDS_START = "<!-- live:cards:start -->"
CARDS_END = "<!-- live:cards:end -->"
FOOTER_START = "<!-- live:footer:start -->"
FOOTER_END = "<!-- live:footer:end -->"

PROFILE_QUERY = """
query($login: String!) {
  user(login: $login) {
    name
    login
    bio
    location
    avatarUrl(size: 160)
    followers { totalCount }
    repositories(
      first: 100
      ownerAffiliations: OWNER
      isFork: false
      privacy: PUBLIC
      orderBy: { field: PUSHED_AT, direction: DESC }
    ) {
      totalCount
      nodes {
        name
        description
        url
        stargazerCount
        forkCount
        pushedAt
        isArchived
        primaryLanguage { name color }
        repositoryTopics(first: 10) { nodes { topic { name } } }
      }
    }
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


def fetch_avatar_data_uri(url: str) -> str:
    parsed = urllib.parse.urlparse(url)
    if parsed.scheme != "https" or parsed.hostname not in ALLOWED_AVATAR_HOSTS:
        raise ValueError(f"unexpected avatar URL: {url!r}")
    request = urllib.request.Request(url, headers={"User-Agent": f"{USER}-profile-readme"})
    with urllib.request.urlopen(request, timeout=30) as response:
        content_type = response.headers.get_content_type() or "image/png"
        raw = response.read()
    encoded = base64.b64encode(raw).decode("ascii")
    return f"data:{content_type};base64,{encoded}"


def normalize_profile(raw_user: dict, avatar_data_uri: str) -> dict:
    all_nodes = raw_user["repositories"]["nodes"]
    mapped_repos = []
    for node in all_nodes:
        if node["name"].lower() == USER.lower() or node.get("isArchived"):
            continue
        lang = node.get("primaryLanguage") or {}
        topics = [t["topic"]["name"] for t in node["repositoryTopics"]["nodes"]]
        mapped_repos.append(
            {
                "name": node["name"],
                "description": node.get("description") or "",
                "url": node["url"],
                "stars": node["stargazerCount"],
                "forks": node["forkCount"],
                "pushed_at": node["pushedAt"],
                "language": lang.get("name"),
                "language_color": lang.get("color"),
                "topics": topics,
            }
        )

    total_stars = sum(node["stargazerCount"] for node in all_nodes)
    latest_repo = mapped_repos[0]["name"] if mapped_repos else None

    by_name = {repo["name"]: repo for repo in mapped_repos}
    featured = [by_name[name] for name in FEATURED_REPOS if name in by_name]
    if not featured:
        featured = sorted(mapped_repos, key=lambda r: (-r["stars"], r["pushed_at"]))[:4]

    return {
        "user": {
            "name": raw_user.get("name") or USER,
            "login": raw_user["login"],
            "bio": raw_user.get("bio") or "",
            "location": raw_user.get("location") or "",
            "followers": raw_user["followers"]["totalCount"],
            "repo_count": raw_user["repositories"]["totalCount"],
            "total_stars": total_stars,
        },
        "repos": mapped_repos,
        "featured": featured,
        "latest_repo": latest_repo,
        "calendar": raw_user["contributionsCollection"]["contributionCalendar"],
        "avatar_data_uri": avatar_data_uri,
    }


def write_if_changed(path: str, content: str) -> bool:
    try:
        with open(path, encoding="utf-8") as file:
            if file.read() == content:
                return False
    except FileNotFoundError:
        pass
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8") as file:
        file.write(content)
    return True


def render_cards_markup(featured: list[dict]) -> str:
    rows = []
    for i in range(0, len(featured), 2):
        pair = featured[i : i + 2]
        cells = []
        for repo in pair:
            name = repo["name"]
            alt = html.escape(f"{name}: {repo['description']}" if repo["description"] else name)
            url = html.escape(repo["url"])
            cells.append(
                f'<a href="{url}"><picture>'
                f'<source media="(prefers-color-scheme: light)" srcset="./{ASSETS}/card-{name}-light.svg" />'
                f'<img src="./{ASSETS}/card-{name}-dark.svg" width="49%" alt="{alt}" />'
                f"</picture></a>"
            )
        rows.append(" ".join(cells))
    return "\n".join(rows)


def replace_block(text: str, start_marker: str, end_marker: str, body: str) -> str:
    start_idx = text.find(start_marker)
    if start_idx == -1:
        raise SystemExit(f"{README} is missing marker {start_marker}")
    end_idx = text.find(end_marker, start_idx + len(start_marker))
    if end_idx == -1:
        raise SystemExit(f"{README} is missing marker {end_marker}")
    replacement = f"{start_marker}\n{body}\n{end_marker}"
    return text[:start_idx] + replacement + text[end_idx + len(end_marker) :]


def main() -> None:
    parser = argparse.ArgumentParser(description="Refresh Atlas profile SVGs and README.")
    parser.add_argument("--snapshot", help="Load GraphQL user JSON from a local file instead of GitHub.")
    parser.add_argument("--avatar-data-uri", help="Path to a file containing a pre-encoded avatar data URI.")
    args = parser.parse_args()

    if args.snapshot:
        with open(args.snapshot, encoding="utf-8") as file:
            raw = json.load(file)
        raw_user = raw["data"]["user"] if "data" in raw else raw
    else:
        raw_user = fetch_profile()

    if args.avatar_data_uri:
        with open(args.avatar_data_uri, encoding="utf-8") as file:
            avatar_uri = file.read().strip()
    else:
        avatar_uri = fetch_avatar_data_uri(raw_user["avatarUrl"])

    data = normalize_profile(raw_user, avatar_uri)

    # Render all light and dark SVG assets.
    expected_files: dict[str, str] = {}
    for mode in ("light", "dark"):
        expected_files[f"map-graph-{mode}.svg"] = render_map_graph(data, mode)
        expected_files[f"map-legend-{mode}.svg"] = render_map_legend(data, mode)
        expected_files[f"atlas-about-{mode}.svg"] = render_about_card(data, mode)
        expected_files[f"atlas-log-{mode}.svg"] = render_log_card(data, mode)
        for idx, repo in enumerate(data["featured"]):
            expected_files[f"card-{repo['name']}-{mode}.svg"] = render_project_card(repo, idx, mode)

    changed = False
    for filename, svg in expected_files.items():
        if write_if_changed(os.path.join(ASSETS, filename), svg):
            print(f"updated {ASSETS}/{filename}")
            changed = True

    # Remove stale generated project cards if the featured list changed.
    if os.path.isdir(ASSETS):
        for existing in os.listdir(ASSETS):
            if existing.startswith("card-") and existing.endswith(".svg") and existing not in expected_files:
                os.remove(os.path.join(ASSETS, existing))
                print(f"removed stale {ASSETS}/{existing}")
                changed = True

    with open(README, encoding="utf-8") as file:
        readme = file.read()

    cards_markup = render_cards_markup(data["featured"])
    updated_readme = replace_block(readme, CARDS_START, CARDS_END, cards_markup)
    if updated_readme != readme:
        changed = True

    if not changed:
        print("no changes")
        return

    now = dt.datetime.now(dt.timezone.utc)
    footer = (
        f"<sub>Project Map · drawn live from my public repositories · "
        f"updated {now:%Y-%m-%d %H:%M} UTC</sub>"
    )
    updated_readme = replace_block(updated_readme, FOOTER_START, FOOTER_END, footer)
    with open(README, "w", encoding="utf-8") as file:
        file.write(updated_readme)
    print("updated README.md")


if __name__ == "__main__":
    main()
