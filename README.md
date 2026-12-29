# dotfiles

For use with GNU Stow.

To set this up: `clone` this inside of ~, then `cd` into it and run `./install.sh`
(`./install.sh -n` first shows what it would do). It:

- creates `~/.config` and `~/.claude/skills` if they're missing, so that stow links the files
  inside them and not the whole directories: other programs keep their own files there, which
  would otherwise land in this repo (for `~/.claude`: Claude Code's login and history)
- adds `[[ -f ~/.bashrc-personal ]] && . ~/.bashrc-personal` to `~/.bashrc` if it isn't there:
  bash reads only `~/.bashrc` (Arco's default one had this line already)
- runs `stow .`

Don't run `stow .` by hand on a new machine before `./install.sh`, for the reason above.
Files stow skips (this README, `install.sh`) are listed in `.stow-local-ignore`.

`.claude/skills/ftpersonal` is a Claude Code plugin with personal hooks and skills; see its README.
