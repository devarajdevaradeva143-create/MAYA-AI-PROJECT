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

    implicitHeight: Math.max(54, textCol.implicitHeight + 20)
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

    // Soft inner glass tile so each control stays readable on the liquid card.
    Rectangle {
        anchors.fill: parent
        radius: 14
        color: Theme.dark
            ? Qt.rgba(0.02, 0.07, 0.17, 0.30)
            : Qt.rgba(1.0, 1.0, 1.0, 0.46)
        border.width: 1
        border.color: Theme.dark
            ? Qt.rgba(0.62, 0.86, 1.0, 0.16)
            : Qt.rgba(0.50, 0.72, 1.0, 0.30)
    }

    Column {
        id: textCol
        anchors.left: parent.left
        anchors.leftMargin: 14
        anchors.right: toggle.left
        anchors.rightMargin: 14
        anchors.verticalCenter: parent.verticalCenter
        spacing: 2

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
        anchors.rightMargin: 14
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
