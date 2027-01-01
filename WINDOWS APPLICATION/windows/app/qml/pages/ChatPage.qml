import QtQuick
import QtQuick.Controls
import QtQuick.Layouts
import "../components"

// Neon-glass conversation page matching the blue voice-assistant shell.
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

    function applyDraft() {
        var draft = String(bridge.chatDraft || "")
        if (draft.length > 0) {
            input.text = draft
            bridge.clearChatDraft()
            input.forceActiveFocus()
        }
    }

    function bannerTone(kind) {
        if (kind === "error") {
            return Theme.error
        }
        if (kind === "warn") {
            return Theme.warning
        }
        return Theme.cyan
    }

    Component.onCompleted: {
        Qt.callLater(list.positionViewAtEnd)
        Qt.callLater(page.applyDraft)
    }

    Connections {
        target: bridge
        function onChatDraftChanged() { page.applyDraft() }
    }

    ColumnLayout {
        anchors.fill: parent
        spacing: 12

        // -- toolbar ---------------------------------------------------
        GlassCard {
            Layout.fillWidth: true
            pad: 9
            implicitHeight: 56
            strong: true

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
            id: banner
            readonly property color tone: page.bannerTone(bridge.chatBannerKind)

            Layout.fillWidth: true
            visible: bridge.chatBanner.length > 0
            implicitHeight: 44
            radius: 14
            color: Qt.rgba(tone.r, tone.g, tone.b, Theme.dark ? 0.16 : 0.12)
            border.width: 1
            border.color: Qt.rgba(tone.r, tone.g, tone.b, 0.55)

            RowLayout {
                anchors.fill: parent
                anchors.leftMargin: 14
                anchors.rightMargin: 8
                spacing: 10

                Icon { name: "info"; glyphSize: 16; token: "warning" }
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

                            // Maya avatar (soft glass orb with cyan rim)
                            Item {
                                visible: !msgRow.mine
                                width: 30
                                height: 30
                                anchors.bottom: parent.bottom
                                anchors.bottomMargin: 18

                                Rectangle {
                                    anchors.fill: parent
                                    radius: 15
                                    gradient: Gradient {
                                        GradientStop { position: 0.0; color: "#3AA8FF" }
                                        GradientStop { position: 0.55; color: "#1556C8" }
                                        GradientStop { position: 1.0; color: "#0A2A6E" }
                                    }
                                    border.width: 1.2
                                    border.color: Theme.cyan
                                }
                                Image {
                                    id: msgAvatarImage
                                    anchors.fill: parent
                                    anchors.margins: 1
                                    source: bridge.avatarSource
                                    sourceSize: Qt.size(60, 60)
                                    fillMode: Image.PreserveAspectFit
                                    smooth: true
                                    cache: true
                                    visible: status === Image.Ready
                                }
                                Text {
                                    anchors.centerIn: parent
                                    visible: msgAvatarImage.status !== Image.Ready
                                    text: "M"
                                    color: Theme.white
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
                                    radius: 17
                                    gradient: msgRow.mine ? userGradient : null
                                    color: msgRow.mine
                                           ? "transparent"
                                           : (Theme.dark
                                              ? Qt.rgba(Theme.primary.r, Theme.primary.g, Theme.primary.b, 0.10)
                                              : Qt.rgba(Theme.primary.r, Theme.primary.g, Theme.primary.b, 0.08))
                                    border.width: 1
                                    border.color: msgRow.mine
                                                  ? Qt.rgba(Theme.cyan.r, Theme.cyan.g, Theme.cyan.b, 0.65)
                                                  : Theme.glassBorder

                                    Gradient {
                                        id: userGradient
                                        GradientStop { position: 0.0; color: Theme.blue }
                                        GradientStop { position: 1.0; color: Theme.primary }
                                    }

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
                                        color: msgRow.mine ? Theme.onPrimary : Theme.text
                                        font.family: Theme.fontFamily
                                        font.pixelSize: 13
                                        lineHeight: 1.22
                                    }
                                }

                                Row {
                                    spacing: 6
                                    anchors.right: msgRow.mine ? parent.right : undefined
                                    opacity: 0.82

                                    Text {
                                        text: msgRow.mine ? "You" : "Maya"
                                        color: msgRow.mine ? Theme.textMuted : Theme.cyan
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
                                width: 30
                                height: 30
                                radius: 15
                                anchors.bottom: parent.bottom
                                anchors.bottomMargin: 18
                                gradient: Gradient {
                                    GradientStop { position: 0.0; color: "#3AA8FF" }
                                    GradientStop { position: 0.55; color: "#1556C8" }
                                    GradientStop { position: 1.0; color: "#0A2A6E" }
                                }
                                border.width: 1.2
                                border.color: Theme.cyan
                                Text {
                                    anchors.centerIn: parent
                                    text: "M"
                                    color: Theme.white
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
                                    radius: 17
                                    color: Theme.dark
                                           ? Qt.rgba(Theme.primary.r, Theme.primary.g, Theme.primary.b, 0.10)
                                           : Qt.rgba(Theme.primary.r, Theme.primary.g, Theme.primary.b, 0.08)
                                    border.width: 1
                                    border.color: Theme.glassBorder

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
                    width: Math.min(parent.width - 80, 540)
                    spacing: 12

                    NeonLogo {
                        anchors.horizontalCenter: parent.horizontalCenter
                        size: 72
                        pulse: true
                    }
                    Text {
                        anchors.horizontalCenter: parent.horizontalCenter
                        text: "Vanakkam da! Naan Maya."
                        color: Theme.text
                        font.family: Theme.fontFamily
                        font.pixelSize: 22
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
                    Item { width: 1; height: 2 }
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
            implicitHeight: 66
            strong: true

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
                    selectionColor: Qt.rgba(Theme.primary.r, Theme.primary.g, Theme.primary.b, 0.34)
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
                        color: Theme.field
                        border.width: 1
                        border.color: input.activeFocus
                                      ? Theme.cyan
                                      : Theme.glassBorder
                        Behavior on border.color { ColorAnimation { duration: 110 } }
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
