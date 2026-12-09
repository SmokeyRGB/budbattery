import QtQuick
import QtQuick.Effects
import Budbattery

Item {
    id: root

    property int level: 84
    readonly property real barRatio: level / 100

    implicitHeight: content.implicitHeight
    height: implicitHeight

    // Mirrors tokens.level_status for a connected device: 31-100 healthy, 16-30 warning, 0-15 critical.
    function statusColor(value) {
        if (value >= 31)
            return Theme.color.healthy
        if (value >= 16)
            return Theme.color.warning
        return Theme.color.critical
    }

    Column {
        id: content
        width: parent.width
        spacing: Theme.space.gutterMd

        Row {
            spacing: Theme.space.gutterSm

            Image {
                id: icon
                source: assetsUrl + "/icons/headphones.svg"
                sourceSize: Qt.size(24 * Screen.devicePixelRatio, 24 * Screen.devicePixelRatio)
                width: 24
                height: 24
                anchors.verticalCenter: parent.verticalCenter
                layer.enabled: true
                layer.effect: MultiEffect {
                    colorization: 1.0
                    colorizationColor: Theme.color.onSurfaceVariant
                    brightness: 1.0
                }
            }

            Text {
                anchors.verticalCenter: parent.verticalCenter
                text: "Example Buds"
                color: Theme.color.onSurface
                font.family: Theme.type.titleMd.family
                font.pixelSize: Theme.type.titleMd.pixelSize
                font.weight: Theme.type.titleMd.weight
                font.letterSpacing: Theme.type.titleMd.letterSpacing
                font.features: Theme.type.titleMd.tabular ? { "tnum": 1 } : {}
            }
        }

        Text {
            id: percent
            text: root.level + "%"
            color: Theme.color.onSurface
            font.family: Theme.type.displayHero.family
            font.pixelSize: Theme.type.displayHero.pixelSize
            font.weight: Theme.type.displayHero.weight
            font.letterSpacing: Theme.type.displayHero.letterSpacing
            font.features: Theme.type.displayHero.tabular ? { "tnum": 1 } : {}

            // Hidden test hook: click cycles 84 -> 11 -> 88 -> 84.
            MouseArea {
                anchors.fill: parent
                onClicked: root.level = root.level === 84 ? 11 : (root.level === 11 ? 88 : 84)
            }
        }

        Rectangle {
            id: track
            width: parent.width
            height: 8
            radius: Theme.radius.bar
            color: Theme.color.surfaceContainerHighest

            Rectangle {
                height: parent.height
                radius: Theme.radius.bar
                width: track.width * root.barRatio
                color: root.statusColor(root.level)
                Behavior on width {
                    NumberAnimation {
                        duration: Theme.motion.barEase.duration
                        easing.type: Easing.BezierSpline
                        easing.bezierCurve: Theme.motion.barEase.bezier.concat([1, 1])
                    }
                }
            }
        }

        Text {
            text: "Updated 20 s ago"
            color: Theme.color.onSurfaceVariant
            font.family: Theme.type.monoSm.family
            font.pixelSize: Theme.type.monoSm.pixelSize
            font.weight: Theme.type.monoSm.weight
            font.letterSpacing: Theme.type.monoSm.letterSpacing
            font.features: Theme.type.monoSm.tabular ? { "tnum": 1 } : {}
        }
    }
}
