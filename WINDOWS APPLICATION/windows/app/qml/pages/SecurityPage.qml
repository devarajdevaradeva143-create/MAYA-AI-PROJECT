import QtQuick
import QtQuick.Controls
import QtQuick.Layouts
import "../components"

Item {
    id: page

    function savePin() {
        var newPin = newPinField.text.trim()
        var confirmPin = confirmPinField.text.trim()
        if (newPin.length === 0) {
            bridge.toast("Enter a new PIN first.", "warn")
            return
        }
        if (newPin !== confirmPin) {
            bridge.toast("PIN entries do not match.", "warn")
            return
        }
        if (bridge.setPin(newPin, oldPinField.text)) {
            oldPinField.text = ""
            newPinField.text = ""
            confirmPinField.text = ""
        }
    }

    Component.onCompleted: bridge.refreshSecurity()

    ScrollView {
        id: scroll
        anchors.fill: parent
        clip: true
        ScrollBar.horizontal.policy: ScrollBar.AlwaysOff
        contentWidth: availableWidth

        ColumnLayout {
            width: scroll.availableWidth
            spacing: 14

            RowLayout {
                Layout.fillWidth: true
                spacing: 12

                // -- PIN lock card ------------------------------------
                GlassCard {
                    Layout.fillWidth: true
                    Layout.preferredHeight: 342
                    pad: 20

                    ColumnLayout {
                        anchors.fill: parent
                        spacing: 10

                        RowLayout {
                            Layout.fillWidth: true
                            spacing: 8
                            Icon { name: "lock"; glyphSize: 18 }
                            Text {
                                text: "App PIN lock"
                                color: Theme.text
                                font.family: Theme.fontFamily
                                font.pixelSize: 15
                                font.weight: Font.DemiBold
                            }
                            Item { Layout.fillWidth: true }
                            Pill {
                                text: bridge.pinSet ? "PIN set" : "No PIN"
                                state: bridge.pinSet ? "ok" : "neutral"
                            }
                            Pill {
                                text: bridge.sessionLocked ? "Locked" : "Unlocked"
                                state: bridge.sessionLocked ? "warn" : "neutral"
                            }
                        }

                        Text {
                            Layout.fillWidth: true
                            text: bridge.pinSet
                                  ? "Change your PIN below, or lock Maya right now."
                                  : "Set a PIN to lock Maya when you step away."
                            color: Theme.textMuted
                            font.family: Theme.fontFamily
                            font.pixelSize: 12
                            wrapMode: Text.WordWrap
                        }

                        MTextField {
                            id: oldPinField
                            visible: bridge.pinSet
                            Layout.fillWidth: true
                            echoMode: TextInput.Password
                            placeholderText: "Current PIN (needed to change)"
                        }
                        MTextField {
                            id: newPinField
                            Layout.fillWidth: true
                            echoMode: TextInput.Password
                            placeholderText: bridge.pinSet ? "New PIN" : "Choose a PIN"
                            onAccepted: confirmPinField.forceActiveFocus()
                        }
                        MTextField {
                            id: confirmPinField
                            Layout.fillWidth: true
                            echoMode: TextInput.Password
                            placeholderText: "Confirm new PIN"
                            onAccepted: page.savePin()
                        }

                        Item { Layout.fillHeight: true }

                        RowLayout {
                            Layout.fillWidth: true
                            spacing: 8
                            MButton {
                                primary: true
                                text: bridge.pinSet ? "Change PIN" : "Set PIN"
                                iconName: "key"
                                onClicked: page.savePin()
                            }
                            MButton {
                                danger: true
                                text: "Lock now"
                                iconName: "lock"
                                enabled: bridge.pinSet && !bridge.sessionLocked
                                onClicked: bridge.lockNow()
                            }
                            Item { Layout.fillWidth: true }
                            MButton {
                                small: true
                                subtle: true
                                text: "Refresh"
                                iconName: "history"
                                onClicked: bridge.refreshSecurity()
                            }
                        }
                    }
                }

                // -- Windows Hello card -------------------------------
                GlassCard {
                    Layout.preferredWidth: 300
                    Layout.preferredHeight: 342
                    pad: 20

                    ColumnLayout {
                        anchors.fill: parent
                        spacing: 10

                        RowLayout {
                            Layout.fillWidth: true
                            spacing: 8
                            Icon { name: "face"; glyphSize: 18 }
                            Text {
                                text: "Windows Hello"
                                color: Theme.text
                                font.family: Theme.fontFamily
                                font.pixelSize: 15
                                font.weight: Font.DemiBold
                            }
                            Item { Layout.fillWidth: true }
                            Pill {
                                text: bridge.faceAvailable ? "Available" : "Unavailable"
                                state: bridge.faceAvailable ? "ok" : "warn"
                            }
                        }

                        Text {
                            Layout.fillWidth: true
                            text: bridge.faceAvailable
                                  ? "Verify with face or fingerprint when unlocking Maya."
                                  : "Windows Hello is not set up on this device."
                            color: Theme.textMuted
                            font.family: Theme.fontFamily
                            font.pixelSize: 12
                            wrapMode: Text.WordWrap
                        }

                        Item { Layout.fillHeight: true }

                        MButton {
                            Layout.fillWidth: true
                            text: "Verify now"
                            iconName: "face"
                            enabled: bridge.faceAvailable
                            onClicked: bridge.unlockWithFace()
                        }
                        MButton {
                            Layout.fillWidth: true
                            text: "Open Windows Hello settings"
                            iconName: "gear"
                            subtle: true
                            enabled: bridge.faceAvailable
                            onClicked: bridge.openFaceSettings()
                        }

                        Text {
                            Layout.fillWidth: true
                            text: "Biometrics are handled by Windows and never leave this laptop."
                            color: Theme.textMuted
                            opacity: 0.7
                            font.family: Theme.fontFamily
                            font.pixelSize: 10
                            wrapMode: Text.WordWrap
                        }
                    }
                }
            }

            // -- voiceprint -------------------------------------------
            GlassCard {
                Layout.fillWidth: true
                Layout.preferredHeight: 244
                pad: 20

                ColumnLayout {
                    anchors.fill: parent
                    spacing: 10

                    RowLayout {
                        Layout.fillWidth: true
                        spacing: 8
                        Icon { name: "waveform"; glyphSize: 18 }
                        Text {
                            text: "Voiceprint"
                            color: Theme.text
                            font.family: Theme.fontFamily
                            font.pixelSize: 15
                            font.weight: Font.DemiBold
                        }
                        Item { Layout.fillWidth: true }
                        Pill {
                            text: bridge.voiceprintEnrolled ? "Enrolled" : "Not enrolled"
                            state: bridge.voiceprintEnrolled ? "ok" : "neutral"
                        }
                    }

                    Text {
                        Layout.fillWidth: true
                        text: "Speak a short phrase a few times to enroll your local voiceprint. Samples and vectors stay on this laptop."
                        color: Theme.textMuted
                        font.family: Theme.fontFamily
                        font.pixelSize: 12
                        wrapMode: Text.WordWrap
                    }

                    RowLayout {
                        Layout.fillWidth: true
                        spacing: 12

                        Pill {
                            text: "Samples " + bridge.voiceEnrollSampleCount + " / " + bridge.voiceEnrollNeeded
                        }
                        Pill {
                            text: bridge.voiceEnrollReady ? "Mic & model ready" : "Not ready"
                            state: bridge.voiceEnrollReady ? "ok" : "warn"
                        }
                        Text {
                            Layout.fillWidth: true
                            visible: !bridge.voiceEnrollReady && bridge.voiceEnrollReason.length > 0
                            text: bridge.voiceEnrollReason
                            color: Theme.textMuted
                            font.family: Theme.fontFamily
                            font.pixelSize: 11
                            elide: Text.ElideRight
                        }
                    }

                    Rectangle {
                        Layout.fillWidth: true
                        Layout.preferredHeight: 4
                        radius: 2
                        color: Qt.rgba(Theme.text.r, Theme.text.g, Theme.text.b, 0.10)

                        Rectangle {
                            width: parent.width * Math.max(0, Math.min(1,
                                bridge.voiceEnrollNeeded > 0
                                ? bridge.voiceEnrollSampleCount / bridge.voiceEnrollNeeded : 0))
                            height: parent.height
                            radius: 2
                            color: Theme.primary
                        }
                    }

                    Text {
                        Layout.fillWidth: true
                        visible: bridge.voiceEnrollText.length > 0
                        text: bridge.voiceEnrollText
                        color: Theme.textMuted
                        font.family: Theme.fontFamily
                        font.pixelSize: 11
                        wrapMode: Text.WordWrap
                    }

                    Item { Layout.fillHeight: true }

                    RowLayout {
                        Layout.fillWidth: true
                        spacing: 8
                        MButton {
                            primary: true
                            text: bridge.voiceEnrollBusy
                                  ? "Recording…"
                                  : (bridge.voiceEnrollSampleCount > 0 ? "Record next sample" : "Record sample")
                            iconName: "mic"
                            busy: bridge.voiceEnrollBusy
                            enabled: bridge.voiceEnrollReady && !bridge.voiceEnrollBusy
                            onClicked: bridge.captureVoiceSample()
                        }
                        MButton {
                            text: "Reset voiceprint"
                            iconName: "history"
                            subtle: true
                            enabled: bridge.voiceprintEnrolled && !bridge.voiceEnrollBusy
                            onClicked: bridge.resetVoiceprint()
                        }
                    }
                }
            }

            // -- activity / security message --------------------------
            GlassCard {
                Layout.fillWidth: true
                Layout.preferredHeight: Math.max(170, 110 + Math.max(1, Math.min(6, bridge.securityAlerts.length)) * 44)
                pad: 20

                ColumnLayout {
                    anchors.fill: parent
                    spacing: 10

                    RowLayout {
                        Layout.fillWidth: true
                        spacing: 8
                        Icon { name: "shield"; glyphSize: 18 }
                        Text {
                            text: "Security activity"
                            color: Theme.text
                            font.family: Theme.fontFamily
                            font.pixelSize: 15
                            font.weight: Font.DemiBold
                        }
                        Item { Layout.fillWidth: true }
                        Text {
                            visible: bridge.securityMessage.length > 0
                            text: bridge.securityMessage
                            color: Theme.textMuted
                            font.family: Theme.fontFamily
                            font.pixelSize: 11
                            elide: Text.ElideRight
                            Layout.maximumWidth: 440
                        }
                    }

                    Rectangle {
                        Layout.fillWidth: true
                        Layout.preferredHeight: 1
                        color: Qt.rgba(Theme.text.r, Theme.text.g, Theme.text.b, 0.08)
                    }

                    Text {
                        visible: bridge.securityAlerts.length === 0
                        Layout.fillWidth: true
                        text: "No unauthorized attempts recorded."
                        color: Theme.textMuted
                        font.family: Theme.fontFamily
                        font.pixelSize: 12
                    }

                    Repeater {
                        model: bridge.securityAlerts.slice(0, 6)
                        delegate: RowLayout {
                            required property var modelData
                            Layout.fillWidth: true
                            spacing: 12

                            Rectangle {
                                width: 7
                                height: 7
                                radius: 4
                                color: Theme.textMuted
                            }
                            Text {
                                Layout.preferredWidth: 150
                                text: modelData.timestamp || "—"
                                color: Theme.textMuted
                                font.family: Theme.fontFamily
                                font.pixelSize: 11
                                elide: Text.ElideRight
                            }
                            Text {
                                Layout.fillWidth: true
                                text: modelData.detail || ""
                                color: Theme.text
                                font.family: Theme.fontFamily
                                font.pixelSize: 12
                                elide: Text.ElideRight
                            }
                        }
                    }
                }
            }

            Item { Layout.preferredHeight: 4 }
        }
    }
}
