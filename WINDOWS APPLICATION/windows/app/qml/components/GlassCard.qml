import QtQuick

// Translucent monochrome card used across the QML pages.
Rectangle {
    id: card

    property real pad: 18
    property alias innerItem: inner
    default property alias content: inner.data

    radius: 18
    color: Theme.surface
    border.width: 1
    border.color: Qt.rgba(Theme.text.r, Theme.text.g, Theme.text.b, Theme.dark ? 0.12 : 0.10)

    // Soft top sheen for the glass look (no extra Qt modules needed).
    Rectangle {
        anchors.fill: parent
        radius: parent.radius
        gradient: Gradient {
            GradientStop {
                position: 0.0
                color: Qt.rgba(Theme.text.r, Theme.text.g, Theme.text.b, Theme.dark ? 0.07 : 0.025)
            }
            GradientStop {
                position: 0.30
                color: Qt.rgba(Theme.text.r, Theme.text.g, Theme.text.b, 0.0)
            }
        }
    }

    Item {
        id: inner
        anchors.fill: parent
        anchors.margins: card.pad
    }
}
