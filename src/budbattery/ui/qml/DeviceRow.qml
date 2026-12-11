import QtQuick
import Budbattery

// One device in the list. The whole row is a radio button: click, Enter and Space select it
// (change 06). The radio icon is only the indicator.
Rectangle {
    id: root
    objectName: "deviceRow"

    property var row
    property bool mouseFocused: false

    signal activated(string mac)

    // `row` is briefly undefined while the list shrinks or grows; fall back to an empty one.
    readonly property var r: row ? row : ({
        mac: "", name: "", secondary: "", percentText: "", level: null, status: "",
        muted: false, tracked: false
    })

    readonly property color textColor: r.tracked ? Theme.color.onPrimaryContainer : (r.muted ? Theme.color.disconnected : Theme.color.onSurface)
    readonly property color subColor: r.tracked ? Theme.color.onPrimaryContainer : (r.muted ? Theme.color.disconnected : Theme.color.onSurfaceVariant)

    implicitHeight: content.implicitHeight + 2 * Theme.space.gutterMd
    height: implicitHeight
    radius: Theme.radius.default
    color: r.tracked
        ? Theme.color.primaryContainer
        : (hover.hovered
            ? (Theme.dark ? Theme.color.surfaceContainerHigh : Theme.color.surfaceContainerLow)
            : "transparent")
    border.width: 1
    border.color: Theme.color.outlineVariant
    activeFocusOnTab: true
    Accessible.role: Accessible.RadioButton
    Accessible.name: r.name
    Accessible.checked: r.tracked
    Accessible.checkable: true
    Accessible.onPressAction: root.activated(root.r.mac)
    Accessible.onToggleAction: root.activated(root.r.mac)
    Accessible.description: r.percentText !== "" ? qsTr("%1, %2").arg(r.secondary).arg(r.percentText) : r.secondary

    onActiveFocusChanged: if (!activeFocus) mouseFocused = false

    Keys.onPressed: (event) => {
        root.mouseFocused = false  // keyboard use shows the focus ring again
        if (event.key === Qt.Key_Space || event.key === Qt.Key_Return || event.key === Qt.Key_Enter) {
            if (!event.isAutoRepeat)
                root.activated(root.r.mac)
            event.accepted = true
        }
    }

    Row {
        id: content
        x: Theme.space.gutterMd
        y: Theme.space.gutterMd
        width: parent.width - 2 * Theme.space.gutterMd
        spacing: Theme.space.gutterMd

        Icon {
            anchors.verticalCenter: parent.verticalCenter
            name: "headphones"
            size: Theme.size.iconLg
            color: root.subColor
        }

        Column {
            width: parent.width - Theme.size.iconLg - Theme.space.gutterMd
                - (percent.visible ? percent.implicitWidth + Theme.space.gutterMd : 0)
                - Theme.size.iconMd - Theme.space.gutterMd
            spacing: Theme.space.gutterXs

            Text {
                width: parent.width
                objectName: "rowName"
                text: root.r.name
                elide: Text.ElideRight
                color: root.textColor
                font.family: Theme.type.labelLg.family
                font.pixelSize: Theme.type.labelLg.pixelSize
                font.weight: Theme.type.labelLg.weight
                font.letterSpacing: Theme.type.labelLg.letterSpacing
                font.features: Theme.type.labelLg.tabular ? { "tnum": 1 } : {}
            }

            Text {
                width: parent.width
                text: root.r.secondary
                elide: Text.ElideRight
                color: root.subColor
                font.family: Theme.type.bodySm.family
                font.pixelSize: Theme.type.bodySm.pixelSize
                font.weight: Theme.type.bodySm.weight
                font.letterSpacing: Theme.type.bodySm.letterSpacing
                font.features: Theme.type.bodySm.tabular ? { "tnum": 1 } : {}
            }

            BatteryBar {
                width: parent.width
                barHeight: Theme.size.rowBarHeight
                level: root.r.level
                status: root.r.status
                objectName: "rowBar"
                visible: !root.r.muted  // no bar for a device that is not connected
            }
        }

        Text {
            id: percent
            objectName: "rowPercent"
            visible: root.r.percentText !== ""
            anchors.verticalCenter: parent.verticalCenter
            text: root.r.percentText
            color: root.textColor
            font.family: Theme.type.labelLg.family
            font.pixelSize: Theme.type.labelLg.pixelSize
            font.weight: Theme.type.labelLg.weight
            font.letterSpacing: Theme.type.labelLg.letterSpacing
            font.features: Theme.type.labelLg.tabular ? { "tnum": 1 } : {}
        }

        Icon {
            objectName: "rowRadio"
            anchors.verticalCenter: parent.verticalCenter
            name: root.r.tracked ? "radio_button_checked" : "radio_button_unchecked"
            size: Theme.size.iconMd
            color: root.r.tracked ? Theme.color.primary : Theme.color.outline
        }
    }

    // Inside the item's bounds: the list's Flickable clips anything outside.
    Rectangle {
        visible: root.activeFocus && !root.mouseFocused
        anchors.fill: parent
        radius: root.radius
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
        onClicked: root.activated(root.r.mac)
    }
}
