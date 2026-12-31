import QtQuick

// Translucent blue-glass card used across the QML pages.
Rectangle {
    id: card

    property real pad: 18
    property bool strong: false

    default property alias content: inner.data
    property alias innerItem: inner

    radius: 20
    color: strong ? Theme.glassStrong : Theme.glass
    border.width: 1
    border.color: Theme.glassBorder

    // Soft top sheen for the glass look (no extra Qt modules needed).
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

    Item {
        id: inner
        anchors.fill: parent
        anchors.margins: card.pad
    }
}
