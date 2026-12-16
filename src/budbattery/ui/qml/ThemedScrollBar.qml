import QtQuick
import QtQuick.Controls.Basic
import Budbattery

// The window's scroll bar (change 09, design D10): the Basic style, so nothing of the native
// style shows; drawn with tokens only. Shown only while the content is taller than the view.
ScrollBar {
    id: control

    policy: ScrollBar.AlwaysOn
    visible: size < 1.0
    // A small gap between the handle and the frame's right edge.
    rightPadding: Theme.space.gutterSm

    contentItem: Rectangle {
        implicitWidth: Theme.size.scrollBarWidth
        implicitHeight: Theme.size.scrollBarWidth
        radius: Theme.radius.bar
        color: control.pressed
            ? Theme.color.onSurface
            : (control.hovered ? Theme.color.onSurfaceVariant : Theme.color.outline)
    }
}
