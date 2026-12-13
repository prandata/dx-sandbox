# dx-sandbox

A small practice repo with two Python scripts.

| File | What it does | Run |
|---|---|---|
| `hello.py` | Prints `hello DX`. | `python3 hello.py` |
| `fetch_prs.py` | Fetches every pull request in this repo (`state=all`, 100 per page) from the GitHub REST API and writes `pull_requests.csv` with number, title, author, state, head and base branch, created and merged times, hours to merge and URL. Text cells that start with `=`, `+`, `-` or `@` get a leading `'` so spreadsheets do not run them as formulas. | see below |

## fetch_prs.py

Needs Python 3 with `requests`, and the GitHub CLI logged in.

```sh
export GITHUB_TOKEN=$(gh auth token)   # read from the environment only, never written to a file
python3 fetch_prs.py                   # owner from `gh api user`, or set OWNER=<login>
```

The repo name is fixed in the script (`REPO = "dx-sandbox"`). Output `pull_requests.csv` is git-ignored.

Open work: PR #3 adds `fetch_merged_prs.py` (merged PRs with author, merger, size and merge time); not merged as of 10 Dec 2026.
