# SPDX-License-Identifier: MIT
"""USB Gadgets: what the device is to a computer over USB.

A front end for a port's USB gadget daemon on the system bus (the Tab S7+:
gts7xl-gadgetd, org.gts7xl.Gadget): serial console, network, a shared disk
image or ISO, the S Pen and cover keyboard as input devices, a sound card, a
second display.  The daemon owns the gadget and asks polkit; this module only
reads its state and calls it.  A device profile opts in with the "usb-gadget"
feature; the page exists while the daemon is on the bus.
"""
import json
import os

from gi.repository import Gio, GLib

from . import device
from .i18n import _, N_

NAME, PATH, IFACE = "org.gts7xl.Gadget", "/org/gts7xl/Gadget", "org.gts7xl.Gadget"

SUBTITLES = {
    "serial": N_("A console for the computer (ttyACM)"),
    "network": N_("Network link, tablet at 172.16.42.1"),
    "storage": N_("Share a disk image or ISO; the computer can boot from it"),
    "pen": N_("The S Pen draws on the computer (pressure, tilt). Leave: pen in the top-right corner, or four fingers"),
    "keyboard": N_("The cover keyboard types on the computer"),
    "touchpad": N_("The cover touchpad moves the computer's pointer"),
    "audio": N_("The device's speakers and microphones as a USB sound card"),
    "midi": N_("A MIDI port for music software"),
    "display": N_("An extra monitor for a Linux computer (GUD, not for video)"),
}
ICONS = {
    "serial": "utilities-terminal-symbolic", "network": "network-wired-symbolic",
    "storage": "drive-removable-media-symbolic", "pen": "input-tablet-symbolic",
    "keyboard": "input-keyboard-symbolic", "touchpad": "input-touchpad-symbolic",
    "audio": "audio-speakers-symbolic", "midi": "audio-x-generic-symbolic",
    "display": "video-display-symbolic",
}
PROFILES = [
    (N_("Second display"), ["display", "pen", "keyboard", "touchpad", "network"]),
    (N_("Drawing tablet"), ["pen", "keyboard", "touchpad", "network"]),
    (N_("Keyboard and touchpad"), ["keyboard", "touchpad", "network"]),
    (N_("Development"), ["serial", "network"]),
    (N_("Sound card"), ["audio", "network"]),
    (N_("Charge only"), []),
]
SPEEDS = {"super-speed-plus": "10 Gbit/s", "super-speed": "5 Gbit/s", "high-speed": "480 Mbit/s",
          "full-speed": "12 Mbit/s"}


def _bus():
    try:
        return Gio.bus_get_sync(Gio.BusType.SYSTEM)
    except GLib.Error:
        return None


def available(dev=None):
    """The profile has the feature and the daemon is on the bus."""
    if not (dev or device.current()).has("usb-gadget"):
        return False
    bus = _bus()
    if not bus:
        return False
    try:
        owner = bus.call_sync("org.freedesktop.DBus", "/org/freedesktop/DBus", "org.freedesktop.DBus",
                              "NameHasOwner", GLib.Variant("(s)", (NAME,)), GLib.VariantType("(b)"),
                              Gio.DBusCallFlags.NONE, 2000, None)
        return owner.unpack()[0]
    except GLib.Error:
        return False


def link_text(state):
    if not state:
        return _("The USB gadget service is not running")
    if state.get("data_role") == "host":
        return _("A device is plugged into this one (USB host)")
    if state.get("udc_state") == "configured":
        speed = SPEEDS.get(state.get("speed"), "")
        return _("Connected to a computer") + (f", {speed}" if speed else "")
    if state.get("udc_state") in ("not attached", "", None):
        return _("Not connected to a computer")
    return state.get("udc_state", "")


def storage_text(state):
    s = (state or {}).get("storage")
    if not s:
        return _("No image"), _("Pick a disk image or ISO to share")
    return s["name"], _("Shared as CD-ROM") if s["cdrom"] else _("Shared as disk")


class Client:
    """The daemon's state and its methods, for both front ends.  Callbacks
    run on GLib's main loop: changed() after every state update, error(text)
    when a call failed (polkit refused, the image could not be shared...)."""

    def __init__(self, changed, error):
        self.changed, self.error = changed, error
        self.state = None
        self.bus = _bus()
        if self.bus:
            self.bus.signal_subscribe(NAME, IFACE, "Changed", PATH, None, Gio.DBusSignalFlags.NONE,
                                      self._on_signal)
        self.refresh()

    def _on_signal(self, *args):
        try:
            self.state = json.loads(args[5].unpack()[0])
        except (ValueError, IndexError, TypeError):
            return
        self.changed()

    def refresh(self):
        if not self.bus:
            return
        try:
            r = self.bus.call_sync(NAME, PATH, IFACE, "GetState", None, GLib.VariantType("(s)"),
                                   Gio.DBusCallFlags.NONE, 5000, None)
            self.state = json.loads(r.unpack()[0])
        except (GLib.Error, ValueError):
            self.state = None
        self.changed()

    def functions(self):
        """[(name, label, subtitle, icon, enabled)] without storage (it has its own section)."""
        if not self.state:
            return []
        return [(n, f["label"], _(SUBTITLES.get(n, "")), ICONS.get(n, "application-x-executable-symbolic"),
                 bool(f["enabled"])) for n, f in self.state["functions"].items() if n != "storage"]

    def enabled(self):
        return [n for n, f in (self.state or {}).get("functions", {}).items() if f["enabled"]]

    def set_functions(self, names):
        keep = ["storage"] if self.state and self.state.get("storage") else []
        self._call("SetFunctions", GLib.Variant("(as)", (list(names) + keep,)))

    def toggle(self, name, on):
        names = [n for n in self.enabled() if n not in (name, "storage")]
        if on:
            names.append(name)
        self.set_functions(names)

    def use_profile(self, index):
        self.set_functions(PROFILES[index][1])

    def share(self, path, cdrom):
        try:
            fd = os.open(path, os.O_RDONLY if cdrom else os.O_RDWR)
        except OSError as e:
            self.error(str(e))
            return
        self._call("SetStorage", GLib.Variant("(hsb)", (0, path, cdrom)), Gio.UnixFDList.new_from_array([fd]))

    def eject(self):
        self._call("EjectStorage", None)

    def _call(self, method, params, fds=None):
        if not self.bus:
            self.error(_("The USB gadget service is not running"))
            return

        def done(bus, res):
            try:
                bus.call_with_unix_fd_list_finish(res) if fds else bus.call_finish(res)
            except GLib.Error as e:
                msg = e.message
                if msg.startswith("GDBus.Error:") and ": " in msg:
                    msg = msg.split(": ", 1)[1]
                self.error(msg)
            self.refresh()
        flags = Gio.DBusCallFlags.ALLOW_INTERACTIVE_AUTHORIZATION
        if fds:
            self.bus.call_with_unix_fd_list(NAME, PATH, IFACE, method, params, None, flags, 30000, fds, None, done)
        else:
            self.bus.call(NAME, PATH, IFACE, method, params, None, flags, 30000, None, done)
