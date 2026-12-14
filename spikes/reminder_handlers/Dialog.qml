import QtQuick
import QtQuick.Window
import Budbattery

// Spike dialog (change 08, D5/D6): shown without activation, keyboard works after a click.
Window {
    id: win

    required property var controller
    property int n: 7

    visible: false
    width: 400
    height: 230
    color: "transparent"
    flags: Qt.Tool | Qt.FramelessWindowHint | Qt.NoDropShadowWindowHint
        | Qt.WindowStaysOnTopHint | Qt.WindowDoesNotAcceptFocus

    // One focusable button: Enter, Space and click trigger it; a focus ring shows on activeFocus.
    component Btn: Rectangle {
        id: btn
        property string label
        signal triggered()
        width: 140
        height: 36
        radius: Theme.radius.sm
        color: Theme.color.surfaceContainerLow
        border.width: activeFocus ? 2 : 1
        border.color: activeFocus ? Theme.color.primary : Theme.color.outlineVariant
        activeFocusOnTab: true
        Text {
            anchors.centerIn: parent
            text: btn.label
            color: Theme.color.onSurface
        }
        TapHandler { onTapped: btn.triggered() }
        Keys.onPressed: (event) => {
            win.controller.log("key " + event.key + " on " + btn.label)
            if (event.key === Qt.Key_Return || event.key === Qt.Key_Enter
                    || event.key === Qt.Key_Space) {
                btn.triggered()
                event.accepted = true
            }
        }
    }

    Rectangle {
        id: panel
        anchors.fill: parent
        radius: Theme.radius.md
        color: Theme.color.surfaceContainerLowest
        border.width: 1
        border.color: Theme.color.outlineVariant

        // Any key press is logged; the specific handlers below still run.
        Keys.onPressed: (event) => win.controller.log("key " + event.key + " " + event.text)
        Keys.onEscapePressed: win.controller.answer("got it")

        // Press anywhere: ask for activation so the keyboard works (does not block button taps).
        TapHandler {
            gesturePolicy: TapHandler.DragThreshold
            onPressedChanged: if (pressed) win.controller.activateForKeyboard()
        }

        Column {
            anchors.fill: parent
            anchors.margins: Theme.space.gutterXl
            spacing: Theme.space.gutterMd

            Text {
                text: "Example Buds — 14%"
                color: Theme.color.critical
                font.pixelSize: Theme.type.titleMd.pixelSize
                font.weight: Theme.type.titleMd.weight
            }
            Text {
                text: "Your 15% reminder"
                color: Theme.color.onSurfaceVariant
            }
            Text {
                id: picker
                focus: true
                activeFocusOnTab: true
                text: win.n + "%"
                color: Theme.color.onSurface
                font.pixelSize: Theme.type.titleMd.pixelSize
                Keys.onUpPressed: win.n = Math.min(13, win.n + 1)
                Keys.onDownPressed: win.n = Math.max(1, win.n - 1)
                Rectangle {
                    anchors.fill: parent
                    anchors.margins: -4
                    z: -1
                    color: "transparent"
                    border.width: picker.activeFocus ? 2 : 0
                    border.color: Theme.color.primary
                }
            }
            Row {
                spacing: Theme.space.gutterSm
                Btn {
                    label: "Remind again"
                    onTriggered: win.controller.answer("remind again " + win.n)
                }
                Btn {
                    label: "Got it"
                    onTriggered: win.controller.answer("got it")
                }
            }
        }
    }
}
