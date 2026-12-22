#!/usr/bin/env bash
set -euo pipefail

SKILL_VERSION="1.1.0"
export GIT_TERMINAL_PROMPT=0

usage() {
  cat <<'EOF'
Usage:
  gitea_git.sh --version
  gitea_git.sh auth
  gitea_git.sh sync <owner/repo> [target_dir] [branch]
EOF
  exit 1
}

cmd="${1:-}"
[ -n "$cmd" ] || usage

if [ "$cmd" = "--version" ] || [ "$cmd" = "-v" ] || [ "$cmd" = "version" ]; then
  echo "gitea-workflow ${SKILL_VERSION}"
  exit 0
fi

shift

configure_auth() {
  python3 - <<'PY'
import os
import sys
import urllib.parse

raw_url = (os.environ.get("GITEA_URL") or os.environ.get("GITEA_HOST") or "").strip()
user = (os.environ.get("GITEA_USER") or "").strip()
token = (os.environ.get("GITEA_TOKEN") or "").strip()

if not raw_url:
    sys.exit("Error: GITEA_URL (or GITEA_HOST) environment variable is not set.")
if not user or not token:
    sys.exit("Error: GITEA_USER and GITEA_TOKEN environment variables must be set.")

if "://" not in raw_url:
    raw_url = "https://" + raw_url

parsed = urllib.parse.urlparse(raw_url)
if not parsed.scheme or not parsed.netloc:
    sys.exit(f"Error: Invalid GITEA_URL: {raw_url}")

base_url = f"{parsed.scheme}://{parsed.netloc}"
cred_path = os.path.expanduser("~/.git-credentials")

enc_user = urllib.parse.quote(user, safe="")
enc_token = urllib.parse.quote(token, safe="")
new_entry = f"{parsed.scheme}://{enc_user}:{enc_token}@{parsed.netloc}"

existing_lines = []
if os.path.exists(cred_path):
    with open(cred_path, "r", encoding="utf-8") as f:
        for line in f:
            stripped = line.strip()
            if not stripped:
                continue
            p = urllib.parse.urlparse(stripped)
            if p.scheme == parsed.scheme and p.hostname == parsed.hostname and p.port == parsed.port:
                continue
            existing_lines.append(stripped)

existing_lines.append(new_entry)

fd = os.open(cred_path, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
with os.fdopen(fd, "w", encoding="utf-8") as f:
    f.write("\n".join(existing_lines) + "\n")

print(base_url)
print(parsed.hostname or "gitea.local")
PY
}

setup_git_config() {
  local hostname="$1"
  git config --global credential.helper store

  local git_name="${GIT_USER_NAME:-${GITEA_USER:-}}"
  local git_email="${GIT_USER_EMAIL:-${GITEA_USER:-agent}@users.noreply.${hostname}}"

  if [ -n "$git_name" ]; then
    git config --global user.name "$git_name"
  fi
  if [ -n "$git_email" ]; then
    git config --global user.email "$git_email"
  fi
}

auth_output="$(configure_auth)"
BASE_URL="$(printf '%s\n' "$auth_output" | sed -n '1p')"
HOST_ONLY="$(printf '%s\n' "$auth_output" | sed -n '2p')"
setup_git_config "$HOST_ONLY"

case "$cmd" in
  auth)
    echo "Git authentication configured for ${BASE_URL} (gitea-workflow v${SKILL_VERSION})."
    ;;

  sync)
    repo_arg="${1:-}"
    [ -n "$repo_arg" ] || usage
    target_dir="${2:-}"
    branch="${3:-}"

    # Strip full URL prefix or trailing .git if provided
    repo_slug="${repo_arg#${BASE_URL}/}"
    repo_slug="${repo_slug#/}"
    repo_slug="${repo_slug%.git}"
    repo_name="${repo_slug##*/}"

    if [ -z "$target_dir" ]; then
      if [ -d "/home/antigravity" ]; then
        default_root="${WORKSPACE_DIR:-/home/antigravity/workspace}"
      else
        default_root="${WORKSPACE_DIR:-$HOME/workspace}"
      fi
      target_dir="${default_root}/${repo_name}"
    fi

    clone_url="${BASE_URL}/${repo_slug}.git"
    mkdir -p "$(dirname "$target_dir")"

    if [ ! -d "${target_dir}/.git" ]; then
      echo "Cloning ${repo_slug} into ${target_dir}..."
      if [ -n "$branch" ]; then
        git clone --branch "$branch" "$clone_url" "$target_dir"
      else
        git clone "$clone_url" "$target_dir"
      fi
    else
      echo "Repository exists at ${target_dir}; fetching latest refs..."
      git -C "$target_dir" fetch --all --prune
      if [ -n "$branch" ]; then
        if [ -z "$(git -C "$target_dir" status --porcelain)" ]; then
          git -C "$target_dir" checkout "$branch"
          git -C "$target_dir" pull --ff-only origin "$branch" || true
        else
          echo "Working tree has uncommitted changes; skipped checkout/pull."
        fi
      fi
    fi

    echo "Ready: ${target_dir}"
    echo "Current branch: $(git -C "$target_dir" rev-parse --abbrev-ref HEAD)"
    echo "HEAD commit: $(git -C "$target_dir" log -1 --oneline)"
    ;;

  *)
    usage
    ;;
esac
