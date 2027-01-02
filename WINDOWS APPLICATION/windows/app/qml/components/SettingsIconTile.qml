import QtQuick

// Vivid rounded-square icon tile used on the Settings category rows.
// Matches the mobile settings mockup: bright gradient tile with a dark
// (dark theme) or white (light theme) glyph plus a soft glossy highlight.
Item {
    id: tile

    property string icon: "gear"
    property string token: "cyan"
    property real size: 42
    property string glyphObjectName: ""

    implicitWidth: size
    implicitHeight: size

    function startColorFor(name) {
        switch (name) {
        case "violet":
            return "#C084FC"
        case "blue":
            return "#60A5FA"
        case "online":
        case "success":
            return "#6EE7B7"
        case "warning":
            return "#FDBA74"
        case "error":
            return "#FDA4AF"
        case "cyan":
        default:
            return "#5CE1FF"
        }
    }

    function endColorFor(name) {
        switch (name) {
        case "violet":
            return "#7C3AED"
        case "blue":
            return "#2563EB"
        case "online":
        case "success":
            return "#10B981"
        case "warning":
            return "#F97316"
        case "error":
            return "#E11D48"
        case "cyan":
        default:
            return "#2196F3"
        }
    }

    readonly property color startColor: tile.startColorFor(tile.token)
    readonly property color endColor: tile.endColorFor(tile.token)

    // Soft neon halo around the bright tile.
    Rectangle {
        anchors.fill: parent
        anchors.margins: -2
        radius: parent.radius + 2
        color: "transparent"
        border.width: 4
        border.color: Qt.rgba(tile.startColor.r, tile.startColor.g, tile.startColor.b,
                              Theme.dark ? 0.16 : 0.10)
    }

    Rectangle {
        id: face
        anchors.fill: parent
        radius: Math.round(tile.size * 0.30)
        border.width: 1
        border.color: Qt.rgba(1.0, 1.0, 1.0, Theme.dark ? 0.38 : 0.62)
        gradient: Gradient {
            GradientStop { position: 0.0; color: tile.startColor }
            GradientStop { position: 1.0; color: tile.endColor }
        }

        // Glossy top light inside the tile.
        Rectangle {
            anchors.left: parent.left
            anchors.right: parent.right
            anchors.top: parent.top
            anchors.margins: 1
            height: parent.height * 0.48
            radius: parent.radius - 1
            gradient: Gradient {
                GradientStop { position: 0.0; color: Qt.rgba(1.0, 1.0, 1.0, 0.36) }
                GradientStop { position: 1.0; color: Qt.rgba(1.0, 1.0, 1.0, 0.0) }
            }
        }

        Icon {
            objectName: tile.glyphObjectName
            anchors.centerIn: parent
            name: tile.icon
            glyphSize: Math.round(tile.size * 0.48)
            token: "onPrimary"
        }
    }
}
