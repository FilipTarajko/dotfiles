# dotfiles

Setup based on GNU Stow, but used via install.sh script.

## Before installing/updating on other PCs

`clone` this repo inside of ~, then check for these:

- Screen layout is set per hostname in `.config/qtile/scripts/autostart.sh`: add a branch for the new PC there. Without one, the default layout is kept.
- `.config/vivaldi-stable.conf` makes Vivaldi keep its passwords in KWallet 6. If Vivaldi on that PC already uses another keyring (GNOME Keyring, KWallet 5), it may lose access to saved data: check before linking the file.
- `.Xresources` sets the cursor theme to `breeze_cursors`, which must be installed.
- Copying from tmux and Claude Code needs `xclip` (X11): Alacritty's own clipboard access for terminal programs (`osc52`) is turned off, because programs froze when pasting while both were in use. So text copied in programs on a remote machine over SSH doesn't reach the local clipboard: select it with Shift held and press Ctrl+Shift+C instead.
- If a file from this repo already exists in `~`, stow reports a conflict and links nothing. Move that file away and run `./install.sh` again.

## Installing

`cd` into the repo, check output of `./install.sh -n`, if dry run is ok, run `./install.sh`. The script:

- creates `~/.config` and `~/.claude/skills` if they're missing, so that stow links the files inside them and not the whole directories: other programs keep their own files there, which would otherwise land in this repo (for `~/.claude`: Claude Code's login and history)
- runs `stow .`
- adds `[[ -f ~/.bashrc-personal ]] && . ~/.bashrc-personal` to `~/.bashrc` if it isn't there: bash reads only `~/.bashrc` (Arco's default one had this line already)

Don't run `stow .` by hand on a new machine before `./install.sh`, for the reason above. Files stow skips (this README, `install.sh`) are listed in `.stow-local-ignore`.

## Other readmes

`.claude/skills/ftpersonal` is a Claude Code plugin with personal hooks and skills; see its README.
