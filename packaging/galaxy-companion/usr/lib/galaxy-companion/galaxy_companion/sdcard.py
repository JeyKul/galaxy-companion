# SPDX-License-Identifier: MIT
"""Mount the memory card at login, where the device has a card slot.

The profile names the slot by its /dev/disk/by-path name (`sdcard.by_path`). The
switch adds or removes an XDG autostart entry in the user's own config that runs
galaxy-companion-mount-sdcard, which mounts the card through udisks like a file
manager would: per user, no root, works on any desktop.
"""
import os
import subprocess
from pathlib import Path

from . import device

HELPER = "/usr/libexec/galaxy-companion-mount-sdcard"
ENTRY = "galaxy-companion-sdcard.desktop"


def config(dev=None):
    dev = dev or device.current()
    return dev.sdcard if dev.has("sdcard") else {}


def available(dev=None):
    return bool(config(dev).get("by_path"))


def _entry():
    base = os.environ.get("XDG_CONFIG_HOME") or os.path.expanduser("~/.config")
    return Path(base) / "autostart" / ENTRY


def mount_at_login():
    return _entry().is_file()


def set_mount_at_login(on, dev=None):
    path = _entry()
    if not on:
        path.unlink(missing_ok=True)
        return
    slot = config(dev)["by_path"]
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("[Desktop Entry]\nType=Application\nName=Mount the memory card\n"
                    f"Exec={HELPER} {slot}\nNoDisplay=true\nX-GNOME-Autostart-Phase=Applications\n")
    # and now, not only from the next login
    try:
        subprocess.Popen([HELPER, slot], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    except OSError:
        pass
