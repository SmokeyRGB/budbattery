import QtQuick
import Budbattery

// "Connected" / "Not connected" header; click, Enter and Space toggle it.
Item {
    id: root

    property string text
    property bool expanded: true
    property bool mouseFocused: false

    signal toggled

    implicitHeight: Theme.size.subgroupHeight
    height: implicitHeight
    activeFocusOnTab: true
    Accessible.role: Accessible.Button
    Accessible.name: text

    onActiveFocusChanged: if (!activeFocus) mouseFocused = false

    Keys.onSpacePressed: toggled()
    Keys.onReturnPressed: toggled()
    Keys.onEnterPressed: toggled()

    Rectangle {
        objectName: "hoverBackground"
        anchors.fill: parent
        radius: Theme.radius.sm
        visible: hover.hovered
        color: Theme.dark ? Theme.color.surfaceContainerHigh : Theme.color.surfaceContainerLow
    }

    Row {
        id: content
        anchors.verticalCenter: parent.verticalCenter
        spacing: Theme.space.gutterXs

        Icon {
            anchors.verticalCenter: parent.verticalCenter
            name: root.expanded ? "expand_more" : "chevron_right"
            size: Theme.size.iconMd
            color: Theme.color.onSurfaceVariant
        }

        Text {
            anchors.verticalCenter: parent.verticalCenter
            text: root.text
            color: Theme.color.onSurfaceVariant
            font.family: Theme.type.labelSm.family
            font.pixelSize: Theme.type.labelSm.pixelSize
            font.weight: Theme.type.labelSm.weight
            font.letterSpacing: Theme.type.labelSm.letterSpacing
            font.features: Theme.type.labelSm.tabular ? { "tnum": 1 } : {}
        }
    }

    // Inside the item's bounds: the list's Flickable clips anything outside.
    Rectangle {
        visible: root.activeFocus && !root.mouseFocused
        anchors.fill: parent
        radius: Theme.radius.sm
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
        onClicked: root.toggled()
    }
}
