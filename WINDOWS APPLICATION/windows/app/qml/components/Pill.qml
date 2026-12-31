import QtQuick

// Rounded neon status chip / tag.
Rectangle {
    id: pill

    property string text: ""
    property string state: "neutral" // neutral | ok | warn | error
    property bool active: false

    implicitHeight: 26
    implicitWidth: label.implicitWidth + 24
    radius: height / 2
    color: {
        if (state === "ok") {
            return Qt.rgba(Theme.success.r, Theme.success.g, Theme.success.b, 0.16)
        }
        if (state === "warn") {
            return Qt.rgba(Theme.warning.r, Theme.warning.g, Theme.warning.b, 0.13)
        }
        if (state === "error") {
            return Qt.rgba(Theme.error.r, Theme.error.g, Theme.error.b, 0.15)
        }
        return active ? Qt.rgba(Theme.primary.r, Theme.primary.g, Theme.primary.b, 0.18)
                      : Theme.glass
    }
    border.width: 1
    border.color: {
        if (state === "ok") {
            return Qt.rgba(Theme.success.r, Theme.success.g, Theme.success.b, 0.55)
        }
        if (state === "warn") {
            return Qt.rgba(Theme.warning.r, Theme.warning.g, Theme.warning.b, 0.50)
        }
        if (state === "error") {
            return Qt.rgba(Theme.error.r, Theme.error.g, Theme.error.b, 0.55)
        }
        return active ? Theme.glassBorderStrong : Theme.glassBorder
    }

    Text {
        id: label
        anchors.centerIn: parent
        text: pill.text
        color: {
            if (pill.state === "ok") {
                return Theme.success
            }
            if (pill.state === "warn") {
                return Theme.warning
            }
            if (pill.state === "error") {
                return Theme.error
            }
            return Theme.text
        }
        font.family: Theme.fontFamily
        font.pixelSize: 11
        font.weight: Font.DemiBold
        opacity: pill.state === "warn" ? 0.92 : 0.96
    }
}
