import QtQuick
import QtQuick.Layouts
import Budbattery

// The Settings window (change 10, design D9; layout from design/settings/budbattery_settings.html).
// It is created by SettingsWindowController. The frame is FramedWindow.qml; this file is the three
// groups. Settings apply when chosen: there is no Save button. The segmented controls and the toggle
// are controlled: they only say what was chosen, the controller sets what is shown.
FramedWindow {
    id: win

    title: qsTr("budbattery Settings")
    titleIcon: "headphones"
    contentWidth: Theme.size.settingsWindowWidth

    // A text in one of the type styles (tokens only), in a colour.
    component Styled: Text {
        required property var style

        wrapMode: Text.Wrap
        font.family: style.family
        font.pixelSize: style.pixelSize
        font.weight: style.weight
        font.letterSpacing: style.letterSpacing
        font.features: style.tabular ? { "tnum": 1 } : {}
    }

    // A heading above a card; the card's content is the group's default property.
    component Group: Column {
        id: group

        property string heading
        default property alias content: cardBody.data

        width: parent.width
        spacing: Theme.space.gutterSm

        Styled {
            objectName: "groupHeading"
            width: parent.width
            text: group.heading
            color: Theme.color.onSurface
            style: Theme.type.titleMd
        }

        Rectangle {
            width: parent.width
            implicitHeight: cardBody.implicitHeight + 2 * Theme.space.gutterLg + 2 * border.width
            height: implicitHeight
            radius: Theme.radius.md
            color: Theme.dark ? Theme.color.surfaceContainerLow : Theme.color.surfaceContainerLowest
            border.width: 1
            border.color: Theme.color.outlineVariant

            Column {
                id: cardBody
                x: Theme.space.gutterLg + parent.border.width
                y: Theme.space.gutterLg + parent.border.width
                width: parent.width - 2 * (Theme.space.gutterLg + parent.border.width)
                spacing: Theme.space.gutterMd
            }
        }
    }

    // A setting's name and its one-line explanation, left; the control goes in the default property.
    component SettingRow: RowLayout {
        id: row

        property string label
        property string hint
        default property alias control: controlSlot.data

        width: parent.width
        spacing: Theme.space.gutterMd

        Column {
            Layout.fillWidth: true
            Layout.alignment: Qt.AlignVCenter
            spacing: Theme.space.gutterXs

            Styled {
                objectName: "settingLabel"
                width: parent.width
                text: row.label
                color: Theme.color.onSurface
                // the mock's "body-md, medium": the tokens have no such style, labelLg is the medium one
                style: Theme.type.labelLg
            }

            Styled {
                objectName: "settingHint"
                width: parent.width
                text: row.hint
                color: Theme.color.onSurfaceVariant
                style: Theme.type.bodySm
            }
        }

        Item {
            id: controlSlot
            Layout.alignment: Qt.AlignVCenter
            implicitWidth: childrenRect.width
            implicitHeight: childrenRect.height
        }
    }

    Group {
        objectName: "groupUpdates"
        heading: qsTr("Updates")

        SettingRow {
            label: qsTr("Poll interval")
            hint: qsTr("How often budbattery checks battery levels.")

            SegmentedControl {
                objectName: "pollControl"
                model: win.controller.pollChoices
                current: win.controller.pollIntervalS
                Accessible.name: qsTr("Poll interval")
                onChosen: (value) => win.controller.choosePollInterval(value)
            }
        }
    }

    Group {
        objectName: "groupStartup"
        heading: qsTr("Startup")

        SettingRow {
            label: qsTr("Start with Windows")
            hint: qsTr("Launch quietly in the system tray when you sign in.")

            Toggle {
                objectName: "autostartToggle"
                checked: win.controller.autostartOn
                Accessible.name: qsTr("Start with Windows")
                onToggled: win.controller.setAutostart(!checked)
            }
        }

        Styled {
            objectName: "autostartNote"
            width: parent.width
            visible: text !== ""
            text: win.controller.autostartNote
            color: Theme.color.error
            style: Theme.type.bodySm
        }
    }

    Group {
        objectName: "groupAppearance"
        heading: qsTr("Appearance")

        SettingRow {
            label: qsTr("Theme")
            hint: qsTr("System follows the Windows app theme.")

            SegmentedControl {
                objectName: "appearanceControl"
                model: win.controller.appearanceChoices
                current: win.controller.appearance
                Accessible.name: qsTr("Theme")
                onChosen: (value) => win.controller.chooseAppearance(value)
            }
        }

        Rectangle {
            width: parent.width
            height: 1
            color: Theme.color.outlineVariant
        }

        Styled {
            objectName: "trayNote"
            width: parent.width
            text: qsTr("The tray icon always follows the taskbar theme.")
            color: Theme.color.onSurfaceVariant
            style: Theme.type.bodySm
        }
    }

    Styled {
        objectName: "ffmpegNote"
        width: parent.width
        text: qsTr("This software uses libraries from the FFmpeg project under the LGPLv2.1.")
        color: Theme.color.onSurfaceVariant
        style: Theme.type.bodySm
    }

    // A link: a keyboard stop (Enter or Space), with the focus ring only for keyboard focus.
    Item {
        id: licencesLink

        property bool mouseFocused: false

        objectName: "licencesLink"
        implicitWidth: linkText.implicitWidth
        implicitHeight: linkText.implicitHeight
        width: implicitWidth
        height: implicitHeight
        activeFocusOnTab: true
        Accessible.role: Accessible.Link
        Accessible.name: linkText.text
        Accessible.onPressAction: win.controller.openLicences()

        onActiveFocusChanged: if (!activeFocus) mouseFocused = false

        Keys.onPressed: (event) => {
            licencesLink.mouseFocused = false
            if (event.key === Qt.Key_Space || event.key === Qt.Key_Return || event.key === Qt.Key_Enter) {
                if (!event.isAutoRepeat)
                    win.controller.openLicences()
                event.accepted = true
            }
        }

        Styled {
            id: linkText
            text: qsTr("Third-party licences")
            color: Theme.color.primary
            style: Theme.type.labelLg
        }

        Rectangle {
            visible: licencesLink.activeFocus && !licencesLink.mouseFocused
            anchors.fill: parent
            anchors.margins: -Theme.focus.offset
            radius: Theme.radius.sm
            border.width: Theme.focus.width
            border.color: Theme.focus.color
            color: "transparent"
        }

        TapHandler {
            cursorShape: Qt.PointingHandCursor
            onPressedChanged: if (pressed) {
                licencesLink.mouseFocused = true
                licencesLink.forceActiveFocus(Qt.MouseFocusReason)
            }
            onTapped: win.controller.openLicences()
        }
    }

    Styled {
        objectName: "licencesNote"
        width: parent.width
        visible: text !== ""
        text: win.controller.licencesNote
        color: Theme.color.error
        style: Theme.type.bodySm
    }
}
