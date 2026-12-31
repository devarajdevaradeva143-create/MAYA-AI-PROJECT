import QtQuick
import QtQuick.Layouts

// Settings row: label + hint + text field that saves on editingFinished.
Item {
    id: root

    property string settingKey: ""
    property string title: ""
    property string hint: ""
    property string placeholder: ""
    property bool numeric: false
    property bool mono: false
    property bool password: false

    implicitHeight: Math.max(48, textCol.implicitHeight + 14)
    Layout.fillWidth: true

    function currentValue() {
        var data = bridge.settingsData
        return data[settingKey]
    }

    function currentText() {
        var value = currentValue()
        if (value === undefined || value === null) {
            return ""
        }
        return String(value)
    }

    function sync() {
        if (!field.activeFocus) {
            field.text = currentText()
        }
    }

    Component.onCompleted: sync()

    Connections {
        target: bridge
        function onSettingsChanged() { root.sync() }
    }

    Column {
        id: textCol
        anchors.left: parent.left
        anchors.right: field.left
        anchors.rightMargin: 18
        anchors.verticalCenter: parent.verticalCenter
        spacing: 3

        Text {
            width: parent.width
            text: root.title
            color: Theme.text
            font.family: Theme.fontFamily
            font.pixelSize: 13
            font.weight: Font.Medium
            elide: Text.ElideRight
        }
        Text {
            width: parent.width
            visible: text.length > 0
            text: root.hint
            color: Theme.textMuted
            font.family: Theme.fontFamily
            font.pixelSize: 11
            wrapMode: Text.WordWrap
        }
    }

    MTextField {
        id: field
        anchors.right: parent.right
        anchors.verticalCenter: parent.verticalCenter
        width: Math.min(280, Math.max(150, root.width * 0.42))
        placeholderText: root.placeholder
        mono: root.mono
        echoMode: root.password ? TextInput.Password : TextInput.Normal
        horizontalAlignment: root.numeric ? TextInput.AlignRight : TextInput.AlignLeft
        onEditingFinished: {
            var raw = field.text.trim()
            var value = raw
            var previous = root.currentText()
            if (root.numeric) {
                if (raw.length === 0) {
                    field.text = previous
                    return
                }
                value = Number(raw)
                if (isNaN(value)) {
                    bridge.toast("Enter a number for " + root.title, "warn")
                    field.text = previous
                    return
                }
                if (Math.floor(value) === value) {
                    value = Math.floor(value)
                }
            }
            if (String(value) === previous) {
                return
            }
            var changes = {}
            changes[root.settingKey] = value
            if (!bridge.saveSettings(changes)) {
                field.text = root.currentText()
            }
        }
    }
}
