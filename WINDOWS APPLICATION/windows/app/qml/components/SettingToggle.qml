import QtQuick
import QtQuick.Layouts

// Settings row with label, hint and a toggle switch backed by settings.yaml.
Item {
    id: root

    property string settingKey: ""
    property string title: ""
    property string hint: ""
    property bool checked: false
    property bool loaded: false

    implicitHeight: Math.max(46, textCol.implicitHeight + 12)
    Layout.fillWidth: true

    function sync() {
        var value = bridge.settingsData[settingKey]
        root.checked = (value === true || value === "true" || value === 1 || value === "yes")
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
        anchors.right: toggle.left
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

    MToggle {
        id: toggle
        anchors.right: parent.right
        anchors.verticalCenter: parent.verticalCenter
        checked: root.checked
        enabled: root.loaded
        onToggled: function(value) {
            root.checked = value
            var changes = {}
            changes[root.settingKey] = value
            if (!bridge.saveSettings(changes)) {
                root.sync()
            }
        }
    }
}
