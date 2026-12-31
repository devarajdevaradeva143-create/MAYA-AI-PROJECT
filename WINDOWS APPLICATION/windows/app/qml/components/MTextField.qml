import QtQuick
import QtQuick.Controls

// Styled single-line text field.
TextField {
    id: field

    property bool mono: false

    implicitHeight: 40
    leftPadding: 14
    rightPadding: 14
    topPadding: 0
    bottomPadding: 0
    verticalAlignment: TextInput.AlignVCenter
    color: Theme.text
    placeholderTextColor: Qt.rgba(Theme.textMuted.r, Theme.textMuted.g, Theme.textMuted.b, 0.72)
    selectionColor: Qt.rgba(Theme.primary.r, Theme.primary.g, Theme.primary.b, 0.34)
    selectedTextColor: Theme.text
    font.family: mono ? "Cascadia Mono" : Theme.fontFamily
    font.pixelSize: 13
    selectByMouse: true

    background: Rectangle {
        radius: 11
        color: Theme.field
        border.width: 1
        border.color: field.activeFocus
                      ? Theme.cyan
                      : Theme.glassBorder
        Behavior on border.color { ColorAnimation { duration: 110 } }
    }
}
