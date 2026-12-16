import QtQuick
import Budbattery

// A toggle chip with an icon (change 09, design D7; states from design/components/code.html).
// Enter and Space toggle it; the focus ring shows on keyboard focus only, as IconButton.
Item {
    id: root

    property string icon: ""
    property string text: ""
    property bool checked: false
    property bool mouseFocused: false
    readonly property bool hovered: hover.hovered

    signal clicked

    implicitWidth: content.implicitWidth + 2 * Theme.space.gutterMd
    implicitHeight: Theme.size.textButtonHeight
    width: implicitWidth
    height: implicitHeight
    activeFocusOnTab: true
    Accessible.role: Accessible.CheckBox
    Accessible.name: text
    Accessible.checkable: true
    Accessible.checked: checked
    Accessible.onPressAction: root.clicked()

    onActiveFocusChanged: if (!activeFocus) mouseFocused = false

    Keys.onPressed: (event) => {
        root.mouseFocused = false
        if (event.key === Qt.Key_Space || event.key === Qt.Key_Return || event.key === Qt.Key_Enter) {
            if (!event.isAutoRepeat)
                root.clicked()
            event.accepted = true
        }
    }

    readonly property color ink: checked ? Theme.color.onPrimaryContainer : Theme.color.onSurfaceVariant

    Rectangle {
        id: background
        anchors.fill: parent
        radius: Theme.radius.sm
        border.width: 1
        border.color: root.checked ? Theme.color.primary : Theme.color.outlineVariant
        color: root.checked
            ? Theme.color.primaryContainer
            : (root.hovered
                ? (Theme.dark ? Theme.color.surfaceContainerHigh : Theme.color.surfaceContainer)
                : (Theme.dark ? Theme.color.surfaceContainer : Theme.color.surfaceContainerLow))
    }

    Row {
        id: content
        anchors.centerIn: parent
        spacing: Theme.space.gutterXs

        Icon {
            anchors.verticalCenter: parent.verticalCenter
            name: root.icon
            size: Theme.size.iconSm
            color: root.ink
        }

        Text {
            anchors.verticalCenter: parent.verticalCenter
            text: root.text
            color: root.ink
            font.family: Theme.type.labelLg.family
            font.pixelSize: Theme.type.labelLg.pixelSize
            font.weight: Theme.type.labelLg.weight
            font.letterSpacing: Theme.type.labelLg.letterSpacing
            font.features: Theme.type.labelLg.tabular ? { "tnum": 1 } : {}
        }
    }

    Rectangle {
        visible: root.activeFocus && !root.mouseFocused
        anchors.fill: background
        anchors.margins: -Theme.focus.offset
        radius: background.radius + Theme.focus.offset
        border.width: Theme.focus.width
        border.color: Theme.focus.color
        color: "transparent"
    }

    HoverHandler {
        id: hover
    }

    TapHandler {
        onPressedChanged: if (pressed) {
            root.mouseFocused = true
            root.forceActiveFocus(Qt.MouseFocusReason)
        }
        onTapped: root.clicked()
    }
}
