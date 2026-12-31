import QtQuick
import QtQuick.Layouts

// Row with title, hint and a toggle switch.
Item {
    id: row

    property string title: ""
    property string hint: ""
    property bool checked: false
    signal toggled(bool value)

    implicitHeight: Math.max(44, textCol.implicitHeight + 12)
    Layout.fillWidth: true

    Column {
        id: textCol
        anchors.left: parent.left
        anchors.right: toggle.left
        anchors.rightMargin: 14
        anchors.verticalCenter: parent.verticalCenter
        spacing: 3

        Text {
            width: parent.width
            text: row.title
            color: Theme.text
            font.family: Theme.fontFamily
            font.pixelSize: 13
            font.weight: Font.Medium
            elide: Text.ElideRight
        }
        Text {
            width: parent.width
            visible: text.length > 0
            text: row.hint
            color: Theme.textMuted
            font.family: Theme.fontFamily
            font.pixelSize: 11
            wrapMode: Text.WordWrap
        }
    }

    MToggle {
        id: toggle
        anchors.right: parent.right
        anchors.verticalCenter: parent.verticalCenter
        checked: row.checked
        onToggled: function(value) { row.toggled(value) }
    }
}
