# Content of this file is adapted from
# https://github.com/BenGH28/qtile-spotify-widget

# The MIT License (MIT)

# Copyright(c) 2022 Ben Hunt

# Permission is hereby granted, free of charge, to any person obtaining a copy
# of this software and associated documentation files(the "Software"), to deal
# in the Software without restriction, including without limitation the rights
# to use, copy, modify, merge, publish, distribute, sublicense, and / or sell
# copies of the Software, and to permit persons to whom the Software is
# furnished to do so, subject to the following conditions:

# The above copyright notice and this permission notice shall be included in all
# copies or substantial portions of the Software.

# THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND, EXPRESS OR
# IMPLIED, INCLUDING BUT NOT LIMITED TO THE WARRANTIES OF MERCHANTABILITY,
# FITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT. IN NO EVENT SHALL THE
# AUTHORS OR COPYRIGHT HOLDERS BE LIABLE FOR ANY CLAIM, DAMAGES OR OTHER
# LIABILITY, WHETHER IN AN ACTION OF CONTRACT, TORT OR OTHERWISE, ARISING FROM,
# OUT OF OR IN CONNECTION WITH THE SOFTWARE OR THE USE OR OTHER DEALINGS IN THE
# SOFTWARE.

from os import path
import asyncio
from subprocess import DEVNULL, PIPE, run
from libqtile.utils import create_task
from typing import List

from libqtile.group import _Group
from libqtile.config import Screen

from libqtile.widget import base
from libqtile.log_utils import logger

SPOTIFY = "Spotify"

from .path import qtile_path
from .theme import colors

MUSIC_PLAYER = path.join(qtile_path, "scripts", "music-player")

# D-Bus signals sent when a player changes track/status, or opens/closes
PLAYER_SIGNALS = [
    "type='signal',member='PropertiesChanged',path='/org/mpris/MediaPlayer2'",
    "type='signal',member='NameOwnerChanged',arg0namespace='org.mpris.MediaPlayer2'",
]

class Spotify(base.BackgroundPoll):
    """
    A widget to interact with spotify via dbus.
    """
    defaults = [
        ("play_icon", "󰐊", "icon to display when playing music"),
        ("pause_icon", "󰏤", "icon to display when music paused"),
        ("update_interval", None, "only update when a player changes"),
        # ("format", "{icon} {artist}: {album} - {track}", "Spotify display format"),
        ("format", " {icon}  {artist}: {track}", "Spotify display format"),
    ]

    def __init__(self, **config) -> None:
        # init base class
        super().__init__(text="",background=colors[1],foreground=colors[2],fontsize=14, **config)
        self.add_defaults(Spotify.defaults)
        self.add_callbacks(
            {
                "Button1": self.toggle_music,
                # Previous track on middle click or scroll up
                "Button2": self.previous_track,
                "Button4": self.previous_track,
                # Next track on right click or scroll down
                "Button3": self.next_track,
                "Button5": self.next_track,
            }
        )

    def _is_proc_running(self, proc_name: str) -> bool:
        # create regex pattern to search for to avoid similar named processes
        pattern = f"{proc_name}$"
        # pgrep will return a string of pids for matching processes
        cmd = ["pgrep", "-fli", pattern]
        proc_out = run(cmd, capture_output=True).stdout.decode(
            "utf-8"
        )

        return proc_out != ""

    def toggle_between_groups(self) -> None:
        """
        remember which group you were on before you switched to spotify
        so you can toggle between the 2 groups
        """
        current_screen: Screen = self.qtile.current_screen
        current_group_info = self.qtile.current_group.info()
        logger.warning(f"current group info: {current_group_info}")
        windows = current_group_info["windows"]
        if SPOTIFY in windows:
            # go to previous group
            logger.warning("going to previous group")
            current_screen.group.get_previous_group().toscreen()
            logger.warning("went to previous group")
        else:
            self.go_to_spotify()

    def go_to_spotify(self) -> None:
        """
        Switch to whichever group has the current spotify instance
        if none exists then we will spawn an instance on the current group
        """
        # spawn spotify if not already running
        if not self._is_proc_running("spotify"):
            self.qtile.spawn("spotify", shell=True)
            return

        all_groups: List[_Group] = self.qtile.groups
        # we need to find the group that has spotify in it
        for group in all_groups:
            info = group.info()
            # get a list of windows for the group.  We look for 'Spotify here'
            windows = info["windows"]
            if SPOTIFY in windows:
                name = group.name
                # switch to 'name' group
                spotify_group = self.qtile.groups_map[name]
                spotify_group.toscreen()
                break

    def timer_setup(self) -> None:
        self._task = create_task(self._refresh_on_change())

    async def _refresh_on_change(self) -> None:
        """Sleep until a player changes, then update the widget"""
        while True:
            monitor = await asyncio.create_subprocess_exec(
                "dbus-monitor", "--session", "--profile", *PLAYER_SIGNALS, stdout=PIPE, stderr=DEVNULL
            )
            try:
                await self.do_tick(requeue=False)
                # wait for each update, so an older one can't overwrite a newer one
                while await monitor.stdout.readline():
                    await self.do_tick(requeue=False)
            finally:
                if monitor.returncode is None:
                    monitor.terminate()
            logger.warning("dbus-monitor exited, restarting it")
            await asyncio.sleep(5)

    def poll(self) -> str: # type: ignore
        """Poll content for the text box"""
        fields = ["status", "markup_escape(artist)", "markup_escape(title)", "markup_escape(album)"]
        output = self._player("metadata", "--format", "\t".join("{{" + f + "}}" for f in fields))
        if not output:
            return ""  # no music player is open

        status, artist, track, album = output.split("\t", 3)
        icon = self.pause_icon if status == "Playing" else self.play_icon
        return self.format.format(icon=icon, artist=artist, track=track, album=album) # type: ignore

    def _player(self, *args: str) -> str:
        """Run a playerctl command on Spotify or Feishin, whichever was active last"""
        return run([MUSIC_PLAYER, *args], capture_output=True, text=True).stdout.rstrip("\n")

    def toggle_music(self) -> None:
        self._player("play-pause")

    def previous_track(self) -> None:
        self._player("previous")

    def next_track(self) -> None:
        self._player("next")
