import QtQuick
import QtQuick.Layouts
import Budbattery

// The inline rule editor of the Reminders window (change 09, design D3, D4, D7). All state lives
// in the controller; this item only shows it and forwards the input.
Rectangle {
    id: root

    required property var controller
    readonly property bool isNew: controller.editing === "new"

    implicitHeight: column.implicitHeight + 2 * Theme.space.gutterLg
    height: implicitHeight
    radius: Theme.radius.md
    color: Theme.color.surfaceContainerLowest
    border.width: Theme.focus.width
    border.color: Theme.color.primary

    Component.onCompleted: levelInput.forceActiveFocus()

    Column {
        id: column
        x: Theme.space.gutterLg
        y: Theme.space.gutterLg
        width: parent.width - 2 * Theme.space.gutterLg
        spacing: Theme.space.gutterLg

        // Heading and the level as a status badge
        Column {
            width: parent.width
            spacing: Theme.space.gutterSm

            Item {
                width: parent.width
                height: Math.max(heading.implicitHeight, badge.implicitHeight)

                Text {
                    id: heading
                    objectName: "editorHeading"
                    anchors.left: parent.left
                    anchors.verticalCenter: parent.verticalCenter
                    text: root.isNew ? qsTr("Add rule") : qsTr("Edit rule")
                    color: Theme.color.onSurface
                    font.family: Theme.type.titleMd.family
                    font.pixelSize: Theme.type.titleMd.pixelSize
                    font.weight: Theme.type.titleMd.weight
                    font.letterSpacing: Theme.type.titleMd.letterSpacing
                    font.features: Theme.type.titleMd.tabular ? { "tnum": 1 } : {}
                }

                Rectangle {
                    id: badge
                    anchors.right: parent.right
                    anchors.verticalCenter: parent.verticalCenter
                    implicitWidth: badgeText.implicitWidth + 2 * Theme.space.gutterSm
                    implicitHeight: badgeText.implicitHeight + 2 * Theme.space.gutterXs
                    width: implicitWidth
                    height: implicitHeight
                    radius: Theme.radius.bar
                    color: Theme.color[root.controller.levelStatus + "Container"]

                    Text {
                        id: badgeText
                        objectName: "levelBadge"
                        anchors.centerIn: parent
                        text: root.controller.levelBadge
                        color: Theme.color["on" + root.controller.levelStatus.charAt(0).toUpperCase()
                            + root.controller.levelStatus.slice(1) + "Container"]
                        font.family: Theme.type.monoSm.family
                        font.pixelSize: Theme.type.monoSm.pixelSize
                        font.weight: Theme.type.monoSm.weight
                        font.letterSpacing: Theme.type.monoSm.letterSpacing
                        font.features: { "tnum": 1 }
                    }
                }
            }

            Rectangle {
                width: parent.width
                height: 1
                color: Theme.color.outlineVariant
            }
        }

        // Level
        Column {
            width: parent.width
            spacing: Theme.space.gutterXs

            Text {
                text: qsTr("Battery level (1–99%)")
                color: Theme.color.onSurface
                font.family: Theme.type.labelLg.family
                font.pixelSize: Theme.type.labelLg.pixelSize
                font.weight: Theme.type.labelLg.weight
                font.letterSpacing: Theme.type.labelLg.letterSpacing
                font.features: Theme.type.labelLg.tabular ? { "tnum": 1 } : {}
            }

            Rectangle {
                id: stepper
                implicitWidth: stepperRow.implicitWidth + 2
                implicitHeight: Theme.size.iconButton + 2
                width: implicitWidth
                height: implicitHeight
                radius: Theme.radius.sm
                color: Theme.dark ? Theme.color.surfaceContainer : Theme.color.surfaceContainerLow
                border.width: levelInput.activeFocus ? Theme.focus.width : 1
                border.color: levelInput.activeFocus ? Theme.focus.color : Theme.color.outlineVariant

                Row {
                    id: stepperRow
                    anchors.centerIn: parent
                    spacing: Theme.space.gutterXs

                    IconButton {
                        objectName: "decreaseButton"
                        icon: "remove"
                        Accessible.name: qsTr("Decrease battery level")
                        onClicked: root.controller.stepLevel(-1)
                    }

                    Row {
                        anchors.verticalCenter: parent.verticalCenter
                        spacing: 0

                        TextInput {
                            id: levelInput
                            objectName: "levelInput"
                            width: Theme.size.levelFieldWidth - 2 * Theme.space.gutterLg
                            anchors.verticalCenter: parent.verticalCenter
                            horizontalAlignment: TextInput.AlignRight
                            activeFocusOnTab: true
                            selectByMouse: true
                            maximumLength: 2
                            inputMethodHints: Qt.ImhDigitsOnly
                            validator: IntValidator { bottom: 0; top: 99 }  // 0 is typed, then checked (spec "Level out of range")
                            text: root.controller.levelText
                            onTextEdited: root.controller.setLevelText(text)
                            Accessible.name: qsTr("Battery level")
                            color: Theme.color.onSurface
                            selectionColor: Theme.color.primary
                            selectedTextColor: Theme.color.onPrimary
                            font.family: Theme.type.titleMd.family
                            font.pixelSize: Theme.type.titleMd.pixelSize
                            font.weight: Theme.type.titleMd.weight
                            font.letterSpacing: Theme.type.titleMd.letterSpacing
                            font.features: { "tnum": 1 }
                        }

                        Text {
                            anchors.verticalCenter: parent.verticalCenter
                            text: qsTr("%")
                            color: Theme.color.onSurfaceVariant
                            font.family: Theme.type.titleMd.family
                            font.pixelSize: Theme.type.titleMd.pixelSize
                            font.weight: Theme.type.titleMd.weight
                            font.letterSpacing: Theme.type.titleMd.letterSpacing
                        }
                    }

                    IconButton {
                        objectName: "increaseButton"
                        icon: "add"
                        Accessible.name: qsTr("Increase battery level")
                        onClicked: root.controller.stepLevel(1)
                    }
                }
            }
        }

        // Actions
        Column {
            width: parent.width
            spacing: Theme.space.gutterXs

            Text {
                text: qsTr("Actions (at least one)")
                color: Theme.color.onSurface
                font.family: Theme.type.labelLg.family
                font.pixelSize: Theme.type.labelLg.pixelSize
                font.weight: Theme.type.labelLg.weight
                font.letterSpacing: Theme.type.labelLg.letterSpacing
                font.features: Theme.type.labelLg.tabular ? { "tnum": 1 } : {}
            }

            Flow {
                width: parent.width
                spacing: Theme.space.gutterSm

                Chip {
                    objectName: "toneChip"
                    icon: "volume_up"
                    text: qsTr("Tone")
                    checked: root.controller.toneAction
                    onClicked: root.controller.toggleAction("tone")
                }

                Chip {
                    objectName: "dialogChip"
                    icon: "dialogs"
                    text: qsTr("Dialog")
                    checked: root.controller.dialogAction
                    onClicked: root.controller.toggleAction("dialog")
                }

                Chip {
                    objectName: "toastChip"
                    icon: "notifications"
                    text: qsTr("Toast")
                    checked: root.controller.toastAction
                    onClicked: root.controller.toggleAction("toast")
                }
            }
        }

        // The failing check
        Row {
            objectName: "editorError"
            visible: root.controller.error !== ""
            width: parent.width
            spacing: Theme.space.gutterSm

            Icon {
                id: errorIcon
                anchors.verticalCenter: parent.verticalCenter
                name: "error"
                size: Theme.size.iconMd
                color: Theme.color.error
            }

            Text {
                objectName: "editorErrorText"
                anchors.verticalCenter: parent.verticalCenter
                width: parent.width - errorIcon.width - parent.spacing
                wrapMode: Text.Wrap
                text: root.controller.error
                color: Theme.color.error
                font.family: Theme.type.bodySm.family
                font.pixelSize: Theme.type.bodySm.pixelSize
                font.weight: Theme.type.bodySm.weight
                font.letterSpacing: Theme.type.bodySm.letterSpacing
                font.features: Theme.type.bodySm.tabular ? { "tnum": 1 } : {}
            }
        }

        // Tone: only while the tone action is on
        Column {
            objectName: "toneSection"
            visible: root.controller.toneAction
            width: parent.width
            spacing: Theme.space.gutterSm

            Rectangle {
                width: parent.width
                height: 1
                color: Theme.color.outlineVariant
            }

            Item {
                width: parent.width
                height: Math.max(toneHeading.implicitHeight, toneButtons.implicitHeight)

                Column {
                    id: toneHeading
                    anchors.left: parent.left
                    anchors.right: toneButtons.left
                    anchors.rightMargin: Theme.space.gutterSm
                    anchors.verticalCenter: parent.verticalCenter

                    Text {
                        text: qsTr("Tone")
                        color: Theme.color.onSurface
                        font.family: Theme.type.labelLg.family
                        font.pixelSize: Theme.type.labelLg.pixelSize
                        font.weight: Theme.type.labelLg.weight
                        font.letterSpacing: Theme.type.labelLg.letterSpacing
                        font.features: Theme.type.labelLg.tabular ? { "tnum": 1 } : {}
                    }

                    Text {
                        objectName: "toneHint"
                        width: parent.width
                        wrapMode: Text.Wrap
                        text: qsTr("WAV, OGG, FLAC or MP3; at most 5 s and 5 MB.")
                        color: Theme.color.onSurfaceVariant
                        font.family: Theme.type.bodySm.family
                        font.pixelSize: Theme.type.bodySm.pixelSize
                        font.weight: Theme.type.bodySm.weight
                        font.letterSpacing: Theme.type.bodySm.letterSpacing
                        font.features: Theme.type.bodySm.tabular ? { "tnum": 1 } : {}
                    }
                }

                Row {
                    id: toneButtons
                    anchors.right: parent.right
                    anchors.verticalCenter: parent.verticalCenter
                    spacing: Theme.space.gutterXs

                    DialogButton {
                        objectName: "previewButton"
                        kind: "secondary"
                        icon: "play_arrow"
                        text: qsTr("Preview")
                        onClicked: root.controller.preview()
                    }

                    DialogButton {
                        objectName: "uploadButton"
                        kind: "secondary"
                        icon: "upload_file"
                        text: qsTr("Upload…")
                        onClicked: root.controller.upload()
                    }
                }
            }

            Rectangle {
                objectName: "toneList"
                width: parent.width
                implicitHeight: tones.implicitHeight + 2
                height: implicitHeight
                radius: Theme.radius.sm
                color: Theme.dark ? Theme.color.surfaceContainer : Theme.color.surfaceContainerLow
                border.width: 1
                border.color: Theme.color.outlineVariant
                clip: true

                Column {
                    id: tones
                    x: 1
                    y: 1
                    width: parent.width - 2

                    Repeater {
                        model: root.controller.toneEntries

                        RadioRow {
                            required property var modelData
                            objectName: "toneRow"
                            width: tones.width
                            selected: modelData.selected
                            missing: modelData.missing
                            text: modelData.missing
                                ? qsTr("%1 (missing)").arg(modelData.name)
                                : (modelData.default ? qsTr("%1 (default)").arg(modelData.name) : modelData.name)
                            trailingIcon: modelData.deletable ? "delete" : ""
                            trailingName: qsTr("Delete %1").arg(modelData.name)
                            onClicked: root.controller.selectTone(modelData.id)
                            onTrailingClicked: root.controller.deleteTone(modelData.id)
                        }
                    }
                }
            }

            Text {
                objectName: "uploadCopying"
                visible: root.controller.uploadState === "copying"
                width: parent.width
                elide: Text.ElideMiddle
                text: qsTr("Copying %1…").arg(root.controller.uploadFileName)
                color: Theme.color.onSurface
                font.family: Theme.type.bodySm.family
                font.pixelSize: Theme.type.bodySm.pixelSize
                font.weight: Theme.type.labelLg.weight
                font.letterSpacing: Theme.type.bodySm.letterSpacing
                font.features: Theme.type.bodySm.tabular ? { "tnum": 1 } : {}
            }

            // A rejection has no dismiss button: it stays until the next upload or the editor closes.
            Rectangle {
                objectName: "uploadRejection"
                visible: root.controller.uploadState === "rejected"
                width: parent.width
                implicitHeight: rejection.implicitHeight + 2 * Theme.space.gutterMd
                height: implicitHeight
                radius: Theme.radius.sm
                color: Theme.color.criticalContainer

                Row {
                    id: rejection
                    x: Theme.space.gutterMd
                    y: Theme.space.gutterMd
                    width: parent.width - 2 * Theme.space.gutterMd
                    spacing: Theme.space.gutterSm

                    Icon {
                        id: warningIcon
                        name: "warning"
                        size: Theme.size.iconMd
                        color: Theme.color.onCriticalContainer
                    }

                    Column {
                        width: parent.width - warningIcon.width - parent.spacing

                        Text {
                            objectName: "uploadRejectionTitle"
                            width: parent.width
                            wrapMode: Text.Wrap
                            text: root.controller.uploadTitle
                            color: Theme.color.onCriticalContainer
                            font.family: Theme.type.labelLg.family
                            font.pixelSize: Theme.type.labelLg.pixelSize
                            font.weight: Theme.type.labelLg.weight
                            font.letterSpacing: Theme.type.labelLg.letterSpacing
                            font.features: Theme.type.labelLg.tabular ? { "tnum": 1 } : {}
                        }

                        Text {
                            objectName: "uploadRejectionMessage"
                            width: parent.width
                            wrapMode: Text.Wrap
                            text: root.controller.uploadMessage
                            color: Theme.color.onCriticalContainer
                            font.family: Theme.type.bodySm.family
                            font.pixelSize: Theme.type.bodySm.pixelSize
                            font.weight: Theme.type.bodySm.weight
                            font.letterSpacing: Theme.type.bodySm.letterSpacing
                            font.features: Theme.type.bodySm.tabular ? { "tnum": 1 } : {}
                        }
                    }
                }
            }
        }

        // Cancel and Save
        Column {
            width: parent.width
            spacing: Theme.space.gutterSm

            Rectangle {
                width: parent.width
                height: 1
                color: Theme.color.outlineVariant
            }

            Row {
                anchors.right: parent.right
                spacing: Theme.space.gutterSm

                DialogButton {
                    objectName: "cancelButton"
                    kind: "secondary"
                    text: qsTr("Cancel")
                    onClicked: root.controller.cancelEdit()
                }

                DialogButton {
                    objectName: "saveButton"
                    kind: "primary"
                    enabled: root.controller.canSave
                    text: qsTr("Save")
                    onClicked: root.controller.save()
                }
            }
        }
    }
}
