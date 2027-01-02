import QtQuick
import QtQuick.Controls
import QtQuick.Layouts
import "../components"

// Voice home redesign following the 58075.png blue-neon voice assistant mockup.
Item {
    id: page

    readonly property bool compact: height < 620
    readonly property int orbDiameter: compact
                                        ? 138
                                        : Math.round(Math.min(176, Math.max(150, height * 0.235)))
    readonly property int orbOuter: orbDiameter + 70
    readonly property int tryCardWidth: width < 840 ? 256 : 300
    property real phase: 0.0
    property string panel: ""       // "" | "setup" | "transcript"
    property string openMenu: ""    // "" | "language" | "volume" | "mode"

    readonly property string statusLabel: {
        if (!bridge.voiceEnabled) {
            return "Voice is off"
        }
        if (bridge.voiceListening) {
            return "Listening..."
        }
        if (bridge.voiceSpeaking) {
            return "Speaking..."
        }
        return "Tap to speak"
    }
    readonly property string hintLabel: {
        if (bridge.voiceListening) {
            return "Tap to stop"
        }
        if (bridge.voiceSpeaking) {
            return "Tap to interrupt Maya"
        }
        if (!bridge.voiceEnabled) {
            return "Turn Voice on below to talk"
        }
        return "Tap the orb or pill to talk"
    }
    readonly property string sttLabel: bridge.voiceSttAvailable
                                      ? ("STT · " + (bridge.voiceSttEngine.length > 0
                                                    ? bridge.voiceSttEngine : "ready"))
                                      : "STT missing"
    readonly property string ttsLabel: bridge.voiceTtsAvailable
                                      ? ("TTS · " + (bridge.voiceTtsEngine.length > 0
                                                    ? bridge.voiceTtsEngine : "ready"))
                                      : "TTS missing"
    readonly property var suggestions: [
        "What is the weather today?",
        "Open YouTube",
        "Explain graph theory",
        "Set a reminder for 5 PM",
        "Open Google",
        "Make a note",
        "What can you do?"
    ]

    function handleOrb() {
        if (bridge.voiceListening) {
            bridge.cancelVoice()
        } else if (bridge.voiceSpeaking) {
            bridge.stopSpeaking()
        } else {
            bridge.listenVoice()
        }
    }

    function togglePanel(name) {
        openMenu = ""
        panel = panel === name ? "" : name
    }

    function toggleMenu(name) {
        panel = ""
        openMenu = openMenu === name ? "" : name
    }

    function menuX(popupWidth) {
        var index = openMenu === "language" ? 1 : (openMenu === "volume" ? 2 : 3)
        var center = controlBar.x + (controlBar.width / 4.0) * (index + 0.5)
        return Math.max(4, Math.min(page.width - popupWidth - 4, center - popupWidth / 2))
    }

    Timer {
        interval: 50
        repeat: true
        running: page.visible
        onTriggered: {
            page.phase += bridge.voiceListening ? 0.34
                        : (bridge.voiceSpeaking ? 0.22 : 0.075)
        }
    }

    // -- inline building blocks -----------------------------------------

    component ControlGroup: Item {
        id: ctrl

        property bool compactMode: false
        property string iconName: "waveform"
        property string title: ""
        property string valueText: ""
        property bool active: false
        property bool valueMuted: false
        signal activated()

        implicitWidth: 120
        implicitHeight: compactMode ? 88 : 104

        readonly property real contentHeight: circle.height + (compactMode ? 2 : 4)
                                              + titleText.implicitHeight
                                              + valueText.implicitHeight

        Rectangle {
            anchors.horizontalCenter: circle.horizontalCenter
            anchors.verticalCenter: circle.verticalCenter
            width: circle.width + (ctrl.active ? 18 : 12)
            height: width
            radius: width / 2
            color: Theme.glow
            opacity: ctrl.active ? (area.containsMouse ? 0.80 : 0.62)
                                 : (area.containsMouse ? 0.40 : 0.20)
            Behavior on opacity { NumberAnimation { duration: 140 } }
        }

        Rectangle {
            id: circle
            anchors.horizontalCenter: parent.horizontalCenter
            y: Math.max(2, (ctrl.height - ctrl.contentHeight) / 2)
            width: ctrl.compactMode ? 46 : 54
            height: width
            radius: width / 2
            gradient: Gradient {
                GradientStop {
                    position: 0.0
                    color: ctrl.active ? Theme.cyan
                                       : (area.containsMouse ? "#2F9BFF" : "#1C78E8")
                }
                GradientStop {
                    position: 1.0
                    color: ctrl.active ? "#1464E6" : "#0A2F78"
                }
            }
            border.width: 1.5
            border.color: ctrl.active
                          ? Theme.cyan
                          : Qt.rgba(Theme.cyan.r, Theme.cyan.g, Theme.cyan.b,
                                    area.containsMouse ? 0.95 : 0.68)
            Behavior on border.color { ColorAnimation { duration: 120 } }

            Rectangle {
                anchors.centerIn: parent
                width: parent.width * 0.78
                height: width
                radius: width / 2
                color: "transparent"
                border.width: 1
                border.color: Qt.rgba(1.0, 1.0, 1.0, 0.22)
            }

            Icon {
                anchors.centerIn: parent
                name: ctrl.iconName
                glyphSize: ctrl.compactMode ? 22 : 26
                token: "white"
            }
        }

        Text {
            id: titleText
            anchors.top: circle.bottom
            anchors.topMargin: ctrl.compactMode ? 2 : 4
            anchors.horizontalCenter: parent.horizontalCenter
            text: ctrl.title
            color: Theme.text
            font.family: Theme.fontFamily
            font.pixelSize: ctrl.compactMode ? 12 : 14
            font.weight: Font.Medium
        }

        Text {
            id: valueText
            anchors.top: titleText.bottom
            anchors.horizontalCenter: parent.horizontalCenter
            text: ctrl.valueText
            color: ctrl.valueMuted ? Theme.textMuted : Theme.cyan
            font.family: Theme.fontFamily
            font.pixelSize: ctrl.compactMode ? 10 : 12
            font.weight: Font.DemiBold
        }

        MouseArea {
            id: area
            anchors.fill: parent
            hoverEnabled: true
            cursorShape: Qt.PointingHandCursor
            onClicked: ctrl.activated()
        }
    }

    component WaveSide: Item {
        id: waveRoot

        property bool mirror: false
        property real phase: 0.0
        property bool active: false
        property bool voiceEnabled: true
        readonly property int barCount: 20
        readonly property real barWidth: Math.max(2.2, Math.min(4.2, width / 58.0))
        readonly property real barGap: Math.max(1.5, (width - barCount * barWidth) / (barCount - 1))

        Repeater {
            model: waveRoot.barCount
            delegate: Rectangle {
                id: bar
                required property int index

                readonly property real t: waveRoot.mirror
                                         ? 0.5 + (index + 0.5) / (2.0 * waveRoot.barCount)
                                         : (index + 0.5) / (2.0 * waveRoot.barCount)
                readonly property real env: Math.pow(Math.max(0.0, Math.sin(Math.PI * t)), 0.55)
                                            * (0.28 + 0.72 * Math.pow(Math.sin(2.0 * Math.PI * t), 2))
                readonly property real seed: 0.5 + 0.5 * Math.abs(Math.sin(index * 0.83 + 0.4
                                                                            + (waveRoot.mirror ? 0.7 : 0.0)))
                readonly property real wave: 0.5 + 0.5 * Math.sin(waveRoot.phase * (waveRoot.active ? 4.8 : 1.8)
                                                                  + index * 0.62
                                                                  + (waveRoot.mirror ? 1.6 : 0.0))
                readonly property real wave2: 0.5 + 0.5 * Math.sin(waveRoot.phase * 2.8
                                                                    - index * 0.31
                                                                    + (waveRoot.mirror ? 0.8 : 0.0))
                readonly property real amp: waveRoot.active
                                            ? (0.38 + 0.62 * wave * wave2) * (0.85 + 0.25 * Math.abs(Math.sin(index * 1.7)))
                                            : (0.30 + 0.58 * wave * seed)
                readonly property real barHeight: Math.max(3.0, waveRoot.height
                                                                * Math.min(1.0, amp * env
                                                                           * (waveRoot.active ? 1.20 : 1.05)))

                width: waveRoot.barWidth
                height: barHeight
                x: index * (waveRoot.barWidth + waveRoot.barGap)
                y: (waveRoot.height - height) / 2.0
                radius: width / 2.0
                opacity: waveRoot.voiceEnabled ? (waveRoot.active ? 1.0 : 0.84) : 0.26
                gradient: Gradient {
                    GradientStop { position: 0.0; color: "#D8FAFF" }
                    GradientStop { position: 0.48; color: Theme.cyan }
                    GradientStop { position: 1.0; color: Theme.blue }
                }
                Behavior on opacity { NumberAnimation { duration: 180 } }
            }
        }
    }

    component FooterChip: Rectangle {
        id: chip

        property string label: ""
        property string iconName: "sliders"
        property bool active: false
        signal activated()

        implicitHeight: 27
        implicitWidth: chipRow.implicitWidth + 22
        radius: 14
        color: chip.active ? Qt.rgba(Theme.primary.r, Theme.primary.g, Theme.primary.b, 0.22)
                           : (chipArea.containsMouse
                              ? Qt.rgba(Theme.primary.r, Theme.primary.g, Theme.primary.b, 0.13)
                              : Theme.glass)
        border.width: 1
        border.color: chip.active ? Theme.cyan
                                  : (chipArea.containsMouse ? Theme.glassBorderStrong : Theme.glassBorder)
        Behavior on color { ColorAnimation { duration: 110 } }

        RowLayout {
            id: chipRow
            anchors.centerIn: parent
            spacing: 6
            Icon {
                name: chip.iconName
                glyphSize: 13
                token: chip.active ? "cyan" : "textMuted"
            }
            Text {
                text: chip.label
                color: chip.active ? Theme.text : Theme.textMuted
                font.family: Theme.fontFamily
                font.pixelSize: 11
                font.weight: Font.Medium
            }
        }
        MouseArea {
            id: chipArea
            anchors.fill: parent
            hoverEnabled: true
            cursorShape: Qt.PointingHandCursor
            onClicked: chip.activated()
        }
    }

    component MenuOption: Rectangle {
        id: option

        property string label: ""
        property string hint: ""
        property bool selected: false
        signal picked()

        implicitHeight: hint.length > 0 ? 46 : 38
        radius: 11
        color: selected
               ? Qt.rgba(Theme.primary.r, Theme.primary.g, Theme.primary.b, 0.22)
               : (optionArea.containsMouse
                  ? Qt.rgba(Theme.primary.r, Theme.primary.g, Theme.primary.b, 0.11)
                  : "transparent")
        border.width: 1
        border.color: selected ? Theme.cyan
                               : (optionArea.containsMouse ? Theme.glassBorderStrong : "transparent")
        Behavior on color { ColorAnimation { duration: 100 } }

        RowLayout {
            anchors.fill: parent
            anchors.leftMargin: 11
            anchors.rightMargin: 10
            spacing: 8

            Column {
                Layout.fillWidth: true
                spacing: 0
                Text {
                    text: option.label
                    color: option.selected ? Theme.text : Theme.text
                    font.family: Theme.fontFamily
                    font.pixelSize: 12
                    font.weight: option.selected ? Font.DemiBold : Font.Medium
                }
                Text {
                    visible: option.hint.length > 0
                    width: parent.width
                    text: option.hint
                    color: Theme.textMuted
                    font.family: Theme.fontFamily
                    font.pixelSize: 10
                    elide: Text.ElideRight
                }
            }
            Rectangle {
                width: 10
                height: 10
                radius: 5
                color: option.selected ? Theme.cyan : "transparent"
                border.width: 1
                border.color: option.selected ? Theme.cyan : Theme.glassBorderStrong
            }
        }
        MouseArea {
            id: optionArea
            anchors.fill: parent
            hoverEnabled: true
            cursorShape: Qt.PointingHandCursor
            onClicked: option.picked()
        }
    }

    // -- dismiss layer behind drawers/menus -----------------------------
    MouseArea {
        z: 15
        anchors.left: parent.left
        anchors.right: parent.right
        anchors.top: parent.top
        height: Math.max(0, bottomRow.y - 8)
        visible: page.openMenu.length > 0 || page.panel.length > 0
        onClicked: {
            page.openMenu = ""
            page.panel = ""
        }
    }

    // -- main content ---------------------------------------------------
    ColumnLayout {
        id: mainColumn
        anchors.fill: parent
        spacing: 8

        RowLayout {
            Layout.fillWidth: true
            Layout.fillHeight: true
            spacing: 16

            // -- hero: brand, waveform + orb, listening pill ------------
            ColumnLayout {
                Layout.fillWidth: true
                Layout.fillHeight: true
                spacing: 0

                Item { Layout.preferredHeight: page.compact ? 2 : 8 }

                RowLayout {
                    Layout.alignment: Qt.AlignHCenter
                    spacing: page.compact ? 8 : 12

                    Icon {
                        name: "waveform"
                        glyphSize: page.compact ? 27 : 36
                        token: "cyan"
                        Layout.alignment: Qt.AlignVCenter
                    }
                    Row {
                        Layout.alignment: Qt.AlignVCenter
                        spacing: page.compact ? 7 : 9
                        Text {
                            text: "MAYA"
                            color: Theme.text
                            font.family: Theme.fontFamily
                            font.pixelSize: page.compact ? 34 : 45
                            font.weight: Font.Bold
                            font.letterSpacing: 1.2
                        }
                        Text {
                            text: "AI"
                            color: Theme.cyan
                            font.family: Theme.fontFamily
                            font.pixelSize: page.compact ? 34 : 45
                            font.weight: Font.Bold
                            font.letterSpacing: 1.2
                        }
                    }
                }

                Text {
                    Layout.alignment: Qt.AlignHCenter
                    Layout.topMargin: page.compact ? 0 : 1
                    text: "Speak naturally · Get instant answers"
                    color: Theme.text
                    opacity: 0.90
                    font.family: Theme.fontFamily
                    font.pixelSize: page.compact ? 11 : 13
                    font.weight: Font.Normal
                }

                Item {
                    id: stage
                    Layout.fillWidth: true
                    Layout.fillHeight: true
                    Layout.minimumHeight: page.orbOuter + (page.compact ? 4 : 16)
                    Layout.preferredHeight: page.orbOuter + (page.compact ? 4 : 16)
                    Layout.topMargin: page.compact ? 2 : 6

                    // Soft ambient glow behind the hero.
                    Rectangle {
                        anchors.centerIn: parent
                        width: Math.min(parent.width * 0.92, page.orbOuter * 1.72)
                        height: width
                        radius: width / 2
                        color: Theme.glow
                        opacity: bridge.voiceListening ? 0.36 : 0.20
                        Behavior on opacity { NumberAnimation { duration: 260 } }
                    }
                    Rectangle {
                        anchors.centerIn: parent
                        width: page.orbOuter * 1.24
                        height: width
                        radius: width / 2
                        color: Theme.glow
                        opacity: bridge.voiceListening ? 0.50 : 0.30
                        Behavior on opacity { NumberAnimation { duration: 260 } }
                    }

                    WaveSide {
                        id: waveLeft
                        anchors.left: parent.left
                        anchors.right: orb.left
                        anchors.rightMargin: page.compact ? 4 : 10
                        anchors.verticalCenter: parent.verticalCenter
                        height: Math.min(parent.height * 0.84, page.orbOuter * 1.26)
                        phase: page.phase
                        active: bridge.voiceListening || bridge.voiceSpeaking
                        voiceEnabled: bridge.voiceEnabled
                    }
                    WaveSide {
                        id: waveRight
                        mirror: true
                        anchors.left: orb.right
                        anchors.leftMargin: page.compact ? 4 : 10
                        anchors.right: parent.right
                        anchors.verticalCenter: parent.verticalCenter
                        height: Math.min(parent.height * 0.84, page.orbOuter * 1.26)
                        phase: page.phase
                        active: bridge.voiceListening || bridge.voiceSpeaking
                        voiceEnabled: bridge.voiceEnabled
                    }

                    Item {
                        id: orb
                        anchors.centerIn: parent
                        width: page.orbOuter
                        height: width

                        // Outer halo and fine orbit ring.
                        Rectangle {
                            anchors.centerIn: parent
                            width: parent.width
                            height: width
                            radius: width / 2
                            color: Theme.glowSoft
                            border.width: 1.2
                            border.color: Qt.rgba(Theme.cyan.r, Theme.cyan.g, Theme.cyan.b, 0.42)
                        }
                        Rectangle {
                            anchors.centerIn: parent
                            width: parent.width * 0.92
                            height: width
                            radius: width / 2
                            color: "transparent"
                            border.width: 1
                            border.color: Qt.rgba(Theme.cyan.r, Theme.cyan.g, Theme.cyan.b, 0.32)
                        }

                        // Expanding listening pulses.
                        Repeater {
                            model: 3
                            delegate: Rectangle {
                                id: pulseRing
                                required property int index
                                anchors.centerIn: parent
                                width: page.orbDiameter + 12
                                height: width
                                radius: width / 2
                                color: "transparent"
                                border.width: 1.5
                                border.color: Theme.cyan
                                opacity: 0.0
                                visible: bridge.voiceListening
                                transformOrigin: Item.Center

                                SequentialAnimation on scale {
                                    running: bridge.voiceListening
                                    loops: Animation.Infinite
                                    PauseAnimation { duration: pulseRing.index * 430 }
                                    NumberAnimation {
                                        from: 1.0; to: 1.38; duration: 1500
                                        easing.type: Easing.OutCubic
                                    }
                                    NumberAnimation { from: 1.38; to: 1.0; duration: 0 }
                                }
                                SequentialAnimation on opacity {
                                    running: bridge.voiceListening
                                    loops: Animation.Infinite
                                    PauseAnimation { duration: pulseRing.index * 430 }
                                    NumberAnimation {
                                        from: 0.52; to: 0.0; duration: 1500
                                        easing.type: Easing.OutCubic
                                    }
                                    NumberAnimation { from: 0.0; to: 0.52; duration: 0 }
                                }
                            }
                        }

                        // Dotted orbit ring rotating slowly.
                        Item {
                            anchors.centerIn: parent
                            width: Math.round(page.orbDiameter * 1.11)
                            height: width
                            transformOrigin: Item.Center

                            Repeater {
                                model: 36
                                delegate: Rectangle {
                                    id: orbitDot
                                    required property int index
                                    readonly property real angle: index / 36.0 * Math.PI * 2.0
                                    width: index % 3 === 0 ? 3.2 : 2.2
                                    height: width
                                    radius: width / 2
                                    color: index % 4 === 0 ? Theme.white : Theme.cyan
                                    opacity: bridge.voiceListening ? 0.98 : 0.72
                                    x: parent.width / 2 + Math.cos(angle) * (parent.width / 2 - 2) - width / 2
                                    y: parent.height / 2 + Math.sin(angle) * (parent.height / 2 - 2) - height / 2
                                }
                            }
                            RotationAnimator on rotation {
                                from: 0
                                to: 360
                                duration: 26000
                                loops: Animation.Infinite
                                running: true
                            }
                        }

                        // Glossy blue-glass microphone sphere.
                        Rectangle {
                            id: sphere
                            anchors.centerIn: parent
                            width: page.orbDiameter
                            height: width
                            radius: width / 2
                            opacity: bridge.voiceEnabled ? 1.0 : 0.46
                            transformOrigin: Item.Center
                            gradient: Gradient {
                                GradientStop { position: 0.00; color: "#A7F0FF" }
                                GradientStop { position: 0.16; color: "#45B4FF" }
                                GradientStop { position: 0.42; color: "#1B66EE" }
                                GradientStop { position: 0.72; color: "#0C2E82" }
                                GradientStop { position: 0.92; color: "#071C50" }
                                GradientStop { position: 1.00; color: "#1785E8" }
                            }
                            border.width: 2.2
                            border.color: Qt.rgba(Theme.cyan.r, Theme.cyan.g, Theme.cyan.b,
                                                  bridge.voiceListening ? 1.0 : 0.88)
                            Behavior on opacity { NumberAnimation { duration: 180 } }

                            Rectangle {
                                x: sphere.width * 0.13
                                y: sphere.height * 0.07
                                width: sphere.width * 0.70
                                height: sphere.height * 0.56
                                radius: width / 2
                                gradient: Gradient {
                                    GradientStop { position: 0.0; color: Qt.rgba(1, 1, 1, 0.42) }
                                    GradientStop { position: 0.55; color: Qt.rgba(1, 1, 1, 0.08) }
                                    GradientStop { position: 1.0; color: Qt.rgba(1, 1, 1, 0.0) }
                                }
                            }
                            Rectangle {
                                anchors.centerIn: parent
                                width: sphere.width * 0.84
                                height: width
                                radius: width / 2
                                color: "transparent"
                                border.width: 1.2
                                border.color: Qt.rgba(0.75, 0.95, 1.0, 0.45)
                            }
                            Rectangle {
                                anchors.horizontalCenter: parent.horizontalCenter
                                anchors.bottom: parent.bottom
                                anchors.bottomMargin: sphere.height * 0.075
                                width: sphere.width * 0.55
                                height: sphere.height * 0.16
                                radius: height / 2
                                color: Qt.rgba(Theme.cyan.r, Theme.cyan.g, Theme.cyan.b,
                                               bridge.voiceListening ? 0.40 : 0.22)
                                opacity: 0.9
                            }
                            Icon {
                                anchors.centerIn: parent
                                name: bridge.voiceListening ? "stop" : "mic-fill"
                                glyphSize: Math.round(sphere.width * 0.44)
                                token: "white"
                            }

                            SequentialAnimation on scale {
                                running: bridge.voiceListening
                                loops: Animation.Infinite
                                NumberAnimation {
                                    from: 1.0; to: 1.035; duration: 700
                                    easing.type: Easing.InOutSine
                                }
                                NumberAnimation {
                                    from: 1.035; to: 1.0; duration: 700
                                    easing.type: Easing.InOutSine
                                }
                            }

                            MouseArea {
                                anchors.fill: parent
                                hoverEnabled: true
                                cursorShape: Qt.PointingHandCursor
                                onClicked: page.handleOrb()
                            }
                        }
                    }
                }

                // Listening / Tap-to-speak pill (clickable like the orb).
                Rectangle {
                    id: micPill
                    Layout.alignment: Qt.AlignHCenter
                    Layout.preferredWidth: page.compact ? 264 : 312
                    Layout.preferredHeight: page.compact ? 42 : 50
                    radius: height / 2
                    color: bridge.voiceListening
                           ? Qt.rgba(Theme.primary.r, Theme.primary.g, Theme.primary.b, 0.22)
                           : Theme.glassStrong
                    border.width: 1.5
                    border.color: bridge.voiceListening
                                  ? Theme.cyan
                                  : Qt.rgba(Theme.cyan.r, Theme.cyan.g, Theme.cyan.b,
                                            micPillArea.containsMouse ? 0.85 : 0.55)
                    opacity: bridge.voiceEnabled ? 1.0 : 0.72
                    Behavior on color { ColorAnimation { duration: 140 } }

                    Row {
                        anchors.centerIn: parent
                        spacing: page.compact ? 9 : 12

                        Icon {
                            anchors.verticalCenter: parent.verticalCenter
                            name: bridge.voiceSpeaking ? "volume" : "waveform"
                            glyphSize: page.compact ? 20 : 24
                            token: "cyan"
                        }
                        Text {
                            anchors.verticalCenter: parent.verticalCenter
                            text: page.statusLabel
                            color: Theme.text
                            font.family: Theme.fontFamily
                            font.pixelSize: page.compact ? 14 : 16
                            font.weight: Font.DemiBold
                        }
                    }
                    MouseArea {
                        id: micPillArea
                        anchors.fill: parent
                        hoverEnabled: true
                        cursorShape: Qt.PointingHandCursor
                        onClicked: page.handleOrb()
                    }
                }

                Text {
                    Layout.alignment: Qt.AlignHCenter
                    Layout.topMargin: page.compact ? 4 : 6
                    Layout.bottomMargin: page.compact ? 2 : 4
                    text: page.hintLabel
                    color: Theme.textMuted
                    opacity: 0.92
                    font.family: Theme.fontFamily
                    font.pixelSize: page.compact ? 10 : 11
                }
            }

            // -- Try Saying glass card ----------------------------------
            GlassCard {
                id: tryCard
                Layout.preferredWidth: page.tryCardWidth
                Layout.alignment: Qt.AlignVCenter
                implicitHeight: tryColumn.implicitHeight + pad * 2
                Layout.preferredHeight: implicitHeight
                pad: page.compact ? 12 : 16
                strong: true
                radius: 20
                color: Theme.dark ? Qt.rgba(0.031, 0.110, 0.270, 0.82)
                                  : Qt.rgba(1.0, 1.0, 1.0, 0.84)
                border.width: 1.5
                border.color: Theme.dark
                              ? Qt.rgba(Theme.cyan.r, Theme.cyan.g, Theme.cyan.b, 0.58)
                              : Qt.rgba(Theme.primary.r, Theme.primary.g, Theme.primary.b, 0.45)

                // Soft neon halo outside the card rim (58075.png glow).
                Rectangle {
                    x: -tryCard.pad - 4
                    y: -tryCard.pad - 4
                    width: tryCard.width + 8
                    height: tryCard.height + 8
                    radius: tryCard.radius + 4
                    color: "transparent"
                    border.width: 2
                    border.color: Qt.rgba(Theme.cyan.r, Theme.cyan.g, Theme.cyan.b,
                                          Theme.dark ? 0.12 : 0.10)
                    z: -2
                }
                Rectangle {
                    x: -tryCard.pad - 1
                    y: -tryCard.pad - 1
                    width: tryCard.width + 2
                    height: tryCard.height + 2
                    radius: tryCard.radius + 1
                    color: "transparent"
                    border.width: 2
                    border.color: Qt.rgba(Theme.cyan.r, Theme.cyan.g, Theme.cyan.b,
                                          Theme.dark ? 0.24 : 0.18)
                    z: -1
                }

                ColumnLayout {
                    id: tryColumn
                    anchors.fill: parent
                    spacing: page.compact ? 6 : 9

                    RowLayout {
                        Layout.fillWidth: true
                        Layout.bottomMargin: page.compact ? 3 : 6
                        spacing: 9

                        Icon {
                            name: "bulb"
                            glyphSize: page.compact ? 20 : 24
                            token: "cyan"
                        }
                        Text {
                            Layout.fillWidth: true
                            text: "Try Saying"
                            color: Theme.text
                            font.family: Theme.fontFamily
                            font.pixelSize: page.compact ? 16 : 20
                            font.weight: Font.DemiBold
                        }
                        Icon {
                            name: "chevron"
                            glyphSize: page.compact ? 16 : 20
                            token: "cyan"
                        }
                    }

                    Repeater {
                        model: page.suggestions
                        delegate: Rectangle {
                            id: suggestion
                            required property var modelData
                            readonly property bool hovered: suggestionArea.containsMouse

                            Layout.fillWidth: true
                            Layout.preferredHeight: page.compact ? 38 : 44
                            radius: 12
                            color: hovered
                                   ? Qt.rgba(Theme.primary.r, Theme.primary.g, Theme.primary.b, 0.26)
                                   : Qt.rgba(Theme.primary.r, Theme.primary.g, Theme.primary.b,
                                             Theme.dark ? 0.15 : 0.09)
                            border.width: 1.2
                            border.color: hovered
                                          ? Theme.cyan
                                          : Qt.rgba(Theme.cyan.r, Theme.cyan.g, Theme.cyan.b,
                                                    Theme.dark ? 0.56 : 0.42)
                            Behavior on color { ColorAnimation { duration: 100 } }

                            RowLayout {
                                anchors.fill: parent
                                anchors.leftMargin: 11
                                anchors.rightMargin: 10
                                spacing: 8

                                Icon {
                                    name: "waveform"
                                    glyphSize: page.compact ? 14 : 16
                                    token: "cyan"
                                }
                                Text {
                                    Layout.fillWidth: true
                                    text: "“" + suggestion.modelData + "”"
                                    color: Theme.text
                                    font.family: Theme.fontFamily
                                    font.pixelSize: page.compact ? 12 : 13
                                    font.weight: Font.Normal
                                    elide: Text.ElideRight
                                }
                            }
                            MouseArea {
                                id: suggestionArea
                                anchors.fill: parent
                                hoverEnabled: true
                                cursorShape: Qt.PointingHandCursor
                                onClicked: bridge.prefillChat(String(suggestion.modelData))
                            }
                        }
                    }
                }
            }
        }

        // -- bottom control bar + tagline -------------------------------
        RowLayout {
            id: bottomRow
            Layout.fillWidth: true
            spacing: 14

            GlassCard {
                id: controlBar
                Layout.fillWidth: true
                Layout.preferredHeight: page.compact ? 106 : 124
                pad: 7
                strong: true
                radius: 20
                color: Theme.dark ? Qt.rgba(0.031, 0.110, 0.270, 0.82)
                                  : Qt.rgba(1.0, 1.0, 1.0, 0.84)
                border.width: 1.5
                border.color: Theme.dark
                              ? Qt.rgba(Theme.cyan.r, Theme.cyan.g, Theme.cyan.b, 0.58)
                              : Qt.rgba(Theme.primary.r, Theme.primary.g, Theme.primary.b, 0.45)

                // Soft neon halo outside the bar rim.
                Rectangle {
                    x: -controlBar.pad - 4
                    y: -controlBar.pad - 4
                    width: controlBar.width + 8
                    height: controlBar.height + 8
                    radius: controlBar.radius + 4
                    color: "transparent"
                    border.width: 2
                    border.color: Qt.rgba(Theme.cyan.r, Theme.cyan.g, Theme.cyan.b,
                                          Theme.dark ? 0.12 : 0.10)
                    z: -2
                }
                Rectangle {
                    x: -controlBar.pad - 1
                    y: -controlBar.pad - 1
                    width: controlBar.width + 2
                    height: controlBar.height + 2
                    radius: controlBar.radius + 1
                    color: "transparent"
                    border.width: 2
                    border.color: Qt.rgba(Theme.cyan.r, Theme.cyan.g, Theme.cyan.b,
                                          Theme.dark ? 0.24 : 0.18)
                    z: -1
                }

                RowLayout {
                    anchors.fill: parent
                    spacing: 0

                    ControlGroup {
                        Layout.fillWidth: true
                        Layout.fillHeight: true
                        compactMode: page.compact
                        iconName: "waveform"
                        title: "Voice"
                        valueText: bridge.voiceEnabled ? "On" : "Off"
                        active: bridge.voiceEnabled
                        valueMuted: !bridge.voiceEnabled
                        onActivated: {
                            page.openMenu = ""
                            bridge.setVoiceEnabled(!bridge.voiceEnabled)
                        }
                    }

                    Rectangle {
                        Layout.preferredWidth: 1
                        Layout.preferredHeight: page.compact ? 48 : 70
                        Layout.alignment: Qt.AlignVCenter
                        color: Qt.rgba(Theme.cyan.r, Theme.cyan.g, Theme.cyan.b,
                                       Theme.dark ? 0.55 : 0.40)
                    }

                    ControlGroup {
                        Layout.fillWidth: true
                        Layout.fillHeight: true
                        compactMode: page.compact
                        iconName: "translate"
                        title: "Language"
                        valueText: (bridge.voiceLanguage === "ta" ? "Tamil" : "English") + " ▾"
                        active: page.openMenu === "language"
                        onActivated: {
                            if (bridge.voiceListening) {
                                return
                            }
                            page.toggleMenu("language")
                        }
                    }

                    Rectangle {
                        Layout.preferredWidth: 1
                        Layout.preferredHeight: page.compact ? 48 : 70
                        Layout.alignment: Qt.AlignVCenter
                        color: Qt.rgba(Theme.cyan.r, Theme.cyan.g, Theme.cyan.b,
                                       Theme.dark ? 0.55 : 0.40)
                    }

                    ControlGroup {
                        Layout.fillWidth: true
                        Layout.fillHeight: true
                        compactMode: page.compact
                        iconName: "volume"
                        title: "Volume"
                        valueText: bridge.voiceVolume + "% ▾"
                        active: page.openMenu === "volume"
                        onActivated: page.toggleMenu("volume")
                    }

                    Rectangle {
                        Layout.preferredWidth: 1
                        Layout.preferredHeight: page.compact ? 48 : 70
                        Layout.alignment: Qt.AlignVCenter
                        color: Qt.rgba(Theme.cyan.r, Theme.cyan.g, Theme.cyan.b,
                                       Theme.dark ? 0.55 : 0.40)
                    }

                    ControlGroup {
                        Layout.fillWidth: true
                        Layout.fillHeight: true
                        compactMode: page.compact
                        iconName: "mic"
                        title: "Mode"
                        valueText: (bridge.voiceWakeEnabled ? "Natural" : "Manual") + " ▾"
                        active: page.openMenu === "mode"
                        onActivated: page.toggleMenu("mode")
                    }
                }
            }

            // "Just Speak... I'm Here for You" tagline
            RowLayout {
                Layout.alignment: Qt.AlignVCenter
                spacing: page.compact ? 8 : 11

                Icon {
                    name: "waveform"
                    glyphSize: page.compact ? 26 : 32
                    token: "cyan"
                }
                Column {
                    spacing: 0
                    Text {
                        text: "Just Speak..."
                        color: Theme.text
                        font.family: Theme.fontFamily
                        font.pixelSize: page.compact ? 13 : 15
                        font.weight: Font.DemiBold
                    }
                    Row {
                        spacing: 4
                        Text {
                            text: "I'm Here for You"
                            color: Theme.text
                            opacity: 0.92
                            font.family: Theme.fontFamily
                            font.pixelSize: page.compact ? 12 : 14
                            font.weight: Font.Normal
                        }
                        Text {
                            text: "♥"
                            color: Theme.cyan
                            font.family: Theme.fontFamily
                            font.pixelSize: page.compact ? 13 : 15
                        }
                    }
                }
            }
        }

        // -- subtle footer: setup / transcript chips + engine readiness ----
        RowLayout {
            id: footerRow
            Layout.fillWidth: true
            Layout.preferredHeight: 28
            spacing: 8

            FooterChip {
                label: "Voice setup"
                iconName: "sliders"
                active: page.panel === "setup"
                onActivated: page.togglePanel("setup")
            }
            FooterChip {
                label: "Transcript" + (bridge.voiceLog.length > 0
                                       ? " · " + bridge.voiceLog.length : "")
                iconName: "chat"
                active: page.panel === "transcript"
                onActivated: page.togglePanel("transcript")
            }
            Item { Layout.fillWidth: true }
            Pill {
                text: page.sttLabel
                state: bridge.voiceSttAvailable ? "ok" : "warn"
            }
            Pill {
                text: page.ttsLabel
                state: bridge.voiceTtsAvailable ? "ok" : "warn"
            }
        }
    }

    // -- dropdown panel for Language / Volume / Mode --------------------
    Rectangle {
        id: optionMenu
        z: 30
        visible: page.openMenu.length > 0
        width: page.openMenu === "volume" ? 292 : 240
        height: optionColumn.implicitHeight + 24
        x: page.menuX(width)
        y: bottomRow.y - height - 10
        radius: 18
        color: Theme.glassStrong
        border.width: 1
        border.color: Theme.glassBorderStrong

        ColumnLayout {
            id: optionColumn
            anchors.left: parent.left
            anchors.right: parent.right
            anchors.top: parent.top
            anchors.margins: 12
            spacing: 6

            // Language options
            ColumnLayout {
                visible: page.openMenu === "language"
                Layout.fillWidth: true
                spacing: 6

                Text {
                    Layout.leftMargin: 4
                    Layout.bottomMargin: 2
                    text: "LANGUAGE"
                    color: Theme.textMuted
                    font.family: Theme.fontFamily
                    font.pixelSize: 9
                    font.weight: Font.DemiBold
                    font.letterSpacing: 1.4
                }
                MenuOption {
                    Layout.fillWidth: true
                    label: "English"
                    selected: bridge.voiceLanguage === "en"
                    onPicked: {
                        bridge.setVoiceLanguage("en")
                        page.openMenu = ""
                    }
                }
                MenuOption {
                    Layout.fillWidth: true
                    label: "Tamil"
                    selected: bridge.voiceLanguage === "ta"
                    onPicked: {
                        bridge.setVoiceLanguage("ta")
                        page.openMenu = ""
                    }
                }
            }

            // Volume slider
            ColumnLayout {
                visible: page.openMenu === "volume"
                Layout.fillWidth: true
                spacing: 8

                RowLayout {
                    Layout.fillWidth: true
                    Layout.leftMargin: 4
                    Layout.rightMargin: 4
                    Text {
                        Layout.fillWidth: true
                        text: "SPEAKING VOLUME"
                        color: Theme.textMuted
                        font.family: Theme.fontFamily
                        font.pixelSize: 9
                        font.weight: Font.DemiBold
                        font.letterSpacing: 1.4
                    }
                    Text {
                        text: bridge.voiceVolume + "%"
                        color: Theme.cyan
                        font.family: Theme.fontFamily
                        font.pixelSize: 12
                        font.weight: Font.DemiBold
                    }
                }
                Slider {
                    id: volumeMenuSlider
                    Layout.fillWidth: true
                    Layout.leftMargin: 2
                    Layout.rightMargin: 2
                    from: 0
                    to: 100
                    stepSize: 5
                    snapMode: Slider.SnapAlways
                    onMoved: bridge.setVoiceVolume(Math.round(value))

                    Binding {
                        target: volumeMenuSlider
                        property: "value"
                        value: bridge.voiceVolume
                        when: !volumeMenuSlider.pressed
                    }

                    background: Rectangle {
                        x: volumeMenuSlider.leftPadding
                        y: volumeMenuSlider.topPadding + (volumeMenuSlider.availableHeight - height) / 2
                        width: volumeMenuSlider.availableWidth
                        height: 5
                        radius: 3
                        color: Theme.field
                        Rectangle {
                            width: volumeMenuSlider.visualPosition * parent.width
                            height: parent.height
                            radius: 3
                            gradient: Gradient {
                                GradientStop { position: 0.0; color: Theme.blue }
                                GradientStop { position: 1.0; color: Theme.cyan }
                            }
                        }
                    }
                    handle: Rectangle {
                        x: volumeMenuSlider.leftPadding
                           + volumeMenuSlider.visualPosition * (volumeMenuSlider.availableWidth - width)
                        y: volumeMenuSlider.topPadding
                           + (volumeMenuSlider.availableHeight - height) / 2
                        width: 17
                        height: 17
                        radius: 9
                        color: Theme.cyan
                        border.width: 2
                        border.color: Theme.white
                    }
                }
                Text {
                    Layout.fillWidth: true
                    Layout.leftMargin: 4
                    Layout.rightMargin: 4
                    text: "Maya's speaking volume · saved locally"
                    color: Theme.textMuted
                    font.family: Theme.fontFamily
                    font.pixelSize: 10
                    wrapMode: Text.WordWrap
                }
            }

            // Mode options
            ColumnLayout {
                visible: page.openMenu === "mode"
                Layout.fillWidth: true
                spacing: 6

                Text {
                    Layout.leftMargin: 4
                    Layout.bottomMargin: 2
                    text: "LISTENING MODE"
                    color: Theme.textMuted
                    font.family: Theme.fontFamily
                    font.pixelSize: 9
                    font.weight: Font.DemiBold
                    font.letterSpacing: 1.4
                }
                MenuOption {
                    Layout.fillWidth: true
                    label: "Natural"
                    hint: "Wake word and clap listening"
                    selected: bridge.voiceWakeEnabled
                    onPicked: {
                        bridge.setWakeMode(true)
                        page.openMenu = ""
                    }
                }
                MenuOption {
                    Layout.fillWidth: true
                    label: "Manual"
                    hint: "Tap the orb to speak"
                    selected: !bridge.voiceWakeEnabled
                    onPicked: {
                        bridge.setWakeMode(false)
                        page.openMenu = ""
                    }
                }
            }
        }
    }

    // -- sliding glass sheet for Voice setup and Transcript -------------
    GlassCard {
        id: sidePanel
        z: 20
        visible: page.panel.length > 0
        x: 0
        width: page.width
        height: page.panel === "transcript"
                ? Math.min(272, Math.max(200, page.height * 0.43))
                : 158
        y: bottomRow.y - height - 8
        pad: 0
        strong: true

        MouseArea {
            anchors.fill: parent
        }

        Item {
            anchors.fill: parent
            anchors.margins: 14

            // Voice setup
            ColumnLayout {
                anchors.fill: parent
                visible: page.panel === "setup"
                spacing: 8

                RowLayout {
                    Layout.fillWidth: true
                    spacing: 8
                    Icon { name: "sliders"; glyphSize: 18; token: "cyan" }
                    Text {
                        Layout.fillWidth: true
                        text: "Voice setup"
                        color: Theme.text
                        font.family: Theme.fontFamily
                        font.pixelSize: 15
                        font.weight: Font.DemiBold
                    }
                    MButton {
                        small: true
                        subtle: true
                        text: "Close"
                        onClicked: page.panel = ""
                    }
                }

                RowLayout {
                    Layout.fillWidth: true
                    Layout.fillHeight: true
                    spacing: 14

                    ColumnLayout {
                        Layout.fillWidth: true
                        Layout.fillHeight: true
                        spacing: 4

                        RowLayout {
                            Layout.fillWidth: true
                            spacing: 8
                            Text {
                                Layout.fillWidth: true
                                text: "Voice assistant"
                                color: Theme.text
                                font.family: Theme.fontFamily
                                font.pixelSize: 12
                                font.weight: Font.Medium
                            }
                            MToggle {
                                checked: bridge.voiceEnabled
                                onToggled: function(value) { bridge.setVoiceEnabled(value) }
                            }
                        }
                        RowLayout {
                            Layout.fillWidth: true
                            spacing: 8
                            Text {
                                Layout.fillWidth: true
                                text: "Wake listening (Natural mode)"
                                color: Theme.text
                                font.family: Theme.fontFamily
                                font.pixelSize: 12
                                font.weight: Font.Medium
                                elide: Text.ElideRight
                            }
                            MToggle {
                                checked: bridge.voiceWakeEnabled
                                onToggled: function(value) { bridge.setWakeMode(value) }
                            }
                        }
                        Item { Layout.fillHeight: true }
                    }

                    Rectangle {
                        Layout.preferredWidth: 1
                        Layout.fillHeight: true
                        color: Theme.glassBorder
                    }

                    ColumnLayout {
                        Layout.fillWidth: true
                        Layout.fillHeight: true
                        spacing: 5

                        RowLayout {
                            Layout.fillWidth: true
                            spacing: 6
                            Pill {
                                text: page.sttLabel
                                state: bridge.voiceSttAvailable ? "ok" : "warn"
                            }
                            Pill {
                                text: page.ttsLabel
                                state: bridge.voiceTtsAvailable ? "ok" : "warn"
                            }
                        }
                        Text {
                            Layout.fillWidth: true
                            text: bridge.voiceWakeText.length > 0
                                  ? bridge.voiceWakeText
                                  : "Wake words: Maya Maya Maya / clap"
                            color: Theme.textMuted
                            font.family: Theme.fontFamily
                            font.pixelSize: 10
                            elide: Text.ElideRight
                        }
                        RowLayout {
                            Layout.fillWidth: true
                            spacing: 6
                            MButton {
                                small: true
                                text: "Test voice"
                                iconName: "waveform"
                                enabled: bridge.voiceEnabled
                                onClicked: bridge.testVoice()
                            }
                            MButton {
                                small: true
                                subtle: true
                                text: "Stop speaking"
                                iconName: "stop"
                                visible: bridge.voiceSpeaking
                                onClicked: bridge.stopSpeaking()
                            }
                            Item { Layout.fillWidth: true }
                        }
                    }
                }
            }

            // Transcript
            ColumnLayout {
                anchors.fill: parent
                visible: page.panel === "transcript"
                spacing: 7

                RowLayout {
                    Layout.fillWidth: true
                    spacing: 8
                    Icon { name: "chat"; glyphSize: 18; token: "cyan" }
                    Text {
                        text: "Transcript"
                        color: Theme.text
                        font.family: Theme.fontFamily
                        font.pixelSize: 15
                        font.weight: Font.DemiBold
                    }
                    Pill {
                        visible: bridge.voiceLog.length > 0
                        text: bridge.voiceLog.length + " lines"
                    }
                    Item { Layout.fillWidth: true }
                    MButton {
                        small: true
                        subtle: true
                        text: "Clear"
                        visible: bridge.voiceLog.length > 0
                        onClicked: bridge.clearVoiceLog()
                    }
                    MButton {
                        small: true
                        subtle: true
                        text: "Close"
                        onClicked: page.panel = ""
                    }
                }

                Rectangle {
                    Layout.fillWidth: true
                    Layout.preferredHeight: 1
                    color: Theme.glassBorder
                }

                Item {
                    Layout.fillWidth: true
                    Layout.fillHeight: true

                    ListView {
                        id: logList
                        anchors.fill: parent
                        clip: true
                        spacing: 8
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
                            height: isSystem ? Math.max(16, sysText.implicitHeight)
                                             : (logRow.modelData.role === "user"
                                                || logRow.modelData.role === "assistant"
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
                                width: Math.min(logList.width * 0.76,
                                                Math.max(84, logMetrics.advanceWidth + 26))
                                height: bubbleText.implicitHeight + 16
                                radius: 13
                                gradient: logRow.isUser
                                         ? userBubbleGradient
                                         : null
                                color: logRow.isUser
                                       ? "transparent"
                                       : Qt.rgba(Theme.primary.r, Theme.primary.g, Theme.primary.b, 0.10)
                                border.width: 1
                                border.color: logRow.isUser
                                              ? Qt.rgba(Theme.cyan.r, Theme.cyan.g, Theme.cyan.b, 0.55)
                                              : Qt.rgba(Theme.cyan.r, Theme.cyan.g, Theme.cyan.b, 0.30)

                                Gradient {
                                    id: userBubbleGradient
                                    GradientStop { position: 0.0; color: Theme.blue }
                                    GradientStop { position: 1.0; color: "#155FCC" }
                                }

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
                                    anchors.leftMargin: 13
                                    anchors.rightMargin: 13
                                    visible: !logRow.isSystem
                                    text: logRow.isSystem ? "" : logRow.modelData.text
                                    textFormat: Text.PlainText
                                    wrapMode: Text.Wrap
                                    color: logRow.isUser ? Theme.white : Theme.text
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
                        spacing: 7

                        Icon {
                            anchors.horizontalCenter: parent.horizontalCenter
                            name: "chat"
                            glyphSize: 28
                            token: "textMuted"
                            opacity: 0.75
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
                            opacity: 0.72
                            font.family: Theme.fontFamily
                            font.pixelSize: 11
                        }
                    }
                }
            }
        }
    }
}
