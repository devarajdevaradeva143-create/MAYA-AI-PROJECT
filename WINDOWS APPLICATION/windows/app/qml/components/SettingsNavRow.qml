import QtQuick
import QtQuick.Layouts

// Single clickable row inside a Settings glass group card, styled like the
// mobile settings mockup: gradient icon tile, bold title, muted description
// and a chevron on the right.
Item {
    id: row

    property string title: ""
    property string description: ""
    property string icon: "gear"
    property string iconToken: "cyan"
    property bool showDivider: false
    signal clicked()

    readonly property bool hovered: mouse.containsMouse

    implicitWidth: 200
    implicitHeight: 60

    Rectangle {
        anchors.fill: parent
        radius: 14
        color: row.hovered
               ? (Theme.dark
                  ? Qt.rgba(0.24, 0.58, 1.0, 0.14)
                  : Qt.rgba(0.12, 0.48, 0.92, 0.09))
               : "transparent"
        Behavior on color { ColorAnimation { duration: 110 } }
    }

    RowLayout {
        anchors.fill: parent
        anchors.leftMargin: 4
        anchors.rightMargin: 8
        spacing: 13

        SettingsIconTile {
            Layout.preferredWidth: 42
            Layout.preferredHeight: 42
            Layout.alignment: Qt.AlignVCenter
            size: 42
            icon: row.icon
            token: row.iconToken
        }

        ColumnLayout {
            Layout.fillWidth: true
            Layout.alignment: Qt.AlignVCenter
            spacing: 1

            Text {
                Layout.fillWidth: true
                text: row.title
                color: Theme.text
                font.family: Theme.fontFamily
                font.pixelSize: 14
                font.weight: Font.DemiBold
                elide: Text.ElideRight
            }
            Text {
                Layout.fillWidth: true
                text: row.description
                color: Theme.textMuted
                font.family: Theme.fontFamily
                font.pixelSize: 11
                elide: Text.ElideRight
                visible: text.length > 0
            }
        }

        Icon {
            Layout.alignment: Qt.AlignVCenter
            name: "chevron"
            glyphSize: 16
            token: row.hovered ? "cyan" : "textMuted"
            opacity: row.hovered ? 1.0 : 0.72
        }
    }

    Rectangle {
        visible: row.showDivider
        anchors.left: parent.left
        anchors.right: parent.right
        anchors.bottom: parent.bottom
        anchors.leftMargin: 58
        height: 1
        color: Theme.dark
               ? Qt.rgba(0.62, 0.88, 1.0, 0.12)
               : Qt.rgba(0.34, 0.56, 0.86, 0.16)
    }

    MouseArea {
        id: mouse
        anchors.fill: parent
        hoverEnabled: true
        cursorShape: Qt.PointingHandCursor
        onClicked: row.clicked()
    }
}
