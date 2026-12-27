# SPDX-License-Identifier: MIT
"""OLED pixel shift, where the port has an overlay for it.

The port's overlay (profile `pixel_shift`) switches a share of the panel's pixels
off in a fine pattern and moves it every few seconds, so a static image wears the
panel less. It reads a shell-style file, PIXELSHIFT=off|light|medium and
INTERVAL=<seconds>: the system one (`system_config`) under the user's own
(`user_config`, relative to $XDG_CONFIG_HOME), and applies changes at once.
Written here per user, no root.
"""
import os
import re
from pathlib import Path

from . import device

MODES = ("off", "light", "medium")
INTERVALS = (30, 60, 300)


def config(dev=None):
    dev = dev or device.current()
    return dev.pixel_shift if dev.has("pixel-shift") else {}


def available(dev=None):
    return bool(config(dev).get("user_config"))


def _user_path(dev=None):
    base = os.environ.get("XDG_CONFIG_HOME") or os.path.expanduser("~/.config")
    return Path(base) / config(dev)["user_config"]


def _read(path):
    try:
        text = Path(path).read_text()
    except (OSError, TypeError):
        return {}
    return dict(re.findall(r"^\s*(PIXELSHIFT|INTERVAL)=[\"']?(\w+)", text, re.M))


def settings(dev=None):
    """(mode, interval in seconds) in effect: the user's file over the system one."""
    values = _read(config(dev).get("system_config"))
    if available(dev):
        values.update(_read(_user_path(dev)))
    mode = values.get("PIXELSHIFT", "off")
    try:
        interval = int(values.get("INTERVAL", 60))
    except ValueError:
        interval = 60
    return (mode if mode in MODES else "off"), interval


def write(mode, interval, dev=None):
    if mode not in MODES or interval <= 0:
        raise ValueError((mode, interval))
    path = _user_path(dev)
    path.parent.mkdir(parents=True, exist_ok=True)
    temp = path.with_suffix(".tmp")
    temp.write_text(f"PIXELSHIFT={mode}\nINTERVAL={int(interval)}\n")
    os.replace(temp, path)
