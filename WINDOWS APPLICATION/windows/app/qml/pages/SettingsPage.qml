import QtQuick
import QtQuick.Controls
import QtQuick.Layouts
import "../components"

Item {
    id: page
    objectName: "settingsPage"

    property string detailKey: ""

    // Category boxes shown on the Settings home view. Each row opens a
    // focused detail page with only the related controls.
    readonly property var homeGroups: [
        {
            "title": "Appearance",
            "description": "Theme for the app",
            "icon": "palette",
            "iconToken": "cyan",
            "rows": [
                {
                    "title": "Theme",
                    "description": "Dark, light or follow Windows",
                    "detail": "appearance"
                }
            ]
        },
        {
            "title": "Startup & tray",
            "description": "Tray, startup and Windows sign-in behaviour",
            "icon": "power",
            "iconToken": "blue",
            "rows": [
                {
                    "title": "Close to tray",
                    "description": "Keep Maya running in the notification area",
                    "detail": "startup"
                },
                {
                    "title": "Minimize to tray",
                    "description": "Hide from the taskbar when minimized",
                    "detail": "startup"
                },
                {
                    "title": "Start minimized",
                    "description": "Open Maya in the tray at launch",
                    "detail": "startup"
                }
            ]
        },
        {
            "title": "AI engine",
            "description": "Local Lemonade engine and model settings",
            "icon": "chip",
            "iconToken": "cyan",
            "rows": [
                {
                    "title": "Local engine",
                    "description": "Use Lemonade on this laptop for chat and lessons",
                    "detail": "engine"
                },
                {
                    "title": "Engine address",
                    "description": "Local Lemonade server URL",
                    "detail": "engine"
                },
                {
                    "title": "Model",
                    "description": "Local model name",
                    "detail": "engine"
                },
                {
                    "title": "Hardware",
                    "description": "Auto picks the fastest available backend",
                    "detail": "engine"
                },
                {
                    "title": "NPU model",
                    "description": "Model used when hardware is NPU",
                    "detail": "engine"
                },
                {
                    "title": "Temperature",
                    "description": "Creativity level for replies",
                    "detail": "engine"
                },
                {
                    "title": "Max tokens",
                    "description": "Maximum response length",
                    "detail": "engine"
                }
            ]
        },
        {
            "title": "Voice & wake",
            "description": "Wake phrase, reply and speech output",
            "icon": "mic",
            "iconToken": "violet",
            "rows": [
                {
                    "title": "Wake listening",
                    "description": "Allow 'Maya Maya Maya' / clap wake",
                    "detail": "voice"
                },
                {
                    "title": "Wake phrase",
                    "description": "What you say to wake Maya",
                    "detail": "voice"
                },
                {
                    "title": "Wake reply",
                    "description": "Spoken reply after waking",
                    "detail": "voice"
                },
                {
                    "title": "Text-to-speech",
                    "description": "Auto picks the best local voice",
                    "detail": "voice"
                },
                {
                    "title": "Speech volume",
                    "description": "0 to 100",
                    "detail": "voice"
                }
            ]
        },
        {
            "title": "Cloud AI",
            "description": "Optional Gemini key and system prompt",
            "icon": "cloud",
            "iconToken": "blue",
            "rows": [
                {
                    "title": "Allow cloud AI",
                    "description": "When off, every request stays on this laptop",
                    "detail": "cloud"
                },
                {
                    "title": "Gemini API key",
                    "description": "Stored in .env, never in settings.yaml",
                    "detail": "cloud"
                },
                {
                    "title": "System prompt",
                    "description": "Optional instruction sent with cloud requests",
                    "detail": "cloud"
                }
            ]
        },
        {
            "title": "Permissions & auto-lock",
            "description": "File access, commands and session limits",
            "icon": "shield",
            "iconToken": "online",
            "rows": [
                {
                    "title": "Read files",
                    "description": "Reading files outside Maya's folders",
                    "detail": "permissions"
                },
                {
                    "title": "Edit files",
                    "description": "Allow, ask or deny file edits",
                    "detail": "permissions"
                },
                {
                    "title": "Delete files",
                    "description": "Allow, ask or deny file deletion",
                    "detail": "permissions"
                },
                {
                    "title": "Run commands",
                    "description": "Allow, ask or deny shell commands",
                    "detail": "permissions"
                },
                {
                    "title": "Auto-lock",
                    "description": "Idle and maximum session limits",
                    "detail": "permissions"
                }
            ]
        },
        {
            "title": "Phone server & connections",
            "description": "Phone pairing server, remote control and P2P",
            "icon": "server",
            "iconToken": "warning",
            "rows": [
                {
                    "title": "LAN phone server",
                    "description": "Local pairing server for the Maya phone app",
                    "detail": "server"
                },
                {
                    "title": "Start server with Maya",
                    "description": "Launch the phone server at startup",
                    "detail": "server"
                },
                {
                    "title": "Bind host and port",
                    "description": "Server address and listening port",
                    "detail": "server"
                },
                {
                    "title": "PIN and QR expiry",
                    "description": "Lifetime of pairing PINs and QR codes",
                    "detail": "server"
                },
                {
                    "title": "Phone Remote",
                    "description": "View and control a paired phone over local Wi-Fi",
                    "detail": "connections"
                },
                {
                    "title": "Bluetooth Remote",
                    "description": "Control the phone over Bluetooth",
                    "detail": "connections"
                },
                {
                    "title": "Internet P2P",
                    "description": "Direct WebRTC link with approvals",
                    "detail": "connections"
                }
            ]
        },
        {
            "title": "About",
            "description": "Version, storage location and privacy",
            "icon": "info",
            "iconToken": "cyan",
            "rows": [
                {
                    "title": "About Maya",
                    "description": "Version and local settings location",
                    "detail": "about"
                }
            ]
        }
    ]

    function tokenColor(token) {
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

    function detailMeta(key) {
        switch (key) {
        case "appearance":
            return {
                "title": "Appearance",
                "description": "Theme for the app",
                "icon": "palette",
                "iconToken": "cyan"
            }
        case "startup":
            return {
                "title": "Startup & tray",
                "description": "Tray, startup and Windows sign-in behaviour",
                "icon": "power",
                "iconToken": "blue"
            }
        case "engine":
            return {
                "title": "AI engine",
                "description": "Local Lemonade engine and model settings",
                "icon": "chip",
                "iconToken": "cyan"
            }
        case "voice":
            return {
                "title": "Voice & wake",
                "description": "Wake phrase, reply and speech output",
                "icon": "mic",
                "iconToken": "violet"
            }
        case "cloud":
            return {
                "title": "Cloud AI",
                "description": "Optional Gemini key and system prompt",
                "icon": "cloud",
                "iconToken": "blue"
            }
        case "permissions":
            return {
                "title": "Permissions & auto-lock",
                "description": "File access, commands and session limits",
                "icon": "shield",
                "iconToken": "online"
            }
        case "server":
            return {
                "title": "Phone server",
                "description": "LAN pairing server, PIN and QR code",
                "icon": "server",
                "iconToken": "warning"
            }
        case "connections":
            return {
                "title": "Phone Remote & connections",
                "description": "Phone Remote, Bluetooth and Internet P2P",
                "icon": "link",
                "iconToken": "blue"
            }
        case "about":
            return {
                "title": "About",
                "description": "Version, storage location and privacy",
                "icon": "info",
                "iconToken": "cyan"
            }
        default:
            return {
                "title": "Settings",
                "description": "Choose a category to change how Maya works",
                "icon": "gear",
                "iconToken": "cyan"
            }
        }
    }

    readonly property var activeDetail: detailMeta(detailKey)

    function openDetail(key) {
        page.detailKey = key
        Qt.callLater(function() {
            if (detailScroll.contentItem) {
                detailScroll.contentItem.contentY = 0
            }
        })
    }

    function showHome() {
        page.detailKey = ""
    }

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

    // -- home: category boxes --------------------------------------------
    ScrollView {
        id: homeScroll
        objectName: "settingsHome"
        anchors.fill: parent
        visible: page.detailKey === ""
        clip: true
        ScrollBar.horizontal.policy: ScrollBar.AlwaysOff
        contentWidth: availableWidth

        ColumnLayout {
            width: homeScroll.availableWidth
            spacing: 12

            RowLayout {
                Layout.fillWidth: true
                Layout.topMargin: 2
                Layout.bottomMargin: 2
                spacing: 12

                ColumnLayout {
                    Layout.fillWidth: true
                    spacing: 2

                    Text {
                        Layout.fillWidth: true
                        text: "Settings"
                        color: Theme.text
                        font.family: Theme.fontFamily
                        font.pixelSize: 24
                        font.weight: Font.Bold
                    }
                    Text {
                        Layout.fillWidth: true
                        text: "Choose a category to change how Maya looks, listens and connects."
                        color: Theme.textMuted
                        font.family: Theme.fontFamily
                        font.pixelSize: 12
                        wrapMode: Text.WordWrap
                    }
                }
            }

            Repeater {
                model: page.homeGroups
                delegate: SettingsCard {
                    id: groupCard
                    required property var modelData
                    readonly property color accentColor: page.tokenColor(modelData.iconToken)

                    Layout.fillWidth: true
                    pad: 16
                    spacing: 0

                    RowLayout {
                        Layout.fillWidth: true
                        spacing: 12

                        Rectangle {
                            Layout.preferredWidth: 38
                            Layout.preferredHeight: 38
                            radius: 12
                            color: Qt.rgba(groupCard.accentColor.r,
                                           groupCard.accentColor.g,
                                           groupCard.accentColor.b, 0.14)
                            border.width: 1
                            border.color: Qt.rgba(groupCard.accentColor.r,
                                                   groupCard.accentColor.g,
                                                   groupCard.accentColor.b, 0.38)

                            Icon {
                                anchors.centerIn: parent
                                name: groupCard.modelData.icon
                                glyphSize: 19
                                token: groupCard.modelData.iconToken
                            }
                        }

                        ColumnLayout {
                            Layout.fillWidth: true
                            Layout.alignment: Qt.AlignVCenter
                            spacing: 1

                            Text {
                                Layout.fillWidth: true
                                text: groupCard.modelData.title
                                color: Theme.text
                                font.family: Theme.fontFamily
                                font.pixelSize: 15
                                font.weight: Font.DemiBold
                                elide: Text.ElideRight
                            }
                            Text {
                                Layout.fillWidth: true
                                text: groupCard.modelData.description
                                color: Theme.textMuted
                                font.family: Theme.fontFamily
                                font.pixelSize: 11
                                elide: Text.ElideRight
                            }
                        }
                    }

                    Rectangle {
                        Layout.fillWidth: true
                        Layout.topMargin: 10
                        Layout.bottomMargin: 4
                        Layout.leftMargin: 4
                        Layout.rightMargin: 4
                        height: 1
                        color: Theme.glassBorder
                        opacity: 0.75
                    }

                    Repeater {
                        model: groupCard.modelData.rows
                        delegate: Rectangle {
                            id: homeRow
                            required property var modelData
                            required property int index
                            readonly property bool hovered: rowArea.containsMouse

                            objectName: "settingsRow_" + modelData.detail + "_" + homeRow.index
                            Layout.fillWidth: true
                            implicitHeight: 52
                            radius: 12
                            color: hovered
                                   ? Qt.rgba(Theme.primary.r, Theme.primary.g, Theme.primary.b, 0.10)
                                   : "transparent"
                            Behavior on color { ColorAnimation { duration: 100 } }

                            RowLayout {
                                anchors.fill: parent
                                anchors.leftMargin: 8
                                anchors.rightMargin: 8
                                spacing: 10

                                ColumnLayout {
                                    Layout.fillWidth: true
                                    Layout.alignment: Qt.AlignVCenter
                                    spacing: 2

                                    Text {
                                        Layout.fillWidth: true
                                        text: homeRow.modelData.title
                                        color: Theme.text
                                        font.family: Theme.fontFamily
                                        font.pixelSize: 13
                                        font.weight: Font.Medium
                                        elide: Text.ElideRight
                                    }
                                    Text {
                                        Layout.fillWidth: true
                                        text: homeRow.modelData.description
                                        color: Theme.textMuted
                                        font.family: Theme.fontFamily
                                        font.pixelSize: 11
                                        elide: Text.ElideRight
                                    }
                                }

                                Icon {
                                    Layout.alignment: Qt.AlignVCenter
                                    name: "chevron"
                                    glyphSize: 15
                                    token: homeRow.hovered ? "cyan" : "textMuted"
                                    opacity: homeRow.hovered ? 1.0 : 0.72
                                }
                            }

                            MouseArea {
                                id: rowArea
                                anchors.fill: parent
                                hoverEnabled: true
                                cursorShape: Qt.PointingHandCursor
                                onClicked: page.openDetail(homeRow.modelData.detail)
                            }
                        }
                    }
                }
            }

            Item { Layout.preferredHeight: 4 }
        }
    }

    // -- detail: focused settings with an arrow-only back button ---------
    ScrollView {
        id: detailScroll
        objectName: "settingsDetail"
        anchors.fill: parent
        visible: page.detailKey !== ""
        clip: true
        ScrollBar.horizontal.policy: ScrollBar.AlwaysOff
        contentWidth: availableWidth

        ColumnLayout {
            width: detailScroll.availableWidth
            spacing: 12

            RowLayout {
                Layout.fillWidth: true
                Layout.topMargin: 2
                Layout.bottomMargin: 2
                spacing: 12

                Rectangle {
                    id: backButton
                    objectName: "settingsBack"
                    readonly property bool hovered: backArea.containsMouse

                    Layout.preferredWidth: 40
                    Layout.preferredHeight: 40
                    Layout.alignment: Qt.AlignVCenter
                    radius: 20
                    color: hovered
                           ? Qt.rgba(Theme.primary.r, Theme.primary.g, Theme.primary.b, 0.20)
                           : Theme.glass
                    border.width: 1
                    border.color: hovered ? Theme.cyan : Theme.glassBorder

                    Icon {
                        anchors.centerIn: parent
                        name: "arrow-left"
                        glyphSize: 18
                        token: backButton.hovered ? "cyan" : "text"
                    }

                    MouseArea {
                        id: backArea
                        anchors.fill: parent
                        hoverEnabled: true
                        cursorShape: Qt.PointingHandCursor
                        onClicked: page.showHome()
                    }
                    Accessible.name: "Back"
                }

                ColumnLayout {
                    Layout.fillWidth: true
                    Layout.alignment: Qt.AlignVCenter
                    spacing: 1

                    Text {
                        Layout.fillWidth: true
                        text: page.activeDetail.title
                        color: Theme.text
                        font.family: Theme.fontFamily
                        font.pixelSize: 22
                        font.weight: Font.Bold
                        elide: Text.ElideRight
                    }
                    Text {
                        Layout.fillWidth: true
                        text: page.activeDetail.description
                        color: Theme.textMuted
                        font.family: Theme.fontFamily
                        font.pixelSize: 12
                        wrapMode: Text.WordWrap
                    }
                }
            }

            // -- appearance ----------------------------------------------
            SettingsCard {
                visible: page.detailKey === "appearance"
                Layout.fillWidth: true
                spacing: 2

                SettingChoice {
                    settingKey: "ui.theme"
                    title: "Theme"
                    hint: "Dark, light or follow Windows"
                    options: ["dark", "light", "system"]
                }
            }

            // -- startup & tray ------------------------------------------
            SettingsCard {
                visible: page.detailKey === "startup"
                Layout.fillWidth: true
                spacing: 2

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

            // -- AI engine -----------------------------------------------
            SettingsCard {
                visible: page.detailKey === "engine"
                Layout.fillWidth: true
                spacing: 2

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
                        hint: "0.0 to 2.0"
                        numeric: true
                    }
                    SettingField {
                        settingKey: "engine.max_tokens"
                        title: "Max tokens"
                        hint: "64 to 4096"
                        numeric: true
                    }
                }
            }

            // -- voice & wake --------------------------------------------
            SettingsCard {
                visible: page.detailKey === "voice"
                Layout.fillWidth: true
                spacing: 2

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

            // -- cloud AI ------------------------------------------------
            SettingsCard {
                visible: page.detailKey === "cloud"
                Layout.fillWidth: true
                spacing: 10

                Text {
                    Layout.fillWidth: true
                    text: "Offline by default. Only when you switch Chat to Cloud does the current message leave this laptop. The key is stored in .env, never in settings.yaml."
                    color: Theme.textMuted
                    font.family: Theme.fontFamily
                    font.pixelSize: 11
                    wrapMode: Text.WordWrap
                }

                RowLayout {
                    Layout.fillWidth: true
                    spacing: 8

                    Pill {
                        text: bridge.cloudConfigured ? "Key saved" : "No key"
                        state: bridge.cloudConfigured ? "ok" : "neutral"
                    }
                    Pill {
                        text: bridge.cloudAvailable ? "Ready" : "Not ready"
                        state: bridge.cloudAvailable ? "ok" : "warn"
                    }
                    Item { Layout.fillWidth: true }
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
                    spacing: 8

                    ScrollView {
                        id: promptScroll
                        Layout.fillWidth: true
                        Layout.preferredHeight: 96
                        clip: true
                        ScrollBar.horizontal.policy: ScrollBar.AlwaysOff
                        contentWidth: availableWidth

                        TextArea {
                            id: promptArea
                            width: promptScroll.availableWidth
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
                        Layout.alignment: Qt.AlignTop
                        onClicked: page.saveCloudPrompt()
                    }
                }
            }

            // -- permissions & auto-lock ---------------------------------
            SettingsCard {
                visible: page.detailKey === "permissions"
                Layout.fillWidth: true
                spacing: 2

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

            // -- phone server --------------------------------------------
            SettingsCard {
                visible: page.detailKey === "server"
                Layout.fillWidth: true
                spacing: 2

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
            }

            // -- phone remote & connections ------------------------------
            SettingsCard {
                visible: page.detailKey === "connections"
                Layout.fillWidth: true
                spacing: 2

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

            // -- about ---------------------------------------------------
            SettingsCard {
                visible: page.detailKey === "about"
                Layout.fillWidth: true
                spacing: 0

                RowLayout {
                    Layout.fillWidth: true
                    spacing: 14

                    Rectangle {
                        Layout.preferredWidth: 44
                        Layout.preferredHeight: 44
                        radius: 14
                        color: Theme.primary

                        Text {
                            anchors.centerIn: parent
                            text: "M"
                            color: Theme.onPrimary
                            font.family: Theme.fontFamily
                            font.pixelSize: 20
                            font.weight: Font.Bold
                        }
                    }

                    ColumnLayout {
                        Layout.fillWidth: true
                        spacing: 3

                        Text {
                            Layout.fillWidth: true
                            text: "Maya AI · v" + bridge.version
                            color: Theme.text
                            font.family: Theme.fontFamily
                            font.pixelSize: 14
                            font.weight: Font.DemiBold
                        }
                        Text {
                            Layout.fillWidth: true
                            text: "Local-first desktop app · QML interface · settings: " + bridge.settingsPath
                            color: Theme.textMuted
                            font.family: Theme.fontFamily
                            font.pixelSize: 11
                            elide: Text.ElideMiddle
                        }
                    }
                }
            }

            Item { Layout.preferredHeight: 4 }
        }
    }
}
