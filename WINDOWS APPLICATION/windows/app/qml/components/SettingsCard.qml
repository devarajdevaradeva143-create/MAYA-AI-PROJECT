import QtQuick
import QtQuick.Layouts

// Auto-height blue-glass card whose children live in a ColumnLayout.
Rectangle {
    id: card

    property real pad: 16
    property alias spacing: inner.spacing
    default property alias content: inner.data

    radius: 20
    color: Theme.glass
    border.width: 1
    border.color: Theme.glassBorder
    implicitHeight: inner.implicitHeight + card.pad * 2
    implicitWidth: 200

    // Soft top sheen for the glass look.
    Rectangle {
        anchors.fill: parent
        radius: parent.radius
        gradient: Gradient {
            GradientStop {
                position: 0.0
                color: Qt.rgba(1.0, 1.0, 1.0, Theme.dark ? 0.10 : 0.35)
            }
            GradientStop {
                position: 0.28
                color: Qt.rgba(1.0, 1.0, 1.0, 0.0)
            }
        }
    }

    // Faint cyan edge light along the top for the neon-glass frame.
    Rectangle {
        anchors.left: parent.left
        anchors.right: parent.right
        anchors.top: parent.top
        anchors.leftMargin: parent.radius * 0.8
        anchors.rightMargin: parent.radius * 0.8
        height: 1
        color: Qt.rgba(Theme.cyan.r, Theme.cyan.g, Theme.cyan.b, 0.30)
    }

    ColumnLayout {
        id: inner
        x: card.pad
        y: card.pad
        width: card.width - card.pad * 2
        spacing: 0
    }
}
