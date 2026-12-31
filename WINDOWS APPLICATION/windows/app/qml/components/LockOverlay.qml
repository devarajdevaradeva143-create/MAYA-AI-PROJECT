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
        color: Theme.backgroundDeep
        gradient: Gradient {
            GradientStop { position: 0.0; color: Theme.dark ? "#071B4C" : "#E8F2FF" }
            GradientStop { position: 0.55; color: Theme.background }
            GradientStop { position: 1.0; color: Theme.backgroundDeep }
        }
    }
    Image {
        anchors.fill: parent
        source: "../../ui/assets/bg_maya.png"
        fillMode: Image.PreserveAspectCrop
        opacity: Theme.dark ? 0.48 : 0.12
    }
    Rectangle {
        anchors.fill: parent
        color: Qt.rgba(Theme.backgroundDeep.r, Theme.backgroundDeep.g, Theme.backgroundDeep.b,
                       Theme.dark ? 0.42 : 0.58)
    }
    Rectangle {
        width: 620
        height: 620
        radius: 310
        anchors.centerIn: parent
        color: Theme.glow
        opacity: 0.20
    }

    GlassCard {
        anchors.centerIn: parent
        width: 410
        implicitHeight: lockColumn.implicitHeight + 56
        strong: true

        ColumnLayout {
            id: lockColumn
            anchors.fill: parent
            spacing: 12

            NeonLogo {
                Layout.alignment: Qt.AlignHCenter
                size: 66
                pulse: true
            }
            Text {
                Layout.alignment: Qt.AlignHCenter
                text: "Maya is locked"
                color: Theme.text
                font.family: Theme.fontFamily
                font.pixelSize: 21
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
            Item { Layout.preferredHeight: 2 }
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
                color: Theme.warning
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
                text: "Local PIN only · nothing leaves this laptop."
                color: Theme.textMuted
                opacity: 0.74
                font.family: Theme.fontFamily
                font.pixelSize: 10
            }
        }
    }
}
