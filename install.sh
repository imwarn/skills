#!/usr/bin/env bash
set -euo pipefail

REPO_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
SKILLS_DIR="$REPO_DIR/skills"

DRY_RUN=false
UNINSTALL=false
CUSTOM_TARGETS=()

usage() {
  cat <<'EOF'
Usage: ./install.sh [options] [target_skills_dir...]

Options:
  --dry-run     Preview symlink actions without modifying files
  --uninstall   Remove symlinks pointing to this repository
  -h, --help    Show this help message

Default targets (when no target_skills_dir is specified):
  - Always includes ~/.agents/skills
  - Automatically includes skills/ under existing agent home dirs:
    ~/.claude, ~/.codex, ~/.cursor, ~/.opencode, ~/.hermes, ~/.gemini/antigravity
EOF
}

while [[ $# -gt 0 ]]; do
  case "$1" in
    --dry-run)
      DRY_RUN=true
      shift
      ;;
    --uninstall)
      UNINSTALL=true
      shift
      ;;
    -h|--help)
      usage
      exit 0
      ;;
    *)
      CUSTOM_TARGETS+=("$1")
      shift
      ;;
  esac
done

resolve_targets() {
  if [[ ${#CUSTOM_TARGETS[@]} -gt 0 ]]; then
    printf '%s\n' "${CUSTOM_TARGETS[@]}"
    return
  fi

  local targets=("$HOME/.agents/skills")
  local candidate_homes=(
    "$HOME/.claude"
    "$HOME/.codex"
    "$HOME/.cursor"
    "$HOME/.opencode"
    "$HOME/.hermes"
    "$HOME/.gemini/antigravity"
  )

  for dir in "${candidate_homes[@]}"; do
    if [[ -d "$dir" ]]; then
      targets+=("$dir/skills")
    fi
  done

  printf '%s\n' "${targets[@]}"
}

if [[ ! -d "$SKILLS_DIR" ]]; then
  echo "No skills/ directory found at $SKILLS_DIR" >&2
  exit 1
fi

SKILL_PATHS=()
for d in "$SKILLS_DIR"/*; do
  if [[ -d "$d" && -f "$d/SKILL.md" ]]; then
    SKILL_PATHS+=("$d")
  fi
done

if [[ ${#SKILL_PATHS[@]} -eq 0 ]]; then
  echo "No valid skills (directories containing SKILL.md) found in $SKILLS_DIR"
  exit 0
fi

while IFS= read -r target_dir; do
  [[ -z "$target_dir" ]] && continue
  echo "==> Target: $target_dir"

  if [[ "$UNINSTALL" == true ]]; then
    for skill_path in "${SKILL_PATHS[@]}"; do
      skill_name="$(basename "$skill_path")"
      dest="$target_dir/$skill_name"
      if [[ -L "$dest" && "$(readlink "$dest")" == "$skill_path" ]]; then
        if [[ "$DRY_RUN" == true ]]; then
          echo "  [dry-run] rm $dest"
        else
          rm "$dest"
          echo "  removed $dest"
        fi
      fi
    done
    continue
  fi

  if [[ "$DRY_RUN" == false ]]; then
    mkdir -p "$target_dir"
  fi

  for skill_path in "${SKILL_PATHS[@]}"; do
    skill_name="$(basename "$skill_path")"
    dest="$target_dir/$skill_name"

    if [[ -L "$dest" ]]; then
      current_target="$(readlink "$dest")"
      if [[ "$current_target" == "$skill_path" ]]; then
        echo "  ok (already linked): $skill_name"
        continue
      fi
      if [[ "$DRY_RUN" == true ]]; then
        echo "  [dry-run] relink $dest -> $skill_path"
      else
        ln -sfn "$skill_path" "$dest"
        echo "  relinked: $skill_name"
      fi
    elif [[ -e "$dest" ]]; then
      echo "  skip (non-symlink already exists): $dest"
    else
      if [[ "$DRY_RUN" == true ]]; then
        echo "  [dry-run] ln -s $skill_path $dest"
      else
        ln -s "$skill_path" "$dest"
        echo "  linked: $skill_name"
      fi
    fi
  done
done < <(resolve_targets)
