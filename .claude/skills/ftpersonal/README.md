# ftpersonal

Filip's personal Claude Code plugin. Loads automatically as `ftpersonal@skills-dir`.

- `hooks/hooks.json` – hook definitions (use `${CLAUDE_PLUGIN_ROOT}` for paths)
- `hooks/notify.sh` – desktop notifications (done / needs attention), closed on next input;
  its "Go to session" button (or a click, where the daemon supports it; xfce4-notifyd
  only closes it) goes to the session's tmux pane and terminal window
- `hooks/ask-packages.py` – asks before Claude runs a command that may download packages or run
  downloaded ones (npm, npx, cargo, pip, pacman…), in auto mode too; see below
- `hooks/test-ask-packages.py` – checks it on example commands, without running them
- `skills/<name>/SKILL.md` – add skills here (frontmatter: `name`, `description`)

After changing `hooks.json` or adding a skill: `/reload-plugins` in each running session.
Changes to `notify.sh` and `ask-packages.py` apply at once. Check with `claude plugin validate .`.

## Asking about packages (ask-packages.py)

Against supply chain attacks. What uses only packages already on the disk goes through without
a question: `cargo build --offline` (or `--frozen`), `npx --no-install`, `npm run`.

It reads only the command's text, so it doesn't see what a script or `npm run` does inside, and
building offline still runs the build scripts of the packages already downloaded. It covers what
Claude runs, not what you type in a terminal. Needs `python3`: without it every command asks.

## Requirements (notify.sh)

- `libnotify` (`notify-send`) and a running notification daemon. Desktops like Plasma have one;
  Qtile doesn't, so this repo's Qtile `autostart.sh` starts `xfce4-notifyd` (install it)
- `glib2` (`gdbus`), to close notifications
- `jq`, to tell sessions apart; without it notifications still work and say so in their text
- `tmux` (optional), to show the session and window in the notification, and to switch to it on click
- `wmctrl` (optional), to find and raise the terminal window on click
- Under Qtile, its Python client (`libqtile`, comes with Qtile) switches to the window's group
  instead, since `focus_on_window_activation = 'smart'` would only mark the window urgent

If notifications don't appear, check `$XDG_RUNTIME_DIR/claude-notify/errors.log`.

If a hook "timed out after 5s", probably no notification daemon is running. Where Plasma is
installed but not running, its D-Bus entry can make requests hang instead of failing at once.
To check, run `notify-send test`.

## Going to the session

- Under tmux: switches the most recently active tmux client to the session's pane, then raises
  the terminal window that client runs in (found by PID).
- Outside tmux: raises the window in `$WINDOWID`, which the terminal sets to the exact window;
  without it, the window is found by Claude's PID.
- X11 only: on Wayland the tmux part still works, but the terminal window isn't raised.
- A terminal's tabs aren't switched. Where one process has several windows (Konsole,
  xfce4-terminal) and tmux is used, the first of them may be raised instead of the right one.
- Each hook has a 5 s timeout, so a hung notification daemon can't hold Claude up.
