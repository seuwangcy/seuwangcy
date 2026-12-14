#!/usr/bin/env python3
"""Sync labeled GitHub Issues into the Notes & Logs section of README.md."""

import json
import os
import re
import urllib.request
from pathlib import Path

START_MARKER = "<!-- ISSUE_KB_START -->"
END_MARKER = "<!-- ISSUE_KB_END -->"
MAX_ITEMS_PER_CATEGORY = 8

CATEGORIES = [
    ("vibe-coding", "Vibe Coding & Human × Agent Logs"),
    ("best-practice", "Engineering Best Practices"),
    ("knowledge", "Knowledge Notes"),
]


def fetch_issues(repo: str, token: str) -> list[dict]:
    """Fetch open non-PR issues from the GitHub REST API."""
    url = f"https://api.github.com/repos/{repo}/issues?state=open&sort=updated&direction=desc&per_page=100"
    headers = {
        "Accept": "application/vnd.github+json",
        "User-Agent": "issue-kb-sync",
    }
    if token:
        headers["Authorization"] = f"Bearer {token}"

    req = urllib.request.Request(url, headers=headers)
    with urllib.request.urlopen(req, timeout=20) as resp:
        items = json.loads(resp.read().decode("utf-8"))

    return [item for item in items if "pull_request" not in item]


def format_kb_section(repo: str, issues: list[dict]) -> str:
    """Group issues by label and render clean Markdown lists."""
    grouped: dict[str, list[dict]] = {label: [] for label, _ in CATEGORIES}

    for issue in issues:
        issue_labels = {lbl["name"].lower() for lbl in issue.get("labels", [])}
        for label, _ in CATEGORIES:
            if label in issue_labels:
                grouped[label].append(issue)
                break

    if not any(grouped.values()):
        return (
            "*No published notes yet. Issues labeled `vibe-coding`, "
            "`best-practice`, or `knowledge` will appear here automatically.*"
        )

    lines: list[str] = []
    for label, heading in CATEGORIES:
        cat_issues = grouped[label]
        if not cat_issues:
            continue
        lines.append(f"#### {heading}")
        for issue in cat_issues[:MAX_ITEMS_PER_CATEGORY]:
            title = issue["title"].replace("[", "\\[").replace("]", "\\]")
            url = issue["html_url"]
            updated = issue["updated_at"][:10]
            lines.append(f"- [{title}]({url}) (`{updated}`)")
        if len(cat_issues) > MAX_ITEMS_PER_CATEGORY:
            more_url = f"https://github.com/{repo}/issues?q=is%3Aissue+is%3Aopen+label%3A{label}"
            lines.append(f"- *[All {len(cat_issues)} items →]({more_url})*")
        lines.append("")

    return "\n".join(lines).strip()


def update_readme(readme_path: Path, new_section: str) -> bool:
    """Replace content between markers in README.md. Returns True if modified."""
    content = readme_path.read_text(encoding="utf-8")
    pattern = re.compile(
        rf"({re.escape(START_MARKER)})(.*?)({re.escape(END_MARKER)})",
        re.DOTALL,
    )
    if not pattern.search(content):
        raise ValueError(f"Markers {START_MARKER} / {END_MARKER} not found in {readme_path}")

    replacement = f"{START_MARKER}\n{new_section}\n{END_MARKER}"
    updated = pattern.sub(replacement, content, count=1)
    if updated == content:
        return False

    readme_path.write_text(updated, encoding="utf-8")
    return True


def main() -> None:
    repo = os.environ.get("GITHUB_REPOSITORY", "seuwangcy/seuwangcy")
    token = os.environ.get("GITHUB_TOKEN", "")
    readme_path = Path("README.md")

    issues = fetch_issues(repo, token)
    section = format_kb_section(repo, issues)
    changed = update_readme(readme_path, section)
    print("README.md updated." if changed else "README.md already up to date.")


if __name__ == "__main__":
    main()
