import QtQuick
import Budbattery

// One device in the list. Read-only: no hover, selection or focus (selecting comes in change 06).
Rectangle {
    id: root
    objectName: "deviceRow"

    property var row

    // `row` is briefly undefined while the list shrinks or grows; fall back to an empty one.
    readonly property var r: row ? row : ({
        mac: "", name: "", secondary: "", percentText: "", level: null, status: "",
        muted: false, tracked: false
    })

    readonly property color textColor: r.muted ? Theme.color.disconnected : Theme.color.onSurface
    readonly property color subColor: r.muted ? Theme.color.disconnected : Theme.color.onSurfaceVariant

    implicitHeight: content.implicitHeight + 2 * Theme.space.gutterMd
    height: implicitHeight
    radius: Theme.radius.default
    color: "transparent"
    border.width: 1
    border.color: Theme.color.outlineVariant
    activeFocusOnTab: false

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
            spacing: Theme.space.gutterXs

            Text {
                width: parent.width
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
    }
}
