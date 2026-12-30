"""Sync pinned project cards in README.md and public stats SVGs."""

from html import escape
import json
import os
from pathlib import Path
import subprocess

USERNAME = os.environ.get("GITHUB_USERNAME") or "NavajyotiBayan"

GRAPHQL_QUERY = """
query($login: String!) {
  user(login: $login) {
    pinnedItems(first: 6, types: REPOSITORY) {
      nodes {
        ... on Repository {
          name
          description
          url
          primaryLanguage { name }
          stargazerCount
          forkCount
          isPrivate
          isArchived
        }
      }
    }
    repositories(first: 100, ownerAffiliations: OWNER, privacy: PUBLIC) {
      totalCount
      nodes {
        isFork
        stargazerCount
      }
    }
    contributionsCollection {
      totalCommitContributions
      totalPullRequestContributions
      totalIssueContributions
      contributionCalendar {
        totalContributions
        weeks {
          contributionDays {
            contributionCount
            contributionLevel
          }
        }
      }
    }
  }
}
"""

LEVEL_INDEX = {
    "NONE": 0,
    "FIRST_QUARTILE": 1,
    "SECOND_QUARTILE": 2,
    "THIRD_QUARTILE": 3,
    "FOURTH_QUARTILE": 4,
}


def fetch_profile_data(username: str) -> dict:
    result = subprocess.run(
        [
            "gh",
            "api",
            "graphql",
            "-f",
            f"query={GRAPHQL_QUERY}",
            "-f",
            f"login={username}",
        ],
        check=True,
        capture_output=True,
        text=True,
        timeout=30,
    )
    payload = json.loads(result.stdout)
    if payload.get("errors"):
        raise SystemExit(f"GitHub GraphQL error: {payload['errors']}")
    user = (payload.get("data") or {}).get("user")
    if not user:
        raise SystemExit(f"GitHub user not found: {username}")
    return user


def render_pinned_section(repos: list[dict]) -> str:
    public_repos = [r for r in repos if not r.get("isPrivate")]
    cards = []

    for repo in public_repos:
        name = escape(repo["name"])
        description = escape(
            (repo.get("description") or "A project by Navajyoti Bayan.").strip()
        )
        url = escape(repo["url"], quote=True)
        language = escape((repo.get("primaryLanguage") or {}).get("name", "Code"))
        stars = int(repo.get("stargazerCount", 0))
        forks = int(repo.get("forkCount", 0))
        fork_label = "fork" if forks == 1 else "forks"
        archived = " &nbsp;·&nbsp; <code>archived</code>" if repo.get("isArchived") else ""

        card = f"""
<td width="33%" valign="top">

<h3>▣ {name}</h3>

<p>{description}</p>

<p>
<code>{language}</code>{archived}
</p>

<p>
★ {stars} &nbsp;·&nbsp; {forks} {fork_label}
</p>

<p>
<a href="{url}"><b>View repository →</b></a>
</p>

</td>
"""
        cards.append(card)

    if not cards:
        return """<table>
<tr>
<td align="center">
<b>No pinned repositories yet.</b>
</td>
</tr>
</table>"""

    rows = []
    for i in range(0, len(cards), 3):
        row = cards[i : i + 3]
        while len(row) < 3:
            row.append('<td width="33%" valign="top"></td>')
        rows.append("<tr>\n" + "\n".join(row) + "\n</tr>")

    return "<table>\n" + "\n".join(rows) + "\n</table>"


def update_readme_pinned(readme_path: Path, repos: list[dict]) -> None:
    text = readme_path.read_text(encoding="utf-8")
    start = "<!-- PINNED:START -->"
    end = "<!-- PINNED:END -->"

    if start not in text or end not in text:
        raise SystemExit("Pinned project markers were not found in README.md")

    before = text.split(start, 1)[0]
    after = text.split(end, 1)[1]
    generated = render_pinned_section(repos)

    replacement = (
        f"{start}\n"
        "<!-- Automatically generated from your GitHub pinned repositories. -->\n\n"
        f"{generated}\n\n"
        f"{end}"
    )
    updated = before + replacement + after
    if updated != text:
        readme_path.write_text(updated, encoding="utf-8")


def render_stats_svg(user_data: dict, dark: bool) -> str:
    bg = "#0b1210" if dark else "#f6f8fa"
    border = "#1e352a" if dark else "#d0d7de"
    fg = "#e6edf3" if dark else "#1f2328"
    muted = "#8b949e" if dark else "#57606a"
    accent = "#39ff88" if dark else "#047857"
    palette = (
        ["#16221c", "#0e4429", "#006d32", "#26a641", "#39ff88"]
        if dark
        else ["#ebedf0", "#9be9a8", "#40c463", "#30a14e", "#047857"]
    )

    repos_info = user_data["repositories"]
    repo_nodes = repos_info["nodes"]
    total_public_repos = int(repos_info["totalCount"])
    original_count = sum(1 for r in repo_nodes if not r["isFork"])
    fork_count = sum(1 for r in repo_nodes if r["isFork"])
    total_stars = sum(int(r["stargazerCount"]) for r in repo_nodes)

    cc = user_data["contributionsCollection"]
    cal = cc["contributionCalendar"]
    total_contrib = int(cal["totalContributions"])
    total_commits = int(cc["totalCommitContributions"])
    total_prs = int(cc["totalPullRequestContributions"])

    weeks = cal["weeks"][-14:]
    cells = []
    cell_size = 10
    step = 13
    origin_x = 20
    origin_y = 54

    for col, week in enumerate(weeks):
        for row, day in enumerate(week["contributionDays"][:7]):
            level = LEVEL_INDEX.get(day.get("contributionLevel", "NONE"), 0)
            x = origin_x + col * step
            y = origin_y + row * step
            cells.append(
                f'  <rect x="{x}" y="{y}" width="{cell_size}" height="{cell_size}" '
                f'rx="2" fill="{palette[level]}"/>'
            )

    pr_label = "PR" if total_prs == 1 else "PRs"
    orig_label = f"{original_count} original"
    fork_label = f"{fork_count} fork" if fork_count == 1 else f"{fork_count} forks"
    heatmap_svg = "\n".join(cells)

    return f"""<svg xmlns="http://www.w3.org/2000/svg" width="760" height="164" viewBox="0 0 760 164" role="img" aria-label="Public GitHub activity snapshot: {total_contrib} contributions, {total_stars} public stars, {total_public_repos} public repositories">
  <rect x="0.5" y="0.5" width="759" height="163" rx="12" fill="{bg}" stroke="{border}"/>
  <text x="20" y="27" font-family="ui-monospace,SFMono-Regular,Menlo,Consolas,monospace" font-size="12" fill="{muted}">SNAPSHOT · PUBLIC SIGNAL · LAST 14 WEEKS</text>
  <text x="20" y="45" font-family="-apple-system,BlinkMacSystemFont,Segoe UI,Helvetica,Arial,sans-serif" font-size="12" font-weight="600" fill="{fg}">Contribution Pulse</text>
{heatmap_svg}
  <line x1="224" y1="24" x2="224" y2="144" stroke="{border}"/>

  <text x="248" y="54" font-family="ui-monospace,SFMono-Regular,Menlo,Consolas,monospace" font-size="12" fill="{muted}">CONTRIBUTIONS</text>
  <text x="248" y="96" font-family="-apple-system,BlinkMacSystemFont,Segoe UI,Helvetica,Arial,sans-serif" font-size="34" font-weight="800" fill="{accent}">{total_contrib}</text>
  <text x="248" y="122" font-family="ui-monospace,SFMono-Regular,Menlo,Consolas,monospace" font-size="12" fill="{muted}">{total_commits} commits · {total_prs} {pr_label}</text>

  <text x="422" y="54" font-family="ui-monospace,SFMono-Regular,Menlo,Consolas,monospace" font-size="12" fill="{muted}">PUBLIC STARS</text>
  <text x="422" y="96" font-family="-apple-system,BlinkMacSystemFont,Segoe UI,Helvetica,Arial,sans-serif" font-size="34" font-weight="800" fill="{fg}">{total_stars}</text>
  <text x="422" y="122" font-family="ui-monospace,SFMono-Regular,Menlo,Consolas,monospace" font-size="12" fill="{muted}">across public repos</text>

  <text x="588" y="54" font-family="ui-monospace,SFMono-Regular,Menlo,Consolas,monospace" font-size="12" fill="{muted}">PUBLIC REPOS</text>
  <text x="588" y="96" font-family="-apple-system,BlinkMacSystemFont,Segoe UI,Helvetica,Arial,sans-serif" font-size="34" font-weight="800" fill="{fg}">{total_public_repos}</text>
  <text x="588" y="122" font-family="ui-monospace,SFMono-Regular,Menlo,Consolas,monospace" font-size="12" fill="{muted}">{orig_label} · {fork_label}</text>
</svg>
"""


def write_if_changed(path: Path, content: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    if path.exists() and path.read_text(encoding="utf-8") == content:
        return
    path.write_text(content, encoding="utf-8")


def main() -> None:
    user_data = fetch_profile_data(USERNAME)
    update_readme_pinned(Path("README.md"), user_data["pinnedItems"]["nodes"])

    if user_data.get("contributionsCollection") and user_data.get("repositories"):
        write_if_changed(
            Path("assets/stats-dark.svg"), render_stats_svg(user_data, dark=True)
        )
        write_if_changed(
            Path("assets/stats-light.svg"), render_stats_svg(user_data, dark=False)
        )


if __name__ == "__main__":
    main()
