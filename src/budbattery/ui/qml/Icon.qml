import QtQuick
import QtQuick.Effects
import Budbattery

// A coloured SVG from assets/icons, rendered at device-pixel size.
Item {
    id: root

    property string name
    property color color: Theme.color.onSurfaceVariant
    property int size: Theme.size.iconMd

    implicitWidth: size
    implicitHeight: size
    width: size
    height: size

    Image {
        anchors.fill: parent
        source: root.name !== "" ? assetsUrl + "/icons/" + root.name + ".svg" : ""
        sourceSize: Qt.size(root.size * Screen.devicePixelRatio, root.size * Screen.devicePixelRatio)
        layer.enabled: true
        layer.effect: MultiEffect {
            colorization: 1.0
            colorizationColor: root.color
            brightness: 1.0
        }
    }
}
