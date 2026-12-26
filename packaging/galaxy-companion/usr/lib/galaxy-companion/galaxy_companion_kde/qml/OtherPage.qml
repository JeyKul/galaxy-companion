// SPDX-License-Identifier: MIT
import QtQuick
import QtQuick.Layouts
import QtQuick.Controls as QQC2
import org.kde.kirigami as Kirigami
import org.kde.kirigamiaddons.formcard as FormCard
import QtQuick.Dialogs

FormCard.FormCardPage {
    id: page
    title: catalogue.tr("Other")

    function tr(t) { return catalogue.tr(t) }

    FormCard.FormHeader { title: tr("Bixby button"); visible: catalogue.has("bixby-key") }
    FormCard.FormCard {
        visible: catalogue.has("bixby-key")
        FormCard.FormSectionText { text: tr("Choose what the side button below the volume keys does.") }
        Repeater {
            model: catalogue.bixbyRows
            delegate: ActionDelegate {
                required property var modelData
                key: modelData.key
                text: modelData.title
                description: modelData.subtitle
            }
        }
    }

    // The charge limit, where the device's profile confirms it works
    readonly property var charge: chargeLimit.state
    readonly property bool hasLimit: charge.available
    FormCard.FormHeader { title: tr("Battery"); visible: page.hasLimit }
    FormCard.FormCard {
        visible: page.hasLimit
        FormCard.FormSectionText {
            text: tr("Keeping the battery below a full charge makes it last longer, which helps a device that stays plugged in most of the time.")
        }
        FormCard.FormSwitchDelegate {
            text: tr("Limit charging")
            description: tr("Stop charging before the battery is full")
            checked: page.charge.enabled
            onToggled: chargeLimit.request(checked, page.charge.limit)
        }
        FormCard.FormComboBoxDelegate {
            visible: page.charge.enabled
            text: tr("Charge up to")
            description: page.charge.subtitle
            model: page.charge.levels.map(function (level) { return level + " %" })
            currentIndex: page.charge.levels.indexOf(page.charge.limit)
            onActivated: chargeLimit.request(true, page.charge.levels[currentIndex])
        }
    }

    // Samsung's stock firmware, for the files the port takes from it
    readonly property var stock: stockFirmware.state
    FormCard.FormHeader { title: tr("Stock firmware"); visible: page.stock.available }
    FormCard.FormCard {
        visible: page.stock.available
        FormCard.FormSectionText {
            text: tr("Some features of this device run Samsung's own software, taken from its stock firmware. Download it from Samsung, or pick the AP file of a firmware you downloaded yourself.")
        }
        FormCard.FormTextDelegate {
            text: tr("Stock firmware")
            description: page.stock.summary
            trailing: QQC2.ToolButton {
                visible: page.stock.stored && !page.stock.busy
                icon.name: "user-trash-symbolic"
                QQC2.ToolTip.text: tr("Remove the downloaded firmware")
                QQC2.ToolTip.visible: hovered
                onClicked: stockFirmware.remove()
            }
        }
        FormCard.AbstractFormDelegate {
            visible: page.stock.busy
            contentItem: QQC2.ProgressBar {
                from: 0; to: 1
                indeterminate: page.stock.fraction < 0
                value: Math.max(0, page.stock.fraction)
            }
        }
        FormCard.FormButtonDelegate {
            text: tr("Download from Samsung")
            enabled: !page.stock.busy
            onClicked: stockFirmware.download()
        }
        FormCard.FormButtonDelegate {
            text: tr("Use a downloaded file…")
            enabled: !page.stock.busy
            onClicked: firmwareDialog.open()
        }
        FormCard.FormButtonDelegate {
            visible: page.stock.stored
            text: tr("Refresh device files")
            description: tr("Take the device's files from the stored firmware again, e.g. after an update")
            enabled: !page.stock.busy
            onClicked: stockFirmware.refresh()
        }
    }
    // System updates through pacman (ports that ship as an Arch Linux repo)
    readonly property var pacman: pacmanUpdate.state
    FormCard.FormHeader { title: tr("System updates"); visible: page.pacman.available }
    FormCard.FormCard {
        visible: page.pacman.available
        FormCard.FormSectionText {
            text: tr("The system, the kernel and the device's packages update together through pacman.")
        }
        FormCard.FormTextDelegate { text: tr("Updates"); description: page.pacman.summary }
        FormCard.AbstractFormDelegate {
            visible: page.pacman.busy
            contentItem: QQC2.ProgressBar { indeterminate: true }
        }
        FormCard.FormButtonDelegate {
            text: tr("Check for updates")
            enabled: !page.pacman.busy
            onClicked: pacmanUpdate.check()
        }
        FormCard.FormButtonDelegate {
            text: tr("Update now")
            enabled: !page.pacman.busy && page.pacman.pending > 0
            onClicked: pacmanUpdate.install()
        }
    }
    FileDialog {
        id: firmwareDialog
        title: tr("Firmware file (AP_….tar.md5 or the firmware zip)")
        nameFilters: [tr("Samsung firmware") + " (*.tar.md5 *.tar *.zip)"]
        onAccepted: stockFirmware.useFile(selectedFile.toString())
    }
}
