import QtQuick
import QtQuick.Layouts

// Settings row that cycles through allowed values (all saved immediately).
Item {
    id: root

    property string settingKey: ""
    property string title: ""
    property string hint: ""
    property var options: []
    property string value: ""
    property bool loaded: false

    implicitHeight: Math.max(46, textCol.implicitHeight + 12)
    Layout.fillWidth: true

    function sync() {
        var raw = bridge.settingsData[settingKey]
        var text = (raw === undefined || raw === null) ? "" : String(raw).toLowerCase()
        root.value = text
    }

    function displayLabel(option) {
        var s = String(option)
        if (s.length === 0) {
            return s
        }
        return s.charAt(0).toUpperCase() + s.slice(1)
    }

    function cycle() {
        if (!root.options || root.options.length === 0) {
            return
        }
        var index = root.options.indexOf(root.value)
        var next = root.options[(index + 1) % root.options.length]
        var changes = {}
        changes[root.settingKey] = next
        if (bridge.saveSettings(changes)) {
            root.value = String(next)
        } else {
            root.sync()
        }
    }

    Component.onCompleted: {
        sync()
        loaded = true
    }

    Connections {
        target: bridge
        function onSettingsChanged() { root.sync() }
    }

    Column {
        id: textCol
        anchors.left: parent.left
        anchors.right: picker.left
        anchors.rightMargin: 16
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

    MButton {
        id: picker
        anchors.right: parent.right
        anchors.verticalCenter: parent.verticalCenter
        small: true
        text: root.displayLabel(root.value) + "  ›"
        enabled: root.loaded
        onClicked: root.cycle()
    }
}
