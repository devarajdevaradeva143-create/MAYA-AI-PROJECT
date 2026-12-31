import QtQuick

// Glowing blue-glass button (fast, theme-driven, no Control style deps).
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
    readonly property color labelColor: {
        if (primary) {
            return Theme.onPrimary
        }
        if (danger) {
            return Theme.error
        }
        if (checked) {
            return Theme.cyan
        }
        return Theme.text
    }

    implicitHeight: small ? 32 : 40
    implicitWidth: Math.max(small ? 32 : 40, row.implicitWidth + (small ? 22 : 32))
    radius: 12
    opacity: enabled ? 1.0 : 0.38
    scale: down ? 0.97 : 1.0
    Behavior on scale { NumberAnimation { duration: 80 } }

    color: {
        if (primary) {
            return hovered ? Theme.cyan : Theme.primary
        }
        if (danger) {
            return Qt.rgba(Theme.error.r, Theme.error.g, Theme.error.b, hovered ? 0.24 : 0.12)
        }
        if (checked) {
            return Qt.rgba(Theme.primary.r, Theme.primary.g, Theme.primary.b, 0.24)
        }
        if (subtle) {
            return Qt.rgba(Theme.primary.r, Theme.primary.g, Theme.primary.b, hovered ? 0.16 : 0.06)
        }
        return Qt.rgba(Theme.primary.r, Theme.primary.g, Theme.primary.b, hovered ? 0.25 : 0.13)
    }
    border.width: 1
    border.color: {
        if (primary) {
            return Qt.rgba(Theme.cyan.r, Theme.cyan.g, Theme.cyan.b, 0.90)
        }
        if (danger) {
            return Qt.rgba(Theme.error.r, Theme.error.g, Theme.error.b, 0.55)
        }
        if (checked) {
            return Theme.cyan
        }
        if (subtle) {
            return Qt.rgba(Theme.cyan.r, Theme.cyan.g, Theme.cyan.b, hovered ? 0.48 : 0.20)
        }
        return Qt.rgba(Theme.cyan.r, Theme.cyan.g, Theme.cyan.b, hovered ? 0.72 : 0.42)
    }
    Behavior on color { ColorAnimation { duration: 110 } }
    Behavior on border.color { ColorAnimation { duration: 110 } }

    Row {
        id: row
        anchors.centerIn: parent
        spacing: 8

        Icon {
            visible: btn.iconName.length > 0
            name: btn.iconName
            glyphSize: btn.small ? 15 : 17
            token: btn.primary ? "onPrimary" : (btn.danger ? "error" : (btn.checked ? "cyan" : "text"))
            anchors.verticalCenter: parent.verticalCenter
        }
        Text {
            anchors.verticalCenter: parent.verticalCenter
            visible: text.length > 0
            text: btn.busy ? btn.text + "…" : btn.text
            color: btn.labelColor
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
