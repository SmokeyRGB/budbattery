import QtQuick
import Budbattery

// A button of the reminder dialog (change 08, design D6). `kind` picks the look of the mock:
// "primary" (Got it), "secondary" (Remind again), "option" (a choice) and "segment" (the mode
// switch, `selected` marks the current mode). Focus ring on keyboard focus only, as IconButton.
// `enabled: false` (any kind) greys it (`Theme.size.disabledOpacity`), and it takes
// no hover, tap, key or Tab focus (Qt reports the accessible state "disabled" from `enabled`).
Item {
    id: root

    property string kind: "secondary"
    property string text: ""
    property string icon: ""
    property bool selected: false
    property bool mouseFocused: false
    readonly property bool hovered: enabled && hover.hovered
    readonly property bool filled: kind === "primary" || (kind === "segment" && selected)
    readonly property bool mono: kind === "option" || kind === "segment"

    signal clicked

    implicitWidth: content.implicitWidth + 2 * Theme.space.gutterMd
    implicitHeight: content.implicitHeight + 2 * Theme.space.gutterSm
    activeFocusOnTab: enabled
    opacity: enabled ? 1 : Theme.size.disabledOpacity
    Accessible.role: Accessible.Button
    Accessible.name: text
    Accessible.onPressAction: if (root.enabled) root.clicked()

    onActiveFocusChanged: if (!activeFocus) mouseFocused = false

    Keys.onPressed: (event) => {
        if (!root.enabled)
            return
        root.mouseFocused = false  // keyboard use shows the focus ring again
        if (event.key === Qt.Key_Space || event.key === Qt.Key_Return || event.key === Qt.Key_Enter) {
            if (!event.isAutoRepeat)
                root.clicked()
            event.accepted = true
        }
    }

    readonly property color fill: {
        if (kind === "primary" || (kind === "segment" && selected))
            return Theme.color.primary
        if (kind === "option")
            return hovered ? Theme.color.primary
                : (Theme.dark ? Theme.color.surfaceContainer : Theme.color.surfaceContainerLow)
        if (kind === "secondary")
            return hovered
                ? (Theme.dark ? Theme.color.surfaceContainerHigh : Theme.color.surfaceContainerLow)
                : (Theme.dark ? Theme.color.surfaceContainer : Theme.color.surfaceContainerLowest)
        return hovered
            ? (Theme.dark ? Theme.color.surfaceContainerHigh : Theme.color.surfaceContainerLow)
            : "transparent"
    }
    readonly property color ink: {
        if (filled || (kind === "option" && hovered))
            return Theme.color.onPrimary
        if (kind === "ghost" || kind === "segment")
            return Theme.color.onSurfaceVariant
        return Theme.color.onSurface
    }

    Rectangle {
        id: background
        anchors.fill: parent
        radius: Theme.radius.sm
        color: root.fill
        border.width: root.kind === "secondary" || root.kind === "option" ? 1 : 0
        border.color: Theme.color.outlineVariant
        opacity: root.filled && root.hovered && root.kind === "primary" ? Theme.size.hoverOpacity : 1
    }

    Row {
        id: content
        anchors.centerIn: parent
        spacing: Theme.space.gutterXs

        Icon {
            visible: root.icon !== ""
            anchors.verticalCenter: parent.verticalCenter
            name: root.icon
            size: Theme.size.iconSm
            color: root.ink
        }

        Text {
            visible: root.text !== ""
            anchors.verticalCenter: parent.verticalCenter
            text: root.text
            color: root.ink
            font.family: (root.mono ? Theme.type.monoSm : Theme.type.labelLg).family
            font.pixelSize: (root.mono ? Theme.type.monoSm : Theme.type.labelLg).pixelSize
            font.weight: (root.mono ? Theme.type.monoSm : Theme.type.labelLg).weight
            font.letterSpacing: (root.mono ? Theme.type.monoSm : Theme.type.labelLg).letterSpacing
            font.features: (root.mono ? Theme.type.monoSm : Theme.type.labelLg).tabular ? { "tnum": 1 } : {}
        }
    }

    Rectangle {
        visible: root.activeFocus && !root.mouseFocused
        anchors.fill: background
        anchors.margins: -Theme.focus.offset
        radius: background.radius + Theme.focus.offset
        border.width: Theme.focus.width
        border.color: Theme.focus.color
        color: "transparent"
    }

    HoverHandler {
        id: hover
        enabled: root.enabled
    }

    // A TapHandler, not a MouseArea: it takes no exclusive grab on press, so the dialog's own
    // press handler (ReminderDialog.qml) still sees the press.
    TapHandler {
        enabled: root.enabled
        onPressedChanged: if (pressed) {
            root.mouseFocused = true
            root.forceActiveFocus(Qt.MouseFocusReason)
        }
        onTapped: root.clicked()
    }
}
