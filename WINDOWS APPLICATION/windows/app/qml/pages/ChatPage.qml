import QtQuick
import QtQuick.Controls
import QtQuick.Layouts
import "../components"

Item {
    id: page

    property bool stickBottom: true
    readonly property var suggestions: [
        "Eppadi irukka?",
        "Oru chinna kavithai sollu",
        "Enna panra inniki?"
    ]

    function submit() {
        var text = input.text.trim()
        if (text.length === 0 || bridge.chatBusy) {
            return
        }
        bridge.sendMessage(text)
        input.text = ""
    }

    function sendSuggestion(text) {
        if (bridge.chatBusy) {
            return
        }
        bridge.sendMessage(text)
    }

    Component.onCompleted: Qt.callLater(list.positionViewAtEnd)

    ColumnLayout {
        anchors.fill: parent
        spacing: 12

        // -- toolbar ---------------------------------------------------
        GlassCard {
            Layout.fillWidth: true
            pad: 9
            implicitHeight: 54

            RowLayout {
                anchors.fill: parent
                spacing: 8

                Text {
                    text: "PERSONA"
                    color: Theme.textMuted
                    font.family: Theme.fontFamily
                    font.pixelSize: 10
                    font.weight: Font.DemiBold
                    font.letterSpacing: 1.3
                    Layout.leftMargin: 6
                }
                Repeater {
                    model: bridge.personalities
                    delegate: MButton {
                        required property var modelData
                        small: true
                        text: modelData.label
                        checked: bridge.chatPersona === modelData.key
                        enabled: !bridge.chatBusy
                        onClicked: bridge.setPersona(modelData.key)
                    }
                }
                Item { Layout.fillWidth: true }
                Pill {
                    visible: bridge.chatModel.length > 0
                    text: bridge.chatModel
                }
                MButton {
                    visible: bridge.cloudAvailable
                    small: true
                    text: "Cloud"
                    iconName: "cloud"
                    checked: bridge.chatCloud
                    onClicked: bridge.setChatCloud(!bridge.chatCloud)
                }
                MButton {
                    small: true
                    text: "New chat"
                    iconName: "chat"
                    subtle: true
                    enabled: !bridge.chatBusy
                    onClicked: bridge.newChat()
                }
            }
        }

        // -- offline / error banner -----------------------------------
        Rectangle {
            Layout.fillWidth: true
            visible: bridge.chatBanner.length > 0
            implicitHeight: 44
            radius: 12
            color: Qt.rgba(Theme.text.r, Theme.text.g, Theme.text.b, 0.07)
            border.width: 1
            border.color: Qt.rgba(Theme.text.r, Theme.text.g, Theme.text.b, 0.28)

            RowLayout {
                anchors.fill: parent
                anchors.leftMargin: 14
                anchors.rightMargin: 8
                spacing: 10

                Icon { name: "info"; glyphSize: 16 }
                Text {
                    Layout.fillWidth: true
                    text: bridge.chatBanner
                    color: Theme.text
                    font.family: Theme.fontFamily
                    font.pixelSize: 12
                    elide: Text.ElideRight
                }
                MButton {
                    small: true
                    subtle: true
                    text: "Dismiss"
                    onClicked: bridge.dismissBanner()
                }
            }
        }

        // -- conversation ---------------------------------------------
        GlassCard {
            Layout.fillWidth: true
            Layout.fillHeight: true
            pad: 0

            Item {
                anchors.fill: parent
                clip: true

                ListView {
                    id: list
                    anchors.fill: parent
                    anchors.margins: 16
                    anchors.rightMargin: 8
                    clip: true
                    spacing: 14
                    model: bridge.chatMessages
                    visible: count > 0 || bridge.chatBusy
                    boundsBehavior: Flickable.StopAtBounds

                    ScrollBar.vertical: ScrollBar { policy: ScrollBar.AsNeeded }

                    onCountChanged: {
                        if (page.stickBottom) {
                            Qt.callLater(list.positionViewAtEnd)
                        }
                    }
                    onContentHeightChanged: {
                        if (page.stickBottom && bridge.chatBusy) {
                            Qt.callLater(list.positionViewAtEnd)
                        }
                    }
                    onMovementEnded: page.stickBottom = atYEnd

                    delegate: Item {
                        id: msgRow
                        required property var modelData
                        readonly property bool mine: modelData.role === "user"
                        readonly property real maxBubble: list.width * 0.72
                        width: list.width - 10
                        height: bubbleColumn.height

                        TextMetrics {
                            id: metrics
                            font: bubbleText.font
                            text: msgRow.modelData.text
                        }

                        Row {
                            anchors.right: msgRow.mine ? parent.right : undefined
                            anchors.left: msgRow.mine ? undefined : parent.left
                            spacing: 10
                            layoutDirection: msgRow.mine ? Qt.RightToLeft : Qt.LeftToRight

                            Rectangle {
                                visible: !msgRow.mine
                                width: 28
                                height: 28
                                radius: 14
                                color: Qt.rgba(Theme.text.r, Theme.text.g, Theme.text.b, 0.10)
                                border.width: 1
                                border.color: Qt.rgba(Theme.text.r, Theme.text.g, Theme.text.b, 0.22)
                                anchors.bottom: parent.bottom
                                anchors.bottomMargin: 18
                                Text {
                                    anchors.centerIn: parent
                                    text: "M"
                                    color: Theme.text
                                    font.family: Theme.fontFamily
                                    font.pixelSize: 12
                                    font.weight: Font.Bold
                                }
                            }

                            Column {
                                id: bubbleColumn
                                spacing: 5

                                Rectangle {
                                    id: bubble
                                    width: Math.min(msgRow.maxBubble, Math.max(84, metrics.advanceWidth + 32))
                                    height: bubbleText.implicitHeight + 24
                                    radius: 16
                                    color: msgRow.mine
                                           ? Theme.primary
                                           : Qt.rgba(Theme.text.r, Theme.text.g, Theme.text.b, 0.07)
                                    border.width: msgRow.mine ? 0 : 1
                                    border.color: Qt.rgba(Theme.text.r, Theme.text.g, Theme.text.b, 0.10)

                                    Text {
                                        id: bubbleText
                                        anchors.left: parent.left
                                        anchors.right: parent.right
                                        anchors.verticalCenter: parent.verticalCenter
                                        anchors.leftMargin: 14
                                        anchors.rightMargin: 14
                                        text: msgRow.modelData.text
                                        textFormat: Text.PlainText
                                        wrapMode: Text.Wrap
                                        color: msgRow.mine ? Theme.background : Theme.text
                                        font.family: Theme.fontFamily
                                        font.pixelSize: 13
                                        lineHeight: 1.22
                                    }
                                }

                                Row {
                                    spacing: 6
                                    anchors.right: msgRow.mine ? parent.right : undefined
                                    opacity: 0.78

                                    Text {
                                        text: msgRow.mine ? "You" : "Maya"
                                        color: Theme.textMuted
                                        font.family: Theme.fontFamily
                                        font.pixelSize: 10
                                        font.weight: Font.DemiBold
                                    }
                                    Text {
                                        visible: !msgRow.mine && msgRow.modelData.source === "cloud"
                                        text: "· Cloud"
                                        color: Theme.textMuted
                                        font.family: Theme.fontFamily
                                        font.pixelSize: 10
                                    }
                                    Text {
                                        visible: msgRow.modelData.stopped === true
                                        text: "· Stopped"
                                        color: Theme.textMuted
                                        font.family: Theme.fontFamily
                                        font.pixelSize: 10
                                    }
                                }
                            }
                        }
                    }

                    footer: Item {
                        width: list.width - 10
                        height: bridge.chatBusy ? typingColumn.height + 14 : 0

                        Row {
                            visible: bridge.chatBusy
                            spacing: 10

                            Rectangle {
                                width: 28
                                height: 28
                                radius: 14
                                color: Qt.rgba(Theme.text.r, Theme.text.g, Theme.text.b, 0.10)
                                border.width: 1
                                border.color: Qt.rgba(Theme.text.r, Theme.text.g, Theme.text.b, 0.22)
                                anchors.bottom: parent.bottom
                                anchors.bottomMargin: 18
                                Text {
                                    anchors.centerIn: parent
                                    text: "M"
                                    color: Theme.text
                                    font.family: Theme.fontFamily
                                    font.pixelSize: 12
                                    font.weight: Font.Bold
                                }
                            }

                            Column {
                                id: typingColumn
                                spacing: 5

                                Rectangle {
                                    width: streamMetrics.advanceWidth > 0
                                           ? Math.min(list.width * 0.60, Math.max(84, streamMetrics.advanceWidth + 32))
                                           : 190
                                    height: streamText.implicitHeight + 24
                                    radius: 16
                                    color: Qt.rgba(Theme.text.r, Theme.text.g, Theme.text.b, 0.07)
                                    border.width: 1
                                    border.color: Qt.rgba(Theme.text.r, Theme.text.g, Theme.text.b, 0.16)

                                    TextMetrics {
                                        id: streamMetrics
                                        font: streamText.font
                                        text: bridge.chatStreamingText
                                    }

                                    Text {
                                        id: streamText
                                        anchors.left: parent.left
                                        anchors.right: parent.right
                                        anchors.verticalCenter: parent.verticalCenter
                                        anchors.leftMargin: 14
                                        anchors.rightMargin: 14
                                        text: bridge.chatStreamingText.length > 0
                                              ? bridge.chatStreamingText
                                              : "Maya is thinking…"
                                        textFormat: Text.PlainText
                                        wrapMode: Text.Wrap
                                        color: Theme.text
                                        font.family: Theme.fontFamily
                                        font.pixelSize: 13
                                        lineHeight: 1.22
                                        opacity: bridge.chatStreamingText.length > 0 ? 1.0 : 0.72

                                        SequentialAnimation on opacity {
                                            running: bridge.chatBusy && bridge.chatStreamingText.length === 0
                                            loops: Animation.Infinite
                                            NumberAnimation { from: 0.75; to: 0.30; duration: 650; easing.type: Easing.InOutSine }
                                            NumberAnimation { from: 0.30; to: 0.75; duration: 650; easing.type: Easing.InOutSine }
                                        }
                                    }
                                }
                            }
                        }
                    }
                }

                // -- empty state --------------------------------------
                Column {
                    anchors.centerIn: parent
                    visible: list.count === 0 && !bridge.chatBusy
                    width: Math.min(parent.width - 80, 520)
                    spacing: 12

                    Rectangle {
                        width: 70
                        height: 70
                        radius: 35
                        anchors.horizontalCenter: parent.horizontalCenter
                        color: Qt.rgba(Theme.text.r, Theme.text.g, Theme.text.b, 0.06)
                        border.width: 1
                        border.color: Qt.rgba(Theme.text.r, Theme.text.g, Theme.text.b, 0.24)
                        Text {
                            anchors.centerIn: parent
                            text: "M"
                            color: Theme.text
                            font.family: Theme.fontFamily
                            font.pixelSize: 28
                            font.weight: Font.Bold
                        }
                    }
                    Text {
                        anchors.horizontalCenter: parent.horizontalCenter
                        text: "Vanakkam da! Naan Maya."
                        color: Theme.text
                        font.family: Theme.fontFamily
                        font.pixelSize: 20
                        font.weight: Font.DemiBold
                    }
                    Text {
                        anchors.horizontalCenter: parent.horizontalCenter
                        width: parent.width
                        horizontalAlignment: Text.AlignHCenter
                        text: "Tanglish la pesalaam. Ellame local — un laptop la mattum."
                        color: Theme.textMuted
                        font.family: Theme.fontFamily
                        font.pixelSize: 12
                        wrapMode: Text.WordWrap
                    }
                    Item { width: 1; height: 4 }
                    Flow {
                        anchors.horizontalCenter: parent.horizontalCenter
                        width: parent.width
                        spacing: 8
                        Repeater {
                            model: page.suggestions
                            delegate: MButton {
                                required property var modelData
                                small: true
                                text: modelData
                                subtle: true
                                enabled: !bridge.chatBusy
                                onClicked: page.sendSuggestion(modelData)
                            }
                        }
                    }
                }
            }
        }

        // -- composer --------------------------------------------------
        GlassCard {
            Layout.fillWidth: true
            pad: 8
            implicitHeight: 64

            RowLayout {
                anchors.fill: parent
                spacing: 8

                TextArea {
                    id: input
                    Layout.fillWidth: true
                    Layout.fillHeight: true
                    placeholderText: "Message Maya…  (Enter to send, Shift+Enter for a new line)"
                    placeholderTextColor: Qt.rgba(Theme.textMuted.r, Theme.textMuted.g, Theme.textMuted.b, 0.85)
                    color: Theme.text
                    selectionColor: Qt.rgba(Theme.primary.r, Theme.primary.g, Theme.primary.b, 0.30)
                    selectedTextColor: Theme.text
                    wrapMode: TextEdit.Wrap
                    selectByMouse: true
                    font.family: Theme.fontFamily
                    font.pixelSize: 13
                    leftPadding: 14
                    rightPadding: 14
                    topPadding: 9
                    bottomPadding: 9
                    background: Rectangle {
                        radius: 14
                        color: Qt.rgba(Theme.text.r, Theme.text.g, Theme.text.b, Theme.dark ? 0.05 : 0.04)
                        border.width: 1
                        border.color: input.activeFocus
                                      ? Qt.rgba(Theme.primary.r, Theme.primary.g, Theme.primary.b, 0.50)
                                      : Qt.rgba(Theme.text.r, Theme.text.g, Theme.text.b, 0.12)
                    }
                    Keys.onPressed: function(event) {
                        if ((event.key === Qt.Key_Return || event.key === Qt.Key_Enter)
                                && !(event.modifiers & Qt.ShiftModifier)) {
                            event.accepted = true
                            page.submit()
                        }
                    }
                }

                MButton {
                    visible: !bridge.chatBusy
                    Layout.preferredWidth: 46
                    Layout.preferredHeight: 46
                    iconName: "send"
                    primary: true
                    enabled: input.text.trim().length > 0
                    onClicked: page.submit()
                }
                MButton {
                    visible: bridge.chatBusy
                    Layout.preferredWidth: 46
                    Layout.preferredHeight: 46
                    iconName: "stop"
                    danger: true
                    onClicked: bridge.cancelChat()
                }
            }
        }
    }
}
