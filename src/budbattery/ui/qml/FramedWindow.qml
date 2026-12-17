import QtQuick
import QtQuick.Controls.Basic
import QtQuick.Effects
import Budbattery

// The frame of the app's ordinary windows (change 10, design D7; moved out of the Reminders window,
// change 09 design D3, D7 and D10). The app draws it like the popup: shadow margin, rounded surface,
// outline, its own title bar (icon, title, minimize, close) and a scrolling body. The window has a
// fixed width and its height follows the body, within `maxHeight`; Windows moves it (startSystemMove,
// through the controller). The content goes in the default property: it is laid out in a column.
// The controller (FramedWindowController) is passed in as `controller`; Esc calls its `escape()`.
Window {
    id: win

    required property var controller

    // The icon in the title bar (a name from assets/icons) and the width of the card in px.
    property string titleIcon: "headphones"
    property int contentWidth: 0
    // Set from Python before each show: the work area, so the window fits inside it.
    property int maxHeight: 10000

    // The window's content: laid out in a column inside the scrolling body.
    default property alias content: body.data

    readonly property int shadowMargin: Theme.space.gutterXl
    // gutterSm above and below the buttons
    readonly property int titleBarHeight: Theme.size.headerHeight + 2 * Theme.space.gutterSm
    // The Flickable stops short of the rounded bottom corners, so content never pokes out of them.
    readonly property int bottomInset: Theme.radius.lg
    readonly property int contentHeight: titleBarHeight + body.implicitHeight
        + 2 * Theme.space.pageMargin + bottomInset + 2 * card.border.width
    // The smallest window: the title bar and one row of controls.
    readonly property int minContentHeight: titleBarHeight + Theme.size.iconButton
        + 2 * Theme.space.gutterMd + bottomInset

    flags: Qt.Window | Qt.FramelessWindowHint | Qt.WindowMinimizeButtonHint
    color: "transparent"
    visible: false
    // Fixed width, no manual resizing: min == max, so Windows shows no resize cursor.
    readonly property int fixedWidth: contentWidth + 2 * shadowMargin
    width: fixedWidth
    minimumWidth: fixedWidth
    maximumWidth: fixedWidth
    // The height follows the content, within the work area.
    height: Math.min(win.contentHeight + 2 * win.shadowMargin, win.maxHeight)
    minimumHeight: minContentHeight + 2 * shadowMargin
    maximumHeight: Math.max(maxHeight, minimumHeight)

    onVisibleChanged: if (visible) root.forceActiveFocus()

    // What Esc does is the controller's decision (Reminders: the open editor first, then the window).
    Shortcut {
        sequence: "Esc"
        onActivated: win.controller.escape()
    }

    // Keep the focused control inside the visible part of the content.
    onActiveFocusItemChanged: {
        const item = activeFocusItem
        if (!item)
            return
        let p = item
        while (p && p !== flick.contentItem)
            p = p.parent
        if (!p)
            return
        const top = item.mapToItem(flick.contentItem, 0, 0).y
        const bottom = top + item.height
        let y = flick.contentY
        if (top < y)
            y = top
        else if (bottom > y + flick.height)
            y = bottom - flick.height
        flick.contentY = Math.max(0, Math.min(y, flick.contentHeight - flick.height))
    }

    Item {
        id: root
        anchors.fill: parent
        focus: true

        // Shadow from a separate shape, as in the popup: a layer on the card would blur its text.
        Rectangle {
            anchors.fill: card
            radius: card.radius
            color: card.color

            layer.enabled: true
            layer.effect: MultiEffect {
                autoPaddingEnabled: true
                shadowEnabled: true
                shadowBlur: 1.0
                shadowVerticalOffset: Theme.size.shadowOffsetY
                shadowOpacity: Theme.dark ? Theme.size.shadowOpacityDark : Theme.size.shadowOpacityLight
                shadowColor: Theme.shadowColor
            }
        }

        Rectangle {
            id: card
            objectName: "frame"
            anchors.fill: parent
            anchors.margins: win.shadowMargin
            radius: Theme.radius.lg
            color: Theme.color.surface
            border.width: 1
            border.color: Theme.color.outlineVariant
        }

        // Title bar: a press on it moves the window (Windows snaps it); no maximize.
        Item {
            id: titleBar
            objectName: "titleBar"
            x: card.x + 1
            y: card.y + 1
            width: card.width - 2
            height: win.titleBarHeight

            MouseArea {
                objectName: "titleBarDrag"
                anchors.fill: parent
                onPressed: win.controller.startMove()
            }

            Row {
                anchors.left: parent.left
                anchors.leftMargin: Theme.space.gutterMd
                anchors.right: windowButtons.left
                anchors.rightMargin: Theme.space.gutterSm
                anchors.verticalCenter: parent.verticalCenter
                spacing: Theme.space.gutterSm

                Icon {
                    id: titleIconItem
                    anchors.verticalCenter: parent.verticalCenter
                    name: win.titleIcon
                    size: Theme.size.iconLg
                    color: Theme.color.primary
                }

                Text {
                    objectName: "titleBarTitle"
                    anchors.verticalCenter: parent.verticalCenter
                    width: parent.width - titleIconItem.width - parent.spacing
                    elide: Text.ElideRight
                    text: win.title
                    color: Theme.color.onSurface
                    font.family: Theme.type.titleMd.family
                    font.pixelSize: Theme.type.titleMd.pixelSize
                    font.weight: Theme.type.titleMd.weight
                    font.letterSpacing: Theme.type.titleMd.letterSpacing
                    font.features: Theme.type.titleMd.tabular ? { "tnum": 1 } : {}
                }
            }

            Row {
                id: windowButtons
                anchors.right: parent.right
                anchors.rightMargin: Theme.space.gutterSm
                anchors.verticalCenter: parent.verticalCenter

                IconButton {
                    objectName: "minimizeButton"
                    icon: "minimize"
                    Accessible.name: qsTr("Minimize")
                    onClicked: win.controller.minimize()
                }

                IconButton {
                    objectName: "closeButton"
                    icon: "close"
                    Accessible.name: qsTr("Close")
                    onClicked: win.close()
                }
            }
        }

        Flickable {
            id: flick
            objectName: "scroll"
            anchors.top: titleBar.bottom
            anchors.left: card.left
            anchors.right: card.right
            anchors.bottom: card.bottom
            anchors.bottomMargin: win.bottomInset
            contentWidth: width
            contentHeight: body.implicitHeight + 2 * Theme.space.pageMargin
            clip: true
            boundsBehavior: Flickable.StopAtBounds
            ScrollBar.vertical: ThemedScrollBar {
                objectName: "scrollBar"
            }

            Column {
                id: body
                x: Theme.space.pageMargin
                y: Theme.space.pageMargin
                width: flick.width - 2 * Theme.space.pageMargin
                spacing: Theme.space.gutterLg
            }
        }
    }
}
