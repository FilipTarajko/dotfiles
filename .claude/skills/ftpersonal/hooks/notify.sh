#!/usr/bin/env bash
# Desktop notifications for Claude Code hooks, one per session.
#   notify.sh show <title> [critical]  show it, replacing this session's previous one
#   notify.sh close                    close this session's notification, if any
#   notify.sh focus <pane> <window>    what a click does: go to the tmux pane and the terminal window
# The hook's JSON comes on stdin (session_id). Prints nothing and always exits 0:
# a UserPromptSubmit hook's stdout would be added to the prompt, and exit 2 would block it.
# Errors go to $XDG_RUNTIME_DIR/claude-notify/errors.log (in RAM, cleared on logout).
#
# A clickable notification makes notify-send wait for the click, so it runs detached
# (setsid), and the hook returns at once. Its PID is kept in <session>.pid, to stop it
# when the notification is replaced or closed.

dir="${XDG_RUNTIME_DIR:-/tmp}/claude-notify"
log="$dir/errors.log"
self=$(readlink -f "$0")

# The terminal window this session runs in: under tmux the one of the most recently
# active client, else the one Claude runs in. Prints its X window id, or nothing.
terminal_window() {
  local pid=$PPID ids
  # Outside tmux the terminal names its window in $WINDOWID: the exact one, even where one
  # process has several windows (Konsole, xfce4-terminal), which the PID can't tell apart.
  # Under tmux it names the window the tmux server was started from, so it isn't used.
  if [ -z "$TMUX_PANE" ] && [[ $WINDOWID =~ ^[0-9]+$ ]]; then
    printf '0x%08x\n' "$WINDOWID"
    return
  fi
  if [ -n "$TMUX_PANE" ]; then
    pid=$(tmux list-clients -F '#{client_activity} #{client_pid}' | sort -rn | awk 'NR==1 {print $2}')
  fi
  if [ -n "$pid" ] && command -v wmctrl >/dev/null; then
    ids=$(wmctrl -lp)
    while [ "${pid:-1}" -gt 1 ]; do
      awk -v p="$pid" '$3 == p {print $1; f=1; exit} END {exit !f}' <<<"$ids" && return
      pid=$(ps -o ppid= -p "$pid" | tr -d ' ')
    done
  fi
}

focus() {
  local pane=$1 win=$2 client
  if [ -n "$pane" ] && tmux has-session -t "$pane" 2>/dev/null; then
    client=$(tmux list-clients -F '#{client_activity} #{client_tty}' | sort -rn | awk 'NR==1 {print $2}')
    [ -n "$client" ] && tmux switch-client -c "$client" -t "$pane"
    tmux select-window -t "$pane"
    tmux select-pane -t "$pane"
  fi
  [ -n "$win" ] || return 0
  # Qtile's focus_on_window_activation = 'smart' only marks a window on another group as
  # urgent, so under Qtile show its group first, through Qtile's own commands. One Python
  # process for all of them: each `qtile cmd-obj` takes ~300 ms to start, this ~90 ms.
  # It fails (and wmctrl is used) where Qtile isn't installed or isn't running.
  if command -v qtile >/dev/null && timeout 2 python3 - "$win" 2>/dev/null <<'EOF'
import sys
from libqtile.command.client import InteractiveCommandClient

qtile = InteractiveCommandClient()
window = qtile.window[int(sys.argv[1], 0)]
group = window.info()["group"]
screen = qtile.group[group].info()["screen"]
if screen is not None:
    qtile.to_screen(screen)  # the group is shown on a screen already: go to that screen
else:
    qtile.group[group].toscreen()  # else show the group on the current screen
window.focus()
EOF
  then
    :
  elif command -v wmctrl >/dev/null; then
    wmctrl -i -a "$win"
  fi
}

# Stops the notify-send still waiting for a click on this session's notification.
stop_waiting() {
  local pid
  pid=$(cat "$file.pid" 2>/dev/null) && [[ $pid =~ ^[0-9]+$ ]] && kill -- "-$pid" 2>/dev/null  # its process group: setsid made it the leader
  rm -f "$file.pid"
}

main() {
  if command -v jq >/dev/null; then
    session=$(jq -r '.session_id // empty')
  else
    # Without jq every session shares one file, so one session can close another's notification.
    warning="⚠ jq is not installed: notifications are shared between sessions"
  fi
  file="$dir/${session:-unknown}"

  case "$1" in
    show)
      title="$2 - $(date +%H:%M)"
      body=$(basename "$CLAUDE_PROJECT_DIR")
      [ -n "$TMUX_PANE" ] && body+=" · $(tmux display -p -t "$TMUX_PANE" '#S:#I #W')"
      [ -n "$warning" ] && body+=$'\n'"$warning"
      args=(-a 'Claude Code' -t 0 -p -A 'default=Go to session')
      [ "$3" = critical ] && args+=(-u critical)
      old=$(cat "$file" 2>/dev/null)
      [[ $old =~ ^[0-9]+$ ]] && args+=(-r "$old")
      stop_waiting
      rm -f "$file"
      win=$(terminal_window)
      # Detached: prints the id at once, then waits; the action's name comes on a click.
      setsid -f bash -c '
        file=$1 self=$2 pane=$3 win=$4; shift 4
        echo $$ > "$file.pid"
        notify-send "$@" | {
          read -r id && [[ $id =~ ^[0-9]+$ ]] && echo "$id" > "$file"
          read -r action
          rm -f "$file.pid"
          [ "$action" = default ] && "$self" focus "$pane" "$win"
        }' _ "$file" "$self" "$TMUX_PANE" "$win" "${args[@]}" "$title" "$body" \
        </dev/null >/dev/null 2>>"$log"
      # Wait (at most 1 s) for the id, so that a close that follows at once finds it.
      for _ in $(seq 20); do [ -s "$file" ] && break; sleep 0.05; done
      ;;
    close)
      stop_waiting
      id=$(cat "$file" 2>/dev/null) || return 0
      rm -f "$file"
      [[ $id =~ ^[0-9]+$ ]] && gdbus call --session --dest org.freedesktop.Notifications \
        --object-path /org/freedesktop/Notifications \
        --method org.freedesktop.Notifications.CloseNotification "$id" >/dev/null
      ;;
    focus)
      focus "$2" "$3"
      ;;
  esac
}

mkdir -p "$dir" 2>/dev/null
if [ "$1" = focus ]; then main "$@" </dev/null 2>>"$log" >/dev/null; exit 0; fi
errors=$(main "$@" 2>&1 >/dev/null)
if [ -n "$errors" ]; then
  # Keep the log small: past 64 KB, keep only its last 100 lines.
  [ "$(stat -c %s "$log" 2>/dev/null || echo 0)" -gt 65536 ] && tail -n 100 "$log" > "$log.tmp" && mv "$log.tmp" "$log"
  printf '%s %s: %s\n' "$(date '+%F %T')" "$1" "$errors" >> "$log"
fi 2>/dev/null
exit 0
