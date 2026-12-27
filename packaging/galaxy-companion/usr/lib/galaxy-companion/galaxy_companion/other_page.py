# SPDX-License-Identifier: MIT
"""Settings that fit no other page.  The page exists only when one applies."""
from gi.repository import Adw, Gtk

from . import charge_limit
from . import device
from . import page_models
from . import pixel_shift
from . import sdcard
from . import sleep_options
from .i18n import _


def has_options():
    return page_models.has_other_options(device.current())


class OtherPage(Adw.PreferencesPage):
    def __init__(self, window):
        super().__init__()
        self.window = window
        self.set_margin_top(18)
        self.set_margin_bottom(18)
        if device.current().has("bixby-key"):
            self.add(self._bixby_group())
        if charge_limit.available():
            self.add(self._battery_group())
        if sleep_options.available():
            self.add(self._sleep_group())
        if pixel_shift.available():
            self.add(self._display_group())
        if sdcard.available():
            self.add(self._storage_group())

    # -- Bixby button ---------------------------------------------------------

    def _bixby_group(self):
        """The same actions and chooser as the S Pen button."""
        group = Adw.PreferencesGroup(title=_("Bixby button"), description=_(
            "Choose what the side button below the volume keys does."))
        for setting, title, subtitle in page_models.action_rows("bixby-", page_models.BIXBY_GESTURES):
            group.add(self.window._action_row(setting, title, subtitle))
        return group

    # -- battery charge limit --------------------------------------------------

    def _battery_group(self):
        group = Adw.PreferencesGroup(title=_("Battery"), description=_(
            "Keeping the battery below a full charge makes it last longer, which helps "
            "a device that stays plugged in most of the time."))
        state = charge_limit.load()
        self.levels = charge_limit.levels()
        self._applying = False
        self.limit_switch = Adw.SwitchRow(title=_("Limit charging"), active=state["enabled"],
                                          subtitle=_("Stop charging before the battery is full"))
        self.limit_level = Adw.ComboRow(title=_("Charge up to"), model=Gtk.StringList.new(
            [f"{level} %" for level in self.levels]), visible=state["enabled"])
        self.limit_level.set_selected(self.levels.index(state["limit"]))
        level = charge_limit.battery_level()
        if level is not None:
            self.limit_level.set_subtitle(_("The battery is at {percent} %").format(percent=level))
        self.limit_switch.connect("notify::active", self._limit_changed)
        self.limit_level.connect("notify::selected", self._limit_changed)
        group.add(self.limit_switch)
        group.add(self.limit_level)
        return group

    def _limit_changed(self, *_args):
        if self._applying:
            return
        enabled = self.limit_switch.get_active()
        # The level only matters while limiting is on.
        self.limit_level.set_visible(enabled)
        charge_limit.request(enabled, self.levels[self.limit_level.get_selected()],
                             lambda ok: None if ok else self._restore())

    def _restore(self):
        """Show what is really in effect after a refused or failed change."""
        state = charge_limit.load()
        self._applying = True
        self.limit_switch.set_active(state["enabled"])
        self.limit_level.set_selected(self.levels.index(state["limit"]))
        self.limit_level.set_visible(state["enabled"])
        self.limit_level.set_subtitle(_("Couldn't change the charge limit"))
        self._applying = False

    # -- sleep -------------------------------------------------------------------

    def _sleep_group(self):
        group = Adw.PreferencesGroup(title=_("Sleep"))
        lock = Adw.SwitchRow(title=_("Lock the screen when sleeping"), active=sleep_options.lock_on_sleep(),
                             subtitle=_("Off, the device goes to sleep a few seconds sooner"))
        lock.connect("notify::active", lambda row, _p: sleep_options.set_lock_on_sleep(row.get_active()))
        group.add(lock)
        if sleep_options.has_wifi():
            self.wifi_sleep = Adw.SwitchRow(title=_("Stay connected to Wi-Fi while sleeping"),
                                            active=sleep_options.wifi_mode() == "wow",
                                            subtitle=_("Messages arrive while the screen is off, but the battery lasts "
                                                       "about a third as long"))
            self._wifi_applying = False
            self.wifi_sleep.connect("notify::active", self._wifi_changed)
            group.add(self.wifi_sleep)
        return group

    def _wifi_changed(self, row, _pspec):
        if self._wifi_applying:
            return

        def done(ok):
            if not ok:
                self._wifi_applying = True
                row.set_active(sleep_options.wifi_mode() == "wow")
                row.set_subtitle(_("Couldn't change the Wi-Fi setting"))
                self._wifi_applying = False
        sleep_options.request_wifi("wow" if row.get_active() else "off", done)

    # -- display -----------------------------------------------------------------

    def _display_group(self):
        group = Adw.PreferencesGroup(title=_("Display"))
        mode, interval = pixel_shift.settings()
        modes = [_("Off"), _("Light, 1 pixel in 4 off"), _("Medium, 1 pixel in 2 off")]
        self.shift_mode = Adw.ComboRow(title=_("Pixel shift"), model=Gtk.StringList.new(modes),
                                       subtitle=_("Rests the screen's pixels in turn, against burn-in. "
                                                  "Makes the screen a little darker"))
        self.shift_mode.set_selected(pixel_shift.MODES.index(mode))
        intervals = [_("Every 30 seconds"), _("Every minute"), _("Every 5 minutes")]
        self.shift_interval = Adw.ComboRow(title=_("Move the pattern"), model=Gtk.StringList.new(intervals))
        self.shift_interval.set_selected(pixel_shift.INTERVALS.index(interval)
                                         if interval in pixel_shift.INTERVALS else 1)
        self.shift_interval.set_sensitive(mode != "off")
        self.shift_mode.connect("notify::selected", self._shift_changed)
        self.shift_interval.connect("notify::selected", self._shift_changed)
        group.add(self.shift_mode)
        group.add(self.shift_interval)
        return group

    def _shift_changed(self, _row, _pspec):
        mode = pixel_shift.MODES[self.shift_mode.get_selected()]
        self.shift_interval.set_sensitive(mode != "off")
        try:
            pixel_shift.write(mode, pixel_shift.INTERVALS[self.shift_interval.get_selected()])
        except (OSError, IndexError, ValueError):
            self.shift_mode.set_subtitle(_("Couldn't change the pixel shift"))

    # -- storage -----------------------------------------------------------------

    def _storage_group(self):
        group = Adw.PreferencesGroup(title=_("Storage"))
        row = Adw.SwitchRow(title=_("Mount the memory card at login"), active=sdcard.mount_at_login(),
                            subtitle=_("Its files are in the file manager right away, without opening it first"))

        def changed(row, _pspec):
            try:
                sdcard.set_mount_at_login(row.get_active())
            except OSError:
                row.set_subtitle(_("Couldn't change the setting"))
        row.connect("notify::active", changed)
        group.add(row)
        return group

