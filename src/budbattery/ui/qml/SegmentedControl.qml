import QtQuick
import Budbattery

// A row of exclusive choices (change 10, design D8; states from design/components/code.html
// "Segmented control (change 10)"). `model` is a list of `{ value, label }`, `current` the value
// that is selected. It is controlled: choosing a segment emits `chosen(value)` (also for the
// current one; the owner decides what a repeat means) and the owner sets `current`. Each segment
// is its own Tab stop; Enter and Space choose; the focus ring shows on keyboard focus only.
// `enabled: false` dims the whole control and ignores input. Give it `Accessible.name` where it
// is used.
Item {
    id: root

    property var model: []
    property var current: null

    signal chosen(var value)

    implicitWidth: frame.implicitWidth
    implicitHeight: frame.implicitHeight
    width: implicitWidth
    height: implicitHeight
    opacity: enabled ? 1 : Theme.size.disabledOpacity

    Rectangle {
        id: frame
        objectName: "frame"
        implicitWidth: segments.implicitWidth + 2 * (Theme.space.gutterXs + border.width)
        implicitHeight: segments.implicitHeight + 2 * (Theme.space.gutterXs + border.width)
        width: implicitWidth
        height: implicitHeight
        radius: Theme.radius.sm
        color: Theme.dark ? Theme.color.surfaceContainer : Theme.color.surfaceContainerLow
        border.width: 1
        border.color: Theme.color.outlineVariant

        Row {
            id: segments
            x: Theme.space.gutterXs + frame.border.width
            y: Theme.space.gutterXs + frame.border.width
            spacing: Theme.space.gutterXs

            Repeater {
                model: root.model

                Item {
                    id: segment
                    objectName: "segment"

                    required property var modelData
                    required property int index
                    readonly property var value: modelData.value
                    readonly property bool selected: value === root.current
                    readonly property bool hovered: root.enabled && hover.hovered
                    property bool mouseFocused: false

                    implicitWidth: label.implicitWidth + 2 * Theme.space.gutterMd
                    implicitHeight: label.implicitHeight + 2 * Theme.space.gutterXs
                    width: implicitWidth
                    height: implicitHeight
                    activeFocusOnTab: root.enabled
                    Accessible.role: Accessible.RadioButton
                    Accessible.name: modelData.label
                    Accessible.checkable: true
                    Accessible.checked: selected
                    Accessible.onPressAction: if (root.enabled) root.chosen(segment.value)

                    onActiveFocusChanged: if (!activeFocus) mouseFocused = false

                    Keys.onPressed: (event) => {
                        if (!root.enabled)
                            return
                        segment.mouseFocused = false
                        if (event.key === Qt.Key_Space || event.key === Qt.Key_Return || event.key === Qt.Key_Enter) {
                            if (!event.isAutoRepeat)
                                root.chosen(segment.value)
                            event.accepted = true
                        }
                    }

                    Rectangle {
                        id: fill
                        objectName: "segmentFill"
                        anchors.fill: parent
                        radius: Theme.radius.sm
                        color: segment.selected
                            ? Theme.color.primary
                            : (segment.hovered
                                ? (Theme.dark ? Theme.color.surfaceContainerHighest : Theme.color.surfaceContainer)
                                : "transparent")

                        Behavior on color {
                            ColorAnimation {
                                duration: Theme.motion.stateChange.duration
                                easing.type: Easing.BezierSpline
                                easing.bezierCurve: Theme.motion.stateChange.bezier.concat([1, 1])
                            }
                        }
                    }

                    Text {
                        id: label
                        objectName: "segmentLabel"
                        anchors.centerIn: parent
                        text: segment.modelData.label
                        color: segment.selected ? Theme.color.onPrimary : Theme.color.onSurfaceVariant
                        font.family: Theme.type.labelSm.family
                        font.pixelSize: Theme.type.labelSm.pixelSize
                        font.weight: Theme.type.labelSm.weight
                        font.letterSpacing: Theme.type.labelSm.letterSpacing
                        font.features: Theme.type.labelSm.tabular ? { "tnum": 1 } : {}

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
                        visible: segment.activeFocus && !segment.mouseFocused
                        anchors.fill: fill
                        anchors.margins: -Theme.focus.offset
                        radius: fill.radius + Theme.focus.offset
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
                            segment.mouseFocused = true
                            segment.forceActiveFocus(Qt.MouseFocusReason)
                        }
                        onTapped: root.chosen(segment.value)
                    }
                }
            }
        }
    }
}
