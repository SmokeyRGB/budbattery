import QtQuick
import Budbattery

// An on/off switch (change 10, design D8; states from design/components/code.html "Toggle").
// It is controlled: input emits `toggled()` and the owner sets `checked` (so a binding to real
// state, such as the registry's, survives and shows what really happened). Enter and Space toggle;
// the focus ring shows on keyboard focus only, as IconButton. `enabled: false` dims it and
// ignores input. Give it `Accessible.name` where it is used.
Item {
    id: root

    property bool checked: false
    property bool mouseFocused: false
    readonly property bool hovered: enabled && hover.hovered
    // The room between the knob and the track's edge: the same on both sides.
    readonly property int knobInset: (Theme.size.toggleHeight - Theme.size.toggleKnob) / 2

    signal toggled

    implicitWidth: Theme.size.toggleWidth
    implicitHeight: Theme.size.toggleHeight
    width: implicitWidth
    height: implicitHeight
    activeFocusOnTab: enabled
    opacity: enabled ? 1 : Theme.size.disabledOpacity
    Accessible.role: Accessible.CheckBox
    Accessible.checkable: true
    Accessible.checked: checked
    Accessible.onPressAction: if (root.enabled) root.toggled()

    onActiveFocusChanged: if (!activeFocus) mouseFocused = false

    Keys.onPressed: (event) => {
        if (!root.enabled)
            return
        root.mouseFocused = false  // keyboard use shows the focus ring again
        if (event.key === Qt.Key_Space || event.key === Qt.Key_Return || event.key === Qt.Key_Enter) {
            if (!event.isAutoRepeat)
                root.toggled()
            event.accepted = true
        }
    }

    // The colours of the state; the track and the knob follow them within the state-change motion.
    readonly property color trackColor: checked
        ? (hovered ? Qt.alpha(Theme.color.primary, Theme.size.hoverOpacity) : Theme.color.primary)
        : (hovered ? Theme.color.surfaceContainerHigh : Theme.color.surfaceContainerHighest)
    readonly property color borderColor: checked ? "transparent" : Theme.color.outline
    readonly property color knobColor: checked ? Theme.color.onPrimary : Theme.color.outline

    Rectangle {
        id: track
        objectName: "track"
        anchors.fill: parent
        radius: Theme.radius.full
        border.width: 1
        border.color: root.borderColor
        color: root.trackColor

        Behavior on color {
            ColorAnimation {
                duration: Theme.motion.stateChange.duration
                easing.type: Easing.BezierSpline
                easing.bezierCurve: Theme.motion.stateChange.bezier.concat([1, 1])
            }
        }
        Behavior on border.color {
            ColorAnimation {
                duration: Theme.motion.stateChange.duration
                easing.type: Easing.BezierSpline
                easing.bezierCurve: Theme.motion.stateChange.bezier.concat([1, 1])
            }
        }
    }

    Rectangle {
        id: knob
        objectName: "knob"
        width: Theme.size.toggleKnob
        height: Theme.size.toggleKnob
        radius: Theme.radius.full
        anchors.verticalCenter: parent.verticalCenter
        x: root.checked ? root.width - width - root.knobInset : root.knobInset
        color: root.knobColor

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

    Rectangle {
        objectName: "focusRing"
        visible: root.activeFocus && !root.mouseFocused
        anchors.fill: track
        anchors.margins: -Theme.focus.offset
        radius: Theme.radius.full
        border.width: Theme.focus.width
        border.color: Theme.focus.color
        color: "transparent"
    }

    HoverHandler {
        id: hover
    }

    TapHandler {
        enabled: root.enabled
        onPressedChanged: if (pressed) {
            root.mouseFocused = true
            root.forceActiveFocus(Qt.MouseFocusReason)
        }
        onTapped: root.toggled()
    }
}
