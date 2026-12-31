import QtQuick

// Lightweight custom button (fast, fully theme-driven, no Control style deps).
Rectangle {
    id: btn

    property string text: ""
    property string iconName: ""
    property bool primary: false
    property bool danger: false
    property bool subtle: false
    property bool checked: false
    property bool small: false
    property bool busy: false
    property string tooltip: ""

    signal clicked()

    readonly property bool hovered: area.containsMouse
    readonly property bool down: area.pressed && area.containsMouse

    implicitHeight: small ? 32 : 40
    implicitWidth: Math.max(small ? 32 : 40, row.implicitWidth + (small ? 22 : 32))
    radius: 12
    opacity: enabled ? 1.0 : 0.38
    scale: down ? 0.97 : 1.0
    Behavior on scale { NumberAnimation { duration: 80 } }

    color: {
        if (primary) {
            return hovered ? Theme.secondary : Theme.primary
        }
        if (danger) {
            var base = Qt.rgba(Theme.error.r, Theme.error.g, Theme.error.b, 0.10)
            var hot = Qt.rgba(Theme.error.r, Theme.error.g, Theme.error.b, 0.20)
            return hovered ? hot : base
        }
        if (checked) {
            return Qt.rgba(Theme.text.r, Theme.text.g, Theme.text.b, 0.14)
        }
        if (subtle) {
            return Qt.rgba(Theme.text.r, Theme.text.g, Theme.text.b, hovered ? 0.10 : 0.05)
        }
        if (hovered) {
            return Qt.rgba(Theme.text.r, Theme.text.g, Theme.text.b, 0.12)
        }
        return Qt.rgba(Theme.text.r, Theme.text.g, Theme.text.b, 0.06)
    }
    border.width: 1
    border.color: {
        if (primary) {
            return "transparent"
        }
        if (danger) {
            return Qt.rgba(Theme.error.r, Theme.error.g, Theme.error.b, 0.45)
        }
        if (checked) {
            return Qt.rgba(Theme.text.r, Theme.text.g, Theme.text.b, 0.45)
        }
        return Qt.rgba(Theme.text.r, Theme.text.g, Theme.text.b, hovered ? 0.30 : 0.14)
    }
    Behavior on color { ColorAnimation { duration: 110 } }

    Row {
        id: row
        anchors.centerIn: parent
        spacing: 8

        Icon {
            visible: btn.iconName.length > 0
            name: btn.iconName
            glyphSize: btn.small ? 15 : 17
            token: btn.primary ? "background" : "text"
            anchors.verticalCenter: parent.verticalCenter
        }
        Text {
            anchors.verticalCenter: parent.verticalCenter
            visible: text.length > 0
            text: btn.busy ? btn.text + "…" : btn.text
            color: btn.primary ? Theme.background : Theme.text
            font.family: Theme.fontFamily
            font.pixelSize: btn.small ? 12 : 13
            font.weight: btn.primary || btn.checked ? Font.DemiBold : Font.Medium
        }
    }

    MouseArea {
        id: area
        anchors.fill: parent
        enabled: btn.enabled && !btn.busy
        hoverEnabled: true
        cursorShape: Qt.PointingHandCursor
        onClicked: btn.clicked()
    }
}
