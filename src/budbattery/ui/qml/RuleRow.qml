import QtQuick
import QtQuick.Layouts
import Budbattery

// One rule of the Reminders window (change 09, design D7). `row` is one entry of the
// controller's `rows`.
Item {
    id: root

    property var row
    readonly property string levelText: qsTr("%1%").arg(row.level)

    signal editClicked
    signal deleteClicked

    implicitHeight: layout.implicitHeight + 2 * Theme.space.gutterMd
    height: implicitHeight

    RowLayout {
        id: layout
        x: Theme.space.gutterLg
        y: Theme.space.gutterMd
        width: parent.width - 2 * Theme.space.gutterLg
        spacing: Theme.space.gutterLg

        Text {
            objectName: "ruleLevel"
            Layout.preferredWidth: Theme.size.levelFieldWidth
            Layout.alignment: Qt.AlignVCenter
            text: root.levelText
            color: Theme.color[root.row.status]
            font.family: Theme.type.headlineLg.family
            font.pixelSize: Theme.type.headlineLg.pixelSize
            font.weight: Theme.type.headlineLg.weight
            font.letterSpacing: Theme.type.headlineLg.letterSpacing
            font.features: { "tnum": 1 }
        }

        Column {
            Layout.fillWidth: true
            Layout.alignment: Qt.AlignVCenter
            spacing: Theme.space.gutterXs

            Text {
                objectName: "ruleActions"
                width: parent.width
                elide: Text.ElideRight
                text: root.row.actionsText
                color: Theme.color.onSurface
                font.family: Theme.type.titleMd.family
                font.pixelSize: Theme.type.titleMd.pixelSize
                font.weight: Theme.type.titleMd.weight
                font.letterSpacing: Theme.type.titleMd.letterSpacing
                font.features: Theme.type.titleMd.tabular ? { "tnum": 1 } : {}
            }

            Text {
                objectName: "ruleTone"
                width: parent.width
                elide: Text.ElideRight
                text: root.row.toneMissing ? qsTr("%1 (missing)").arg(root.row.toneName) : root.row.toneName
                color: root.row.toneMissing ? Theme.color.error : Theme.color.onSurfaceVariant
                font.family: Theme.type.bodySm.family
                font.pixelSize: Theme.type.bodySm.pixelSize
                font.weight: Theme.type.bodySm.weight
                font.letterSpacing: Theme.type.bodySm.letterSpacing
                font.features: Theme.type.bodySm.tabular ? { "tnum": 1 } : {}
            }
        }

        IconButton {
            objectName: "editButton"
            Layout.alignment: Qt.AlignVCenter
            icon: "edit"
            Accessible.name: qsTr("Edit %1 rule").arg(root.levelText)
            onClicked: root.editClicked()
        }

        IconButton {
            objectName: "deleteButton"
            Layout.alignment: Qt.AlignVCenter
            icon: "delete"
            Accessible.name: qsTr("Delete %1 rule").arg(root.levelText)
            onClicked: root.deleteClicked()
        }
    }
}
