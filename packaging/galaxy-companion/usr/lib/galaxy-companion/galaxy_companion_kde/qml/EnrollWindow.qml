// SPDX-License-Identifier: MIT
import QtQuick
import QtQuick.Window
import QtQuick.Layouts
import QtQuick.Controls as QQC2
import org.kde.kirigami as Kirigami

// Full-screen enrollment for an under-display reader, after the stock one: black,
// the progress around the sensor, one clear instruction at a time. Shown while an
// enroll runs on a device whose profile knows where the sensor is.
Window {
    id: win
    property var op: ({})
    property var sensor: ({})
    property real fraction: 0
    signal cancelRequested()
    signal closeRequested()

    function tr(t) { return catalogue.tr(t) }

    color: "black"
    flags: Qt.Window | Qt.FramelessWindowHint
    visibility: Window.FullScreen
    title: tr("Add fingerprint")

    readonly property real cx: (sensor.x || 0.5) * width
    readonly property real cy: (sensor.y || 0.5) * height
    readonly property real d: (sensor.diameter || 0.035) * Math.max(width, height)
    readonly property bool running: op.status === "running" || op.status === "starting"
    readonly property bool done: op.status === "completed"
    readonly property bool failed: !running && !done && op.status !== undefined
    readonly property bool late: fraction >= 0.6
    // What to tell the user now
    readonly property string phase: done ? "done"
        : failed ? "failed"
        : op.status === "starting" ? "starting"
        : op.finger_down ? (op.feedback === "accepted" ? "lift" : "hold")
        : op.feedback === "accepted" ? "again"
        : op.feedback === "retry" ? "retry" : "place"

    readonly property var texts: ({
        "starting": [tr("Getting ready"), tr("Don't touch the sensor yet.")],
        "place": [tr("Touch the sensor"), tr("Place your finger on the circle and hold it there.")],
        "hold": [tr("Hold still"), tr("Keep your finger on the sensor.")],
        "lift": [tr("Lift your finger"), tr("Lift it off the screen completely.")],
        "again": late ? [tr("Now the edges"), tr("Touch again with the edges of your finger.")]
                      : [tr("Touch again"), tr("Move your finger a little each time.")],
        "retry": [tr("Try again"), tr("Cover the whole circle and hold still until asked to lift.")],
        "done": [tr("Fingerprint added"), tr("You can now unlock with this finger.")],
        "failed": [op.title || tr("Could not add the fingerprint"), op.text || ""],
    })

    // Samsung's animations when extracted from the stock firmware, else a plain ring
    Loader {
        id: lottie
        active: (win.sensor.animations || "") !== ""
        source: "EnrollLottie.qml"
        x: win.cx - width / 2
        y: win.cy - height / 2
        width: win.d * 2.4
        height: width
        onLoaded: {
            item.base = win.sensor.animations
            item.fraction = Qt.binding(() => win.fraction)
            item.fingerDown = Qt.binding(() => !!win.op.finger_down)
            item.phase = Qt.binding(() => win.phase)
        }
    }

    Item {
        id: ring
        visible: !lottie.active || lottie.status !== Loader.Ready
        x: win.cx - width / 2
        y: win.cy - height / 2
        width: win.d * 3
        height: width

        Canvas {
            id: arc
            anchors.fill: parent
            property real value: win.done ? 1 : win.fraction
            Behavior on value { NumberAnimation { duration: 350; easing.type: Easing.OutCubic } }
            onValueChanged: requestPaint()
            onPaint: {
                const g = getContext("2d"), r = width / 2 - 6
                g.reset()
                g.lineWidth = 8
                g.lineCap = "round"
                g.strokeStyle = "#333333"
                g.beginPath(); g.arc(width / 2, height / 2, r, 0, 2 * Math.PI); g.stroke()
                g.strokeStyle = win.phase === "retry" ? "#ff6b5e" : "#3e91ff"
                g.beginPath(); g.arc(width / 2, height / 2, r, -Math.PI / 2, -Math.PI / 2 + 2 * Math.PI * value); g.stroke()
            }
        }
        Kirigami.Icon {
            anchors.centerIn: parent
            width: win.d * 1.3
            height: width
            source: win.done ? "checkmark-symbolic" : "fingerprint-symbolic"
            color: win.done ? "#3e91ff" : "#cccccc"
            isMask: true
            opacity: win.op.finger_down ? 0 : 1
        }
    }

    // The instructions sit on the half of the screen away from the sensor
    ColumnLayout {
        id: textBlock
        readonly property bool sensorRight: win.cx > win.width / 2
        readonly property bool sensorLow: win.cy > win.height / 2
        readonly property bool portrait: win.height > win.width
        width: portrait ? win.width * 0.8 : win.width * 0.4
        x: portrait ? (win.width - width) / 2 : (sensorRight ? win.width * 0.08 : win.width * 0.52)
        y: portrait ? (sensorLow ? win.height * 0.18 : win.height * 0.58) : (win.height - height) / 2
        spacing: Kirigami.Units.largeSpacing

        QQC2.Label {
            Layout.fillWidth: true
            text: win.texts[win.phase][0]
            color: "white"
            font.pixelSize: Math.round(Math.min(win.width, win.height) * 0.055)
            font.weight: Font.DemiBold
            wrapMode: Text.Wrap
        }
        QQC2.Label {
            Layout.fillWidth: true
            text: win.texts[win.phase][1]
            color: "#b3b3b3"
            font.pixelSize: Math.round(Math.min(win.width, win.height) * 0.028)
            wrapMode: Text.Wrap
            visible: text !== ""
        }
        QQC2.Label {
            text: Math.round((win.done ? 1 : win.fraction) * 100) + "%"
            color: win.phase === "retry" ? "#ff6b5e" : "#3e91ff"
            font.pixelSize: Math.round(Math.min(win.width, win.height) * 0.04)
            font.weight: Font.DemiBold
            visible: win.running || win.done
        }
        RowLayout {
            Layout.topMargin: Kirigami.Units.gridUnit
            spacing: Kirigami.Units.largeSpacing
            QQC2.Button {
                text: win.running ? tr("Cancel") : win.done ? tr("Done") : tr("Close")
                font.pixelSize: Math.round(Math.min(win.width, win.height) * 0.024)
                onClicked: win.running ? win.cancelRequested() : win.closeRequested()
            }
        }
    }
}
