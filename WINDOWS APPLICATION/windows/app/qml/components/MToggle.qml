import QtQuick

// Small neon pill toggle switch.
Item {
    id: root

    property bool checked: false
    signal toggled(bool value)

    implicitWidth: 44
    implicitHeight: 24
    opacity: enabled ? 1.0 : 0.4

    Rectangle {
        anchors.fill: parent
        radius: height / 2
        color: root.checked
               ? Theme.primary
               : Theme.field
        border.width: 1
        border.color: root.checked
                      ? Theme.cyan
                      : Theme.glassBorder
        Behavior on color { ColorAnimation { duration: 130 } }

        Rectangle {
            width: 18
            height: 18
            radius: 9
            y: 3
            x: root.checked ? parent.width - width - 3 : 3
            color: root.checked ? Theme.onPrimary : Theme.textMuted
            Behavior on x { NumberAnimation { duration: 130; easing.type: Easing.OutCubic } }
        }
    }

    MouseArea {
        anchors.fill: parent
        enabled: root.enabled
        cursorShape: Qt.PointingHandCursor
        onClicked: root.toggled(!root.checked)
    }
}
