import QtQuick
import Budbattery

// Icon-only (32x32) or text button. Focus ring on keyboard focus only (see the spike's Toggle).
Item {
    id: root

    property string icon: ""
    property string text: ""
    property bool mouseFocused: false
    readonly property bool hovered: hover.hovered

    signal clicked

    implicitWidth: text !== "" ? label.implicitWidth + 2 * Theme.space.gutterMd : Theme.size.iconButton
    implicitHeight: text !== "" ? Theme.size.textButtonHeight : Theme.size.iconButton
    width: implicitWidth
    height: implicitHeight
    activeFocusOnTab: true
    Accessible.role: Accessible.Button
    Accessible.name: text
    Accessible.onPressAction: root.clicked()

    onActiveFocusChanged: if (!activeFocus) mouseFocused = false

    Keys.onPressed: (event) => {
        root.mouseFocused = false  // keyboard use shows the focus ring again
        if (event.key === Qt.Key_Space || event.key === Qt.Key_Return || event.key === Qt.Key_Enter) {
            if (!event.isAutoRepeat)
                root.clicked()
            event.accepted = true
        }
    }

    Rectangle {
        id: background
        objectName: "hoverBackground"
        anchors.fill: parent
        radius: Theme.radius.default
        // The mock: hover:bg-container-low, dark:hover:bg-container-high (the card is container-low in dark).
        visible: root.hovered
        color: Theme.dark ? Theme.color.surfaceContainerHigh : Theme.color.surfaceContainerLow
    }

    Icon {
        visible: root.icon !== ""
        anchors.centerIn: parent
        name: root.icon
        size: Theme.size.iconLg
        color: Theme.color.onSurfaceVariant
    }

    Text {
        id: label
        visible: root.text !== ""
        anchors.centerIn: parent
        text: root.text
        color: Theme.color.onSurfaceVariant
        font.family: Theme.type.labelLg.family
        font.pixelSize: Theme.type.labelLg.pixelSize
        font.weight: Theme.type.labelLg.weight
        font.letterSpacing: Theme.type.labelLg.letterSpacing
        font.features: Theme.type.labelLg.tabular ? { "tnum": 1 } : {}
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

    MouseArea {
        anchors.fill: parent
        onPressed: {
            root.mouseFocused = true
            root.forceActiveFocus(Qt.MouseFocusReason)
        }
        onClicked: root.clicked()
    }
}
