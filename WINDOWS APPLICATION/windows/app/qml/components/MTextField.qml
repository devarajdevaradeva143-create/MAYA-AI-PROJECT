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
    placeholderTextColor: Qt.rgba(Theme.textMuted.r, Theme.textMuted.g, Theme.textMuted.b, 0.85)
    selectionColor: Qt.rgba(Theme.primary.r, Theme.primary.g, Theme.primary.b, 0.30)
    selectedTextColor: Theme.text
    font.family: mono ? "Cascadia Mono" : Theme.fontFamily
    font.pixelSize: 13
    selectByMouse: true

    background: Rectangle {
        radius: 10
        color: Qt.rgba(Theme.text.r, Theme.text.g, Theme.text.b, Theme.dark ? 0.05 : 0.04)
        border.width: 1
        border.color: field.activeFocus
                      ? Qt.rgba(Theme.primary.r, Theme.primary.g, Theme.primary.b, 0.55)
                      : Qt.rgba(Theme.text.r, Theme.text.g, Theme.text.b, 0.14)
        Behavior on border.color { ColorAnimation { duration: 110 } }
    }
}
