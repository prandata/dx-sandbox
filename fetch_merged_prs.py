#!/usr/bin/env python3
"""Fetch every merged pull request in a GitHub repo and write them to merged_pull_requests.csv.

Each row has the PR's size and timing, plus GitHub profile details for the
author and for the user who merged it.

Usage:
    export GITHUB_TOKEN=$(gh auth token)
    python3 fetch_merged_prs.py     # owner comes from `gh api user`, or set OWNER=...
"""
import csv

from fetch_prs import API, REPO, api_get, fetch_pulls, get_owner, get_token, parse_time, safe_cell

OUT_FILE = "merged_pull_requests.csv"
# Public profile fields from GET /users/{login}. Email is blank unless the user made it public.
USER_FIELDS = ["login", "id", "name", "email", "type", "company", "location",
               "public_repos", "followers", "created_at", "html_url"]
PR_FIELDS = ["number", "title", "additions", "deletions", "created_at", "merged_at",
             "time_to_merge_seconds", "time_to_merge"]
COLUMNS = (PR_FIELDS + [f"author_{f}" for f in USER_FIELDS]
           + [f"merged_by_{f}" for f in USER_FIELDS])


def user_details(login, token, cache):
    """Profile for one user, fetched once per login."""
    if not login:
        return {}
    if login not in cache:
        cache[login], _ = api_get(f"{API}/users/{login}", token)
    return cache[login]


def prefixed(prefix, user):
    return {f"{prefix}_{f}": safe_cell(user.get(f)) if user.get(f) is not None else ""
            for f in USER_FIELDS}


def to_row(pr, token, cache):
    """pr is the single-PR response, which carries additions, deletions and merged_by."""
    delta = parse_time(pr["merged_at"]) - parse_time(pr["created_at"])
    author = user_details((pr.get("user") or {}).get("login"), token, cache)
    merger = user_details((pr.get("merged_by") or {}).get("login"), token, cache)
    return {
        "number": pr["number"],
        "title": safe_cell(pr["title"]),
        "additions": pr["additions"],
        "deletions": pr["deletions"],
        "created_at": pr["created_at"],
        "merged_at": pr["merged_at"],
        "time_to_merge_seconds": int(delta.total_seconds()),
        "time_to_merge": str(delta),  # e.g. "2 days, 3:04:05"
        **prefixed("author", author),
        **prefixed("merged_by", merger),
    }


def main():
    token = get_token()
    owner = get_owner()
    cache = {}
    rows = []
    for pr in fetch_pulls(owner, token):
        if not pr["merged_at"]:
            continue  # closed without merging, or still open
        # The list endpoint has no additions, deletions or merged_by, so fetch the full PR.
        detail, _ = api_get(f"{API}/repos/{owner}/{REPO}/pulls/{pr['number']}", token)
        rows.append(to_row(detail, token, cache))
    with open(OUT_FILE, "w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=COLUMNS)
        writer.writeheader()
        writer.writerows(rows)
    print(f"Wrote {len(rows)} merged PRs from {owner}/{REPO} to {OUT_FILE}")


if __name__ == "__main__":
    main()
