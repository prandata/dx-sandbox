#!/usr/bin/env python3
"""Fetch every pull request in a GitHub repo and write them to pull_requests.csv.

Usage:
    export GITHUB_TOKEN=$(gh auth token)
    python3 fetch_prs.py            # owner comes from `gh api user`, or set OWNER=...
"""
import csv
import os
import subprocess
import sys
from datetime import datetime

import requests

REPO = "dx-sandbox"
API = "https://api.github.com"
TIMEOUT = 15  # seconds per request
OUT_FILE = "pull_requests.csv"
COLUMNS = ["number", "title", "author", "state", "head_branch", "base_branch",
           "created_at", "merged_at", "hours_to_merge", "html_url"]


def get_owner():
    """Owner from the OWNER env var, else the logged-in gh user."""
    if os.environ.get("OWNER"):
        return os.environ["OWNER"]
    try:
        result = subprocess.run(["gh", "api", "user", "--jq", ".login"],
                                capture_output=True, text=True, timeout=TIMEOUT)
    except (FileNotFoundError, subprocess.TimeoutExpired):
        sys.exit("Could not run `gh api user`. Install gh and log in, or set OWNER=<login>.")
    owner = result.stdout.strip()
    if result.returncode != 0 or not owner:
        sys.exit(f"`gh api user` failed: {result.stderr.strip() or 'no login returned'}. "
                 "Run `gh auth login`, or set OWNER=<login>.")
    return owner


def get_token():
    """Token from the GITHUB_TOKEN env var only. Never hard-coded."""
    token = os.environ.get("GITHUB_TOKEN")
    if not token:
        sys.exit("GITHUB_TOKEN is not set. Run: export GITHUB_TOKEN=$(gh auth token)")
    return token


def check_response(resp):
    """Give a clear message for auth and rate-limit errors, then raise on anything else."""
    if resp.status_code == 401:
        sys.exit("401 Unauthorized: GITHUB_TOKEN is missing, expired or invalid.")
    if resp.status_code in (403, 429):
        remaining = resp.headers.get("X-RateLimit-Remaining")
        retry_after = resp.headers.get("Retry-After")
        if resp.status_code == 429 or remaining == "0" or retry_after:
            wait = f"retry after {retry_after}s" if retry_after else \
                   f"limit resets at epoch {resp.headers.get('X-RateLimit-Reset', '?')}"
            sys.exit(f"{resp.status_code} rate limited (remaining={remaining}); {wait}.")
        sys.exit(f"403 Forbidden: {api_message(resp)} (the token may lack the 'repo' scope).")
    if resp.status_code == 404:
        sys.exit(f"404 Not Found: {resp.url} does not exist or the token cannot see it.")
    resp.raise_for_status()


def api_message(resp):
    """GitHub's own error text, if the body is JSON."""
    try:
        return resp.json().get("message", "")
    except ValueError:
        return ""


def api_get(url, token, params=None):
    """One GET to the GitHub API. Returns (parsed JSON, next-page URL or None)."""
    headers = {
        "Accept": "application/vnd.github+json",
        "Authorization": f"Bearer {token}",
        "X-GitHub-Api-Version": "2022-11-28",
    }
    try:
        resp = requests.get(url, headers=headers, params=params, timeout=TIMEOUT)
        check_response(resp)
        return resp.json(), resp.links.get("next", {}).get("url")
    except requests.Timeout:
        sys.exit(f"Request timed out after {TIMEOUT}s: {url}")
    except requests.RequestException as err:  # connection errors, 5xx, other HTTP errors
        sys.exit(f"GitHub request failed: {err}")
    except ValueError:
        sys.exit(f"GitHub returned a response that is not JSON: {url}")


def fetch_pulls(owner, token):
    """Yield every PR, following the Link header's 'next' page."""
    url = f"{API}/repos/{owner}/{REPO}/pulls"
    params = {"state": "all", "per_page": 100}
    while url:
        page, url = api_get(url, token, params)
        params = None  # the 'next' URL already carries the query string
        yield from page


def parse_time(value):
    return datetime.fromisoformat(value.replace("Z", "+00:00")) if value else None


def safe_cell(value):
    """Stop spreadsheet apps running user-supplied text (e.g. a PR title) as a formula."""
    if isinstance(value, str) and value[:1] in ("=", "+", "-", "@", "\t", "\r"):
        return "'" + value
    return value


def to_row(pr):
    created, merged = parse_time(pr["created_at"]), parse_time(pr["merged_at"])
    hours = round((merged - created).total_seconds() / 3600, 2) if merged else ""
    return {
        "number": pr["number"],
        "title": safe_cell(pr["title"]),
        "author": safe_cell((pr.get("user") or {}).get("login", "")),
        "state": pr["state"],
        "head_branch": safe_cell(pr["head"]["ref"]),
        "base_branch": safe_cell(pr["base"]["ref"]),
        "created_at": pr["created_at"],
        "merged_at": pr["merged_at"] or "",
        "hours_to_merge": hours,
        "html_url": pr["html_url"],
    }


def main():
    token = get_token()
    owner = get_owner()
    rows = [to_row(pr) for pr in fetch_pulls(owner, token)]
    with open(OUT_FILE, "w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=COLUMNS)
        writer.writeheader()
        writer.writerows(rows)
    print(f"Wrote {len(rows)} PRs from {owner}/{REPO} to {OUT_FILE}")


if __name__ == "__main__":
    main()
