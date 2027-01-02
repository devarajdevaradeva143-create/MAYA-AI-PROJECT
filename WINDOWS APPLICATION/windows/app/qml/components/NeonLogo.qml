import QtQuick

// Glowing circular Maya emblem (nav header / lock screen / logos).
Item {
    id: root

    property real size: 46
    property bool pulse: false

    implicitWidth: size
    implicitHeight: size

    // Soft outer halo.
    Rectangle {
        anchors.centerIn: parent
        width: parent.size * 1.34
        height: width
        radius: width / 2
        color: Theme.glow
        opacity: root.pulse ? 0.52 : 0.30
        scale: root.pulse ? 1.0 : 0.92

        SequentialAnimation on scale {
            running: root.pulse
            loops: Animation.Infinite
            NumberAnimation { from: 0.94; to: 1.06; duration: 1400; easing.type: Easing.InOutSine }
            NumberAnimation { from: 1.06; to: 0.94; duration: 1400; easing.type: Easing.InOutSine }
        }
    }

    // Glass disc with neon rim.
    Rectangle {
        anchors.centerIn: parent
        width: root.size
        height: root.size
        radius: width / 2
        gradient: Gradient {
            GradientStop { position: 0.0; color: Theme.dark ? "#2A7DEB" : "#7CC7FF" }
            GradientStop { position: 0.48; color: Theme.dark ? "#0E3A8E" : "#2F8AE6" }
            GradientStop { position: 1.0; color: Theme.dark ? "#04102C" : "#0B3A82" }
        }
        border.width: 1.5
        border.color: Theme.cyan
    }

    Rectangle {
        anchors.centerIn: parent
        width: root.size * 0.80
        height: width
        radius: width / 2
        color: "transparent"
        border.width: 1
        border.color: Qt.rgba(Theme.cyan.r, Theme.cyan.g, Theme.cyan.b, 0.48)
    }

    // Avatar photo inside the glass disc (same photo as the sidebar profile).
    // Falls back to the "M" monogram while the image loads or is missing.
    Image {
        id: logoAvatar
        objectName: "neonLogoAvatarImage"
        anchors.centerIn: parent
        width: root.size * 0.80
        height: width
        source: (typeof bridge !== "undefined" && bridge.avatarSource.length > 0)
                ? bridge.avatarSource
                : "../../ui/assets/maya_avatar.png"
        sourceSize: Qt.size(Math.ceil(root.size * 2), Math.ceil(root.size * 2))
        fillMode: Image.PreserveAspectFit
        smooth: true
        cache: true
        visible: status === Image.Ready
    }

    Text {
        anchors.centerIn: parent
        anchors.verticalCenterOffset: root.size * 0.02
        visible: logoAvatar.status !== Image.Ready
        text: "M"
        color: Theme.white
        font.family: Theme.fontFamily
        font.pixelSize: Math.round(root.size * 0.46)
        font.weight: Font.Black
    }
}
