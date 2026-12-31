import QtQuick
import QtQuick.Layouts
import "."

// Full-window lock screen shown while `bridge.sessionLocked` is true.
Item {
    id: root

    anchors.fill: parent
    visible: bridge.sessionLocked

    function alpha(c, a) { return Qt.rgba(c.r, c.g, c.b, a) }

    function tryPin() {
        var pin = pinInput.text.trim()
        if (pin.length === 0) {
            return
        }
        if (bridge.unlockSession(pin)) {
            pinInput.text = ""
        } else {
            pinInput.selectAll()
            pinInput.forceActiveFocus()
        }
    }

    onVisibleChanged: {
        if (visible) {
            pinInput.text = ""
            pinInput.forceActiveFocus()
        }
    }

    Connections {
        target: bridge
        function onSecurityChanged() {
            if (root.visible && bridge.sessionLocked && !pinInput.activeFocus) {
                pinInput.forceActiveFocus()
            }
        }
    }

    Rectangle {
        anchors.fill: parent
        color: Qt.rgba(Theme.background.r, Theme.background.g, Theme.background.b, 0.97)
    }
    Rectangle {
        width: 560
        height: 560
        radius: 280
        anchors.centerIn: parent
        color: Qt.rgba(Theme.text.r, Theme.text.g, Theme.text.b, 0.035)
    }

    GlassCard {
        anchors.centerIn: parent
        width: 390
        pad: 28

        ColumnLayout {
            anchors.fill: parent
            spacing: 12

            Rectangle {
                Layout.alignment: Qt.AlignHCenter
                width: 58
                height: 58
                radius: 29
                color: Qt.rgba(Theme.text.r, Theme.text.g, Theme.text.b, 0.08)
                border.width: 1
                border.color: Qt.rgba(Theme.text.r, Theme.text.g, Theme.text.b, 0.20)

                Icon {
                    anchors.centerIn: parent
                    name: "lock"
                    glyphSize: 26
                }
            }
            Text {
                Layout.alignment: Qt.AlignHCenter
                text: "Maya is locked"
                color: Theme.text
                font.family: Theme.fontFamily
                font.pixelSize: 20
                font.weight: Font.DemiBold
            }
            Text {
                Layout.alignment: Qt.AlignHCenter
                Layout.fillWidth: true
                horizontalAlignment: Text.AlignHCenter
                text: "Enter your PIN or use Windows Hello to continue."
                color: Theme.textMuted
                font.family: Theme.fontFamily
                font.pixelSize: 12
                wrapMode: Text.WordWrap
            }
            Item { Layout.preferredHeight: 4 }
            MTextField {
                id: pinInput
                Layout.fillWidth: true
                Layout.preferredHeight: 44
                echoMode: TextInput.Password
                placeholderText: "PIN"
                horizontalAlignment: TextInput.AlignHCenter
                onAccepted: root.tryPin()
            }
            Text {
                Layout.fillWidth: true
                visible: bridge.securityMessage.length > 0
                text: bridge.securityMessage
                color: Theme.textMuted
                font.family: Theme.fontFamily
                font.pixelSize: 11
                wrapMode: Text.WordWrap
            }
            MButton {
                Layout.fillWidth: true
                Layout.preferredHeight: 44
                primary: true
                text: "Unlock"
                iconName: "lock"
                onClicked: root.tryPin()
            }
            MButton {
                visible: bridge.faceAvailable
                Layout.fillWidth: true
                text: "Use Windows Hello"
                iconName: "face"
                subtle: true
                onClicked: bridge.unlockWithFace()
            }
            Text {
                Layout.alignment: Qt.AlignHCenter
                text: "Local PIN only — nothing leaves this laptop."
                color: Theme.textMuted
                opacity: 0.7
                font.family: Theme.fontFamily
                font.pixelSize: 10
            }
        }
    }
}
