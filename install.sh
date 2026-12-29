#!/usr/bin/env bash
# Links these dotfiles into ~ with GNU Stow. Safe to run again.
#   ./install.sh       link them
#   ./install.sh -n    only show what it would do (any other stow options work too)
set -euo pipefail

cd "$(dirname "$(readlink -f "$0")")"
command -v stow >/dev/null || { echo "stow is not installed (pacman -S stow)" >&2; exit 1; }

# Whether stow is told to only simulate: -n, --no, --simulate, or -n among short options
# (-vn). A short option with its value attached (-t~/x) that holds an n counts too: wrongly
# taking a run for a dry one is the safe side.
dry_run=false
for a in "$@"; do
  case "$a" in
    -n | --no | --simulate) dry_run=true ;;
    --*) ;;
    -*n*) dry_run=true ;;
  esac
done

# Stow links a whole directory when it doesn't exist in ~ yet. These must stay real
# directories: other programs keep their own files in them, which would land in this repo
# (for ~/.claude: Claude Code's login, history and settings).
for d in .config .claude .claude/skills; do
  if [ -L "$HOME/$d" ]; then
    # Most likely from `stow .` run without this script: then what programs saved in ~/$d
    # is in the link's target, and moving the link away would leave them without it.
    target=$(readlink -f "$HOME/$d")
    cat >&2 <<EOF
~/$d is a link to $target, not a directory: most likely stow linked it
before this script was used. What programs saved in ~/$d is in $target now.
To fix it:
  1. rm ~/$d              (removes only the link)
  2. mkdir ~/$d
  3. move back to ~/$d what isn't part of this repo: the files that
     git -C $PWD status --short --ignored --untracked-files=all -- $d
     lists (marked ?? and !!)
  4. run this again
EOF
    exit 1
  fi
  # Made with -n too: empty directories change nothing, and without them stow's dry run
  # would show the whole-directory links that the real run won't make.
  mkdir -p "$HOME/$d"
done

# bash reads only ~/.bashrc; it must load .bashrc-personal (Arco's default .bashrc does).
line='[[ -f ~/.bashrc-personal ]] && . ~/.bashrc-personal'
if ! grep -qF "$line" "$HOME/.bashrc" 2>/dev/null; then
  if $dry_run; then
    echo "would add to ~/.bashrc: $line"
  else
    printf '\n%s\n' "$line" >> "$HOME/.bashrc"
    echo "added to ~/.bashrc: $line"
  fi
fi

stow -v -t "$HOME" "$@" .
