import QtQuick
import Budbattery

// Custom switch. The focus ring shows on keyboard focus only: a mouse press sets
// `mouseFocused`, which is cleared when focus leaves, so Tab-in shows the ring and click does not.
Item {
    id: root

    property bool checked: false
    property bool mouseFocused: false

    implicitWidth: 36
    implicitHeight: 20
    width: implicitWidth
    height: implicitHeight
    activeFocusOnTab: true

    onActiveFocusChanged: if (!activeFocus) mouseFocused = false

    function toggle() {
        checked = !checked
    }

    Keys.onSpacePressed: toggle()
    Keys.onReturnPressed: toggle()
    Keys.onEnterPressed: toggle()

    Rectangle {
        id: track
        anchors.fill: parent
        radius: Theme.radius.full
        color: root.checked ? Theme.color.primary : Theme.color.outline
        Behavior on color {
            ColorAnimation {
                duration: Theme.motion.stateChange.duration
                easing.type: Easing.BezierSpline
                easing.bezierCurve: Theme.motion.stateChange.bezier.concat([1, 1])
            }
        }

        Rectangle {
            id: knob
            width: 16
            height: 16
            radius: Theme.radius.full
            anchors.verticalCenter: parent.verticalCenter
            x: root.checked ? parent.width - width - 2 : 2
            color: root.checked ? Theme.color.onPrimary : Theme.color.surfaceContainerLowest
            Behavior on x {
                NumberAnimation {
                    duration: Theme.motion.stateChange.duration
                    easing.type: Easing.BezierSpline
                    easing.bezierCurve: Theme.motion.stateChange.bezier.concat([1, 1])
                }
            }
            Behavior on color {
                ColorAnimation {
                    duration: Theme.motion.stateChange.duration
                    easing.type: Easing.BezierSpline
                    easing.bezierCurve: Theme.motion.stateChange.bezier.concat([1, 1])
                }
            }
        }
    }

    Rectangle {
        visible: root.activeFocus && !root.mouseFocused
        anchors.fill: track
        anchors.margins: -Theme.focus.offset
        radius: track.radius + Theme.focus.offset
        border.width: Theme.focus.width
        border.color: Theme.focus.color
        color: "transparent"
    }

    MouseArea {
        anchors.fill: parent
        onPressed: {
            root.mouseFocused = true
            root.forceActiveFocus(Qt.MouseFocusReason)
        }
        onClicked: root.toggle()
    }
}
