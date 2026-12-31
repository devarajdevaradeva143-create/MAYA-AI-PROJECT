import QtQuick

// Rounded status chip / tag.
Rectangle {
    id: pill

    property string text: ""
    property string state: "neutral" // neutral | ok | warn | error
    property bool active: false

    implicitHeight: 26
    implicitWidth: label.implicitWidth + 22
    radius: height / 2
    color: {
        if (state === "ok") {
            return Qt.rgba(Theme.text.r, Theme.text.g, Theme.text.b, 0.16)
        }
        if (state === "warn") {
            return Qt.rgba(Theme.text.r, Theme.text.g, Theme.text.b, 0.10)
        }
        if (state === "error") {
            return Qt.rgba(Theme.text.r, Theme.text.g, Theme.text.b, 0.20)
        }
        return Qt.rgba(Theme.text.r, Theme.text.g, Theme.text.b, 0.07)
    }
    border.width: 1
    border.color: {
        if (state === "ok") {
            return Qt.rgba(Theme.text.r, Theme.text.g, Theme.text.b, 0.30)
        }
        if (state === "error") {
            return Qt.rgba(Theme.text.r, Theme.text.g, Theme.text.b, 0.42)
        }
        return Qt.rgba(Theme.text.r, Theme.text.g, Theme.text.b, 0.14)
    }

    Text {
        id: label
        anchors.centerIn: parent
        text: pill.text
        color: Theme.text
        font.family: Theme.fontFamily
        font.pixelSize: 11
        font.weight: Font.DemiBold
        opacity: pill.state === "warn" ? 0.78 : 0.92
    }
}
