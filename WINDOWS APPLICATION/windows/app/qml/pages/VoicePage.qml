import QtQuick
import QtQuick.Controls
import QtQuick.Layouts
import "../components"

Item {
    id: page

    RowLayout {
        anchors.fill: parent
        spacing: 16

        // -- voice control card ----------------------------------------
        GlassCard {
            Layout.preferredWidth: 390
            Layout.fillHeight: true
            pad: 24

            ColumnLayout {
                anchors.fill: parent
                spacing: 10

                Item {
                    Layout.alignment: Qt.AlignHCenter
                    Layout.topMargin: 6
                    Layout.preferredWidth: 210
                    Layout.preferredHeight: 210

                    Repeater {
                        model: 3
                        delegate: Rectangle {
                            required property int index
                            anchors.centerIn: parent
                            width: 150 + index * 26
                            height: width
                            radius: width / 2
                            color: "transparent"
                            border.width: 1
                            border.color: Qt.rgba(Theme.text.r, Theme.text.g, Theme.text.b,
                                                  bridge.voiceListening ? 0.22 : 0.08)
                            opacity: bridge.voiceListening ? 1.0 : 0.6

                            SequentialAnimation on scale {
                                running: bridge.voiceListening
                                loops: Animation.Infinite
                                NumberAnimation {
                                    from: 1.0
                                    to: 1.12 + index * 0.03
                                    duration: 1100 + index * 220
                                    easing.type: Easing.InOutSine
                                }
                                NumberAnimation {
                                    from: 1.12 + index * 0.03
                                    to: 1.0
                                    duration: 1100 + index * 220
                                    easing.type: Easing.InOutSine
                                }
                            }
                        }
                    }

                    Rectangle {
                        anchors.centerIn: parent
                        width: 148
                        height: 148
                        radius: 74
                        color: "transparent"
                        gradient: Gradient {
                            GradientStop {
                                position: 0.0
                                color: Qt.rgba(Theme.text.r, Theme.text.g, Theme.text.b,
                                               bridge.voiceListening ? 0.18 : 0.10)
                            }
                            GradientStop {
                                position: 1.0
                                color: Qt.rgba(Theme.text.r, Theme.text.g, Theme.text.b, 0.03)
                            }
                        }
                        border.width: 1
                        border.color: Qt.rgba(Theme.text.r, Theme.text.g, Theme.text.b,
                                              bridge.voiceListening ? 0.55 : 0.22)

                        Icon {
                            anchors.centerIn: parent
                            name: "waveform"
                            glyphSize: 44
                            token: "text"
                            opacity: bridge.voiceEnabled ? 0.92 : 0.35
                        }
                    }
                }

                Text {
                    Layout.alignment: Qt.AlignHCenter
                    text: "MAYA VOICE"
                    color: Theme.text
                    font.family: Theme.fontFamily
                    font.pixelSize: 15
                    font.weight: Font.Bold
                    font.letterSpacing: 2.2
                }

                Text {
                    Layout.alignment: Qt.AlignHCenter
                    Layout.fillWidth: true
                    horizontalAlignment: Text.AlignHCenter
                    text: {
                        if (!bridge.voiceEnabled) {
                            return "Voice is off — turn it on below."
                        }
                        if (bridge.voiceListening) {
                            return "Listening… speak now"
                        }
                        if (bridge.voiceSpeaking) {
                            return "Maya is speaking…"
                        }
                        return "Tap the mic to talk to Maya"
                    }
                    color: bridge.voiceListening || bridge.voiceSpeaking ? Theme.text : Theme.textMuted
                    font.family: Theme.fontFamily
                    font.pixelSize: 12
                    wrapMode: Text.WordWrap
                }

                Item { Layout.preferredHeight: 2 }

                // mic button
                Rectangle {
                    id: micButton
                    Layout.alignment: Qt.AlignHCenter
                    width: 78
                    height: 78
                    radius: 39
                    opacity: bridge.voiceEnabled ? 1.0 : 0.35
                    scale: micArea.pressed ? 0.95 : 1.0
                    color: bridge.voiceListening ? Qt.rgba(Theme.text.r, Theme.text.g, Theme.text.b, 0.14) : Theme.primary
                    border.width: bridge.voiceListening ? 1 : 0
                    border.color: Qt.rgba(Theme.text.r, Theme.text.g, Theme.text.b, 0.45)
                    Behavior on color { ColorAnimation { duration: 140 } }
                    Behavior on scale { NumberAnimation { duration: 90 } }

                    Icon {
                        anchors.centerIn: parent
                        name: bridge.voiceListening ? "stop" : "mic"
                        glyphSize: 28
                        token: bridge.voiceListening ? "text" : "background"
                    }

                    MouseArea {
                        id: micArea
                        anchors.fill: parent
                        enabled: bridge.voiceEnabled
                        hoverEnabled: true
                        cursorShape: Qt.PointingHandCursor
                        onClicked: {
                            if (bridge.voiceListening) {
                                bridge.cancelVoice()
                            } else {
                                bridge.listenVoice()
                            }
                        }
                    }
                }

                RowLayout {
                    Layout.alignment: Qt.AlignHCenter
                    spacing: 8

                    MButton {
                        small: true
                        text: "English"
                        checked: bridge.voiceLanguage === "en"
                        enabled: !bridge.voiceListening
                        onClicked: bridge.setVoiceLanguage("en")
                    }
                    MButton {
                        small: true
                        text: "Tamil"
                        checked: bridge.voiceLanguage === "ta"
                        enabled: !bridge.voiceListening
                        onClicked: bridge.setVoiceLanguage("ta")
                    }
                    MButton {
                        small: true
                        text: "Stop speaking"
                        iconName: "stop"
                        visible: bridge.voiceSpeaking
                        onClicked: bridge.stopSpeaking()
                    }
                }

                Rectangle {
                    Layout.fillWidth: true
                    Layout.preferredHeight: 1
                    color: Qt.rgba(Theme.text.r, Theme.text.g, Theme.text.b, 0.10)
                    Layout.topMargin: 4
                    Layout.bottomMargin: 2
                }

                RowLayout {
                    Layout.fillWidth: true
                    spacing: 10

                    Column {
                        Layout.fillWidth: true
                        spacing: 2
                        Text {
                            text: "Voice assistant"
                            color: Theme.text
                            font.family: Theme.fontFamily
                            font.pixelSize: 13
                            font.weight: Font.Medium
                        }
                        Text {
                            text: "Mic + replies stay on this laptop"
                            color: Theme.textMuted
                            font.family: Theme.fontFamily
                            font.pixelSize: 11
                        }
                    }
                    MToggle {
                        checked: bridge.voiceEnabled
                        onToggled: function(value) { bridge.setVoiceEnabled(value) }
                    }
                }

                RowLayout {
                    Layout.fillWidth: true
                    spacing: 10

                    Column {
                        Layout.fillWidth: true
                        spacing: 2
                        Text {
                            text: "Wake listening"
                            color: Theme.text
                            font.family: Theme.fontFamily
                            font.pixelSize: 13
                            font.weight: Font.Medium
                        }
                        Text {
                            text: bridge.voiceWakeText.length > 0
                                  ? bridge.voiceWakeText
                                  : "Say 'Maya Maya Maya' / clap to wake"
                            color: Theme.textMuted
                            font.family: Theme.fontFamily
                            font.pixelSize: 11
                        }
                    }
                    MToggle {
                        checked: bridge.voiceWakeEnabled
                        onToggled: function(value) { bridge.setWakeMode(value) }
                    }
                }

                RowLayout {
                    Layout.fillWidth: true
                    spacing: 12

                    Text {
                        text: "Volume"
                        color: Theme.text
                        font.family: Theme.fontFamily
                        font.pixelSize: 12
                        font.weight: Font.Medium
                    }
                    Slider {
                        id: volumeSlider
                        Layout.fillWidth: true
                        from: 0
                        to: 100
                        stepSize: 10
                        snapMode: Slider.SnapAlways
                        background: Rectangle {
                            x: volumeSlider.leftPadding
                            y: volumeSlider.topPadding + (volumeSlider.availableHeight - height) / 2
                            width: volumeSlider.availableWidth
                            height: 5
                            radius: 3
                            color: Qt.rgba(Theme.text.r, Theme.text.g, Theme.text.b, 0.14)
                            Rectangle {
                                width: volumeSlider.visualPosition * parent.width
                                height: parent.height
                                radius: 3
                                color: Theme.primary
                            }
                        }
                        handle: Rectangle {
                            x: volumeSlider.leftPadding + volumeSlider.visualPosition * (volumeSlider.availableWidth - width)
                            y: volumeSlider.topPadding + (volumeSlider.availableHeight - height) / 2
                            width: 16
                            height: 16
                            radius: 8
                            color: Theme.background
                            border.width: 2
                            border.color: Theme.primary
                        }
                        Binding {
                            target: volumeSlider
                            property: "value"
                            value: bridge.voiceVolume
                            when: !volumeSlider.pressed
                        }
                        onMoved: bridge.setVoiceVolume(Math.round(value))
                    }
                    Text {
                        text: bridge.voiceVolume + "%"
                        color: Theme.textMuted
                        font.family: Theme.fontFamily
                        font.pixelSize: 11
                        Layout.preferredWidth: 34
                        horizontalAlignment: Text.AlignRight
                    }
                }

                Item { Layout.fillHeight: true }

                RowLayout {
                    Layout.fillWidth: true
                    spacing: 8
                    Pill {
                        text: bridge.voiceSttAvailable ? "STT ready" : "STT missing"
                        state: bridge.voiceSttAvailable ? "ok" : "warn"
                    }
                    Pill {
                        text: bridge.voiceTtsAvailable ? "TTS ready" : "TTS missing"
                        state: bridge.voiceTtsAvailable ? "ok" : "warn"
                    }
                    Item { Layout.fillWidth: true }
                    MButton {
                        small: true
                        text: "Test voice"
                        iconName: "waveform"
                        enabled: bridge.voiceEnabled
                        onClicked: bridge.testVoice()
                    }
                }
            }
        }

        // -- transcript card -------------------------------------------
        GlassCard {
            Layout.fillWidth: true
            Layout.fillHeight: true
            pad: 0

            ColumnLayout {
                anchors.fill: parent
                spacing: 0

                RowLayout {
                    Layout.fillWidth: true
                    Layout.leftMargin: 20
                    Layout.rightMargin: 16
                    Layout.topMargin: 16
                    Layout.bottomMargin: 10
                    spacing: 8

                    Text {
                        text: "Transcript"
                        color: Theme.text
                        font.family: Theme.fontFamily
                        font.pixelSize: 15
                        font.weight: Font.DemiBold
                    }
                    Pill {
                        text: bridge.voiceSttEngine.length > 0 ? "STT · " + bridge.voiceSttEngine : "STT"
                    }
                    Pill {
                        text: bridge.voiceTtsEngine.length > 0 ? "TTS · " + bridge.voiceTtsEngine : "TTS"
                    }
                    Item { Layout.fillWidth: true }
                    MButton {
                        small: true
                        subtle: true
                        text: "Clear"
                        visible: bridge.voiceLog.length > 0
                        onClicked: bridge.clearVoiceLog()
                    }
                }

                Rectangle {
                    Layout.fillWidth: true
                    Layout.preferredHeight: 1
                    color: Qt.rgba(Theme.text.r, Theme.text.g, Theme.text.b, 0.08)
                }

                Item {
                    Layout.fillWidth: true
                    Layout.fillHeight: true

                    ListView {
                        id: logList
                        anchors.fill: parent
                        anchors.margins: 16
                        clip: true
                        spacing: 12
                        model: bridge.voiceLog
                        visible: count > 0
                        boundsBehavior: Flickable.StopAtBounds
                        ScrollBar.vertical: ScrollBar { policy: ScrollBar.AsNeeded }
                        onCountChanged: Qt.callLater(logList.positionViewAtEnd)
                        onContentHeightChanged: {
                            if (atYEnd) {
                                Qt.callLater(logList.positionViewAtEnd)
                            }
                        }

                        delegate: Item {
                            id: logRow
                            required property var modelData
                            readonly property bool isUser: modelData.role === "user"
                            readonly property bool isSystem: modelData.role === "system"
                            width: logList.width - 8
                            height: isSystem ? Math.max(18, sysText.implicitHeight)
                                             : (logRow.modelData.role === "user" || logRow.modelData.role === "assistant"
                                                ? bubble.height : 0)

                            Text {
                                id: sysText
                                visible: logRow.isSystem
                                width: parent.width
                                anchors.horizontalCenter: parent.horizontalCenter
                                text: logRow.isSystem ? logRow.modelData.text : ""
                                color: Theme.textMuted
                                font.family: Theme.fontFamily
                                font.pixelSize: 11
                                font.italic: true
                                wrapMode: Text.Wrap
                                horizontalAlignment: Text.AlignHCenter
                            }

                            Rectangle {
                                id: bubble
                                visible: !logRow.isSystem
                                anchors.right: logRow.isUser ? parent.right : undefined
                                anchors.left: logRow.isUser ? undefined : parent.left
                                width: Math.min(logList.width * 0.76, Math.max(84, logMetrics.advanceWidth + 28))
                                height: bubbleText.implicitHeight + 20
                                radius: 14
                                color: logRow.isUser
                                       ? Theme.primary
                                       : Qt.rgba(Theme.text.r, Theme.text.g, Theme.text.b, 0.07)
                                border.width: logRow.isUser ? 0 : 1
                                border.color: Qt.rgba(Theme.text.r, Theme.text.g, Theme.text.b, 0.10)

                                TextMetrics {
                                    id: logMetrics
                                    font: bubbleText.font
                                    text: logRow.modelData.text
                                }

                                Text {
                                    id: bubbleText
                                    anchors.left: parent.left
                                    anchors.right: parent.right
                                    anchors.verticalCenter: parent.verticalCenter
                                    anchors.leftMargin: 14
                                    anchors.rightMargin: 14
                                    visible: !logRow.isSystem
                                    text: logRow.isSystem ? "" : logRow.modelData.text
                                    textFormat: Text.PlainText
                                    wrapMode: Text.Wrap
                                    color: logRow.isUser ? Theme.background : Theme.text
                                    font.family: Theme.fontFamily
                                    font.pixelSize: 12
                                    lineHeight: 1.2
                                }
                            }
                        }
                    }

                    Column {
                        anchors.centerIn: parent
                        visible: logList.count === 0
                        spacing: 8

                        Icon {
                            anchors.horizontalCenter: parent.horizontalCenter
                            name: "chat"
                            glyphSize: 30
                            token: "textMuted"
                            opacity: 0.7
                        }
                        Text {
                            anchors.horizontalCenter: parent.horizontalCenter
                            text: "Voice conversation appears here"
                            color: Theme.textMuted
                            font.family: Theme.fontFamily
                            font.pixelSize: 12
                        }
                        Text {
                            anchors.horizontalCenter: parent.horizontalCenter
                            text: "Ask in Tanglish, English or Tamil"
                            color: Theme.textMuted
                            opacity: 0.7
                            font.family: Theme.fontFamily
                            font.pixelSize: 11
                        }
                    }
                }
            }
        }
    }
}
