import QtQuick
import QtQuick.Controls
import QtQuick.Layouts
import "../components"

Item {
    id: page
    objectName: "settingsPage"

    property string detailKey: ""
    property bool showPromptAdvanced: false
    property string pendingWallpaperPath: ""
    property string pendingWallpaperOriginalPath: ""
    property bool pendingWallpaperCropped: false
    property var wallpaperSelectedPages: ({})

    // Pages that support a custom wallpaper behind their content.
    // World Explorer is intentionally not listed.
    readonly property var wallpaperTargets: [
        {
            "key": "chat",
            "label": "Chat",
            "description": "Background behind the Chat page",
            "icon": "chat",
            "iconToken": "cyan"
        },
        {
            "key": "voice",
            "label": "Voice",
            "description": "Background behind the Voice page",
            "icon": "mic",
            "iconToken": "violet"
        },
        {
            "key": "monitor",
            "label": "Monitoring",
            "description": "Background behind the Monitoring page",
            "icon": "chip",
            "iconToken": "cyan"
        },
        {
            "key": "phone_remote",
            "label": "Phone Remote",
            "description": "Background behind the Phone Remote page",
            "icon": "phone",
            "iconToken": "blue"
        },
        {
            "key": "teacher",
            "label": "English Teacher",
            "description": "Background behind the English Teacher page",
            "icon": "book",
            "iconToken": "violet"
        },
        {
            "key": "security",
            "label": "Security",
            "description": "Background behind the Security page",
            "icon": "shield",
            "iconToken": "online"
        },
        {
            "key": "settings",
            "label": "Settings",
            "description": "Background behind the Settings page",
            "icon": "gear",
            "iconToken": "cyan"
        }
    ]

    readonly property string wallpaperKey: page.detailKey.indexOf("wallpaper_") === 0
                                          ? page.detailKey.slice(10)
                                          : ""
    readonly property var wallpaperTarget: page.wallpaperInfo(page.wallpaperKey)
    readonly property string wallpaperPreviewSource: {
        var key = page.wallpaperKey
        if (key.length === 0) {
            return ""
        }
        var sources = bridge.wallpaperSources || ({})
        return String(sources[key] || "")
    }
    readonly property bool wallpaperPreviewCustom: {
        var key = page.wallpaperKey
        if (key.length === 0) {
            return false
        }
        var flags = bridge.wallpaperCustom || ({})
        return Boolean(flags[key])
    }

    function wallpaperInfo(key) {
        for (var i = 0; i < page.wallpaperTargets.length; i++) {
            if (page.wallpaperTargets[i].key === key) {
                return page.wallpaperTargets[i]
            }
        }
        return null
    }

    // Category boxes shown on the Settings home view. Each row opens a
    // focused detail page with only the related controls.
    readonly property var homeGroups: [
        {
            "title": "Appearance",
            "description": "Theme, Maya DP and your DP",
            "icon": "palette",
            "iconToken": "cyan",
            "rows": [
                {
                    "title": "Theme",
                    "description": "Dark, light or follow Windows",
                    "icon": "auto",
                    "iconToken": "cyan",
                    "detail": "appearance"
                },
                {
                    "title": "Your DP",
                    "description": "Crop and set your chat profile photo",
                    "icon": "image",
                    "iconToken": "blue",
                    "detail": "user_avatar"
                },
                {
                    "title": "Maya DP",
                    "description": "Crop and set Maya's profile photo",
                    "icon": "image",
                    "iconToken": "violet",
                    "detail": "avatar"
                }
            ]
        },
        {
            "title": "Wallpaper",
            "description": "Background image for each page",
            "icon": "image",
            "iconToken": "blue",
            "rows": [
                {
                    "title": "Chat",
                    "description": "Wallpaper behind the Chat page",
                    "icon": "chat",
                    "iconToken": "cyan",
                    "detail": "wallpaper_chat"
                },
                {
                    "title": "Voice",
                    "description": "Wallpaper behind the Voice page",
                    "icon": "mic",
                    "iconToken": "violet",
                    "detail": "wallpaper_voice"
                },
                {
                    "title": "Monitoring",
                    "description": "Wallpaper behind the Monitoring page",
                    "icon": "chip",
                    "iconToken": "cyan",
                    "detail": "wallpaper_monitor"
                },
                {
                    "title": "Phone Remote",
                    "description": "Wallpaper behind the Phone Remote page",
                    "icon": "phone",
                    "iconToken": "blue",
                    "detail": "wallpaper_phone_remote"
                },
                {
                    "title": "English Teacher",
                    "description": "Wallpaper behind the English Teacher page",
                    "icon": "book",
                    "iconToken": "violet",
                    "detail": "wallpaper_teacher"
                },
                {
                    "title": "Security",
                    "description": "Wallpaper behind the Security page",
                    "icon": "shield",
                    "iconToken": "online",
                    "detail": "wallpaper_security"
                },
                {
                    "title": "Settings",
                    "description": "Wallpaper behind the Settings page",
                    "icon": "gear",
                    "iconToken": "cyan",
                    "detail": "wallpaper_settings"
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
                    "icon": "window",
                    "iconToken": "blue",
                    "detail": "startup"
                },
                {
                    "title": "Minimize to tray",
                    "description": "Hide from the taskbar when minimized",
                    "icon": "window",
                    "iconToken": "blue",
                    "detail": "startup"
                },
                {
                    "title": "Start minimized",
                    "description": "Open Maya in the tray at launch",
                    "icon": "power",
                    "iconToken": "violet",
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
                    "icon": "chip",
                    "iconToken": "cyan",
                    "detail": "engine"
                },
                {
                    "title": "Engine address",
                    "description": "Local Lemonade server URL",
                    "icon": "link",
                    "iconToken": "blue",
                    "detail": "engine"
                },
                {
                    "title": "Model",
                    "description": "Local model name",
                    "icon": "book",
                    "iconToken": "violet",
                    "detail": "engine"
                },
                {
                    "title": "Hardware",
                    "description": "Auto picks the fastest available backend",
                    "icon": "bolt",
                    "iconToken": "warning",
                    "detail": "engine"
                },
                {
                    "title": "NPU model",
                    "description": "Model used when hardware is NPU",
                    "icon": "chip",
                    "iconToken": "online",
                    "detail": "engine"
                },
                {
                    "title": "Temperature",
                    "description": "Creativity level for replies",
                    "icon": "sliders",
                    "iconToken": "warning",
                    "detail": "engine"
                },
                {
                    "title": "Max tokens",
                    "description": "Maximum response length",
                    "icon": "sliders",
                    "iconToken": "cyan",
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
                    "icon": "mic",
                    "iconToken": "violet",
                    "detail": "voice"
                },
                {
                    "title": "Wake phrase",
                    "description": "What you say to wake Maya",
                    "icon": "waveform",
                    "iconToken": "violet",
                    "detail": "voice"
                },
                {
                    "title": "Wake reply",
                    "description": "Spoken reply after waking",
                    "icon": "chat",
                    "iconToken": "cyan",
                    "detail": "voice"
                },
                {
                    "title": "Text-to-speech",
                    "description": "Auto picks the best local voice",
                    "icon": "volume",
                    "iconToken": "blue",
                    "detail": "voice"
                },
                {
                    "title": "Speech volume",
                    "description": "0 to 100",
                    "icon": "volume",
                    "iconToken": "blue",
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
                    "icon": "cloud",
                    "iconToken": "blue",
                    "detail": "cloud"
                },
                {
                    "title": "Gemini API key",
                    "description": "Stored in .env, never in settings.yaml",
                    "icon": "key",
                    "iconToken": "warning",
                    "detail": "cloud"
                },
                {
                    "title": "System prompt",
                    "description": "Optional instruction sent with cloud requests",
                    "icon": "file",
                    "iconToken": "violet",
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
                    "icon": "folder",
                    "iconToken": "online",
                    "detail": "permissions"
                },
                {
                    "title": "Edit files",
                    "description": "Allow, ask or deny file edits",
                    "icon": "file",
                    "iconToken": "online",
                    "detail": "permissions"
                },
                {
                    "title": "Delete files",
                    "description": "Allow, ask or deny file deletion",
                    "icon": "stop",
                    "iconToken": "error",
                    "detail": "permissions"
                },
                {
                    "title": "Run commands",
                    "description": "Allow, ask or deny shell commands",
                    "icon": "bolt",
                    "iconToken": "warning",
                    "detail": "permissions"
                },
                {
                    "title": "Auto-lock",
                    "description": "Idle and maximum session limits",
                    "icon": "lock",
                    "iconToken": "violet",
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
                    "icon": "server",
                    "iconToken": "warning",
                    "detail": "server"
                },
                {
                    "title": "Start server with Maya",
                    "description": "Launch the phone server at startup",
                    "icon": "power",
                    "iconToken": "warning",
                    "detail": "server"
                },
                {
                    "title": "Bind host and port",
                    "description": "Server address and listening port",
                    "icon": "link",
                    "iconToken": "blue",
                    "detail": "server"
                },
                {
                    "title": "PIN and QR expiry",
                    "description": "Lifetime of pairing PINs and QR codes",
                    "icon": "timer",
                    "iconToken": "warning",
                    "detail": "server"
                },
                {
                    "title": "Phone Remote",
                    "description": "View and control a paired phone over local Wi-Fi",
                    "icon": "phone",
                    "iconToken": "blue",
                    "detail": "connections"
                },
                {
                    "title": "Bluetooth Remote",
                    "description": "Control the phone over Bluetooth",
                    "icon": "bluetooth",
                    "iconToken": "cyan",
                    "detail": "connections"
                },
                {
                    "title": "Internet P2P",
                    "description": "Direct WebRTC link with approvals",
                    "icon": "globe",
                    "iconToken": "online",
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
                    "icon": "info",
                    "iconToken": "cyan",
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
        case "avatar":
            return {
                "title": "Maya DP",
                "description": "Crop and choose a photo for Maya's profile",
                "icon": "image",
                "iconToken": "violet"
            }
        case "user_avatar":
            return {
                "title": "Your DP",
                "description": "Crop and choose a photo for your chat messages",
                "icon": "image",
                "iconToken": "blue"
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
        case "wallpaper":
            return {
                "title": "Wallpaper",
                "description": "Choose an image, then select the pages",
                "icon": "image",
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
            if (key.indexOf("wallpaper_") === 0) {
                var info = page.wallpaperInfo(key.slice(10))
                if (info !== null) {
                    return {
                        "title": info.label + " wallpaper",
                        "description": info.description,
                        "icon": info.icon,
                        "iconToken": info.iconToken
                    }
                }
            }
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
        if (key === "wallpaper") {
            page.clearWallpaperDraft()
        }
        page.detailKey = key
        if (key === "server") {
            bridge.refreshServerState()
            if (bridge.serverRunning) {
                bridge.ensurePairingReady()
            }
        }
        Qt.callLater(function() {
            if (detailScroll.contentItem) {
                detailScroll.contentItem.contentY = 0
            }
        })
    }

    function showHome() {
        page.detailKey = ""
    }

    function clearWallpaperDraft() {
        page.pendingWallpaperPath = ""
        page.pendingWallpaperOriginalPath = ""
        page.pendingWallpaperCropped = false
        page.wallpaperSelectedPages = ({})
        bridge.discardWallpaperCrop()
    }

    function localFileUrl(path) {
        var value = String(path || "").replace(/\\/g, "/")
        if (value.length === 0) {
            return ""
        }
        if (value.indexOf("file://") === 0) {
            return value
        }
        return "file:///" + value
    }

    function chooseWallpaperImage() {
        var path = bridge.pickWallpaperImage()
        if (path.length > 0) {
            bridge.discardWallpaperCrop()
            page.pendingWallpaperPath = path
            page.pendingWallpaperOriginalPath = path
            page.pendingWallpaperCropped = false
            page.wallpaperSelectedPages = ({})
        }
    }

    function editWallpaperCrop() {
        if (page.pendingWallpaperOriginalPath.length === 0) {
            return
        }
        bridge.prepareWallpaperCrop(page.pendingWallpaperOriginalPath)
    }

    function wallpaperPageSelected(key) {
        var selected = page.wallpaperSelectedPages || ({})
        return Boolean(selected[key])
    }

    function toggleWallpaperPage(key) {
        var next = {}
        var current = page.wallpaperSelectedPages || ({})
        for (var existing in current) {
            if (current[existing]) {
                next[existing] = true
            }
        }
        if (next[key]) {
            delete next[key]
        } else {
            next[key] = true
        }
        page.wallpaperSelectedPages = next
    }

    function selectAllWallpaperPages() {
        var next = {}
        var rows = page.homeGroups[1].rows
        for (var i = 0; i < rows.length; i++) {
            next[rows[i].detail.slice(10)] = true
        }
        page.wallpaperSelectedPages = next
    }

    function clearWallpaperPageSelection() {
        page.wallpaperSelectedPages = ({})
    }

    function selectedWallpaperTargets() {
        var targets = []
        var selected = page.wallpaperSelectedPages || ({})
        var rows = page.homeGroups[1].rows
        for (var i = 0; i < rows.length; i++) {
            var key = rows[i].detail.slice(10)
            if (selected[key]) {
                targets.push(key)
            }
        }
        return targets
    }

    function selectedWallpaperCount() {
        return page.selectedWallpaperTargets().length
    }

    function applyWallpaperToSelected() {
        if (page.pendingWallpaperPath.length === 0) {
            bridge.toast("Choose an image first.", "warn")
            return
        }
        var targets = page.selectedWallpaperTargets()
        if (targets.length === 0) {
            bridge.toast("Select at least one page.", "warn")
            return
        }
        var applied = bridge.applyWallpaperToPages(targets, page.pendingWallpaperPath)
        if (applied > 0) {
            page.clearWallpaperDraft()
        }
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

    // -- home: grouped liquid-glass settings list ------------------------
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

            ColumnLayout {
                Layout.fillWidth: true
                Layout.topMargin: 4
                Layout.bottomMargin: 2
                Layout.leftMargin: 4
                Layout.rightMargin: 4
                spacing: 3

                Text {
                    Layout.fillWidth: true
                    text: "Settings"
                    color: Theme.text
                    font.family: Theme.fontFamily
                    font.pixelSize: 28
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

            // -- appearance ------------------------------------------
            LiquidGlassCard {
                objectName: "settingsCard_appearance"
                Layout.fillWidth: true
                strong: true
                autoHeight: true
                pad: 10

                ColumnLayout {
                    anchors.left: parent.left
                    anchors.right: parent.right
                    anchors.top: parent.top
                    spacing: 0

                    Repeater {
                        model: page.homeGroups[0].rows
                        delegate: SettingsNavRow {
                            required property var modelData
                            required property int index
                            Layout.fillWidth: true
                            objectName: "settingsRow_" + modelData.detail + "_" + index
                            title: modelData.title
                            description: modelData.description
                            icon: modelData.icon
                            iconToken: modelData.iconToken
                            showDivider: true
                            onClicked: page.openDetail(modelData.detail)
                        }
                    }

                    SettingsNavRow {
                        Layout.fillWidth: true
                        objectName: "settingsCard_wallpaper"
                        title: page.homeGroups[1].title
                        description: page.homeGroups[1].description
                        icon: page.homeGroups[1].icon
                        iconToken: page.homeGroups[1].iconToken
                        showDivider: false
                        onClicked: page.openDetail("wallpaper")
                    }
                }
            }

            // -- startup, voice & permissions -------------------------
            LiquidGlassCard {
                Layout.fillWidth: true
                strong: true
                autoHeight: true
                pad: 10

                ColumnLayout {
                    anchors.left: parent.left
                    anchors.right: parent.right
                    anchors.top: parent.top
                    spacing: 0

                    SettingsNavRow {
                        Layout.fillWidth: true
                        objectName: "settingsCard_startup"
                        title: page.homeGroups[2].title
                        description: page.homeGroups[2].description
                        icon: page.homeGroups[2].icon
                        iconToken: page.homeGroups[2].iconToken
                        showDivider: true
                        onClicked: page.openDetail("startup")
                    }
                    SettingsNavRow {
                        Layout.fillWidth: true
                        objectName: "settingsCard_voice"
                        title: page.homeGroups[4].title
                        description: page.homeGroups[4].description
                        icon: page.homeGroups[4].icon
                        iconToken: page.homeGroups[4].iconToken
                        showDivider: true
                        onClicked: page.openDetail("voice")
                    }
                    SettingsNavRow {
                        Layout.fillWidth: true
                        objectName: "settingsCard_permissions"
                        title: page.homeGroups[6].title
                        description: page.homeGroups[6].description
                        icon: page.homeGroups[6].icon
                        iconToken: page.homeGroups[6].iconToken
                        showDivider: true
                        onClicked: page.openDetail("permissions")
                    }
                    SettingsNavRow {
                        Layout.fillWidth: true
                        objectName: "settingsCard_security"
                        title: "Security"
                        description: "PIN lock, Windows Hello and voiceprint"
                        icon: "shield"
                        iconToken: "violet"
                        showDivider: false
                        onClicked: bridge.navigate("security")
                    }
                }
            }

            // -- AI engine & cloud -----------------------------------
            LiquidGlassCard {
                Layout.fillWidth: true
                strong: true
                autoHeight: true
                pad: 10

                ColumnLayout {
                    anchors.left: parent.left
                    anchors.right: parent.right
                    anchors.top: parent.top
                    spacing: 0

                    SettingsNavRow {
                        Layout.fillWidth: true
                        objectName: "settingsCard_engine"
                        title: page.homeGroups[3].title
                        description: page.homeGroups[3].description
                        icon: page.homeGroups[3].icon
                        iconToken: page.homeGroups[3].iconToken
                        showDivider: true
                        onClicked: page.openDetail("engine")
                    }
                    SettingsNavRow {
                        Layout.fillWidth: true
                        objectName: "settingsCard_cloud"
                        title: page.homeGroups[5].title
                        description: page.homeGroups[5].description
                        icon: page.homeGroups[5].icon
                        iconToken: page.homeGroups[5].iconToken
                        showDivider: false
                        onClicked: page.openDetail("cloud")
                    }
                }
            }

            // -- phone server & connections --------------------------
            LiquidGlassCard {
                Layout.fillWidth: true
                strong: true
                autoHeight: true
                pad: 10

                ColumnLayout {
                    anchors.left: parent.left
                    anchors.right: parent.right
                    anchors.top: parent.top
                    spacing: 0

                    SettingsNavRow {
                        Layout.fillWidth: true
                        title: page.homeGroups[7].title
                        description: page.homeGroups[7].description
                        icon: page.homeGroups[7].icon
                        iconToken: page.homeGroups[7].iconToken
                        showDivider: true
                        onClicked: page.openDetail("server")
                    }
                    SettingsNavRow {
                        Layout.fillWidth: true
                        objectName: "settingsCard_phone_server"
                        title: "Phone server"
                        description: "LAN pairing server, PIN and QR"
                        icon: "server"
                        iconToken: "warning"
                        showDivider: true
                        onClicked: page.openDetail("server")
                    }
                    SettingsNavRow {
                        Layout.fillWidth: true
                        objectName: "settingsCard_phone_connections"
                        title: "Remote & P2P"
                        description: "Phone Remote, Bluetooth and Internet P2P"
                        icon: "link"
                        iconToken: "blue"
                        showDivider: false
                        onClicked: page.openDetail("connections")
                    }
                }
            }

            // -- about -----------------------------------------------
            LiquidGlassCard {
                Layout.fillWidth: true
                strong: true
                autoHeight: true
                pad: 10

                ColumnLayout {
                    anchors.left: parent.left
                    anchors.right: parent.right
                    anchors.top: parent.top
                    spacing: 0

                    SettingsNavRow {
                        Layout.fillWidth: true
                        title: page.homeGroups[8].title
                        description: page.homeGroups[8].description
                        icon: page.homeGroups[8].icon
                        iconToken: page.homeGroups[8].iconToken
                        showDivider: false
                        onClicked: page.openDetail("about")
                    }
                }
            }

            Item { Layout.preferredHeight: 4 }
        }
    }

    // -- detail: focused settings in liquid-glass sections ---------------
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
            spacing: 14

            RowLayout {
                Layout.fillWidth: true
                Layout.topMargin: 4
                Layout.leftMargin: 2
                Layout.rightMargin: 2
                spacing: 12

                Rectangle {
                    id: backButton
                    objectName: "settingsBack"
                    readonly property bool hovered: backArea.containsMouse

                    Layout.preferredWidth: 42
                    Layout.preferredHeight: 42
                    Layout.alignment: Qt.AlignVCenter
                    radius: 21
                    color: hovered
                           ? Qt.rgba(Theme.primary.r, Theme.primary.g, Theme.primary.b, 0.22)
                           : (Theme.dark
                              ? Qt.rgba(0.055, 0.145, 0.310, 0.64)
                              : Qt.rgba(1.0, 1.0, 1.0, 0.72))
                    border.width: 1
                    border.color: hovered
                                  ? Theme.cyan
                                  : (Theme.dark
                                     ? Qt.rgba(0.62, 0.88, 1.0, 0.36)
                                     : Qt.rgba(0.50, 0.72, 1.0, 0.54))
                    Behavior on color { ColorAnimation { duration: 110 } }
                    Behavior on border.color { ColorAnimation { duration: 110 } }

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

                SettingsIconTile {
                    id: detailIconTile
                    objectName: "settingsDetailIcon"
                    glyphObjectName: "settingsDetailIconGlyph"

                    Layout.preferredWidth: 46
                    Layout.preferredHeight: 46
                    Layout.alignment: Qt.AlignVCenter
                    size: 46
                    icon: page.activeDetail.icon
                    token: page.activeDetail.iconToken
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
            LiquidGlassCard {
                visible: page.detailKey === "appearance"
                Layout.fillWidth: true
                strong: true
                autoHeight: true
                pad: 16

                ColumnLayout {
                    anchors.left: parent.left
                    anchors.right: parent.right
                    anchors.top: parent.top
                    spacing: 10

                    SettingChoice {
                        settingKey: "ui.theme"
                        title: "Theme"
                        hint: "Dark, light or follow Windows"
                        options: ["dark", "light", "system"]
                        optionIcons: ({
                            "dark": "moon",
                            "light": "sun",
                            "system": "auto"
                        })
                        optionDescriptions: ({
                            "dark": "Dim surfaces, easy on the eyes at night",
                            "light": "Bright surfaces with dark text",
                            "system": "Follow Windows' light or dark setting"
                        })
                    }
                }
            }

            // -- maya dp -------------------------------------------------
            LiquidGlassCard {
                visible: page.detailKey === "avatar"
                Layout.fillWidth: true
                strong: true
                autoHeight: true
                pad: 16

                ColumnLayout {
                    anchors.left: parent.left
                    anchors.right: parent.right
                    anchors.top: parent.top
                    spacing: 14

                    RowLayout {
                        Layout.fillWidth: true
                        spacing: 18

                        Rectangle {
                            Layout.preferredWidth: 112
                            Layout.preferredHeight: 112
                            radius: 56
                            color: Theme.backgroundDeep
                            border.width: 2
                            border.color: Qt.rgba(Theme.cyan.r, Theme.cyan.g, Theme.cyan.b, 0.85)

                            Image {
                                id: avatarPreview
                                objectName: "avatarPreview"
                                anchors.fill: parent
                                anchors.margins: 5
                                source: bridge.avatarSource
                                sourceSize: Qt.size(224, 224)
                                fillMode: Image.PreserveAspectFit
                                smooth: true
                                cache: true
                                visible: status === Image.Ready
                            }

                            Text {
                                anchors.centerIn: parent
                                visible: avatarPreview.status !== Image.Ready
                                text: "M"
                                color: Theme.white
                                font.family: Theme.fontFamily
                                font.pixelSize: 40
                                font.weight: Font.Bold
                            }
                        }

                        ColumnLayout {
                            Layout.fillWidth: true
                            spacing: 6

                            RowLayout {
                                Layout.fillWidth: true
                                spacing: 8

                                Text {
                                    text: "Maya profile photo"
                                    color: Theme.text
                                    font.family: Theme.fontFamily
                                    font.pixelSize: 14
                                    font.weight: Font.DemiBold
                                }
                                Pill {
                                    text: bridge.avatarCustom ? "Custom photo" : "Default photo"
                                    state: bridge.avatarCustom ? "ok" : "neutral"
                                }
                            }
                            Text {
                                Layout.fillWidth: true
                                text: "PNG, JPG or WebP. Shown in the sidebar and chat."
                                color: Theme.textMuted
                                font.family: Theme.fontFamily
                                font.pixelSize: 11
                                wrapMode: Text.WordWrap
                            }
                        }
                    }

                    RowLayout {
                        Layout.fillWidth: true
                        spacing: 10

                        MButton {
                            objectName: "avatarChoose"
                            text: "Choose photo"
                            iconName: "image"
                            primary: true
                            onClicked: bridge.chooseAvatar()
                        }
                        MButton {
                            objectName: "avatarReset"
                            text: "Reset to default"
                            subtle: true
                            enabled: bridge.avatarCustom
                            onClicked: bridge.resetAvatar()
                        }
                        Item { Layout.fillWidth: true }
                    }
                }
            }

            // -- user dp -------------------------------------------------
            LiquidGlassCard {
                visible: page.detailKey === "user_avatar"
                Layout.fillWidth: true
                strong: true
                autoHeight: true
                pad: 16

                ColumnLayout {
                    anchors.left: parent.left
                    anchors.right: parent.right
                    anchors.top: parent.top
                    spacing: 14

                    RowLayout {
                        Layout.fillWidth: true
                        spacing: 18

                        Rectangle {
                            Layout.preferredWidth: 112
                            Layout.preferredHeight: 112
                            radius: 56
                            color: Theme.backgroundDeep
                            border.width: 2
                            border.color: Qt.rgba(Theme.cyan.r, Theme.cyan.g, Theme.cyan.b, 0.85)

                            Image {
                                id: userAvatarPreview
                                objectName: "userAvatarPreview"
                                anchors.fill: parent
                                anchors.margins: 5
                                source: bridge.userAvatarSource
                                sourceSize: Qt.size(224, 224)
                                fillMode: Image.PreserveAspectFit
                                smooth: true
                                cache: true
                                visible: status === Image.Ready
                            }

                            Item {
                                width: 44
                                height: 42
                                anchors.centerIn: parent
                                visible: userAvatarPreview.status !== Image.Ready
                                clip: true

                                Rectangle {
                                    width: 18
                                    height: 18
                                    radius: 9
                                    anchors.horizontalCenter: parent.horizontalCenter
                                    y: 2
                                    color: Theme.dark ? "#DDEBFF" : Theme.primary
                                }
                                Rectangle {
                                    width: 38
                                    height: 24
                                    radius: 12
                                    anchors.horizontalCenter: parent.horizontalCenter
                                    y: 24
                                    color: Theme.dark ? "#DDEBFF" : Theme.primary
                                }
                            }
                        }

                        ColumnLayout {
                            Layout.fillWidth: true
                            spacing: 6

                            RowLayout {
                                Layout.fillWidth: true
                                spacing: 8

                                Text {
                                    text: "Your profile photo"
                                    color: Theme.text
                                    font.family: Theme.fontFamily
                                    font.pixelSize: 14
                                    font.weight: Font.DemiBold
                                }
                                Pill {
                                    text: bridge.userAvatarCustom ? "Custom photo" : "Default icon"
                                    state: bridge.userAvatarCustom ? "ok" : "neutral"
                                }
                            }
                            Text {
                                Layout.fillWidth: true
                                text: "PNG, JPG or WebP. Shown on your messages in Chat."
                                color: Theme.textMuted
                                font.family: Theme.fontFamily
                                font.pixelSize: 11
                                wrapMode: Text.WordWrap
                            }
                        }
                    }

                    RowLayout {
                        Layout.fillWidth: true
                        spacing: 10

                        MButton {
                            objectName: "userAvatarChoose"
                            text: "Choose photo"
                            iconName: "image"
                            primary: true
                            onClicked: bridge.chooseUserAvatar()
                        }
                        MButton {
                            objectName: "userAvatarReset"
                            text: "Reset to default"
                            subtle: true
                            enabled: bridge.userAvatarCustom
                            onClicked: bridge.resetUserAvatar()
                        }
                        Item { Layout.fillWidth: true }
                    }
                }
            }

            // -- apply wallpaper: choose image then pages ----------------
            LiquidGlassCard {
                visible: page.detailKey === "wallpaper"
                Layout.fillWidth: true
                strong: true
                autoHeight: true
                pad: 16

                ColumnLayout {
                    anchors.left: parent.left
                    anchors.right: parent.right
                    anchors.top: parent.top
                    spacing: 12

                    Rectangle {
                        id: pendingWallpaperPreview
                        objectName: "wallpaperOrderPreview"
                        Layout.fillWidth: true
                        Layout.preferredHeight: {
                            if (page.pendingWallpaperPath.length === 0
                                    || pendingWallpaperImage.status !== Image.Ready) {
                                return 240
                            }
                            var natural = pendingWallpaperImage.implicitHeight
                                          / Math.max(1, pendingWallpaperImage.implicitWidth)
                            return Math.max(220, Math.min(520,
                                Math.round(pendingWallpaperPreview.width * natural)))
                        }
                        radius: 16
                        clip: true
                        color: Theme.backgroundDeep
                        border.width: 1
                        border.color: page.pendingWallpaperPath.length > 0
                                      ? Qt.rgba(Theme.cyan.r, Theme.cyan.g, Theme.cyan.b, 0.55)
                                      : Theme.glassBorder

                        Rectangle {
                            anchors.fill: parent
                            visible: page.pendingWallpaperPath.length === 0
                            gradient: Gradient {
                                GradientStop {
                                    position: 0.0
                                    color: Theme.dark ? "#071B4C" : "#E8F2FF"
                                }
                                GradientStop { position: 0.55; color: Theme.background }
                                GradientStop { position: 1.0; color: Theme.backgroundDeep }
                            }
                        }

                        Image {
                            id: pendingWallpaperImage
                            objectName: "wallpaperOrderPreviewImage"
                            anchors.fill: parent
                            source: page.localFileUrl(page.pendingWallpaperPath)
                            sourceSize: Qt.size(1600, 1200)
                            fillMode: Image.PreserveAspectFit
                            smooth: true
                            cache: true
                            visible: page.pendingWallpaperPath.length > 0
                                     && status === Image.Ready
                        }

                        ColumnLayout {
                            anchors.centerIn: parent
                            visible: page.pendingWallpaperPath.length === 0
                            spacing: 4

                            Icon {
                                Layout.alignment: Qt.AlignHCenter
                                name: "image"
                                glyphSize: 28
                                token: "textMuted"
                            }
                            Text {
                                Layout.alignment: Qt.AlignHCenter
                                text: "No image selected yet"
                                color: Theme.textMuted
                                font.family: Theme.fontFamily
                                font.pixelSize: 13
                                font.weight: Font.Medium
                            }
                        }

                        Pill {
                            anchors.right: parent.right
                            anchors.top: parent.top
                            anchors.margins: 12
                            text: page.pendingWallpaperPath.length === 0
                                  ? "Step 1"
                                  : (page.pendingWallpaperCropped
                                     ? "Cropped image"
                                     : "Full image preview")
                            state: page.pendingWallpaperPath.length > 0 ? "ok" : "neutral"
                        }
                    }

                    RowLayout {
                        Layout.fillWidth: true
                        spacing: 10

                        ColumnLayout {
                            Layout.fillWidth: true
                            spacing: 2

                            Text {
                                Layout.fillWidth: true
                                text: "Choose an image first"
                                color: Theme.text
                                font.family: Theme.fontFamily
                                font.pixelSize: 14
                                font.weight: Font.DemiBold
                            }
                            Text {
                                Layout.fillWidth: true
                                text: "PNG, JPG or WebP. Full image preview — crop is optional, then pick the pages below and apply."
                                color: Theme.textMuted
                                font.family: Theme.fontFamily
                                font.pixelSize: 11
                                wrapMode: Text.WordWrap
                            }
                        }

                        MButton {
                            objectName: "wallpaperOrderChoose"
                            text: page.pendingWallpaperPath.length > 0 ? "Change image" : "Choose image"
                            iconName: "image"
                            primary: true
                            onClicked: page.chooseWallpaperImage()
                        }
                        MButton {
                            objectName: "wallpaperOrderCrop"
                            visible: page.pendingWallpaperPath.length > 0
                            text: page.pendingWallpaperCropped ? "Edit crop" : "Edit / Crop"
                            iconName: "sliders"
                            subtle: true
                            onClicked: page.editWallpaperCrop()
                        }
                        MButton {
                            objectName: "wallpaperOrderClear"
                            visible: page.pendingWallpaperPath.length > 0
                            text: "Clear"
                            subtle: true
                            onClicked: page.clearWallpaperDraft()
                        }
                    }
                }
            }

            LiquidGlassCard {
                id: wallpaperPagesCard
                objectName: "wallpaperOrderPagesCard"
                visible: page.detailKey === "wallpaper"
                         && page.pendingWallpaperPath.length > 0
                Layout.fillWidth: true
                strong: true
                autoHeight: true
                pad: 16

                ColumnLayout {
                    anchors.left: parent.left
                    anchors.right: parent.right
                    anchors.top: parent.top
                    spacing: 12

                    RowLayout {
                        Layout.fillWidth: true
                        spacing: 10

                        ColumnLayout {
                            Layout.fillWidth: true
                            spacing: 2

                            Text {
                                Layout.fillWidth: true
                                text: "Step 2 · Select pages"
                                color: Theme.text
                                font.family: Theme.fontFamily
                                font.pixelSize: 14
                                font.weight: Font.DemiBold
                            }
                            Text {
                                Layout.fillWidth: true
                                text: "Pick one or more pages. The image applies only to the pages you select."
                                color: Theme.textMuted
                                font.family: Theme.fontFamily
                                font.pixelSize: 11
                                wrapMode: Text.WordWrap
                            }
                        }

                        MButton {
                            objectName: "wallpaperOrderSelectAll"
                            small: true
                            subtle: true
                            text: "Select all"
                            onClicked: page.selectAllWallpaperPages()
                        }
                        MButton {
                            objectName: "wallpaperOrderClearPages"
                            visible: page.selectedWallpaperCount() > 0
                            small: true
                            subtle: true
                            text: "Clear selection"
                            onClicked: page.clearWallpaperPageSelection()
                        }
                    }

                    GridLayout {
                        Layout.fillWidth: true
                        columns: Math.max(2, Math.min(4,
                            Math.floor(detailScroll.availableWidth / 220)))
                        columnSpacing: 10
                        rowSpacing: 10

                        Repeater {
                            model: page.homeGroups[1].rows
                            delegate: Rectangle {
                                id: wallpaperPageTile
                                required property var modelData
                                required property int index
                                readonly property string pageKey: String(modelData.detail || "").slice(10)
                                readonly property bool selected: page.wallpaperPageSelected(wallpaperPageTile.pageKey)
                                readonly property bool customNow: Boolean(
                                    (bridge.wallpaperCustom || ({}))[wallpaperPageTile.pageKey])
                                readonly property bool hovered: wallpaperPageMouse.containsMouse

                                objectName: "wallpaperPageTile_" + pageKey
                                Layout.fillWidth: true
                                implicitHeight: 66
                                radius: 14
                                color: selected
                                       ? (Theme.dark
                                          ? Qt.rgba(0.16, 0.52, 1.0, 0.24)
                                          : Qt.rgba(0.10, 0.46, 0.92, 0.14))
                                       : (hovered
                                          ? (Theme.dark
                                             ? Qt.rgba(0.16, 0.42, 0.82, 0.22)
                                             : Qt.rgba(0.30, 0.56, 0.94, 0.10))
                                          : (Theme.dark
                                             ? Qt.rgba(0.02, 0.07, 0.17, 0.28)
                                             : Qt.rgba(1.0, 1.0, 1.0, 0.52)))
                                border.width: selected ? 2 : 1
                                border.color: selected
                                              ? Theme.cyan
                                              : (hovered
                                                 ? Qt.rgba(Theme.cyan.r, Theme.cyan.g, Theme.cyan.b, 0.55)
                                                 : Qt.rgba(Theme.cyan.r, Theme.cyan.g, Theme.cyan.b, 0.18))
                                Behavior on color { ColorAnimation { duration: 100 } }
                                Behavior on border.color { ColorAnimation { duration: 100 } }

                                RowLayout {
                                    anchors.fill: parent
                                    anchors.leftMargin: 10
                                    anchors.rightMargin: 10
                                    spacing: 10

                                    SettingsIconTile {
                                        Layout.preferredWidth: 38
                                        Layout.preferredHeight: 38
                                        Layout.alignment: Qt.AlignVCenter
                                        size: 38
                                        icon: wallpaperPageTile.modelData.icon || "image"
                                        token: wallpaperPageTile.modelData.iconToken || "cyan"
                                    }

                                    ColumnLayout {
                                        Layout.fillWidth: true
                                        Layout.alignment: Qt.AlignVCenter
                                        spacing: 1

                                        Text {
                                            Layout.fillWidth: true
                                            text: wallpaperPageTile.modelData.title
                                            color: Theme.text
                                            font.family: Theme.fontFamily
                                            font.pixelSize: 13
                                            font.weight: Font.DemiBold
                                            elide: Text.ElideRight
                                        }
                                        Text {
                                            Layout.fillWidth: true
                                            text: wallpaperPageTile.customNow
                                                  ? "Custom wallpaper"
                                                  : "Default backdrop"
                                            color: wallpaperPageTile.customNow
                                                   ? Theme.cyan
                                                   : Theme.textMuted
                                            font.family: Theme.fontFamily
                                            font.pixelSize: 10
                                            elide: Text.ElideRight
                                        }
                                    }

                                    Rectangle {
                                        Layout.preferredWidth: 22
                                        Layout.preferredHeight: 22
                                        Layout.alignment: Qt.AlignVCenter
                                        radius: 11
                                        color: wallpaperPageTile.selected
                                               ? Theme.cyan
                                               : "transparent"
                                        border.width: wallpaperPageTile.selected ? 0 : 1.5
                                        border.color: Qt.rgba(Theme.cyan.r, Theme.cyan.g,
                                                              Theme.cyan.b, 0.55)

                                        Text {
                                            anchors.centerIn: parent
                                            visible: wallpaperPageTile.selected
                                            text: "✓"
                                            color: Theme.onPrimary
                                            font.family: Theme.fontFamily
                                            font.pixelSize: 13
                                            font.weight: Font.Bold
                                        }
                                    }
                                }

                                MouseArea {
                                    id: wallpaperPageMouse
                                    anchors.fill: parent
                                    hoverEnabled: true
                                    cursorShape: Qt.PointingHandCursor
                                    onClicked: page.toggleWallpaperPage(wallpaperPageTile.pageKey)
                                }
                            }
                        }
                    }

                    RowLayout {
                        Layout.fillWidth: true
                        spacing: 10

                        Text {
                            Layout.fillWidth: true
                            text: page.selectedWallpaperCount() > 0
                                  ? page.selectedWallpaperCount() + " page"
                                    + (page.selectedWallpaperCount() === 1 ? "" : "s")
                                    + " selected"
                                  : "Select at least one page"
                            color: Theme.textMuted
                            font.family: Theme.fontFamily
                            font.pixelSize: 11
                        }

                        MButton {
                            objectName: "wallpaperOrderApply"
                            text: "Apply to selected pages ("
                                  + page.selectedWallpaperCount() + ")"
                            primary: true
                            enabled: page.selectedWallpaperCount() > 0
                            onClicked: page.applyWallpaperToSelected()
                        }
                    }
                }
            }

            // -- per-page wallpaper --------------------------------------
            LiquidGlassCard {
                id: wallpaperCard
                objectName: "wallpaperDetailCard"
                visible: page.wallpaperKey.length > 0
                Layout.fillWidth: true
                strong: true
                autoHeight: true
                pad: 16

                ColumnLayout {
                    anchors.left: parent.left
                    anchors.right: parent.right
                    anchors.top: parent.top
                    spacing: 12

                    Rectangle {
                        id: wallpaperPreview
                        objectName: "wallpaperPreview"
                        Layout.fillWidth: true
                        Layout.preferredHeight: 176
                        radius: 16
                        clip: true
                        color: Theme.backgroundDeep
                        border.width: 1
                        border.color: page.wallpaperPreviewCustom
                                      ? Qt.rgba(Theme.cyan.r, Theme.cyan.g, Theme.cyan.b, 0.55)
                                      : Theme.glassBorder

                        // Default blue-neon backdrop shown when no image is set.
                        Rectangle {
                            anchors.fill: parent
                            gradient: Gradient {
                                GradientStop {
                                    position: 0.0
                                    color: Theme.dark ? "#071B4C" : "#E8F2FF"
                                }
                                GradientStop { position: 0.55; color: Theme.background }
                                GradientStop { position: 1.0; color: Theme.backgroundDeep }
                            }
                        }

                        Image {
                            anchors.fill: parent
                            source: "../../ui/assets/bg_maya.png"
                            fillMode: Image.PreserveAspectCrop
                            cache: true
                            opacity: Theme.dark ? 0.98 : 0.20
                            visible: status === Image.Ready && !page.wallpaperPreviewCustom
                        }

                        Image {
                            id: wallpaperPreviewImage
                            objectName: "wallpaperPreviewImage"
                            anchors.fill: parent
                            source: page.wallpaperPreviewSource
                            sourceSize: Qt.size(960, 420)
                            fillMode: Image.PreserveAspectCrop
                            smooth: true
                            cache: true
                            visible: page.wallpaperPreviewCustom && status === Image.Ready
                        }

                        Rectangle {
                            anchors.fill: parent
                            visible: page.wallpaperPreviewCustom
                                     && wallpaperPreviewImage.status === Image.Ready
                            gradient: Gradient {
                                GradientStop {
                                    position: 0.0
                                    color: Theme.dark
                                           ? Qt.rgba(0.008, 0.03, 0.09, 0.42)
                                           : Qt.rgba(0.93, 0.96, 1.0, 0.48)
                                }
                                GradientStop {
                                    position: 0.5
                                    color: Theme.dark
                                           ? Qt.rgba(0.008, 0.03, 0.10, 0.28)
                                           : Qt.rgba(0.94, 0.97, 1.0, 0.36)
                                }
                                GradientStop {
                                    position: 1.0
                                    color: Theme.dark
                                           ? Qt.rgba(0.004, 0.015, 0.055, 0.48)
                                           : Qt.rgba(0.90, 0.95, 1.0, 0.52)
                                }
                            }
                        }

                        Text {
                            anchors.centerIn: parent
                            visible: !page.wallpaperPreviewCustom
                            text: "Default blue-neon backdrop"
                            color: Theme.textMuted
                            font.family: Theme.fontFamily
                            font.pixelSize: 12
                            font.weight: Font.Medium
                        }
                    }

                    RowLayout {
                        Layout.fillWidth: true
                        spacing: 12

                        ColumnLayout {
                            Layout.fillWidth: true
                            spacing: 4

                            Text {
                                Layout.fillWidth: true
                                text: page.wallpaperTarget !== null
                                      ? page.wallpaperTarget.label + " page wallpaper"
                                      : "Page wallpaper"
                                color: Theme.text
                                font.family: Theme.fontFamily
                                font.pixelSize: 14
                                font.weight: Font.DemiBold
                            }
                            Text {
                                Layout.fillWidth: true
                                text: page.wallpaperTarget !== null
                                      ? "Shown only behind the " + page.wallpaperTarget.label
                                        + " page content. PNG, JPG or WebP."
                                      : "Shown only behind the page content. PNG, JPG or WebP."
                                color: Theme.textMuted
                                font.family: Theme.fontFamily
                                font.pixelSize: 11
                                wrapMode: Text.WordWrap
                            }
                        }

                        Pill {
                            objectName: "wallpaperStatusPill"
                            Layout.alignment: Qt.AlignTop
                            text: page.wallpaperPreviewCustom ? "Custom wallpaper" : "Default backdrop"
                            state: page.wallpaperPreviewCustom ? "ok" : "neutral"
                        }
                    }

                    RowLayout {
                        Layout.fillWidth: true
                        spacing: 10

                        MButton {
                            objectName: "wallpaperChoose"
                            text: "Choose image"
                            iconName: "image"
                            primary: true
                            onClicked: bridge.chooseWallpaper(page.wallpaperKey)
                        }
                        MButton {
                            objectName: "wallpaperReset"
                            text: "Reset to default"
                            subtle: true
                            enabled: page.wallpaperPreviewCustom
                            onClicked: bridge.resetWallpaper(page.wallpaperKey)
                        }
                        Item { Layout.fillWidth: true }
                    }
                }
            }

            // -- startup & tray ------------------------------------------
            LiquidGlassCard {
                visible: page.detailKey === "startup"
                Layout.fillWidth: true
                strong: true
                autoHeight: true
                pad: 16

                ColumnLayout {
                    anchors.left: parent.left
                    anchors.right: parent.right
                    anchors.top: parent.top
                    spacing: 8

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

            // -- AI engine -----------------------------------------------
            Text {
                visible: page.detailKey === "engine"
                Layout.leftMargin: 6
                Layout.topMargin: 2
                text: "CONNECTION"
                color: Theme.textMuted
                font.family: Theme.fontFamily
                font.pixelSize: 10
                font.weight: Font.DemiBold
                font.letterSpacing: 1.3
            }

            LiquidGlassCard {
                visible: page.detailKey === "engine"
                Layout.fillWidth: true
                strong: true
                autoHeight: true
                pad: 16

                ColumnLayout {
                    anchors.left: parent.left
                    anchors.right: parent.right
                    anchors.top: parent.top
                    spacing: 8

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
                }
            }

            Text {
                visible: page.detailKey === "engine"
                Layout.leftMargin: 6
                Layout.topMargin: 2
                text: "GENERATION"
                color: Theme.textMuted
                font.family: Theme.fontFamily
                font.pixelSize: 10
                font.weight: Font.DemiBold
                font.letterSpacing: 1.3
            }

            LiquidGlassCard {
                visible: page.detailKey === "engine"
                Layout.fillWidth: true
                strong: true
                autoHeight: true
                pad: 16

                ColumnLayout {
                    anchors.left: parent.left
                    anchors.right: parent.right
                    anchors.top: parent.top
                    spacing: 8

                    SettingChoice {
                        settingKey: "engine.hardware"
                        title: "Hardware"
                        hint: "Auto picks the fastest available backend"
                        options: ["auto", "cpu", "gpu", "npu"]
                        optionIcons: ({
                            "auto": "auto",
                            "cpu": "chip",
                            "gpu": "bolt",
                            "npu": "chip"
                        })
                        optionLabels: ({
                            "auto": "Auto",
                            "cpu": "CPU",
                            "gpu": "GPU",
                            "npu": "NPU"
                        })
                        optionDescriptions: ({
                            "auto": "Picks the fastest available backend",
                            "cpu": "Always run on CPU",
                            "gpu": "Use the graphics card",
                            "npu": "Use the neural processor"
                        })
                    }
                    SettingField {
                        settingKey: "engine.npu_model"
                        title: "NPU model"
                        hint: "Model used when hardware is NPU"
                        mono: true
                    }
                    RowLayout {
                        Layout.fillWidth: true
                        spacing: 10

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
            }

            // -- voice & wake --------------------------------------------
            Text {
                visible: page.detailKey === "voice"
                Layout.leftMargin: 6
                Layout.topMargin: 2
                text: "WAKE"
                color: Theme.textMuted
                font.family: Theme.fontFamily
                font.pixelSize: 10
                font.weight: Font.DemiBold
                font.letterSpacing: 1.3
            }

            LiquidGlassCard {
                visible: page.detailKey === "voice"
                Layout.fillWidth: true
                strong: true
                autoHeight: true
                pad: 16

                ColumnLayout {
                    anchors.left: parent.left
                    anchors.right: parent.right
                    anchors.top: parent.top
                    spacing: 8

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
                }
            }

            Text {
                visible: page.detailKey === "voice"
                Layout.leftMargin: 6
                Layout.topMargin: 2
                text: "SPEECH"
                color: Theme.textMuted
                font.family: Theme.fontFamily
                font.pixelSize: 10
                font.weight: Font.DemiBold
                font.letterSpacing: 1.3
            }

            LiquidGlassCard {
                visible: page.detailKey === "voice"
                Layout.fillWidth: true
                strong: true
                autoHeight: true
                pad: 16

                ColumnLayout {
                    anchors.left: parent.left
                    anchors.right: parent.right
                    anchors.top: parent.top
                    spacing: 8

                    SettingChoice {
                        settingKey: "voice.tts.engine"
                        title: "Text-to-speech"
                        hint: "Auto picks the best local voice"
                        options: ["auto", "kuyil", "piper", "sapi"]
                        accentToken: "violet"
                        optionIcons: ({
                            "auto": "auto",
                            "kuyil": "volume",
                            "piper": "mic",
                            "sapi": "waveform"
                        })
                        optionLabels: ({
                            "auto": "Auto",
                            "kuyil": "Kuyil",
                            "piper": "Piper",
                            "sapi": "SAPI"
                        })
                        optionDescriptions: ({
                            "auto": "Picks the best local voice",
                            "kuyil": "Local Kuyil voice",
                            "piper": "Local Piper voice",
                            "sapi": "Windows built-in speech"
                        })
                    }
                    SettingField {
                        settingKey: "voice.tts.volume"
                        title: "Speech volume"
                        hint: "0 to 100"
                        numeric: true
                    }
                }
            }

            // -- cloud AI ------------------------------------------------
            LiquidGlassCard {
                visible: page.detailKey === "cloud"
                Layout.fillWidth: true
                strong: true
                autoHeight: true
                pad: 16

                ColumnLayout {
                    anchors.left: parent.left
                    anchors.right: parent.right
                    anchors.top: parent.top
                    spacing: 10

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

                    Text {
                        Layout.fillWidth: true
                        text: "Offline by default. The Gemini key is used only when Chat is switched to Cloud and is stored in .env, never in settings.yaml."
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

                    MButton {
                        objectName: "cloudAdvancedToggle"
                        small: true
                        subtle: true
                        text: page.showPromptAdvanced
                              ? "Hide system prompt"
                              : "Advanced · system prompt"
                        iconName: "sliders"
                        onClicked: page.showPromptAdvanced = !page.showPromptAdvanced
                    }

                    ColumnLayout {
                        visible: page.showPromptAdvanced
                        Layout.fillWidth: true
                        spacing: 8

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

                            Item {
                                Layout.fillWidth: true
                                Layout.preferredHeight: 88

                                ScrollView {
                                    id: promptScroll
                                    anchors.fill: parent
                                    clip: true
                                    ScrollBar.horizontal.policy: ScrollBar.AlwaysOff
                                    contentWidth: availableWidth

                                    TextArea {
                                        id: promptArea
                                        width: promptScroll.availableWidth
                                        text: String(bridge.settingsData["cloud.system_prompt"] || "")
                                        color: Theme.text
                                        wrapMode: TextEdit.Wrap
                                        selectByMouse: true
                                        font.family: Theme.fontFamily
                                        font.pixelSize: 12
                                        padding: 10
                                        background: Rectangle {
                                            radius: 10
                                            color: Theme.dark
                                                ? Qt.rgba(0.02, 0.07, 0.17, 0.38)
                                                : Qt.rgba(1.0, 1.0, 1.0, 0.56)
                                            border.width: 1
                                            border.color: promptArea.activeFocus
                                                          ? Theme.cyan
                                                          : Theme.glassBorder
                                        }
                                    }
                                }

                                // Custom placeholder: the Basic TextArea placeholder
                                // width binding loops when wrapMode is Wrap inside a
                                // ScrollView, so hide it and draw this overlay instead.
                                Text {
                                    objectName: "promptPlaceholder"
                                    anchors.left: parent.left
                                    anchors.right: parent.right
                                    anchors.top: parent.top
                                    anchors.leftMargin: 14
                                    anchors.rightMargin: 14
                                    anchors.topMargin: 10
                                    text: "Optional instruction sent with each cloud request"
                                    color: Qt.rgba(Theme.textMuted.r, Theme.textMuted.g, Theme.textMuted.b, 0.85)
                                    font.family: Theme.fontFamily
                                    font.pixelSize: 12
                                    wrapMode: Text.WordWrap
                                    visible: promptArea.text.length === 0 && !promptArea.activeFocus
                                }
                            }

                            MButton {
                                small: true
                                text: "Save prompt"
                                Layout.alignment: Qt.AlignTop
                                onClicked: page.saveCloudPrompt()
                            }
                        }

                        Text {
                            Layout.fillWidth: true
                            text: "Saved encrypted on this laptop, never as plain text in settings.yaml."
                            color: Theme.textMuted
                            font.family: Theme.fontFamily
                            font.pixelSize: 11
                            wrapMode: Text.WordWrap
                        }
                    }
                }
            }

            // -- permissions & auto-lock ---------------------------------
            Text {
                visible: page.detailKey === "permissions"
                Layout.leftMargin: 6
                Layout.topMargin: 2
                text: "ACTIONS"
                color: Theme.textMuted
                font.family: Theme.fontFamily
                font.pixelSize: 10
                font.weight: Font.DemiBold
                font.letterSpacing: 1.3
            }

            LiquidGlassCard {
                visible: page.detailKey === "permissions"
                Layout.fillWidth: true
                strong: true
                autoHeight: true
                pad: 16

                ColumnLayout {
                    anchors.left: parent.left
                    anchors.right: parent.right
                    anchors.top: parent.top
                    spacing: 14

                    SettingChoice {
                        settingKey: "permissions.read"
                        title: "Read files"
                        hint: "Reading files outside Maya's folders"
                        options: ["allow", "ask", "deny"]
                        accentToken: "online"
                        optionIcons: ({
                            "allow": "shield",
                            "ask": "lock",
                            "deny": "stop"
                        })
                        optionDescriptions: ({
                            "allow": "Allow without asking",
                            "ask": "Ask every time before reading",
                            "deny": "Block this action"
                        })
                    }
                    SettingChoice {
                        settingKey: "permissions.edit"
                        title: "Edit files"
                        options: ["allow", "ask", "deny"]
                        accentToken: "online"
                        optionIcons: ({
                            "allow": "shield",
                            "ask": "lock",
                            "deny": "stop"
                        })
                        optionDescriptions: ({
                            "allow": "Allow without asking",
                            "ask": "Ask every time before editing",
                            "deny": "Block this action"
                        })
                    }
                    SettingChoice {
                        settingKey: "permissions.delete"
                        title: "Delete files"
                        options: ["allow", "ask", "deny"]
                        accentToken: "online"
                        optionIcons: ({
                            "allow": "shield",
                            "ask": "lock",
                            "deny": "stop"
                        })
                        optionDescriptions: ({
                            "allow": "Allow without asking",
                            "ask": "Ask every time before deleting",
                            "deny": "Block this action"
                        })
                    }
                    SettingChoice {
                        settingKey: "permissions.shell"
                        title: "Run commands"
                        options: ["allow", "ask", "deny"]
                        accentToken: "online"
                        optionIcons: ({
                            "allow": "shield",
                            "ask": "lock",
                            "deny": "stop"
                        })
                        optionDescriptions: ({
                            "allow": "Allow without asking",
                            "ask": "Ask every time before running",
                            "deny": "Block this action"
                        })
                    }
                }
            }

            Text {
                visible: page.detailKey === "permissions"
                Layout.leftMargin: 6
                Layout.topMargin: 2
                text: "AUTO-LOCK"
                color: Theme.textMuted
                font.family: Theme.fontFamily
                font.pixelSize: 10
                font.weight: Font.DemiBold
                font.letterSpacing: 1.3
            }

            LiquidGlassCard {
                visible: page.detailKey === "permissions"
                Layout.fillWidth: true
                strong: true
                autoHeight: true
                pad: 16

                ColumnLayout {
                    anchors.left: parent.left
                    anchors.right: parent.right
                    anchors.top: parent.top
                    spacing: 8

                    RowLayout {
                        Layout.fillWidth: true
                        spacing: 10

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

            // -- phone server --------------------------------------------
            Text {
                visible: page.detailKey === "server"
                Layout.leftMargin: 6
                Layout.topMargin: 2
                text: "PHONE SERVER"
                color: Theme.textMuted
                font.family: Theme.fontFamily
                font.pixelSize: 10
                font.weight: Font.DemiBold
                font.letterSpacing: 1.3
            }

            LiquidGlassCard {
                visible: page.detailKey === "server"
                Layout.fillWidth: true
                strong: true
                autoHeight: true
                pad: 16

                ColumnLayout {
                    anchors.left: parent.left
                    anchors.right: parent.right
                    anchors.top: parent.top
                    spacing: 8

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
                        spacing: 10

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
                }
            }

            Text {
                visible: page.detailKey === "server"
                Layout.leftMargin: 6
                Layout.topMargin: 2
                text: "PAIR PHONE"
                color: Theme.textMuted
                font.family: Theme.fontFamily
                font.pixelSize: 10
                font.weight: Font.DemiBold
                font.letterSpacing: 1.3
            }

            LiquidGlassCard {
                visible: page.detailKey === "server"
                Layout.fillWidth: true
                strong: true
                autoHeight: true
                pad: 16

                ColumnLayout {
                    anchors.left: parent.left
                    anchors.right: parent.right
                    anchors.top: parent.top
                    spacing: 10

                    RowLayout {
                        Layout.fillWidth: true
                        spacing: 10

                        Icon {
                            name: "phone"
                            glyphSize: 18
                            token: "cyan"
                        }
                        Column {
                            Layout.fillWidth: true
                            spacing: 2

                            Text {
                                text: "Maya phone pairing"
                                color: Theme.text
                                font.family: Theme.fontFamily
                                font.pixelSize: 14
                                font.weight: Font.DemiBold
                            }
                            Text {
                                width: parent.width
                                text: bridge.serverRunning
                                      ? (bridge.serverAddress.length > 0
                                         ? "Running · " + bridge.serverAddress
                                         : bridge.serverStatusText)
                                      : bridge.serverStatusText
                                color: Theme.textMuted
                                font.family: Theme.fontFamily
                                font.pixelSize: 11
                                elide: Text.ElideRight
                            }
                        }
                        Pill {
                            objectName: "settingsPairingStatus"
                            text: bridge.serverRunning ? "Online" : "Stopped"
                            state: bridge.serverRunning ? "ok" : "neutral"
                        }
                        MButton {
                            objectName: "settingsPairingStart"
                            visible: !bridge.serverRunning || bridge.serverBusy
                            small: true
                            primary: true
                            text: "Start server"
                            iconName: "power"
                            busy: bridge.serverBusy && !bridge.serverRunning
                            enabled: !bridge.serverBusy
                            onClicked: bridge.startServer()
                        }
                        MButton {
                            objectName: "settingsPairingStop"
                            visible: bridge.serverRunning
                            small: true
                            danger: true
                            text: "Stop"
                            enabled: !bridge.serverBusy
                            onClicked: bridge.stopServer()
                        }
                    }

                    Text {
                        visible: !bridge.serverRunning
                        Layout.fillWidth: true
                        text: "Start the phone server on the same Wi-Fi to show the pairing QR code and PIN. Then open Maya on your phone → Pair laptop."
                        color: Theme.textMuted
                        font.family: Theme.fontFamily
                        font.pixelSize: 12
                        wrapMode: Text.WordWrap
                    }

                    RowLayout {
                        visible: bridge.serverRunning
                        Layout.fillWidth: true
                        Layout.preferredHeight: 190
                        spacing: 12

                        // PIN panel
                        Rectangle {
                            Layout.fillWidth: true
                            Layout.fillHeight: true
                            radius: 14
                            color: Qt.rgba(Theme.text.r, Theme.text.g, Theme.text.b, 0.04)
                            border.width: 1
                            border.color: Qt.rgba(Theme.text.r, Theme.text.g, Theme.text.b, 0.10)

                            ColumnLayout {
                                anchors.fill: parent
                                anchors.margins: 14
                                spacing: 6

                                Text {
                                    text: "PAIRING PIN"
                                    color: Theme.textMuted
                                    font.family: Theme.fontFamily
                                    font.pixelSize: 10
                                    font.weight: Font.DemiBold
                                    font.letterSpacing: 1.3
                                }
                                Text {
                                    objectName: "settingsPairingPin"
                                    Layout.fillWidth: true
                                    text: bridge.pairingPin.length > 0
                                          ? bridge.pairingPin
                                          : "— — — — — —"
                                    color: Theme.text
                                    font.family: "Cascadia Mono"
                                    font.pixelSize: 28
                                    font.weight: Font.Bold
                                    font.letterSpacing: bridge.pairingPin.length > 0 ? 6 : 4
                                }
                                Text {
                                    Layout.fillWidth: true
                                    text: bridge.pairingPin.length > 0
                                          ? "Expires in " + bridge.pairingPinSeconds
                                            + "s · single use"
                                          : "Generate a 6-digit PIN for the Maya phone app."
                                    color: Theme.textMuted
                                    font.family: Theme.fontFamily
                                    font.pixelSize: 11
                                    wrapMode: Text.WordWrap
                                }
                                Item { Layout.fillHeight: true }
                                MButton {
                                    objectName: "settingsPairingNewPin"
                                    text: "New PIN"
                                    iconName: "key"
                                    small: true
                                    onClicked: bridge.generatePairingPin()
                                }
                            }
                        }

                        // QR panel
                        Rectangle {
                            Layout.fillWidth: true
                            Layout.fillHeight: true
                            radius: 14
                            color: Qt.rgba(Theme.text.r, Theme.text.g, Theme.text.b, 0.04)
                            border.width: 1
                            border.color: Qt.rgba(Theme.text.r, Theme.text.g, Theme.text.b, 0.10)

                            RowLayout {
                                anchors.fill: parent
                                anchors.margins: 14
                                spacing: 14

                                Rectangle {
                                    Layout.preferredWidth: 150
                                    Layout.preferredHeight: 150
                                    Layout.alignment: Qt.AlignVCenter
                                    radius: 12
                                    color: "#FFFFFF"
                                    border.width: 1
                                    border.color: Qt.rgba(Theme.text.r, Theme.text.g, Theme.text.b, 0.16)

                                    Image {
                                        objectName: "settingsPairingQr"
                                        anchors.fill: parent
                                        anchors.margins: 8
                                        visible: bridge.pairingQrActive
                                        source: bridge.pairingQrActive
                                                ? bridge.pairingQrSource : ""
                                        sourceSize: Qt.size(320, 320)
                                        fillMode: Image.PreserveAspectFit
                                        cache: false
                                        smooth: true
                                    }
                                    Text {
                                        anchors.centerIn: parent
                                        visible: !bridge.pairingQrActive
                                        text: "QR code"
                                        color: "#777777"
                                        font.family: Theme.fontFamily
                                        font.pixelSize: 12
                                    }
                                }

                                ColumnLayout {
                                    Layout.fillWidth: true
                                    Layout.fillHeight: true
                                    spacing: 6

                                    Text {
                                        text: "SCAN TO PAIR"
                                        color: Theme.textMuted
                                        font.family: Theme.fontFamily
                                        font.pixelSize: 10
                                        font.weight: Font.DemiBold
                                        font.letterSpacing: 1.3
                                    }
                                    Text {
                                        Layout.fillWidth: true
                                        text: bridge.pairingQrActive
                                              ? "Open Maya on your phone → Pairing → Scan QR. Expires in "
                                                + bridge.pairingQrSeconds + "s."
                                              : "Create a one-time QR code for the phone app on the same Wi-Fi."
                                        color: Theme.textMuted
                                        font.family: Theme.fontFamily
                                        font.pixelSize: 11
                                        wrapMode: Text.WordWrap
                                    }
                                    Item { Layout.fillHeight: true }
                                    MButton {
                                        objectName: "settingsPairingNewQr"
                                        text: "New QR code"
                                        iconName: "link"
                                        small: true
                                        onClicked: bridge.generatePairingQr()
                                    }
                                }
                            }
                        }
                    }
                }
            }

            Text {
                visible: page.detailKey === "server"
                Layout.leftMargin: 6
                Layout.topMargin: 2
                text: "PAIRING & EXPIRY"
                color: Theme.textMuted
                font.family: Theme.fontFamily
                font.pixelSize: 10
                font.weight: Font.DemiBold
                font.letterSpacing: 1.3
            }

            LiquidGlassCard {
                visible: page.detailKey === "server"
                Layout.fillWidth: true
                strong: true
                autoHeight: true
                pad: 16

                ColumnLayout {
                    anchors.left: parent.left
                    anchors.right: parent.right
                    anchors.top: parent.top
                    spacing: 8

                    RowLayout {
                        Layout.fillWidth: true
                        spacing: 10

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
            }

            // -- phone remote & connections ------------------------------
            Text {
                visible: page.detailKey === "connections"
                Layout.leftMargin: 6
                Layout.topMargin: 2
                text: "REMOTE & P2P"
                color: Theme.textMuted
                font.family: Theme.fontFamily
                font.pixelSize: 10
                font.weight: Font.DemiBold
                font.letterSpacing: 1.3
            }

            LiquidGlassCard {
                visible: page.detailKey === "connections"
                Layout.fillWidth: true
                strong: true
                autoHeight: true
                pad: 16

                ColumnLayout {
                    anchors.left: parent.left
                    anchors.right: parent.right
                    anchors.top: parent.top
                    spacing: 8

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

            // -- about ---------------------------------------------------
            LiquidGlassCard {
                visible: page.detailKey === "about"
                Layout.fillWidth: true
                strong: true
                autoHeight: true
                pad: 18

                ColumnLayout {
                    anchors.left: parent.left
                    anchors.right: parent.right
                    anchors.top: parent.top
                    spacing: 12

                    RowLayout {
                        Layout.fillWidth: true
                        spacing: 14

                        NeonLogo {
                            size: 46
                            Layout.alignment: Qt.AlignVCenter
                        }

                        ColumnLayout {
                            Layout.fillWidth: true
                            spacing: 2

                            Text {
                                Layout.fillWidth: true
                                text: "Maya AI · v" + bridge.version
                                color: Theme.text
                                font.family: Theme.fontFamily
                                font.pixelSize: 15
                                font.weight: Font.DemiBold
                                elide: Text.ElideRight
                            }
                            Text {
                                Layout.fillWidth: true
                                text: "Local-first desktop app · QML interface"
                                color: Theme.textMuted
                                font.family: Theme.fontFamily
                                font.pixelSize: 11
                                elide: Text.ElideRight
                            }
                        }
                    }

                    Rectangle {
                        Layout.fillWidth: true
                        height: 1
                        color: Theme.glassBorder
                        opacity: 0.6
                    }

                    RowLayout {
                        Layout.fillWidth: true
                        spacing: 8

                        Icon {
                            name: "file"
                            glyphSize: 14
                            token: "textMuted"
                        }
                        Text {
                            Layout.fillWidth: true
                            text: "Settings file: " + bridge.settingsPath
                            color: Theme.textMuted
                            font.family: Theme.fontFamily
                            font.pixelSize: 11
                            elide: Text.ElideMiddle
                        }
                    }
                }
            }

            Item { Layout.preferredHeight: 8 }
        }
    }

    Timer {
        interval: 1500
        repeat: true
        running: page.visible && page.detailKey === "server" && bridge.serverRunning
        onTriggered: bridge.ensurePairingReady()
    }

    Connections {
        target: bridge
        function onWallpaperCropSaved(path) {
            if (page.detailKey === "wallpaper"
                    && page.pendingWallpaperOriginalPath.length > 0) {
                page.pendingWallpaperPath = path
                page.pendingWallpaperCropped = true
            } else {
                bridge.discardWallpaperCrop()
            }
        }
        function onServerChanged() {
            if (page.visible && page.detailKey === "server" && bridge.serverRunning) {
                bridge.ensurePairingReady()
            }
        }
    }
}
