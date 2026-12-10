import QtQuick
import Budbattery

// Level bar, filled in the status colour. Not drawn for devices that are not connected
// (owner, 2026-12-10: the dashed outline looked odd).
Item {
    id: root

    property var level: null
    property string status: ""
    property int barHeight: Theme.size.barHeight

    readonly property bool hasLevel: level !== null && level !== undefined

    implicitHeight: barHeight
    height: barHeight

    Rectangle {
        id: track
        anchors.fill: parent
        radius: Theme.radius.bar
        color: Theme.color.surfaceContainerHigh
    }

    Rectangle {
        visible: root.hasLevel && root.status !== ""
        height: parent.height
        radius: Theme.radius.bar
        width: root.hasLevel ? track.width * Math.max(0, Math.min(100, root.level)) / 100 : 0
        color: Theme.color[root.status] !== undefined ? Theme.color[root.status] : "transparent"
        Behavior on width {
            NumberAnimation {
                duration: Theme.motion.barEase.duration
                easing.type: Easing.BezierSpline
                easing.bezierCurve: Theme.motion.barEase.bezier.concat([1, 1])
            }
        }
    }
}
