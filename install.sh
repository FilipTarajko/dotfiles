#!/usr/bin/env bash
# Links these dotfiles into ~ with GNU Stow. Safe to run again.
#   ./install.sh       link them
#   ./install.sh -n    only show what it would do
set -euo pipefail

# As root, this would link into root's home, or leave files owned by root in yours.
if [ "$EUID" -eq 0 ]; then
  echo "error: run this as your user, not as root. Nothing was changed." >&2
  exit 1
fi

# Only -n is accepted: the steps before stow always set up $HOME for linking, so stow's other
# options (-D to unlink, -t for another directory) would still change $HOME, or the wrong one.
dry_run=false
stow_options=(-v -t "$HOME")
for a in "$@"; do
  if [ "$a" != -n ]; then
    cat >&2 <<EOF
error: unsupported argument: $a
Only -n (show what would be done) is accepted. This script also creates directories in ~
and edits ~/.bashrc, which would be wrong with other stow options, like -D or -t.
To use those, run stow itself. Nothing was changed.
EOF
    exit 2
  fi
  dry_run=true
  stow_options+=(-n)
done

cd "$(dirname "$(readlink -f "$0")")"
command -v stow >/dev/null || { echo "stow is not installed (pacman -S stow)" >&2; exit 1; }

# Stow links a whole directory when it doesn't exist in ~ yet. These must stay real
# directories: other programs keep their own files in them, which would land in this repo
# (for ~/.claude: Claude Code's login, history and settings).
for d in .config .claude .claude/skills; do
  if [ -L "$HOME/$d" ]; then
    # -m: also works when the target is gone (-f could fail then, stopping the script here).
    target=$(readlink -m "$HOME/$d")
    if [ "$target" != "$PWD/$d" ]; then
      cat >&2 <<EOF
~/$d is a link to $target, which isn't this repo's $d.
It must be a real directory. Either:
  - you linked it there yourself: replace the link with a real directory that has
    the files from $target
  - or stow linked it, and this repo was moved since: then what programs saved in
    ~/$d moved with the repo. Replace the link with a real directory, and
    move back to it the files that
      git -C $PWD status --short --ignored --untracked-files=all -- $d
    lists (marked ?? and !!)
Then run this again. Nothing in ~/$d was changed.
EOF
      exit 1
    fi
    # Most likely from `stow .` run without this script: then what programs saved in ~/$d
    # is in the link's target, and moving the link away would leave them without it.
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

# Before the ~/.bashrc edit: on a conflict stow links nothing and the script stops here.
stow "${stow_options[@]}" .

# bash reads only ~/.bashrc; it must load .bashrc-personal (Arco's default .bashrc does).
line='[[ -f ~/.bashrc-personal ]] && . ~/.bashrc-personal'
if ! grep -qxF "$line" "$HOME/.bashrc" 2>/dev/null; then
  if $dry_run; then
    echo "would add to ~/.bashrc: $line"
  else
    printf '\n%s\n' "$line" >> "$HOME/.bashrc"
    echo "added to ~/.bashrc: $line"
  fi
fi
