import QtQuick
import QtQuick.Controls
import QtQuick.Layouts
import "../components"

Item {
    id: page

    function saveCloudPrompt() {
        var changes = {}
        changes["cloud.system_prompt"] = promptArea.text
        bridge.saveSettings(changes)
    }

    function saveCloudKey() {
        var key = keyField.text.trim()
        if (key.length === 0) {
            bridge.toast("Paste a Gemini API key first.", "warn")
            return
        }
        if (bridge.saveCloudKey(key)) {
            keyField.text = ""
        }
    }

    Rectangle {
        anchors.fill: parent
        visible: false
    }

    ScrollView {
        id: scroll
        anchors.fill: parent
        clip: true
        ScrollBar.horizontal.policy: ScrollBar.AlwaysOff
        contentWidth: availableWidth

        ColumnLayout {
            width: scroll.availableWidth
            spacing: 14

            // -- Appearance & startup --------------------------------
            GlassCard {
                Layout.fillWidth: true
                Layout.preferredHeight: 304
                pad: 20

                ColumnLayout {
                    anchors.fill: parent
                    spacing: 2

                    RowLayout {
                        Layout.fillWidth: true
                        Layout.bottomMargin: 6
                        spacing: 8
                        Icon { name: "palette"; glyphSize: 18 }
                        Text {
                            text: "Appearance & startup"
                            color: Theme.text
                            font.family: Theme.fontFamily
                            font.pixelSize: 15
                            font.weight: Font.DemiBold
                        }
                        Item { Layout.fillWidth: true }
                        Pill {
                            text: "Theme · " + bridge.themeMode
                        }
                    }

                    SettingChoice {
                        settingKey: "ui.theme"
                        title: "Theme"
                        hint: "Dark, light or follow Windows"
                        options: ["dark", "light", "system"]
                    }
                    SettingToggle {
                        settingKey: "ui.close_to_tray"
                        title: "Close to tray"
                        hint: "Keep Maya running in the notification area"
                    }
                    SettingToggle {
                        settingKey: "ui.minimize_to_tray"
                        title: "Minimize to tray"
                        hint: "Hide from the taskbar when minimized"
                    }
                    SettingToggle {
                        settingKey: "ui.start_minimized"
                        title: "Start minimized"
                        hint: "Open Maya in the tray at launch"
                    }
                }
            }

            // -- AI engine --------------------------------------------
            GlassCard {
                Layout.fillWidth: true
                Layout.preferredHeight: 498
                pad: 20

                ColumnLayout {
                    anchors.fill: parent
                    spacing: 2

                    RowLayout {
                        Layout.fillWidth: true
                        Layout.bottomMargin: 6
                        spacing: 8
                        Icon { name: "chip"; glyphSize: 18 }
                        Text {
                            text: "AI engine · local Lemonade"
                            color: Theme.text
                            font.family: Theme.fontFamily
                            font.pixelSize: 15
                            font.weight: Font.DemiBold
                        }
                        Item { Layout.fillWidth: true }
                        Pill {
                            text: bridge.engineStatusText
                            state: bridge.engineStatusState
                        }
                    }

                    SettingToggle {
                        settingKey: "engine.enabled"
                        title: "Local engine"
                        hint: "Use Lemonade on this laptop for chat and lessons"
                    }
                    SettingField {
                        settingKey: "engine.host"
                        title: "Engine address"
                        hint: "Local Lemonade server URL"
                        placeholder: "http://localhost:13305"
                    }
                    SettingField {
                        settingKey: "engine.model"
                        title: "Model"
                        hint: "Local model name"
                        mono: true
                    }
                    SettingChoice {
                        settingKey: "engine.hardware"
                        title: "Hardware"
                        hint: "Auto picks the fastest available backend"
                        options: ["auto", "cpu", "gpu", "npu"]
                    }
                    SettingField {
                        settingKey: "engine.npu_model"
                        title: "NPU model"
                        hint: "Model used when hardware is NPU"
                        mono: true
                    }
                    RowLayout {
                        Layout.fillWidth: true
                        spacing: 24
                        SettingField {
                            settingKey: "engine.temperature"
                            title: "Temperature"
                            numeric: true
                            Layout.preferredWidth: 280
                        }
                        SettingField {
                            settingKey: "engine.max_tokens"
                            title: "Max tokens"
                            numeric: true
                            Layout.preferredWidth: 280
                        }
                    }
                }
            }

            // -- voice & wake -----------------------------------------
            GlassCard {
                Layout.fillWidth: true
                Layout.preferredHeight: 332
                pad: 20

                ColumnLayout {
                    anchors.fill: parent
                    spacing: 2

                    RowLayout {
                        Layout.fillWidth: true
                        Layout.bottomMargin: 6
                        spacing: 8
                        Icon { name: "mic"; glyphSize: 18 }
                        Text {
                            text: "Voice & wake"
                            color: Theme.text
                            font.family: Theme.fontFamily
                            font.pixelSize: 15
                            font.weight: Font.DemiBold
                        }
                    }

                    SettingToggle {
                        settingKey: "wake.enabled"
                        title: "Wake listening"
                        hint: "Allow 'Maya Maya Maya' / clap wake"
                    }
                    SettingField {
                        settingKey: "wake.name"
                        title: "Wake phrase"
                        hint: "What you say to wake Maya"
                    }
                    SettingField {
                        settingKey: "wake.reply"
                        title: "Wake reply"
                        hint: "Spoken reply after waking"
                    }
                    SettingChoice {
                        settingKey: "voice.tts.engine"
                        title: "Text-to-speech"
                        hint: "Auto picks the best local voice"
                        options: ["auto", "kuyil", "piper", "sapi"]
                    }
                    SettingField {
                        settingKey: "voice.tts.volume"
                        title: "Speech volume"
                        hint: "0 to 100"
                        numeric: true
                    }
                }
            }

            // -- cloud AI ---------------------------------------------
            GlassCard {
                Layout.fillWidth: true
                Layout.preferredHeight: 318
                pad: 20

                ColumnLayout {
                    anchors.fill: parent
                    spacing: 8

                    RowLayout {
                        Layout.fillWidth: true
                        spacing: 8
                        Icon { name: "cloud"; glyphSize: 18 }
                        Text {
                            text: "Cloud AI · Gemini (optional)"
                            color: Theme.text
                            font.family: Theme.fontFamily
                            font.pixelSize: 15
                            font.weight: Font.DemiBold
                        }
                        Item { Layout.fillWidth: true }
                        Pill {
                            text: bridge.cloudConfigured ? "Key saved" : "No key"
                            state: bridge.cloudConfigured ? "ok" : "neutral"
                        }
                        Pill {
                            text: bridge.cloudAvailable ? "Ready" : "Not ready"
                            state: bridge.cloudAvailable ? "ok" : "warn"
                        }
                    }

                    Text {
                        Layout.fillWidth: true
                        text: "Offline by default. Only when you switch Chat to Cloud does the current message leave this laptop. The key is stored in .env, never in settings.yaml."
                        color: Theme.textMuted
                        font.family: Theme.fontFamily
                        font.pixelSize: 11
                        wrapMode: Text.WordWrap
                    }

                    SettingToggle {
                        settingKey: "cloud.enabled"
                        title: "Allow cloud AI"
                        hint: "When off, every request stays on this laptop"
                    }

                    RowLayout {
                        Layout.fillWidth: true
                        spacing: 8
                        MTextField {
                            id: keyField
                            Layout.fillWidth: true
                            echoMode: TextInput.Password
                            placeholderText: "Paste a Gemini API key (AIza…)"
                            onAccepted: page.saveCloudKey()
                        }
                        MButton {
                            small: true
                            text: "Save key"
                            iconName: "key"
                            onClicked: page.saveCloudKey()
                        }
                    }

                    Text {
                        text: "Gemini system prompt"
                        color: Theme.textMuted
                        font.family: Theme.fontFamily
                        font.pixelSize: 11
                        font.weight: Font.DemiBold
                    }

                    RowLayout {
                        Layout.fillWidth: true
                        Layout.fillHeight: true
                        spacing: 8

                        ScrollView {
                            Layout.fillWidth: true
                            Layout.fillHeight: true
                            clip: true
                            ScrollBar.horizontal.policy: ScrollBar.AlwaysOff
                            TextArea {
                                id: promptArea
                                text: String(bridge.settingsData["cloud.system_prompt"] || "")
                                placeholderText: "Optional instruction sent with each cloud request"
                                color: Theme.text
                                placeholderTextColor: Qt.rgba(Theme.textMuted.r, Theme.textMuted.g, Theme.textMuted.b, 0.85)
                                wrapMode: TextEdit.Wrap
                                selectByMouse: true
                                font.family: Theme.fontFamily
                                font.pixelSize: 12
                                padding: 10
                                background: Rectangle {
                                    radius: 10
                                    color: Qt.rgba(Theme.text.r, Theme.text.g, Theme.text.b, 0.05)
                                    border.width: 1
                                    border.color: Qt.rgba(Theme.text.r, Theme.text.g, Theme.text.b, 0.12)
                                }
                            }
                        }
                        MButton {
                            small: true
                            text: "Save prompt"
                            onClicked: page.saveCloudPrompt()
                        }
                    }
                }
            }

            // -- permissions & watchdogs ------------------------------
            GlassCard {
                Layout.fillWidth: true
                Layout.preferredHeight: 388
                pad: 20

                ColumnLayout {
                    anchors.fill: parent
                    spacing: 2

                    RowLayout {
                        Layout.fillWidth: true
                        Layout.bottomMargin: 6
                        spacing: 8
                        Icon { name: "shield"; glyphSize: 18 }
                        Text {
                            text: "Permissions & auto-lock"
                            color: Theme.text
                            font.family: Theme.fontFamily
                            font.pixelSize: 15
                            font.weight: Font.DemiBold
                        }
                    }

                    SettingChoice {
                        settingKey: "permissions.read"
                        title: "Read files"
                        hint: "Reading files outside Maya's folders"
                        options: ["allow", "ask", "deny"]
                    }
                    SettingChoice {
                        settingKey: "permissions.edit"
                        title: "Edit files"
                        options: ["allow", "ask", "deny"]
                    }
                    SettingChoice {
                        settingKey: "permissions.delete"
                        title: "Delete files"
                        options: ["allow", "ask", "deny"]
                    }
                    SettingChoice {
                        settingKey: "permissions.shell"
                        title: "Run commands"
                        options: ["allow", "ask", "deny"]
                    }
                    RowLayout {
                        Layout.fillWidth: true
                        spacing: 20
                        SettingField {
                            settingKey: "security.watchdog.idle_lock_minutes"
                            title: "Idle lock (minutes)"
                            hint: "0 disables"
                            numeric: true
                        }
                        SettingField {
                            settingKey: "security.watchdog.max_session_minutes"
                            title: "Max session (minutes)"
                            hint: "0 disables"
                            numeric: true
                        }
                    }
                }
            }

            // -- phone server & connections ---------------------------
            GlassCard {
                Layout.fillWidth: true
                Layout.preferredHeight: 498
                pad: 20

                ColumnLayout {
                    anchors.fill: parent
                    spacing: 2

                    RowLayout {
                        Layout.fillWidth: true
                        Layout.bottomMargin: 6
                        spacing: 8
                        Icon { name: "server"; glyphSize: 18 }
                        Text {
                            text: "Phone server & connections"
                            color: Theme.text
                            font.family: Theme.fontFamily
                            font.pixelSize: 15
                            font.weight: Font.DemiBold
                        }
                    }

                    SettingToggle {
                        settingKey: "server.enabled"
                        title: "LAN phone server"
                        hint: "Local pairing server for the Maya phone app"
                    }
                    SettingToggle {
                        settingKey: "server.auto_start"
                        title: "Start server with Maya"
                        hint: "Launch the phone server at startup"
                    }
                    RowLayout {
                        Layout.fillWidth: true
                        spacing: 20
                        SettingField {
                            settingKey: "server.host"
                            title: "Bind host"
                            hint: "0.0.0.0 or localhost"
                        }
                        SettingField {
                            settingKey: "server.port"
                            title: "Port"
                            numeric: true
                        }
                    }
                    RowLayout {
                        Layout.fillWidth: true
                        spacing: 20
                        SettingField {
                            settingKey: "server.pin_ttl_seconds"
                            title: "PIN TTL (s)"
                            numeric: true
                        }
                        SettingField {
                            settingKey: "server.qr_ttl_seconds"
                            title: "QR TTL (s)"
                            numeric: true
                        }
                    }
                    SettingToggle {
                        settingKey: "phone_remote.enabled"
                        title: "Phone Remote"
                        hint: "View and control a paired phone over local Wi-Fi"
                    }
                    SettingToggle {
                        settingKey: "bluetooth_remote.enabled"
                        title: "Bluetooth Remote"
                        hint: "Control the phone over Bluetooth"
                    }
                    SettingToggle {
                        settingKey: "p2p.enabled"
                        title: "Internet P2P"
                        hint: "Direct WebRTC link with approvals"
                    }
                }
            }

            // -- about -------------------------------------------------
            GlassCard {
                Layout.fillWidth: true
                Layout.preferredHeight: 118
                pad: 20

                RowLayout {
                    anchors.fill: parent
                    spacing: 14
                    Rectangle {
                        width: 44
                        height: 44
                        radius: 14
                        color: Theme.primary
                        Text {
                            anchors.centerIn: parent
                            text: "M"
                            color: Theme.background
                            font.family: Theme.fontFamily
                            font.pixelSize: 20
                            font.weight: Font.Bold
                        }
                    }
                    Column {
                        Layout.fillWidth: true
                        spacing: 3
                        Text {
                            text: "Maya AI · v" + bridge.version
                            color: Theme.text
                            font.family: Theme.fontFamily
                            font.pixelSize: 14
                            font.weight: Font.DemiBold
                        }
                        Text {
                            text: "Local-first desktop app · QML interface · settings: " + bridge.settingsPath
                            color: Theme.textMuted
                            font.family: Theme.fontFamily
                            font.pixelSize: 11
                            elide: Text.ElideMiddle
                            width: parent.width
                        }
                    }
                }
            }

            Item { Layout.preferredHeight: 4 }
        }
    }
}
