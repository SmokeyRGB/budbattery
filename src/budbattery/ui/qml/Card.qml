import QtQuick
import Budbattery

// Tracked-device card. `card` is Popup.view.card (CardView as a map).
Item {
    id: root

    property var card

    // The card is null for a moment when the view loses it; fall back to an empty one.
    readonly property var d: card ? card : ({
        icon: "", headline: "", statusLine: "", hint: "", extraHint: "",
        percentText: "", level: null, status: "", muted: false, updatedText: "", canRemind: false, deviceName: ""
    })
    readonly property bool hasLevel: d.level !== null && d.level !== undefined

    implicitHeight: content.implicitHeight
    height: implicitHeight

    Column {
        id: content
        width: parent.width
        spacing: Theme.space.gutterMd

        Row {
            id: headlineRow
            width: parent.width
            spacing: Theme.space.gutterSm

            Icon {
                id: headlineIcon
                anchors.verticalCenter: parent.verticalCenter
                name: root.d.icon
                size: Theme.size.iconXl
                color: root.d.muted ? Theme.color.disconnected : Theme.color.onSurfaceVariant
            }

            Text {
                objectName: "cardHeadline"
                anchors.verticalCenter: parent.verticalCenter
                width: headlineRow.width - headlineIcon.width - headlineRow.spacing
                    - (remindersButton.visible ? remindersButton.width + headlineRow.spacing : 0)
                elide: Text.ElideRight
                text: root.d.headline
                color: root.d.muted ? Theme.color.disconnected : Theme.color.onSurface
                font.family: Theme.type.titleMd.family
                font.pixelSize: Theme.type.titleMd.pixelSize
                font.weight: Theme.type.titleMd.weight
                font.letterSpacing: Theme.type.titleMd.letterSpacing
                font.features: Theme.type.titleMd.tabular ? { "tnum": 1 } : {}
            }

            // Whenever a device is tracked, in every card state; no disabled state (change 09).
            IconButton {
                id: remindersButton
                objectName: "remindersButton"
                visible: root.d.canRemind
                anchors.verticalCenter: parent.verticalCenter
                icon: "notifications"
                Accessible.name: qsTr("Reminders for %1").arg(root.d.deviceName)
                onClicked: Popup.remind()
            }
        }

        Text {
            objectName: "cardStatus"
            visible: root.d.statusLine !== ""
            width: parent.width
            text: root.d.statusLine
            wrapMode: Text.WordWrap
            color: Theme.color.onSurfaceVariant
            font.family: Theme.type.bodyMd.family
            font.pixelSize: Theme.type.bodyMd.pixelSize
            font.weight: Theme.type.bodyMd.weight
            font.letterSpacing: Theme.type.bodyMd.letterSpacing
            font.features: Theme.type.bodyMd.tabular ? { "tnum": 1 } : {}
        }

        Text {
            objectName: "cardPercent"
            visible: root.d.percentText !== ""
            text: root.d.percentText
            color: root.d.muted ? Theme.color.disconnected : Theme.color.onSurface
            font.family: Theme.type.displayHero.family
            font.pixelSize: Theme.type.displayHero.pixelSize
            font.weight: Theme.type.displayHero.weight
            font.letterSpacing: Theme.type.displayHero.letterSpacing
            font.features: Theme.type.displayHero.tabular ? { "tnum": 1 } : {}
        }

        BatteryBar {
            objectName: "cardBar"
            visible: root.hasLevel && !root.d.muted  // no bar for a device that is not connected
            width: parent.width
            level: root.d.level
            status: root.d.status
        }

        Text {
            visible: root.d.updatedText !== ""
            text: root.d.updatedText
            color: Theme.color.onSurfaceVariant
            font.family: Theme.type.monoSm.family
            font.pixelSize: Theme.type.monoSm.pixelSize
            font.weight: Theme.type.monoSm.weight
            font.letterSpacing: Theme.type.monoSm.letterSpacing
            font.features: Theme.type.monoSm.tabular ? { "tnum": 1 } : {}
        }

        Row {
            visible: root.d.hint !== ""
            width: parent.width
            spacing: Theme.space.gutterSm

            Icon {
                visible: Popup.view.state === "S4"
                name: "schedule"
                size: Theme.size.iconSm
                color: Theme.color.warning
            }

            Text {
                width: parent.width - (parent.children[0].visible ? Theme.size.iconSm + Theme.space.gutterSm : 0)
                text: root.d.hint
                wrapMode: Text.Wrap
                color: Theme.color.onSurfaceVariant
                font.family: Theme.type.bodySm.family
                font.pixelSize: Theme.type.bodySm.pixelSize
                font.weight: Theme.type.bodySm.weight
                font.letterSpacing: Theme.type.bodySm.letterSpacing
                font.features: Theme.type.bodySm.tabular ? { "tnum": 1 } : {}
            }
        }

        Text {
            visible: root.d.extraHint !== ""
            width: parent.width
            text: root.d.extraHint
            wrapMode: Text.Wrap
            color: Theme.color.onSurfaceVariant
            font.family: Theme.type.bodySm.family
            font.pixelSize: Theme.type.bodySm.pixelSize
            font.weight: Theme.type.bodySm.weight
            font.letterSpacing: Theme.type.bodySm.letterSpacing
            font.features: Theme.type.bodySm.tabular ? { "tnum": 1 } : {}
        }
    }
}
