// SPDX-License-Identifier: MIT
import QtQuick
import Qt.labs.lottieqt

// Samsung's own enrollment animations (BiometricSetting.apk), taken from the
// device's stock firmware by the port: the progress around the sensor, the white
// circle under the finger, and a short hint animation when a reading failed.
Item {
    id: root
    property string base: ""
    property real fraction: 0
    property bool fingerDown: false
    property string phase: ""

    function frameFor(anim, f) {
        return Math.round(anim.startFrame + Math.max(0, Math.min(1, f)) * (anim.endFrame - anim.startFrame))
    }

    LottieAnimation {
        id: progress
        anchors.fill: parent
        source: root.base + "/fingerprint_registration_progress.json"
        autoPlay: false
        loops: 1
        quality: LottieAnimation.HighQuality
        property real shown: root.phase === "done" ? 1 : root.fraction
        Behavior on shown { NumberAnimation { duration: 350; easing.type: Easing.OutCubic } }
        onShownChanged: if (status === LottieAnimation.Ready) gotoAndStop(root.frameFor(progress, shown))
        onStatusChanged: if (status === LottieAnimation.Ready) gotoAndStop(root.frameFor(progress, shown))
    }

    // The white circle the stock UI shows under the finger on this tablet
    LottieAnimation {
        id: touch
        anchors.centerIn: parent
        width: parent.width * 0.6
        height: width
        source: root.base + "/indisplay_fingerprint_touch_effect_white_circle.json"
        autoPlay: false
        loops: LottieAnimation.Infinite
        visible: root.fingerDown
        onVisibleChanged: visible ? gotoAndPlay(startFrame) : stop()
    }

    LottieAnimation {
        id: hint
        anchors.centerIn: parent
        width: parent.width * 0.7
        height: width
        source: root.base + "/fingerprint_error_move.json"
        autoPlay: false
        loops: 1
        visible: root.phase === "retry"
        onVisibleChanged: if (visible) gotoAndPlay(startFrame)
    }
}
