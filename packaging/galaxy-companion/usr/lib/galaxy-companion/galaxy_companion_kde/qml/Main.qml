// SPDX-License-Identifier: MIT
import QtQuick
import QtQuick.Controls as QQC2
import org.kde.kirigami as Kirigami

Kirigami.ApplicationWindow {
    id: root
    title: "Galaxy Companion"
    width: Kirigami.Units.gridUnit * 36
    height: Kirigami.Units.gridUnit * 42
    minimumWidth: Kirigami.Units.gridUnit * 20

    readonly property bool hasPen: catalogue.has("spen") && (catalogue.has("spen-dock") || catalogue.has("spen-remote"))

    globalDrawer: Kirigami.GlobalDrawer {
        modal: !root.wideScreen
        collapsible: true
        collapsed: !root.wideScreen
        actions: [
            Kirigami.Action {
                text: catalogue.tr("Home")
                icon.name: "go-home"
                onTriggered: root.show(homePage)
            },
            Kirigami.Action {
                text: "S Pen"
                icon.name: "input-tablet"
                visible: root.hasPen
                onTriggered: root.show(penPage)
            },
            Kirigami.Action {
                text: catalogue.tr("Haptics")
                icon.name: "preferences-desktop-notification-bell"
                visible: catalogue.has("haptics")
                onTriggered: root.show(hapticsPage)
            }
        ]
    }

    function show(component) {
        pageStack.clear()
        pageStack.push(component)
    }

    Component { id: homePage; HomePage {} }
    Component { id: penPage; PenPage {} }
    Component { id: hapticsPage; HapticsPage {} }

    Component.onCompleted: {
        var pages = { "home": homePage, "pen": penPage, "haptics": hapticsPage }
        root.show(pages[startPage] || homePage)
    }
}
