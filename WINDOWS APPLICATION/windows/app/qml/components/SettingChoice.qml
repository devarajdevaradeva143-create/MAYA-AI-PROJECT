import QtQuick
import QtQuick.Layouts

// Settings single-choice control rendered as mobile-style option cards
// (accent icon tile, label, optional description and a radio dot). Picking an
// option saves it immediately through `bridge.saveSettings`.
Item {
    id: root

    property string settingKey: ""
    property string title: ""
    property string hint: ""
    property var options: []
    property string value: ""
    property bool loaded: false
    property var optionIcons: ({})
    property var optionDescriptions: ({})
    property var optionLabels: ({})
    property string accentToken: "cyan"
    readonly property color accentColor: colorForToken(accentToken)

    implicitHeight: mainColumn.implicitHeight
    Layout.fillWidth: true

    function colorForToken(token) {
        switch (token) {
        case "violet":
            return Theme.violet
        case "blue":
            return Theme.blue
        case "online":
            return Theme.online
        case "success":
            return Theme.success
        case "warning":
            return Theme.warning
        case "error":
            return Theme.error
        case "cyan":
            return Theme.cyan
        default:
            return Theme.cyan
        }
    }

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

    function optionLabel(option) {
        if (root.optionLabels && root.optionLabels[option] !== undefined) {
            return String(root.optionLabels[option])
        }
        return displayLabel(option)
    }

    function optionIcon(option) {
        if (root.optionIcons && root.optionIcons[option] !== undefined) {
            return String(root.optionIcons[option])
        }
        return "gear"
    }

    function optionDescription(option) {
        if (root.optionDescriptions && root.optionDescriptions[option] !== undefined) {
            return String(root.optionDescriptions[option])
        }
        return ""
    }

    function select(option) {
        if (!root.options || root.options.indexOf(option) < 0) {
            return
        }
        var changes = {}
        changes[root.settingKey] = option
        if (bridge.saveSettings(changes)) {
            root.value = String(option).toLowerCase()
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

    ColumnLayout {
        id: mainColumn
        anchors.left: parent.left
        anchors.right: parent.right
        anchors.top: parent.top
        spacing: 10

        ColumnLayout {
            Layout.fillWidth: true
            spacing: 2

            Text {
                Layout.fillWidth: true
                text: root.title
                color: Theme.text
                font.family: Theme.fontFamily
                font.pixelSize: 13
                font.weight: Font.DemiBold
                elide: Text.ElideRight
            }
            Text {
                Layout.fillWidth: true
                visible: text.length > 0
                text: root.hint
                color: Theme.textMuted
                font.family: Theme.fontFamily
                font.pixelSize: 11
                wrapMode: Text.WordWrap
            }
        }

        ColumnLayout {
            Layout.fillWidth: true
            spacing: 8

            Repeater {
                model: root.options
                delegate: Rectangle {
                    id: optionCard
                    required property var modelData
                    required property int index
                    readonly property string optionValue: String(optionCard.modelData)
                    readonly property bool selected: root.value === optionCard.optionValue.toLowerCase()
                    readonly property bool hovered: optionMouse.containsMouse

                    objectName: "settingsChoice_" + root.settingKey + "_" + optionCard.optionValue
                    Layout.fillWidth: true
                    implicitHeight: cardRow.implicitHeight + 22
                    radius: 15
                    color: optionCard.selected
                           ? Qt.rgba(root.accentColor.r, root.accentColor.g, root.accentColor.b, 0.16)
                           : (optionCard.hovered
                              ? Qt.rgba(root.accentColor.r, root.accentColor.g, root.accentColor.b, 0.10)
                              : Theme.field)
                    border.width: 1
                    border.color: optionCard.selected
                                  ? Qt.rgba(root.accentColor.r, root.accentColor.g, root.accentColor.b, 0.85)
                                  : Theme.glassBorder

                    RowLayout {
                        id: cardRow
                        anchors.fill: parent
                        anchors.leftMargin: 12
                        anchors.rightMargin: 12
                        anchors.topMargin: 11
                        anchors.bottomMargin: 11
                        spacing: 12

                        Rectangle {
                            Layout.preferredWidth: 36
                            Layout.preferredHeight: 36
                            Layout.alignment: Qt.AlignVCenter
                            radius: 11
                            color: optionCard.selected
                                   ? root.accentColor
                                   : Qt.rgba(root.accentColor.r, root.accentColor.g, root.accentColor.b, 0.13)
                            border.width: optionCard.selected ? 0 : 1
                            border.color: Qt.rgba(root.accentColor.r, root.accentColor.g, root.accentColor.b, 0.38)

                            Icon {
                                anchors.centerIn: parent
                                name: root.optionIcon(optionCard.optionValue)
                                glyphSize: 18
                                token: optionCard.selected ? "onPrimary" : root.accentToken
                            }
                        }

                        ColumnLayout {
                            Layout.fillWidth: true
                            Layout.alignment: Qt.AlignVCenter
                            spacing: 2

                            Text {
                                Layout.fillWidth: true
                                text: root.optionLabel(optionCard.optionValue)
                                color: Theme.text
                                font.family: Theme.fontFamily
                                font.pixelSize: 13
                                font.weight: optionCard.selected ? Font.DemiBold : Font.Medium
                                elide: Text.ElideRight
                            }
                            Text {
                                Layout.fillWidth: true
                                visible: text.length > 0
                                text: root.optionDescription(optionCard.optionValue)
                                color: Theme.textMuted
                                font.family: Theme.fontFamily
                                font.pixelSize: 11
                                wrapMode: Text.WordWrap
                            }
                        }

                        Rectangle {
                            Layout.preferredWidth: 20
                            Layout.preferredHeight: 20
                            Layout.alignment: Qt.AlignVCenter
                            radius: 10
                            color: "transparent"
                            border.width: optionCard.selected ? 2 : 1
                            border.color: optionCard.selected
                                          ? root.accentColor
                                          : Qt.rgba(Theme.textMuted.r, Theme.textMuted.g, Theme.textMuted.b, 0.55)

                            Rectangle {
                                anchors.centerIn: parent
                                width: 10
                                height: 10
                                radius: 5
                                visible: optionCard.selected
                                color: root.accentColor
                            }
                        }
                    }

                    MouseArea {
                        id: optionMouse
                        anchors.fill: parent
                        hoverEnabled: true
                        cursorShape: Qt.PointingHandCursor
                        onClicked: root.select(optionCard.optionValue)
                    }
                }
            }
        }
    }
}
