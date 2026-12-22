---
name: gitea-workflow
description: Clones, syncs, pushes branches, reads issues, and creates pull requests on self-hosted Gitea repositories using bundled scripts. Use when working with Gitea projects, Gitea issues, or Gitea pull requests. Do not use for GitHub repositories (use the GitHub plugin instead).
---

# Gitea Workflow

Use the bundled scripts in this skill's `scripts/` directory directly as black-box tools—do not read their full source unless debugging a failure.

## Prerequisites

The cloud environment must provide these environment variables (configured in Antigravity **Settings → Environments** or **Project Settings → Environment**):
- `GITEA_URL` (e.g. `https://git.example.com` or `https://git.example.com:3000`; also accepts `GITEA_HOST` without scheme)
- `GITEA_USER` (Gitea username)
- `GITEA_TOKEN` (Gitea Personal Access Token)
- Optional: `GIT_USER_NAME`, `GIT_USER_EMAIL`

## Security Rules

- **NEVER** print, echo, log, or embed `GITEA_TOKEN` or the contents of `~/.git-credentials` in terminal output, code, commit messages, or replies.
- **NEVER** put credentials in `.git/config` remote URLs.
- **NEVER** push directly to `main` or `master` unless the user explicitly instructs you to. Always create a feature/fix branch (e.g. `fix/issue-12` or `feat/add-export`) and open a Pull Request.

## Commands

Resolve `<SKILL_DIR>` to the directory containing this `SKILL.md`.

### 1. Clone or sync a repository (also configures git auth)
```bash
bash "<SKILL_DIR>/scripts/gitea_git.sh" sync <owner/repo> [target_dir] [branch]
```
- Default `target_dir`: `/home/antigravity/workspace/<repo>`.
- Safe to re-run: if the repo already exists, it runs `git fetch --all --prune` without overwriting uncommitted local changes.
- To only initialize git credentials without cloning:
```bash
bash "<SKILL_DIR>/scripts/gitea_git.sh" auth
```

### 2. Query Gitea & manage Issues / PRs
```bash
# Verify authentication
python3 "<SKILL_DIR>/scripts/gitea_api.py" whoami

# List accessible repositories
python3 "<SKILL_DIR>/scripts/gitea_api.py" repos --limit 30

# List open issues
python3 "<SKILL_DIR>/scripts/gitea_api.py" issues <owner/repo> --state open --limit 20

# Inspect a single issue and its comments
python3 "<SKILL_DIR>/scripts/gitea_api.py" issue <owner/repo> <number>

# Comment on an issue or PR
python3 "<SKILL_DIR>/scripts/gitea_api.py" comment <owner/repo> <number> --body "comment text"

# List pull requests
python3 "<SKILL_DIR>/scripts/gitea_api.py" prs <owner/repo> --state open --limit 20

# Create a pull request after pushing your branch
python3 "<SKILL_DIR>/scripts/gitea_api.py" pr-create <owner/repo> \
  --head <feature-branch> \
  --base <base-branch> \
  --title "PR title" \
  --body "Summary of changes and test results"
```

## Standard Workflow

1. Run `gitea_git.sh sync <owner/repo>` to fetch the repository and set up non-interactive git credentials.
2. If working from an issue, inspect it via `gitea_api.py issue <owner/repo> <number>`.
3. Create a new branch from the latest base branch: `git checkout -b <type>/<short-desc> origin/<base>`.
4. Implement changes and run relevant build/tests before committing.
5. Push with `git push -u origin <branch>` and open a PR with `gitea_api.py pr-create`.
6. Report the branch name, test results, and PR URL back to the user.
