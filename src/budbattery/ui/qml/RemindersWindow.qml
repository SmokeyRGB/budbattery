import QtQuick
import QtQuick.Controls.Basic
import QtQuick.Effects
import Budbattery

// The Reminders window (change 09, design D3, D7 and D10; layout from the owner's mock
// design/settings/reminder_settings.html). It is created by RemindersWindowController. The app
// draws the frame like the popup (shadow margin, rounded surface, outline), its own title bar and
// the window has a fixed width and its height follows the content; Windows moves it
// (startSystemMove, through the controller). Closing hides it; the controller keeps the object.
Window {
    id: win

    required property var controller

    // Set from Python before each show: the work area, so the window fits inside it.
    property int maxHeight: 10000

    readonly property int shadowMargin: Theme.space.gutterXl
    // gutterSm above and below the buttons
    readonly property int titleBarHeight: Theme.size.headerHeight + 2 * Theme.space.gutterSm
    // The Flickable stops short of the rounded bottom corners, so content never pokes out of them.
    readonly property int bottomInset: Theme.radius.lg
    readonly property int contentHeight: titleBarHeight + body.implicitHeight
        + 2 * Theme.space.pageMargin + bottomInset + 2 * card.border.width
    // The smallest window: the title bar and one rule row.
    readonly property int minContentHeight: titleBarHeight + Theme.size.iconButton
        + 2 * Theme.space.gutterMd + bottomInset

    title: qsTr("Reminders — %1").arg(controller.deviceName)
    flags: Qt.Window | Qt.FramelessWindowHint | Qt.WindowMinimizeButtonHint
    color: "transparent"
    visible: false
    // Fixed width, no manual resizing: min == max, so Windows shows no resize cursor.
    readonly property int fixedWidth: Theme.size.remindersWindowWidth + 2 * shadowMargin
    width: fixedWidth
    minimumWidth: fixedWidth
    maximumWidth: fixedWidth
    // The height follows the content, within the work area.
    height: Math.min(win.contentHeight + 2 * win.shadowMargin, win.maxHeight)
    minimumHeight: minContentHeight + 2 * shadowMargin
    maximumHeight: Math.max(maxHeight, minimumHeight)

    onVisibleChanged: if (visible) root.forceActiveFocus()

    // Esc closes the open editor first, then the window.
    Shortcut {
        sequence: "Esc"
        onActivated: {
            if (win.controller.editorOpen)
                win.controller.cancelEdit()
            else
                win.close()
        }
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
                    id: titleIcon
                    anchors.verticalCenter: parent.verticalCenter
                    name: "notifications"
                    size: Theme.size.iconLg
                    color: Theme.color.primary
                }

                Text {
                    objectName: "titleBarTitle"
                    anchors.verticalCenter: parent.verticalCenter
                    width: parent.width - titleIcon.width - parent.spacing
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

                // Header: device, the two explanations
                Column {
                    width: parent.width
                    spacing: Theme.space.gutterSm

                    Row {
                        width: parent.width
                        spacing: Theme.space.gutterMd

                        Rectangle {
                            id: tile
                            anchors.verticalCenter: parent.verticalCenter
                            implicitWidth: Theme.size.iconButton + Theme.space.gutterMd
                            implicitHeight: implicitWidth
                            width: implicitWidth
                            height: implicitHeight
                            radius: Theme.radius.sm
                            color: Theme.color.primaryContainer

                            Icon {
                                anchors.centerIn: parent
                                name: "headphones"
                                size: Theme.size.iconLg
                                color: Theme.color.onPrimaryContainer
                            }
                        }

                        Column {
                            anchors.verticalCenter: parent.verticalCenter
                            width: parent.width - tile.width - parent.spacing

                            Text {
                                objectName: "headerTitle"
                                width: parent.width
                                elide: Text.ElideRight
                                text: win.title
                                color: Theme.color.onSurface
                                font.family: Theme.type.headlineLg.family
                                font.pixelSize: Theme.type.headlineLg.pixelSize
                                font.weight: Theme.type.headlineLg.weight
                                font.letterSpacing: Theme.type.headlineLg.letterSpacing
                                font.features: Theme.type.headlineLg.tabular ? { "tnum": 1 } : {}
                            }

                            Text {
                                objectName: "headerAppliesTo"
                                width: parent.width
                                wrapMode: Text.Wrap
                                text: qsTr("Applies only to this tracked device. Tracking another device switches this window.")
                                color: Theme.color.onSurfaceVariant
                                font.family: Theme.type.bodySm.family
                                font.pixelSize: Theme.type.bodySm.pixelSize
                                font.weight: Theme.type.bodySm.weight
                                font.letterSpacing: Theme.type.bodySm.letterSpacing
                                font.features: Theme.type.bodySm.tabular ? { "tnum": 1 } : {}
                            }
                        }
                    }

                    Rectangle {
                        width: parent.width
                        implicitHeight: note.implicitHeight + 2 * Theme.space.gutterSm
                        height: implicitHeight
                        radius: Theme.radius.sm
                        color: Theme.dark ? Theme.color.surfaceContainer : Theme.color.surfaceContainerLow
                        border.width: 1
                        border.color: Theme.color.outlineVariant

                        Text {
                            id: note
                            objectName: "headerNote"
                            x: Theme.space.gutterMd
                            y: Theme.space.gutterSm
                            width: parent.width - 2 * Theme.space.gutterMd
                            wrapMode: Text.Wrap
                            text: qsTr("A reminder comes once when the battery drops to a rule's level.")
                            color: Theme.color.onSurfaceVariant
                            font.family: Theme.type.bodyMd.family
                            font.pixelSize: Theme.type.bodyMd.pixelSize
                            font.weight: Theme.type.bodyMd.weight
                            font.letterSpacing: Theme.type.bodyMd.letterSpacing
                            font.features: Theme.type.bodyMd.tabular ? { "tnum": 1 } : {}
                        }
                    }
                }

                // Toolbar
                Item {
                    width: parent.width
                    height: addRuleButton.implicitHeight

                    Text {
                        anchors.left: parent.left
                        anchors.verticalCenter: parent.verticalCenter
                        text: qsTr("Rules")
                        color: Theme.color.onSurface
                        font.family: Theme.type.titleMd.family
                        font.pixelSize: Theme.type.titleMd.pixelSize
                        font.weight: Theme.type.titleMd.weight
                        font.letterSpacing: Theme.type.titleMd.letterSpacing
                        font.features: Theme.type.titleMd.tabular ? { "tnum": 1 } : {}
                    }

                    DialogButton {
                        id: addRuleButton
                        objectName: "addRuleButton"
                        anchors.right: parent.right
                        kind: "primary"
                        icon: "add"
                        text: qsTr("Add rule")
                        onClicked: win.controller.addRule()
                    }
                }

                // The service refused the last edit: it was not saved. Same look as an upload rejection.
                Rectangle {
                    objectName: "editNote"
                    visible: win.controller.note !== ""
                    width: parent.width
                    implicitHeight: noteRow.implicitHeight + 2 * Theme.space.gutterMd
                    height: implicitHeight
                    radius: Theme.radius.sm
                    color: Theme.color.criticalContainer

                    Row {
                        id: noteRow
                        x: Theme.space.gutterMd
                        y: Theme.space.gutterMd
                        width: parent.width - 2 * Theme.space.gutterMd
                        spacing: Theme.space.gutterSm

                        Icon {
                            id: noteIcon
                            name: "warning"
                            size: Theme.size.iconMd
                            color: Theme.color.onCriticalContainer
                        }

                        Text {
                            objectName: "editNoteText"
                            width: parent.width - noteIcon.width - parent.spacing
                            wrapMode: Text.Wrap
                            text: win.controller.note
                            color: Theme.color.onCriticalContainer
                            font.family: Theme.type.bodySm.family
                            font.pixelSize: Theme.type.bodySm.pixelSize
                            font.weight: Theme.type.bodySm.weight
                            font.letterSpacing: Theme.type.bodySm.letterSpacing
                            font.features: Theme.type.bodySm.tabular ? { "tnum": 1 } : {}
                        }
                    }
                }

                // The editor of a new rule
                Loader {
                    objectName: "newRuleEditor"
                    active: win.controller.editing === "new"
                    visible: active
                    width: parent.width
                    // No explicit height: a Loader with one forces it onto the editor and breaks
                    // the editor's own height binding (owner check 9.3); it takes the editor's.
                    sourceComponent: Component {
                        RuleEditor {
                            controller: win.controller
                        }
                    }
                }

                // The rules; an edited rule shows its editor in place of its row
                Rectangle {
                    objectName: "ruleList"
                    visible: !win.controller.empty
                    width: parent.width
                    implicitHeight: list.implicitHeight + 2
                    height: implicitHeight
                    radius: Theme.radius.md
                    color: Theme.color.surfaceContainerLowest
                    border.width: 1
                    border.color: Theme.color.outlineVariant

                    Column {
                        id: list
                        x: 1
                        y: 1
                        width: parent.width - 2

                        Repeater {
                            // Only the levels: a change of a row's content leaves the delegates, and an
                            // editor open in one of them, alone.
                            model: win.controller.rowLevels

                            Item {
                                id: entry
                                required property int modelData
                                required property int index
                                readonly property int level: modelData
                                readonly property var row: {
                                    const rows = win.controller.rows
                                    for (let i = 0; i < rows.length; ++i) {
                                        if (rows[i].level === entry.level)
                                            return rows[i]
                                    }
                                    return { level: entry.level, status: "healthy", actionsText: "", toneName: "", toneMissing: false }
                                }
                                readonly property bool editing: win.controller.editing === level

                                width: list.width
                                height: editing ? editorLoader.height + 2 * Theme.space.gutterMd : rule.height

                                Rectangle {
                                    visible: entry.index > 0
                                    width: parent.width
                                    height: 1
                                    color: Theme.color.outlineVariant
                                }

                                RuleRow {
                                    id: rule
                                    objectName: "ruleRow"
                                    visible: !entry.editing
                                    width: parent.width
                                    row: entry.row
                                    onEditClicked: win.controller.editRule(entry.level)
                                    onDeleteClicked: win.controller.deleteRule(entry.level)
                                }

                                Loader {
                                    id: editorLoader
                                    objectName: "ruleEditor"
                                    active: entry.editing
                                    x: Theme.space.gutterMd
                                    y: Theme.space.gutterMd
                                    width: parent.width - 2 * Theme.space.gutterMd
                                    // No explicit height (see the new-rule editor's Loader).
                                    sourceComponent: Component {
                                        RuleEditor {
                                            controller: win.controller
                                        }
                                    }
                                }
                            }
                        }
                    }
                }

                // No rules
                Rectangle {
                    objectName: "emptyState"
                    visible: win.controller.empty
                    width: parent.width
                    implicitHeight: empty.implicitHeight + 2 * Theme.space.gutterXl
                    height: implicitHeight
                    radius: Theme.radius.md
                    color: Theme.color.surfaceContainerLowest
                    border.width: 1
                    border.color: Theme.color.outlineVariant

                    Column {
                        id: empty
                        x: Theme.space.gutterXl
                        y: Theme.space.gutterXl
                        width: parent.width - 2 * Theme.space.gutterXl
                        spacing: Theme.space.gutterMd

                        Rectangle {
                            anchors.horizontalCenter: parent.horizontalCenter
                            implicitWidth: Theme.size.iconButton + Theme.space.gutterLg
                            implicitHeight: implicitWidth
                            width: implicitWidth
                            height: implicitHeight
                            radius: Theme.radius.full
                            color: Theme.color.surfaceContainer

                            Icon {
                                anchors.centerIn: parent
                                name: "notifications_off"
                                size: Theme.size.iconXl
                                color: Theme.color.onSurfaceVariant
                            }
                        }

                        Text {
                            objectName: "emptyTitle"
                            width: parent.width
                            horizontalAlignment: Text.AlignHCenter
                            wrapMode: Text.Wrap
                            text: qsTr("No rules for %1").arg(win.controller.deviceName)
                            color: Theme.color.onSurface
                            font.family: Theme.type.titleMd.family
                            font.pixelSize: Theme.type.titleMd.pixelSize
                            font.weight: Theme.type.titleMd.weight
                            font.letterSpacing: Theme.type.titleMd.letterSpacing
                            font.features: Theme.type.titleMd.tabular ? { "tnum": 1 } : {}
                        }

                        Text {
                            objectName: "emptyText"
                            width: parent.width
                            horizontalAlignment: Text.AlignHCenter
                            wrapMode: Text.Wrap
                            text: qsTr("Add a rule to get a quiet reminder when the battery drops to a level you care about.")
                            color: Theme.color.onSurfaceVariant
                            font.family: Theme.type.bodyMd.family
                            font.pixelSize: Theme.type.bodyMd.pixelSize
                            font.weight: Theme.type.bodyMd.weight
                            font.letterSpacing: Theme.type.bodyMd.letterSpacing
                            font.features: Theme.type.bodyMd.tabular ? { "tnum": 1 } : {}
                        }

                        DialogButton {
                            objectName: "emptyAddButton"
                            anchors.horizontalCenter: parent.horizontalCenter
                            kind: "primary"
                            icon: "add"
                            text: qsTr("Add rule")
                            onClicked: win.controller.addRule()
                        }
                    }
                }
            }
        }
    }
}
