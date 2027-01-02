import QtQuick
import QtQuick.Controls
import QtQuick.Layouts
import "../components"

// Liquid-glass conversation page — milky frosted surfaces on the blue shell.
Item {
    id: page

    property bool stickBottom: true
    readonly property color userTextColor: "#F5FAFF"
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

    function messageTime(value) {
        var stamp = Number(value || 0)
        if (!(stamp > 0)) {
            return ""
        }
        return Qt.formatDateTime(new Date(stamp * 1000), "hh:mm AP")
    }

    function messageMeta(item) {
        var parts = []
        if (item && item.source === "cloud") {
            parts.push("Cloud")
        }
        if (item && item.stopped === true) {
            parts.push("Stopped")
        }
        return parts.join(" · ")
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
        spacing: 10

        // -- toolbar ---------------------------------------------------
        LiquidGlassCard {
            Layout.fillWidth: true
            pad: 8
            implicitHeight: 52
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
            radius: 16
            color: Qt.rgba(tone.r, tone.g, tone.b, Theme.dark ? 0.18 : 0.14)
            border.width: 1
            border.color: Qt.rgba(tone.r, tone.g, tone.b, 0.55)

            // Milky specular rim so alerts sit on the same frosted surface.
            Rectangle {
                anchors.left: parent.left
                anchors.right: parent.right
                anchors.top: parent.top
                anchors.leftMargin: banner.radius
                anchors.rightMargin: banner.radius
                height: 1
                color: Theme.dark ? Qt.rgba(1.0, 1.0, 1.0, 0.16)
                                  : Qt.rgba(1.0, 1.0, 1.0, 0.72)
            }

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
        LiquidGlassCard {
            Layout.fillWidth: true
            Layout.fillHeight: true
            pad: 0
            glow: true

            Item {
                anchors.fill: parent
                clip: true

                ListView {
                    id: list
                    anchors.fill: parent
                    anchors.leftMargin: 16
                    anchors.rightMargin: 8
                    anchors.topMargin: 16
                    anchors.bottomMargin: 14
                    clip: true
                    spacing: 16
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
                        readonly property real maxBubble: Math.min(list.width * 0.66, 660)
                        readonly property string meta: page.messageMeta(modelData)
                        readonly property string stamp: page.messageTime(modelData.time)
                        width: list.width - 8
                        height: bubbleRow.height

                        TextMetrics {
                            id: metrics
                            font: bubbleText.font
                            text: msgRow.modelData.text
                        }

                        Row {
                            id: bubbleRow
                            anchors.right: msgRow.mine ? parent.right : undefined
                            anchors.left: msgRow.mine ? undefined : parent.left
                            spacing: 12
                            layoutDirection: msgRow.mine ? Qt.RightToLeft : Qt.LeftToRight

                            // Maya avatar — profile photo in a glowing glass ring.
                            Item {
                                visible: !msgRow.mine
                                width: 44
                                height: 44
                                anchors.top: parent.top
                                anchors.topMargin: 2

                                Rectangle {
                                    anchors.fill: parent
                                    anchors.margins: -4
                                    radius: width / 2
                                    color: "transparent"
                                    border.width: 3
                                    border.color: Qt.rgba(Theme.cyan.r, Theme.cyan.g, Theme.cyan.b,
                                                          Theme.dark ? 0.28 : 0.20)
                                }
                                Rectangle {
                                    anchors.fill: parent
                                    radius: width / 2
                                    gradient: Gradient {
                                        GradientStop { position: 0.0; color: "#3AA8FF" }
                                        GradientStop { position: 0.55; color: "#1556C8" }
                                        GradientStop { position: 1.0; color: "#0A2A6E" }
                                    }
                                    border.width: 1.2
                                    border.color: Theme.cyan
                                }
                                Image {
                                    id: bubbleAvatarImage
                                    anchors.fill: parent
                                    anchors.margins: 1
                                    source: bridge.avatarSource.length > 0
                                            ? bridge.avatarSource
                                            : "../ui/assets/maya_avatar.png"
                                    sourceSize: Qt.size(88, 88)
                                    fillMode: Image.PreserveAspectFit
                                    smooth: true
                                    cache: true
                                    visible: status === Image.Ready
                                }
                                Text {
                                    anchors.centerIn: parent
                                    visible: bubbleAvatarImage.status !== Image.Ready
                                    text: "M"
                                    color: Theme.white
                                    font.family: Theme.fontFamily
                                    font.pixelSize: 16
                                    font.weight: Font.Bold
                                }
                            }

                            // User avatar — glass circle with a person glyph.
                            Item {
                                visible: msgRow.mine
                                width: 40
                                height: 40
                                anchors.top: parent.top
                                anchors.topMargin: 4

                                Rectangle {
                                    anchors.fill: parent
                                    radius: 20
                                    gradient: Gradient {
                                        GradientStop {
                                            position: 0.0
                                            color: Theme.dark
                                                ? Qt.rgba(0.25, 0.55, 0.98, 0.58)
                                                : Qt.rgba(0.16, 0.45, 0.92, 0.20)
                                        }
                                        GradientStop {
                                            position: 1.0
                                            color: Theme.dark
                                                ? Qt.rgba(0.06, 0.20, 0.52, 0.74)
                                                : Qt.rgba(0.12, 0.36, 0.82, 0.14)
                                        }
                                    }
                                    border.width: 1.2
                                    border.color: Qt.rgba(Theme.cyan.r, Theme.cyan.g, Theme.cyan.b, 0.75)
                                }
                                Item {
                                    width: 22
                                    height: 21
                                    anchors.centerIn: parent
                                    clip: true

                                    Rectangle {
                                        width: 9
                                        height: 9
                                        radius: 4.5
                                        anchors.horizontalCenter: parent.horizontalCenter
                                        y: 1
                                        color: Theme.dark ? "#DDEBFF" : Theme.primary
                                    }
                                    Rectangle {
                                        width: 19
                                        height: 12
                                        radius: 6
                                        anchors.horizontalCenter: parent.horizontalCenter
                                        y: 12
                                        color: Theme.dark ? "#DDEBFF" : Theme.primary
                                    }
                                }
                            }

                            Column {
                                id: bubbleColumn
                                spacing: 0

                                Rectangle {
                                    id: bubble
                                    width: Math.min(msgRow.maxBubble, Math.max(120, metrics.advanceWidth + 38))
                                    height: bubbleContent.implicitHeight + 22
                                    radius: 20
                                    color: "transparent"
                                    gradient: msgRow.mine ? userGradient : assistantGradient
                                    border.width: 1
                                    border.color: msgRow.mine
                                                  ? Qt.rgba(0.55, 0.86, 1.0, Theme.dark ? 0.78 : 0.72)
                                                  : (Theme.dark
                                                     ? Qt.rgba(0.45, 0.78, 1.0, 0.42)
                                                     : Qt.rgba(0.45, 0.68, 1.0, 0.55))

                                    Gradient {
                                        id: userGradient
                                        GradientStop {
                                            position: 0.0
                                            color: Theme.dark ? "#3FA2FF" : "#2F8BFF"
                                        }
                                        GradientStop {
                                            position: 1.0
                                            color: Theme.dark ? "#1558D6" : "#1A63D8"
                                        }
                                    }

                                    // Milky frosted bubble for Maya's replies.
                                    Gradient {
                                        id: assistantGradient
                                        GradientStop {
                                            position: 0.0
                                            color: Theme.dark
                                                ? Qt.rgba(0.14, 0.32, 0.62, 0.32)
                                                : Qt.rgba(1.0, 1.0, 1.0, 0.88)
                                        }
                                        GradientStop {
                                            position: 1.0
                                            color: Theme.dark
                                                ? Qt.rgba(0.03, 0.10, 0.28, 0.48)
                                                : Qt.rgba(0.86, 0.93, 1.0, 0.74)
                                        }
                                    }

                                    // Soft neon halo around the bubble.
                                    Rectangle {
                                        anchors.fill: parent
                                        anchors.margins: -2
                                        radius: parent.radius + 2
                                        color: "transparent"
                                        border.width: 3
                                        border.color: msgRow.mine
                                            ? Qt.rgba(Theme.cyan.r, Theme.cyan.g, Theme.cyan.b,
                                                      Theme.dark ? 0.16 : 0.12)
                                            : Qt.rgba(Theme.cyan.r, Theme.cyan.g, Theme.cyan.b,
                                                      Theme.dark ? 0.08 : 0.05)
                                    }

                                    // Glass rim light along the top of the bubble.
                                    Rectangle {
                                        anchors.left: parent.left
                                        anchors.right: parent.right
                                        anchors.top: parent.top
                                        anchors.leftMargin: 16
                                        anchors.rightMargin: 16
                                        anchors.topMargin: 1
                                        height: 1
                                        color: msgRow.mine
                                            ? Qt.rgba(1.0, 1.0, 1.0, 0.36)
                                            : (Theme.dark
                                               ? Qt.rgba(1.0, 1.0, 1.0, 0.18)
                                               : Qt.rgba(1.0, 1.0, 1.0, 0.90))
                                    }

                                    Column {
                                        id: bubbleContent
                                        anchors.fill: parent
                                        anchors.leftMargin: 16
                                        anchors.rightMargin: 14
                                        anchors.topMargin: 11
                                        anchors.bottomMargin: 9
                                        spacing: 6

                                        Text {
                                            id: bubbleText
                                            width: parent.width
                                            text: msgRow.modelData.text
                                            textFormat: Text.PlainText
                                            wrapMode: Text.Wrap
                                            color: msgRow.mine ? page.userTextColor : Theme.text
                                            font.family: Theme.fontFamily
                                            font.pixelSize: 14
                                            lineHeight: 1.22
                                        }

                                        Row {
                                            anchors.right: parent.right
                                            spacing: 6
                                            visible: msgRow.meta.length > 0
                                                     || msgRow.stamp.length > 0
                                                     || msgRow.mine

                                            Text {
                                                visible: msgRow.meta.length > 0
                                                text: msgRow.meta
                                                color: msgRow.mine
                                                    ? Qt.rgba(0.92, 0.97, 1.0, 0.72)
                                                    : Theme.textMuted
                                                font.family: Theme.fontFamily
                                                font.pixelSize: 10
                                                font.weight: Font.Medium
                                                anchors.verticalCenter: parent.verticalCenter
                                            }
                                            Text {
                                                visible: msgRow.stamp.length > 0
                                                text: msgRow.stamp
                                                color: msgRow.mine
                                                    ? Qt.rgba(0.90, 0.96, 1.0, 0.80)
                                                    : Theme.textMuted
                                                font.family: Theme.fontFamily
                                                font.pixelSize: 10
                                                font.weight: Font.Medium
                                                anchors.verticalCenter: parent.verticalCenter
                                            }
                                            Text {
                                                visible: msgRow.mine
                                                text: "✓✓"
                                                color: Qt.rgba(0.70, 0.95, 1.0, 0.95)
                                                font.family: Theme.fontFamily
                                                font.pixelSize: 10
                                                font.weight: Font.DemiBold
                                                anchors.verticalCenter: parent.verticalCenter
                                            }
                                        }
                                    }
                                }
                            }
                        }
                    }

                    footer: Item {
                        width: list.width - 8
                        height: bridge.chatBusy ? typingRow.height + 16 : 0

                        Row {
                            id: typingRow
                            visible: bridge.chatBusy
                            spacing: 12

                            // Maya avatar — matches the reply bubbles.
                            Item {
                                width: 44
                                height: 44
                                anchors.top: parent.top
                                anchors.topMargin: 2

                                Rectangle {
                                    anchors.fill: parent
                                    anchors.margins: -4
                                    radius: width / 2
                                    color: "transparent"
                                    border.width: 3
                                    border.color: Qt.rgba(Theme.cyan.r, Theme.cyan.g, Theme.cyan.b,
                                                          Theme.dark ? 0.28 : 0.20)
                                }
                                Rectangle {
                                    anchors.fill: parent
                                    radius: width / 2
                                    gradient: Gradient {
                                        GradientStop { position: 0.0; color: "#3AA8FF" }
                                        GradientStop { position: 0.55; color: "#1556C8" }
                                        GradientStop { position: 1.0; color: "#0A2A6E" }
                                    }
                                    border.width: 1.2
                                    border.color: Theme.cyan
                                }
                                Image {
                                    id: typingAvatarImage
                                    anchors.fill: parent
                                    anchors.margins: 1
                                    source: bridge.avatarSource.length > 0
                                            ? bridge.avatarSource
                                            : "../ui/assets/maya_avatar.png"
                                    sourceSize: Qt.size(88, 88)
                                    fillMode: Image.PreserveAspectFit
                                    smooth: true
                                    cache: true
                                    visible: status === Image.Ready
                                }
                                Text {
                                    anchors.centerIn: parent
                                    visible: typingAvatarImage.status !== Image.Ready
                                    text: "M"
                                    color: Theme.white
                                    font.family: Theme.fontFamily
                                    font.pixelSize: 16
                                    font.weight: Font.Bold
                                }
                            }

                            Rectangle {
                                width: streamMetrics.advanceWidth > 0
                                       ? Math.min(list.width * 0.66, Math.max(120, streamMetrics.advanceWidth + 38))
                                       : 190
                                height: streamColumn.implicitHeight + 22
                                radius: 20
                                color: "transparent"
                                gradient: Gradient {
                                    GradientStop {
                                        position: 0.0
                                        color: Theme.dark
                                            ? Qt.rgba(0.14, 0.32, 0.62, 0.32)
                                            : Qt.rgba(1.0, 1.0, 1.0, 0.88)
                                    }
                                    GradientStop {
                                        position: 1.0
                                        color: Theme.dark
                                            ? Qt.rgba(0.03, 0.10, 0.28, 0.48)
                                            : Qt.rgba(0.86, 0.93, 1.0, 0.74)
                                    }
                                }
                                border.width: 1
                                border.color: Theme.dark
                                              ? Qt.rgba(0.45, 0.78, 1.0, 0.42)
                                              : Qt.rgba(0.45, 0.68, 1.0, 0.55)

                                Rectangle {
                                    anchors.left: parent.left
                                    anchors.right: parent.right
                                    anchors.top: parent.top
                                    anchors.leftMargin: 16
                                    anchors.rightMargin: 16
                                    anchors.topMargin: 1
                                    height: 1
                                    color: Theme.dark
                                        ? Qt.rgba(1.0, 1.0, 1.0, 0.18)
                                        : Qt.rgba(1.0, 1.0, 1.0, 0.90)
                                }

                                TextMetrics {
                                    id: streamMetrics
                                    font: streamText.font
                                    text: bridge.chatStreamingText
                                }

                                Column {
                                    id: streamColumn
                                    anchors.fill: parent
                                    anchors.leftMargin: 16
                                    anchors.rightMargin: 14
                                    anchors.topMargin: 11
                                    anchors.bottomMargin: 9

                                    Text {
                                        id: streamText
                                        width: parent.width
                                        text: bridge.chatStreamingText.length > 0
                                              ? bridge.chatStreamingText
                                              : "Maya is thinking…"
                                        textFormat: Text.PlainText
                                        wrapMode: Text.Wrap
                                        color: Theme.text
                                        font.family: Theme.fontFamily
                                        font.pixelSize: 14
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
        LiquidGlassCard {
            Layout.fillWidth: true
            pad: 8
            implicitHeight: 76
            strong: true
            glow: true

            RowLayout {
                anchors.fill: parent
                spacing: 10

                // Voice input — round glass mic button.
                Rectangle {
                    Layout.preferredWidth: 44
                    Layout.preferredHeight: 44
                    Layout.alignment: Qt.AlignVCenter
                    radius: 22
                    color: micArea.containsMouse || bridge.voiceListening
                           ? Qt.rgba(Theme.cyan.r, Theme.cyan.g, Theme.cyan.b, 0.20)
                           : (Theme.dark
                              ? Qt.rgba(0.05, 0.14, 0.32, 0.55)
                              : Qt.rgba(1.0, 1.0, 1.0, 0.72))
                    border.width: 1
                    border.color: bridge.voiceListening
                                  ? Theme.cyan
                                  : Qt.rgba(Theme.cyan.r, Theme.cyan.g, Theme.cyan.b,
                                            micArea.containsMouse ? 0.75 : 0.42)
                    Behavior on color { ColorAnimation { duration: 110 } }
                    Behavior on border.color { ColorAnimation { duration: 110 } }

                    Icon {
                        anchors.centerIn: parent
                        name: bridge.voiceListening ? "mic-fill" : "mic"
                        glyphSize: 18
                        token: bridge.voiceListening ? "cyan"
                                                     : (micArea.containsMouse ? "cyan" : "text")
                    }
                    MouseArea {
                        id: micArea
                        anchors.fill: parent
                        hoverEnabled: true
                        cursorShape: Qt.PointingHandCursor
                        Accessible.name: bridge.voiceListening ? "Stop listening" : "Voice input"
                        onClicked: {
                            if (bridge.voiceListening) {
                                bridge.cancelVoice()
                            } else {
                                bridge.listenVoice()
                            }
                        }
                    }
                }

                // Input pill — milky glass field.
                Rectangle {
                    Layout.fillWidth: true
                    Layout.fillHeight: true
                    radius: 22
                    color: Theme.dark
                           ? Qt.rgba(0.02, 0.07, 0.17, 0.55)
                           : Qt.rgba(1.0, 1.0, 1.0, 0.80)
                    border.width: 1
                    border.color: input.activeFocus
                                  ? Qt.rgba(Theme.cyan.r, Theme.cyan.g, Theme.cyan.b, 0.85)
                                  : (Theme.dark
                                     ? Qt.rgba(0.62, 0.82, 1.0, 0.28)
                                     : Qt.rgba(0.55, 0.74, 1.0, 0.45))
                    Behavior on border.color { ColorAnimation { duration: 110 } }

                    TextArea {
                        id: input
                        anchors.fill: parent
                        placeholderText: "Type your message..."
                        placeholderTextColor: Qt.rgba(Theme.textMuted.r, Theme.textMuted.g, Theme.textMuted.b, 0.85)
                        color: Theme.text
                        selectionColor: Qt.rgba(Theme.primary.r, Theme.primary.g, Theme.primary.b, 0.34)
                        selectedTextColor: Theme.text
                        wrapMode: TextEdit.Wrap
                        selectByMouse: true
                        font.family: Theme.fontFamily
                        font.pixelSize: 13
                        leftPadding: 18
                        rightPadding: 18
                        topPadding: 18
                        bottomPadding: 10
                        background: Rectangle { color: "transparent"; border.width: 0 }
                        Keys.onPressed: function(event) {
                            if ((event.key === Qt.Key_Return || event.key === Qt.Key_Enter)
                                    && !(event.modifiers & Qt.ShiftModifier)) {
                                event.accepted = true
                                page.submit()
                            }
                        }
                    }
                }

                // Image attach — round glass image button.
                Rectangle {
                    Layout.preferredWidth: 40
                    Layout.preferredHeight: 40
                    Layout.alignment: Qt.AlignVCenter
                    radius: 20
                    color: imageArea.containsMouse
                           ? Qt.rgba(Theme.cyan.r, Theme.cyan.g, Theme.cyan.b, 0.18)
                           : "transparent"
                    border.width: 1
                    border.color: Qt.rgba(Theme.cyan.r, Theme.cyan.g, Theme.cyan.b,
                                          imageArea.containsMouse ? 0.55 : 0.25)
                    Behavior on color { ColorAnimation { duration: 110 } }

                    Icon {
                        anchors.centerIn: parent
                        name: "image"
                        glyphSize: 18
                        token: imageArea.containsMouse ? "cyan" : "textMuted"
                    }
                    MouseArea {
                        id: imageArea
                        anchors.fill: parent
                        hoverEnabled: true
                        cursorShape: Qt.PointingHandCursor
                        Accessible.name: "Attach image"
                        onClicked: bridge.toast("Image attachments are coming soon.", "info")
                    }
                }

                // Send / Stop — round glowing button.
                Item {
                    Layout.preferredWidth: 48
                    Layout.preferredHeight: 48
                    Layout.alignment: Qt.AlignVCenter

                    Rectangle {
                        visible: !bridge.chatBusy
                        anchors.fill: parent
                        radius: 24
                        opacity: input.text.trim().length > 0 ? 1.0 : 0.42
                        color: "transparent"
                        gradient: Gradient {
                            GradientStop {
                                position: 0.0
                                color: Theme.dark ? "#46B4FF" : "#2F8BFF"
                            }
                            GradientStop {
                                position: 1.0
                                color: Theme.dark ? "#1564E8" : "#1858D6"
                            }
                        }
                        border.width: 1.5
                        border.color: Qt.rgba(0.62, 0.92, 1.0, 0.92)
                        scale: sendArea.pressed ? 0.94 : 1.0
                        Behavior on scale { NumberAnimation { duration: 80 } }

                        Rectangle {
                            anchors.fill: parent
                            anchors.margins: -4
                            radius: parent.radius + 4
                            color: "transparent"
                            border.width: 4
                            border.color: Qt.rgba(Theme.cyan.r, Theme.cyan.g, Theme.cyan.b,
                                                  input.text.trim().length > 0 ? 0.18 : 0.08)
                        }

                        Icon {
                            anchors.centerIn: parent
                            name: "send"
                            glyphSize: 19
                            token: "onPrimary"
                        }

                        MouseArea {
                            id: sendArea
                            anchors.fill: parent
                            hoverEnabled: true
                            enabled: input.text.trim().length > 0
                            cursorShape: enabled ? Qt.PointingHandCursor : Qt.ArrowCursor
                            Accessible.name: "Send message"
                            onClicked: page.submit()
                        }
                    }

                    Rectangle {
                        visible: bridge.chatBusy
                        anchors.fill: parent
                        radius: 24
                        color: Qt.rgba(Theme.error.r, Theme.error.g, Theme.error.b,
                                       stopArea.containsMouse ? 0.30 : 0.18)
                        border.width: 1.5
                        border.color: Qt.rgba(Theme.error.r, Theme.error.g, Theme.error.b, 0.80)

                        Icon {
                            anchors.centerIn: parent
                            name: "stop"
                            glyphSize: 18
                            token: "error"
                        }

                        MouseArea {
                            id: stopArea
                            anchors.fill: parent
                            hoverEnabled: true
                            cursorShape: Qt.PointingHandCursor
                            Accessible.name: "Stop generating"
                            onClicked: bridge.cancelChat()
                        }
                    }
                }
            }
        }
    }
}
