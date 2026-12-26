# SPDX-License-Identifier: MIT
"""Settings that fit no other page.  The page exists only when one applies."""
from gi.repository import Adw, Gio, GLib, Gtk

from . import charge_limit
from . import pacman_update
from . import stock_firmware
from . import device
from . import page_models
from .i18n import _

def _button_row(title):
    """A row that acts as a button; ActionRow before libadwaita 1.6."""
    if hasattr(Adw, "ButtonRow"):
        return Adw.ButtonRow(title=title)
    return Adw.ActionRow(title=title, activatable=True)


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
        if stock_firmware.available():
            self.add(self._stock_group())
        if pacman_update.available():
            self.add(self._pacman_group())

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

    # -- stock firmware ---------------------------------------------------------

    def _stock_group(self):
        group = Adw.PreferencesGroup(title=_("Stock firmware"), description=_(
            "Some features of this device run Samsung's own software, taken from its stock "
            "firmware. Download it from Samsung, or pick the AP file of a firmware you "
            "downloaded yourself."))
        self.stock = stock_firmware.Flow(self._stock_changed)
        self.stock_row = Adw.ActionRow(title=_("Stock firmware"))
        self.stock_remove = Gtk.Button(icon_name="user-trash-symbolic", valign=Gtk.Align.CENTER,
                                       tooltip_text=_("Remove the downloaded firmware"))
        self.stock_remove.add_css_class("flat")
        self.stock_remove.connect("clicked", lambda *_a: self.stock.remove())
        self.stock_row.add_suffix(self.stock_remove)
        group.add(self.stock_row)
        self.stock_download = _button_row(_("Download from Samsung"))
        self.stock_download.connect("activated", lambda *_a: self.stock.download())
        group.add(self.stock_download)
        self.stock_file = _button_row(_("Use a downloaded file…"))
        self.stock_file.connect("activated", self._stock_pick)
        group.add(self.stock_file)
        self.stock_refresh = _button_row(_("Refresh device files"))
        self.stock_refresh.set_tooltip_text(_("Take the device's files from the stored firmware again, e.g. after an update"))
        self.stock_refresh.connect("activated", lambda *_a: self.stock.refresh())
        group.add(self.stock_refresh)
        self.stock_progress = Gtk.ProgressBar(show_text=True, margin_top=12, visible=False)
        group.add(self.stock_progress)
        self._stock_changed()
        return group

    def _stock_pick(self, *_args):
        dialog = Gtk.FileDialog(title=_("Firmware file (AP_….tar.md5 or the firmware zip)"))
        filters = Gio.ListStore.new(Gtk.FileFilter)
        firmware = Gtk.FileFilter(name=_("Samsung firmware"))
        for pattern in ("*.tar.md5", "*.tar", "*.zip"):
            firmware.add_pattern(pattern)
        filters.append(firmware)
        dialog.set_filters(filters)

        def chosen(source, result):
            try:
                picked = source.open_finish(result)
            except GLib.Error:
                return
            if picked and picked.get_path():
                self.stock.use_file(picked.get_path())
        dialog.open(self.window, None, chosen)

    def _stock_changed(self):
        flow = self.stock
        self.stock_row.set_subtitle(flow.error or (flow.text if flow.busy else flow.summary))
        self.stock_remove.set_visible(flow.stored and not flow.busy)
        self.stock_download.set_sensitive(not flow.busy)
        self.stock_file.set_sensitive(not flow.busy)
        self.stock_refresh.set_visible(flow.stored)
        self.stock_refresh.set_sensitive(not flow.busy)
        self.stock_progress.set_visible(flow.busy)
        if flow.fraction is None:
            self.stock_progress.pulse()
            self.stock_progress.set_text(flow.text)
        else:
            self.stock_progress.set_fraction(flow.fraction)
            self.stock_progress.set_text(flow.text)

    # -- system updates through pacman --------------------------------------------

    def _pacman_group(self):
        group = Adw.PreferencesGroup(title=_("System updates"), description=_(
            "The system, the kernel and the device's packages update together through pacman."))
        self.pacman = pacman_update.Flow(self._pacman_changed)
        self.pacman_row = Adw.ActionRow(title=_("Updates"))
        group.add(self.pacman_row)
        self.pacman_check = _button_row(_("Check for updates"))
        self.pacman_check.connect("activated", lambda *_a: self.pacman.check())
        group.add(self.pacman_check)
        self.pacman_install = _button_row(_("Update now"))
        self.pacman_install.connect("activated", lambda *_a: self.pacman.install())
        group.add(self.pacman_install)
        self._pacman_changed()
        self.pacman.check()
        return group

    def _pacman_changed(self):
        flow = self.pacman
        self.pacman_row.set_subtitle(flow.summary)
        self.pacman_check.set_sensitive(not flow.busy)
        self.pacman_install.set_sensitive(not flow.busy and bool(flow.updates))
