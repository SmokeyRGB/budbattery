import QtQuick
import QtQuick.Controls
import QtQuick.Effects
import Budbattery

// The tray popup (design D3, D4, D8). Window flags, shadow shape and close sequence come from the
// approved spike (change 00).
Window {
    id: popup

    readonly property int cardWidth: Theme.size.popupCardWidth
    readonly property int shadowMargin: Theme.space.gutterXl

    // Set from Python before each open: tallest window that fits the work area.
    property int maxHeight: 10000
    property bool connectedExpanded: true
    property bool notConnectedExpanded: false
    property double shownAt: 0
    property string hideReason: "other"  // why the last dismissal started: "esc", "focus", "other"
    readonly property bool closing: hideLater.running  // fading out, not yet hidden

    // Everything in the column except the list, so the list gets the remaining height.
    readonly property real fixedHeight: {
        let h = 0
        let n = 0
        for (let i = 0; i < column.children.length; i++) {
            const c = column.children[i]
            if (c === listView || !c.visible)
                continue
            h += c.height
            n++
        }
        if (listView.visible)
            n++
        return h + Math.max(0, n - 1) * column.spacing
    }

    flags: Qt.FramelessWindowHint | Qt.Tool | Qt.NoDropShadowWindowHint | Qt.WindowStaysOnTopHint
    color: "transparent"
    visible: false
    width: cardWidth + 2 * shadowMargin
    height: Math.min(column.implicitHeight + 2 * Theme.space.pageMargin + 2 * shadowMargin, maxHeight)

    function resetCollapse() {
        connectedExpanded = true
        notConnectedExpanded = !Popup.view.anyConnected
    }

    // Closing in two steps: make the content transparent, then hide once that frame is on
    // screen (see the spike's notes: a stale frame can flash on the next show otherwise).
    onActiveChanged: if (!active) deactivated()

    Shortcut {
        sequence: "Esc"
        onActivated: popup.dismiss("esc")
    }

    // The second mouse-down of a double click on the tray icon takes the focus away before
    // Windows reports the DoubleClick. Within the double-click interval the dismissal waits,
    // so `keepOpen()` can cancel it.
    function deactivated() {
        const left = Qt.styleHints.mouseDoubleClickInterval - (Date.now() - shownAt)
        if (visible && left > 0) {
            deferredDismiss.interval = left
            deferredDismiss.restart()
        } else {
            dismiss("focus")
        }
    }

    property int keepOpenCount: 0  // only read by tests

    function keepOpen() {
        keepOpenCount++
        deferredDismiss.stop()
        if (visible && !hideLater.running)
            popup.requestActivate()
    }

    Timer {
        id: deferredDismiss
        objectName: "deferredDismiss"
        onTriggered: if (!popup.active) popup.dismiss("focus")
    }

    Timer {
        id: hideLater
        interval: 100  // several frames at 60 Hz
        onTriggered: {
            popup.hide()
            Popup.dismissed()
        }
    }

    function dismiss(reason) {
        if (!visible || hideLater.running)
            return
        hideReason = reason
        if (reason === "focus")
            Popup.focusLost()
        enter.stop()
        slide.opacity = 0
        hideLater.restart()
    }

    function show_at(x, y) {
        hideLater.stop()
        deferredDismiss.stop()
        shownAt = Date.now()
        popup.x = x
        popup.y = y
        slide.opacity = 0
        slide.y = Theme.size.popupEnterOffset
        // Focus an inert item so no button keeps the focus from the last open (a stray Enter
        // must not press Quit). Tab then starts at Refresh.
        slide.forceActiveFocus()
        popup.show()
        popup.requestActivate()
        enter.restart()
        Popup.shown()
    }

    ParallelAnimation {
        id: enter
        NumberAnimation {
            target: slide
            property: "opacity"
            from: 0
            to: 1
            duration: Theme.motion.popupEnter.duration
            easing.type: Easing.BezierSpline
            easing.bezierCurve: Theme.motion.popupEnter.bezier.concat([1, 1])
        }
        NumberAnimation {
            target: slide
            property: "y"
            from: Theme.size.popupEnterOffset
            to: 0
            duration: Theme.motion.popupEnter.duration
            easing.type: Easing.BezierSpline
            easing.bezierCurve: Theme.motion.popupEnter.bezier.concat([1, 1])
        }
    }

    Item {
        id: slide
        focus: true
        width: parent.width
        height: parent.height

        // Shadow from a separate shape; a layer on the card would blur its text at 125/150%.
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
            anchors.fill: parent
            anchors.margins: popup.shadowMargin
            radius: Theme.radius.md
            color: Theme.dark ? Theme.color.surfaceContainerLow : Theme.color.surfaceContainerLowest
            border.width: 1
            border.color: Theme.color.outlineVariant

            Column {
                id: column
                x: Theme.space.pageMargin
                y: Theme.space.pageMargin
                width: parent.width - 2 * Theme.space.pageMargin
                spacing: Theme.space.gutterLg

                // 1. Header
                Item {
                    width: parent.width
                    height: Theme.size.headerHeight

                    Row {
                        anchors.left: parent.left
                        anchors.verticalCenter: parent.verticalCenter
                        spacing: Theme.space.gutterSm

                        Icon {
                            anchors.verticalCenter: parent.verticalCenter
                            name: "bluetooth_connected"
                            size: Theme.size.iconLg
                            color: Theme.color.primary
                        }

                        Text {
                            anchors.verticalCenter: parent.verticalCenter
                            text: qsTr("budbattery")
                            color: Theme.color.onSurface
                            font.family: Theme.type.titleMd.family
                            font.pixelSize: Theme.type.titleMd.pixelSize
                            font.weight: Theme.type.titleMd.weight
                            font.letterSpacing: Theme.type.titleMd.letterSpacing
                            font.features: Theme.type.titleMd.tabular ? { "tnum": 1 } : {}
                        }
                    }

                    Row {
                        anchors.right: parent.right
                        anchors.verticalCenter: parent.verticalCenter
                        spacing: Theme.space.gutterXs

                        IconButton {
                            id: refreshButton
                            icon: "refresh"
                            Accessible.name: qsTr("Refresh battery")
                            onClicked: Popup.refresh()
                        }

                        IconButton {
                            id: settingsButton
                            objectName: "settingsButton"
                            icon: "settings"
                            Accessible.name: qsTr("Settings")
                            onClicked: Popup.settings()
                        }
                    }
                }

                // 2. Looking / error
                Text {
                    visible: Popup.view.kind === "looking"
                    width: parent.width
                    height: visible ? implicitHeight : 0
                    text: qsTr("Looking for devices…")
                    color: Theme.color.onSurfaceVariant
                    font.family: Theme.type.bodyMd.family
                    font.pixelSize: Theme.type.bodyMd.pixelSize
                    font.weight: Theme.type.bodyMd.weight
                    font.letterSpacing: Theme.type.bodyMd.letterSpacing
                    font.features: Theme.type.bodyMd.tabular ? { "tnum": 1 } : {}
                }

                Column {
                    visible: Popup.view.errorBanner !== ""
                    width: parent.width
                    spacing: Theme.space.gutterXs

                    Row {
                        spacing: Theme.space.gutterSm

                        Icon {
                            anchors.verticalCenter: parent.verticalCenter
                            name: "error"
                            size: Theme.size.iconMd
                            color: Theme.color.error
                        }

                        Text {
                            anchors.verticalCenter: parent.verticalCenter
                            text: Popup.view.errorBanner
                            color: Theme.color.error
                            font.family: Theme.type.labelLg.family
                            font.pixelSize: Theme.type.labelLg.pixelSize
                            font.weight: Theme.type.labelLg.weight
                            font.letterSpacing: Theme.type.labelLg.letterSpacing
                            font.features: Theme.type.labelLg.tabular ? { "tnum": 1 } : {}
                        }
                    }

                    Text {
                        visible: Popup.view.errorDetail !== ""
                        width: parent.width
                        wrapMode: Text.Wrap
                        text: Popup.view.errorDetail
                        color: Theme.color.onSurfaceVariant
                        font.family: Theme.type.bodySm.family
                        font.pixelSize: Theme.type.bodySm.pixelSize
                        font.weight: Theme.type.bodySm.weight
                        font.letterSpacing: Theme.type.bodySm.letterSpacing
                        font.features: Theme.type.bodySm.tabular ? { "tnum": 1 } : {}
                    }
                }

                // 3. Card
                Card {
                    visible: Popup.view.card !== null && Popup.view.card !== undefined
                    width: parent.width
                    card: Popup.view.card
                }

                // 4. Device list
                Flickable {
                    id: listView
                    objectName: "deviceList"
                    visible: Popup.view.showList
                    width: parent.width
                    implicitHeight: list.implicitHeight
                    height: Math.max(0, Math.min(implicitHeight,
                        popup.maxHeight - 2 * popup.shadowMargin - 2 * Theme.space.pageMargin
                        - popup.fixedHeight))
                    contentWidth: width
                    contentHeight: list.implicitHeight
                    clip: true
                    boundsBehavior: Flickable.StopAtBounds
                    ScrollBar.vertical: ScrollBar {}

                    // Scroll so that `item` (a focused subgroup header) is fully inside the viewport.
                    function ensureVisible(item) {
                        const top = item.mapToItem(contentItem, 0, 0).y
                        const bottom = top + item.height
                        let y = contentY
                        if (top < y)
                            y = top
                        else if (bottom > y + height)
                            y = bottom - height
                        contentY = Math.max(0, Math.min(y, contentHeight - height))
                    }

                    Column {
                        id: list
                        width: listView.width
                        spacing: Theme.space.gutterSm

                        Text {
                            objectName: "listHeading"
                            width: parent.width
                            text: Popup.view.listHeading
                            color: Theme.color.onSurfaceVariant
                            font.family: Theme.type.labelSm.family
                            font.pixelSize: Theme.type.labelSm.pixelSize
                            font.weight: Theme.type.labelSm.weight
                            font.letterSpacing: Theme.type.labelSm.letterSpacing
                            font.features: Theme.type.labelSm.tabular ? { "tnum": 1 } : {}
                        }

                        SubgroupHeader {
                            width: parent.width
                            text: qsTr("Connected")
                            expanded: popup.connectedExpanded
                            onToggled: popup.connectedExpanded = !popup.connectedExpanded
                            onActiveFocusChanged: if (activeFocus) listView.ensureVisible(this)
                        }

                        Column {
                            visible: popup.connectedExpanded
                            width: parent.width
                            spacing: Theme.space.gutterSm

                            Text {
                                visible: Popup.connectedCount === 0
                                width: parent.width
                                text: Popup.view.noConnectedText
                                color: Theme.color.onSurfaceVariant
                                font.family: Theme.type.bodySm.family
                                font.pixelSize: Theme.type.bodySm.pixelSize
                                font.weight: Theme.type.bodySm.weight
                                font.letterSpacing: Theme.type.bodySm.letterSpacing
                                font.features: Theme.type.bodySm.tabular ? { "tnum": 1 } : {}
                            }

                            // The model is a count, so a tick changes the delegates' text but never
                            // recreates them (that would reset the list's scroll position).
                            Repeater {
                                model: Popup.connectedCount
                                DeviceRow {
                                    required property int index
                                    width: parent.width
                                    row: Popup.view.connectedRows[index]
                                    onActivated: (mac) => Popup.track(mac)
                                    onActiveFocusChanged: if (activeFocus) listView.ensureVisible(this)
                                }
                            }
                        }

                        SubgroupHeader {
                            visible: Popup.notConnectedCount > 0
                            width: parent.width
                            text: qsTr("Not connected")
                            expanded: popup.notConnectedExpanded
                            onToggled: popup.notConnectedExpanded = !popup.notConnectedExpanded
                            onActiveFocusChanged: if (activeFocus) listView.ensureVisible(this)
                        }

                        Column {
                            visible: popup.notConnectedExpanded && Popup.notConnectedCount > 0
                            width: parent.width
                            spacing: Theme.space.gutterSm

                            Repeater {
                                model: Popup.notConnectedCount
                                DeviceRow {
                                    required property int index
                                    width: parent.width
                                    row: Popup.view.notConnectedRows[index]
                                    onActivated: (mac) => Popup.track(mac)
                                    onActiveFocusChanged: if (activeFocus) listView.ensureVisible(this)
                                }
                            }
                        }
                    }
                }

                // 5. Footer
                Item {
                    width: parent.width
                    height: Theme.size.footerHeight

                    Text {
                        anchors.left: parent.left
                        anchors.verticalCenter: parent.verticalCenter
                        text: Popup.view.footerText
                        color: Theme.color.onSurfaceVariant
                        font.family: Theme.type.bodySm.family
                        font.pixelSize: Theme.type.bodySm.pixelSize
                        font.weight: Theme.type.bodySm.weight
                        font.letterSpacing: Theme.type.bodySm.letterSpacing
                        font.features: Theme.type.bodySm.tabular ? { "tnum": 1 } : {}
                    }

                    IconButton {
                        anchors.right: parent.right
                        anchors.verticalCenter: parent.verticalCenter
                        text: qsTr("Quit budbattery")
                        onClicked: Popup.quit()
                    }
                }
            }
        }
    }
}
