import QtQuick

// Liquid Glass card — milky frosted translucent surface with a soft top-left
// light bloom, specular rim and cool bottom sheen. Used on the Chat page.
// Keeps the same API surface as GlassCard (pad / strong / default content).
Rectangle {
    id: card

    property real pad: 18
    property bool strong: false
    property bool glow: false
    // When true the card grows to fit the items placed inside `inner`.
    property bool autoHeight: false

    default property alias content: inner.data
    property alias innerItem: inner

    implicitHeight: autoHeight ? inner.childrenRect.height + pad * 2 : 0
    radius: strong ? 26 : 24
    color: Theme.dark
        ? (strong ? Qt.rgba(0.055, 0.145, 0.310, 0.64)
                  : Qt.rgba(0.030, 0.105, 0.245, 0.44))
        : (strong ? Qt.rgba(1.000, 1.000, 1.000, 0.84)
                  : Qt.rgba(1.000, 1.000, 1.000, 0.64))
    border.width: 1
    border.color: Theme.dark
        ? Qt.rgba(0.62, 0.88, 1.00, 0.36)
        : Qt.rgba(0.50, 0.72, 1.00, 0.58)

    // Milky sheen: bright top highlight fading into a cooler bottom edge.
    Rectangle {
        anchors.fill: parent
        radius: parent.radius
        gradient: Gradient {
            GradientStop {
                position: 0.0
                color: Theme.dark
                    ? Qt.rgba(0.78, 0.92, 1.00, 0.20)
                    : Qt.rgba(1.00, 1.00, 1.00, 0.80)
            }
            GradientStop {
                position: 0.36
                color: Theme.dark
                    ? Qt.rgba(0.78, 0.92, 1.00, 0.03)
                    : Qt.rgba(1.00, 1.00, 1.00, 0.18)
            }
            GradientStop {
                position: 1.0
                color: Theme.dark
                    ? Qt.rgba(0.16, 0.40, 0.80, 0.26)
                    : Qt.rgba(0.70, 0.85, 1.00, 0.28)
            }
        }
    }

    // Specular rim along the top edge (glass highlight).
    Rectangle {
        anchors.left: parent.left
        anchors.right: parent.right
        anchors.top: parent.top
        anchors.leftMargin: parent.radius * 0.55
        anchors.rightMargin: parent.radius * 0.55
        anchors.topMargin: 1
        height: 1
        color: Theme.dark
            ? Qt.rgba(0.88, 0.97, 1.00, 0.58)
            : Qt.rgba(1.00, 1.00, 1.00, 0.98)
    }

    // Fine inner bevel that gives the glass some thickness.
    Rectangle {
        anchors.fill: parent
        anchors.margins: 1
        radius: parent.radius - 1
        color: "transparent"
        border.width: 1
        border.color: Theme.dark
            ? Qt.rgba(0.82, 0.95, 1.00, 0.08)
            : Qt.rgba(1.00, 1.00, 1.00, 0.55)
    }

    // Faint reflected light along the bottom edge.
    Rectangle {
        anchors.left: parent.left
        anchors.right: parent.right
        anchors.bottom: parent.bottom
        anchors.leftMargin: parent.radius * 0.9
        anchors.rightMargin: parent.radius * 0.9
        anchors.bottomMargin: 1
        height: 1
        color: Theme.dark
            ? Qt.rgba(0.35, 0.60, 1.00, 0.18)
            : Qt.rgba(0.42, 0.66, 1.00, 0.30)
    }

    // Cyan neon rim + soft outer halo for the key chat panels.
    Rectangle {
        visible: card.glow
        anchors.fill: parent
        anchors.margins: -4
        radius: card.radius + 4
        color: "transparent"
        border.width: 8
        border.color: Qt.rgba(Theme.cyan.r, Theme.cyan.g, Theme.cyan.b,
                              Theme.dark ? 0.10 : 0.06)
    }
    Rectangle {
        visible: card.glow
        anchors.fill: parent
        anchors.margins: -1
        radius: card.radius + 1
        color: "transparent"
        border.width: 2
        border.color: Qt.rgba(Theme.cyan.r, Theme.cyan.g, Theme.cyan.b,
                              Theme.dark ? 0.52 : 0.30)
    }

    Item {
        id: inner
        anchors.fill: parent
        anchors.margins: card.pad
    }
}
