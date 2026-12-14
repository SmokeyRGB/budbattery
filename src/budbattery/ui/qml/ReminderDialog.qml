import QtQuick
import QtQuick.Effects
import QtQuick.Layouts
import Budbattery

// The reminder dialog (change 08, design D5 and D6; layout from the owner's mock
// design/reminder_modal_dialog/reminder_modal_dialog.html). It is created by
// ReminderDialogController and appears without taking the keyboard focus; a press anywhere asks
// the controller to let it take the focus, so Tab, Enter, Space and Esc work after a click.
Window {
    id: dialog

    required property var controller

    readonly property int shadowMargin: Theme.space.gutterXl
    readonly property string status: controller.status
    readonly property string statusOn: "on" + status.charAt(0).toUpperCase() + status.slice(1)

    flags: Qt.Tool | Qt.FramelessWindowHint | Qt.NoDropShadowWindowHint
        | Qt.WindowStaysOnTopHint | Qt.WindowDoesNotAcceptFocus
    color: "transparent"
    visible: false
    width: Theme.size.popupCardWidth + 2 * shadowMargin
    height: column.implicitHeight + 2 * Theme.space.gutterXl + 2 * shadowMargin

    // Alt+F4 or a close request answers "Got it".
    onClosing: (close) => {
        close.accepted = true
        controller.gotIt()
    }

    // After a click the window is active: park the focus on an inert item, so no button is
    // pressed by a stray Enter and Tab starts at the first button.
    onActiveChanged: if (active) slide.forceActiveFocus()
    onVisibleChanged: if (visible) slide.forceActiveFocus()

    Shortcut {
        sequence: "Esc"
        onActivated: {
            if (dialog.controller.choosing)
                dialog.controller.back()
            else
                dialog.controller.gotIt()
        }
    }

    Item {
        id: slide
        focus: true
        anchors.fill: parent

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
            anchors.margins: dialog.shadowMargin
            radius: Theme.radius.md
            color: Theme.dark ? Theme.color.surfaceContainerLow : Theme.color.surfaceContainerLowest
            border.width: 1
            border.color: Theme.color.outlineVariant

            Column {
                id: column
                x: Theme.space.gutterXl
                y: Theme.space.gutterXl
                width: parent.width - 2 * Theme.space.gutterXl
                spacing: Theme.space.gutterLg

                // Header: device tile and name, reminder text, the level
                RowLayout {
                    width: parent.width
                    spacing: Theme.space.gutterMd

                    Rectangle {
                        Layout.alignment: Qt.AlignVCenter
                        implicitWidth: Theme.size.iconButton + Theme.space.gutterMd
                        implicitHeight: implicitWidth
                        radius: Theme.radius.md
                        color: Theme.color[dialog.status + "Container"]

                        Icon {
                            anchors.centerIn: parent
                            name: "headphones"
                            size: Theme.size.iconXl
                            color: Theme.color[dialog.statusOn + "Container"]
                        }
                    }

                    Column {
                        Layout.fillWidth: true
                        Layout.alignment: Qt.AlignVCenter

                        Text {
                            objectName: "deviceName"
                            width: parent.width
                            elide: Text.ElideRight
                            text: dialog.controller.deviceName
                            color: Theme.color.onSurface
                            font.family: Theme.type.titleMd.family
                            font.pixelSize: Theme.type.titleMd.pixelSize
                            font.weight: Theme.type.titleMd.weight
                            font.letterSpacing: Theme.type.titleMd.letterSpacing
                            font.features: Theme.type.titleMd.tabular ? { "tnum": 1 } : {}
                        }

                        Text {
                            objectName: "reminderText"
                            width: parent.width
                            elide: Text.ElideRight
                            text: dialog.controller.reminderText
                            color: Theme.color.onSurfaceVariant
                            font.family: Theme.type.monoSm.family
                            font.pixelSize: Theme.type.monoSm.pixelSize
                            font.weight: Theme.type.monoSm.weight
                            font.letterSpacing: Theme.type.monoSm.letterSpacing
                            font.features: Theme.type.monoSm.tabular ? { "tnum": 1 } : {}
                        }
                    }

                    Text {
                        objectName: "levelText"
                        Layout.alignment: Qt.AlignVCenter
                        text: dialog.controller.levelText
                        color: Theme.color[dialog.status]
                        font.family: Theme.type.displayHeroMobile.family
                        font.pixelSize: Theme.type.displayHeroMobile.pixelSize
                        font.weight: Theme.type.displayHeroMobile.weight
                        font.letterSpacing: Theme.type.displayHeroMobile.letterSpacing
                        font.features: Theme.type.displayHeroMobile.tabular ? { "tnum": 1 } : {}
                    }
                }

                BatteryBar {
                    width: parent.width
                    level: dialog.controller.level
                    status: dialog.status
                }

                // Step 1: Remind again, Got it
                RowLayout {
                    id: firstStep
                    objectName: "firstStep"
                    visible: !dialog.controller.choosing
                    width: parent.width
                    spacing: Theme.space.gutterSm

                    DialogButton {
                        objectName: "remindAgainButton"
                        visible: dialog.controller.offerMinutes
                        Layout.fillWidth: true
                        kind: "secondary"
                        text: qsTr("Remind again")
                        onClicked: dialog.controller.openChoices()
                    }

                    DialogButton {
                        objectName: "gotItButton"
                        Layout.fillWidth: !dialog.controller.offerMinutes
                        kind: "primary"
                        text: qsTr("Got it")
                        onClicked: dialog.controller.gotIt()
                    }
                }

                // Step 2: the mode switch, the choices, back
                RowLayout {
                    id: secondStep
                    objectName: "secondStep"
                    visible: dialog.controller.choosing
                    width: parent.width
                    spacing: Theme.space.gutterXs

                    Row {
                        visible: dialog.controller.showModeSwitch
                        spacing: Theme.space.gutterXs

                        DialogButton {
                            objectName: "minutesMode"
                            kind: "segment"
                            icon: "schedule"
                            selected: dialog.controller.mode === "minutes"
                            Accessible.name: qsTr("Minutes")
                            onClicked: dialog.controller.setMode("minutes")
                        }

                        DialogButton {
                            objectName: "levelsMode"
                            kind: "segment"
                            enabled: dialog.controller.levelsOffered
                            text: qsTr("%")
                            selected: dialog.controller.mode === "levels"
                            Accessible.name: qsTr("Battery level")
                            onClicked: dialog.controller.setMode("levels")
                        }
                    }

                    RowLayout {
                        Layout.fillWidth: true
                        spacing: Theme.space.gutterXs

                        Repeater {
                            model: dialog.controller.mode === "minutes"
                                ? dialog.controller.minuteChoices
                                : dialog.controller.levelChoices

                            DialogButton {
                                required property var modelData
                                objectName: "choice"
                                Layout.fillWidth: true
                                Layout.preferredWidth: 1
                                Layout.minimumWidth: 0
                                kind: "option"
                                // Short minute labels ("10m") fit five choices in one row (owner, 2026-12-14);
                                // screen readers get the full unit.
                                text: dialog.controller.mode === "minutes"
                                    ? qsTr("%1m").arg(modelData)
                                    : qsTr("%1%").arg(modelData)
                                Accessible.name: dialog.controller.mode === "minutes"
                                    ? qsTr("%n min", "", modelData)
                                    : text
                                onClicked: {
                                    if (dialog.controller.mode === "minutes")
                                        dialog.controller.chooseMinutes(modelData)
                                    else
                                        dialog.controller.chooseLevel(modelData)
                                }
                            }
                        }
                    }

                    DialogButton {
                        objectName: "backButton"
                        kind: "ghost"
                        text: qsTr("×")
                        Accessible.name: qsTr("Back")
                        onClicked: dialog.controller.back()
                    }
                }
            }
        }

        // A press anywhere lets the dialog take the keyboard focus. The handler only observes: it
        // takes no grab, so the buttons below still get their clicks.
        TapHandler {
            onPressedChanged: if (pressed) dialog.controller.activateForKeyboard()
        }
    }
}
