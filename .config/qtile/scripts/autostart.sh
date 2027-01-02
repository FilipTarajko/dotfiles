#!/bin/bash 

# Kill if already running
killall -9 picom xfce4-power-manager ksuperkey dunst sxhkd eww

# setup screen layout
if [ "$HOSTNAME" = cachy ]; then
  xrandr --output DisplayPort-0 --set TearFree on
  xrandr --output HDMI-A-1 --mode 2560x1440 --rate 74.92 --set TearFree on
elif [ "$HOSTNAME" = oldPcHostname ]; then # TODO
  xrandr --output DP-0 --off --output DP-1 --off --output HDMI-0 --mode 2560x1440 --pos 0x460 --rotate normal --output DP-2 --off --output DP-3 --off --output DP-4 --mode 2560x1440 --pos 2560x0 --rotate left --output DP-5 --off --output None-1-1 --off
fi


# Set background scaled
# feh --no-fehbg --bg-scale "$HOME/.config/qtile/icons/wallpaper.jpg"

# Set background filling each screen
feh --no-fehbg --bg-fill "$HOME/.config/qtile/icons/wallpaper.jpg"

# Set background filling each screen, with different screens centered on different parts of the image
# feh --no-fehbg --bg-fill \
#     --geometry +0+0 \
#     "$HOME/.config/qtile/icons/wallpaper.jpg" \
#     --geometry +1920+0 \
#     "$HOME/.config/qtile/icons/wallpaper.jpg"

#lxsession &

# unlock KWallet with the login password (Plasma does this itself)
[ -x /usr/lib/pam_kwallet_init ] && /usr/lib/pam_kwallet_init &

# start notification daemon
/usr/lib/xfce4/notifyd/xfce4-notifyd &

# start hotkey daemon
sxhkd &

# start picom
picom &

# start volumeicon
# volumeicon &

# start nm-applet
nm-applet &

# start flameshot
flameshot &

# forward headphone media buttons to the most recently active player
# (must start before any media player)
playerctld daemon

# start bluetooth
bluetooth &

# wal -R &
# nitrogen --restore &
#discord &
#caprine &
#firefox &
#discord &

# start redshift
redshift-gtk &

# start programs specific to this PC (not in this repo)
[ -x "$HOME/.config/qtile-autostart.local.sh" ] && "$HOME/.config/qtile-autostart.local.sh" &

setxkbmap -option caps:escape
