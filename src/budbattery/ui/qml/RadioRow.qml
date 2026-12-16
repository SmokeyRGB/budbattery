import QtQuick
import Budbattery

// One radio row of the tone list (change 09, design D7). A missing tone is drawn in the error
// colour. Enter and Space select it; the focus ring shows on keyboard focus only. An optional
// trailing icon button (`trailingIcon`; the delete button of an uploaded tone, design D11) has
// its own accessible name and signal.
Item {
    id: root

    property string text: ""
    property bool selected: false
    property bool missing: false
    property string trailingIcon: ""
    property string trailingName: ""
    property bool mouseFocused: false
    readonly property bool hovered: hover.hovered

    signal clicked
    signal trailingClicked

    implicitHeight: Math.max(content.implicitHeight + 2 * Theme.space.gutterSm,
                             trailing.visible ? trailing.height : 0)
    height: implicitHeight
    activeFocusOnTab: true
    Accessible.role: Accessible.RadioButton
    Accessible.name: text
    Accessible.checkable: true
    Accessible.checked: selected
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

    Rectangle {
        anchors.fill: parent
        color: root.selected
            ? Theme.color.primaryContainer
            : (root.hovered
                ? (Theme.dark ? Theme.color.surfaceContainerHigh : Theme.color.surfaceContainer)
                : "transparent")
    }

    Row {
        id: content
        anchors.verticalCenter: parent.verticalCenter
        x: Theme.space.gutterMd
        width: parent.width - 2 * Theme.space.gutterMd
            - (trailing.visible ? trailing.width + Theme.space.gutterSm : 0)
        spacing: Theme.space.gutterSm

        Icon {
            id: radio
            anchors.verticalCenter: parent.verticalCenter
            name: root.selected ? "radio_button_checked" : "radio_button_unchecked"
            size: Theme.size.iconMd
            color: root.selected ? Theme.color.primary : Theme.color.onSurfaceVariant
        }

        Text {
            anchors.verticalCenter: parent.verticalCenter
            width: parent.width - radio.width - parent.spacing
            elide: Text.ElideRight
            text: root.text
            color: root.missing ? Theme.color.error : Theme.color.onSurface
            font.family: Theme.type.bodyMd.family
            font.pixelSize: Theme.type.bodyMd.pixelSize
            font.weight: Theme.type.bodyMd.weight
            font.letterSpacing: Theme.type.bodyMd.letterSpacing
            font.features: Theme.type.bodyMd.tabular ? { "tnum": 1 } : {}
        }
    }

    Rectangle {
        visible: root.activeFocus && !root.mouseFocused
        anchors.fill: parent
        anchors.margins: Theme.focus.offset
        radius: Theme.radius.sm
        border.width: Theme.focus.width
        border.color: Theme.focus.color
        color: "transparent"
    }

    IconButton {
        id: trailing
        objectName: "trailingButton"
        visible: root.trailingIcon !== ""
        anchors.right: parent.right
        anchors.rightMargin: Theme.space.gutterSm
        anchors.verticalCenter: parent.verticalCenter
        icon: root.trailingIcon
        Accessible.name: root.trailingName
        onClicked: root.trailingClicked()
    }

    HoverHandler {
        id: hover
    }

    // Selecting covers the row except the trailing button.
    Item {
        anchors.left: parent.left
        anchors.top: parent.top
        anchors.bottom: parent.bottom
        anchors.right: trailing.visible ? trailing.left : parent.right

        TapHandler {
            onPressedChanged: if (pressed) {
                root.mouseFocused = true
                root.forceActiveFocus(Qt.MouseFocusReason)
            }
            onTapped: root.clicked()
        }
    }
}
