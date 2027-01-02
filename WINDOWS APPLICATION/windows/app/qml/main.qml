import QtQuick
import QtQuick.Controls
import QtQuick.Layouts
import QtQuick.Window
import "components"

ApplicationWindow {
    id: appWindow

    property string toastMessage: ""
    property string toastKind: "info"
    property int toastSerial: 0
    property var now: new Date()

    readonly property string statusLabel: {
        if (bridge.statusState === "ok") {
            return "Online"
        }
        if (bridge.statusState === "error") {
            return "Offline"
        }
        return bridge.statusText
    }

    function statusTone(state) {
        if (state === "ok") {
            return Theme.success
        }
        if (state === "warn") {
            return Theme.warning
        }
        if (state === "error") {
            return Theme.error
        }
        return Theme.textMuted
    }

    function toastTone(kind) {
        if (kind === "ok") {
            return Theme.success
        }
        if (kind === "warn") {
            return Theme.warning
        }
        if (kind === "error") {
            return Theme.error
        }
        return Theme.cyan
    }

    function showToast(message, kind) {
        var text = String(message || "").trim()
        if (text.length === 0) {
            return
        }
        toastMessage = text
        toastKind = String(kind || "info")
        toastSerial += 1
        toastTimer.restart()
    }

    function cycleTheme() {
        var order = ["dark", "light", "system"]
        var index = order.indexOf(bridge.themeMode)
        bridge.setThemeMode(order[(index + 1) % order.length])
    }

    width: Math.max(minimumWidth, Math.min(3840, bridge.windowStartWidth))
    height: Math.max(minimumHeight, Math.min(2160, bridge.windowStartHeight))
    minimumWidth: 1020
    minimumHeight: 660
    visible: true
    title: "Maya AI"
    color: Theme.backgroundDeep

    onClosing: function(close) {
        bridge.saveWindowSize(Math.round(appWindow.width), Math.round(appWindow.height))
        if (bridge.trayAvailable && bridge.closeToTray) {
            close.accepted = false
            appWindow.hide()
            appWindow.showToast("Maya is still running in the tray.", "info")
        } else {
            close.accepted = true
            Qt.quit()
        }
    }

    onVisibilityChanged: {
        if (appWindow.visibility === Window.Minimized
                && bridge.trayAvailable && bridge.minimizeToTray) {
            Qt.callLater(function() {
                if (appWindow.visibility === Window.Minimized) {
                    appWindow.hide()
                }
            })
        }
    }

    Connections {
        target: bridge
        function onToast(message, kind) { appWindow.showToast(message, kind) }
    }

    Timer {
        id: toastTimer
        interval: 2800
        repeat: false
        onTriggered: appWindow.toastMessage = ""
    }

    Timer {
        interval: 1000
        running: true
        repeat: true
        onTriggered: appWindow.now = new Date()
    }

    // -- full-window neon bokeh backdrop --------------------------------
    Rectangle {
        anchors.fill: parent
        color: Theme.backgroundDeep

        Rectangle {
            anchors.fill: parent
            gradient: Gradient {
                GradientStop { position: 0.0; color: Theme.dark ? "#071B4C" : "#E8F2FF" }
                GradientStop { position: 0.55; color: Theme.background }
                GradientStop { position: 1.0; color: Theme.backgroundDeep }
            }
        }

        Image {
            id: backdropImage
            anchors.fill: parent
            source: "../ui/assets/bg_maya.png"
            fillMode: Image.PreserveAspectCrop
            asynchronous: false
            cache: true
            opacity: Theme.dark ? 0.98 : 0.20
            visible: status === Image.Ready
        }

        // Keep foreground text crisp while letting the bokeh breathe through.
        Rectangle {
            anchors.fill: parent
            gradient: Gradient {
                GradientStop {
                    position: 0.0
                    color: Theme.dark
                           ? Qt.rgba(0.015, 0.045, 0.14, 0.22)
                           : Qt.rgba(0.92, 0.96, 1.0, 0.35)
                }
                GradientStop {
                    position: 0.48
                    color: Theme.dark
                           ? Qt.rgba(0.01, 0.03, 0.10, 0.06)
                           : Qt.rgba(0.94, 0.97, 1.0, 0.50)
                }
                GradientStop {
                    position: 1.0
                    color: Theme.dark
                           ? Qt.rgba(0.005, 0.015, 0.055, 0.58)
                           : Qt.rgba(0.90, 0.95, 1.0, 0.62)
                }
            }
        }
    }

    // Glow halos around the outer glass frame (mockup 58075.png).
    Rectangle {
        anchors.fill: shellFrame
        anchors.margins: -7
        radius: 32
        color: "transparent"
        border.width: 10
        border.color: Qt.rgba(Theme.cyan.r, Theme.cyan.g, Theme.cyan.b,
                              Theme.dark ? 0.065 : 0.05)
    }
    Rectangle {
        anchors.fill: shellFrame
        anchors.margins: -2
        radius: 28
        color: "transparent"
        border.width: 1
        border.color: Qt.rgba(Theme.cyan.r, Theme.cyan.g, Theme.cyan.b,
                              Theme.dark ? 0.22 : 0.16)
    }

    // -- glass shell frame ---------------------------------------------
    Rectangle {
        id: shellFrame
        anchors.fill: parent
        anchors.margins: 14
        radius: 26
        color: Theme.dark ? Qt.rgba(0.02, 0.06, 0.17, 0.42)
                          : Qt.rgba(1.0, 1.0, 1.0, 0.56)
        border.width: 1.5
        border.color: Qt.rgba(Theme.cyan.r, Theme.cyan.g, Theme.cyan.b,
                              Theme.dark ? 0.62 : 0.50)

        // Top glass sheen inside the frame.
        Rectangle {
            anchors.left: parent.left
            anchors.right: parent.right
            anchors.top: parent.top
            anchors.margins: 1
            height: 90
            radius: parent.radius - 1
            gradient: Gradient {
                GradientStop {
                    position: 0.0
                    color: Qt.rgba(1.0, 1.0, 1.0, Theme.dark ? 0.055 : 0.28)
                }
                GradientStop { position: 1.0; color: Qt.rgba(1.0, 1.0, 1.0, 0.0) }
            }
        }

        RowLayout {
            anchors.fill: parent
            anchors.margins: 8
            spacing: 0

            // -- glass sidebar ------------------------------------------
            Rectangle {
                Layout.preferredWidth: 208
                Layout.fillHeight: true
                radius: 20
                color: Theme.sidebar
                border.width: 1
                border.color: Theme.glassBorder

                // Soft violet wash behind the Maya profile block.
                Rectangle {
                    anchors.left: parent.left
                    anchors.right: parent.right
                    anchors.top: parent.top
                    anchors.margins: 1
                    height: 200
                    radius: parent.radius - 1
                    gradient: Gradient {
                        GradientStop {
                            position: 0.0
                            color: Qt.rgba(Theme.violet.r, Theme.violet.g, Theme.violet.b,
                                           Theme.dark ? 0.20 : 0.12)
                        }
                        GradientStop {
                            position: 1.0
                            color: Qt.rgba(Theme.violet.r, Theme.violet.g, Theme.violet.b, 0.0)
                        }
                    }
                }

                ColumnLayout {
                    anchors.fill: parent
                    anchors.leftMargin: 11
                    anchors.rightMargin: 11
                    anchors.topMargin: 12
                    anchors.bottomMargin: 11
                    spacing: 6

                    // -- Maya profile block (avatar + live status) -------
                    Item {
                        Layout.fillWidth: true
                        Layout.preferredHeight: 154

                        Rectangle {
                            anchors.horizontalCenter: avatarRing.horizontalCenter
                            anchors.top: parent.top
                            anchors.topMargin: -8
                            width: 118
                            height: 118
                            radius: 59
                            color: Theme.violet
                            opacity: Theme.dark ? 0.22 : 0.14
                        }

                        Item {
                            id: avatarRing
                            anchors.horizontalCenter: parent.horizontalCenter
                            y: 4
                            width: 94
                            height: 94

                            Rectangle {
                                anchors.centerIn: parent
                                width: 100
                                height: 100
                                radius: 50
                                color: Theme.backgroundDeep
                                border.width: 2
                                border.color: Qt.rgba(Theme.violet.r, Theme.violet.g, Theme.violet.b, 0.90)
                            }

                            Image {
                                id: avatarImage
                                objectName: "mayaAvatarImage"
                                anchors.centerIn: parent
                                width: 88
                                height: 88
                                source: bridge.avatarSource.length > 0
                                        ? bridge.avatarSource
                                        : "../ui/assets/maya_avatar.png"
                                sourceSize: Qt.size(176, 176)
                                fillMode: Image.PreserveAspectFit
                                smooth: true
                                cache: true
                                visible: status === Image.Ready
                            }

                            // Fallback badge if the avatar is missing.
                            Rectangle {
                                anchors.centerIn: parent
                                visible: avatarImage.status !== Image.Ready
                                width: 88
                                height: 88
                                radius: 44
                                color: Theme.surfaceHigh
                                border.width: 1
                                border.color: Theme.violet
                                Text {
                                    anchors.centerIn: parent
                                    text: "M"
                                    color: Theme.white
                                    font.family: Theme.fontFamily
                                    font.pixelSize: 34
                                    font.weight: Font.Bold
                                }
                            }

                            // Real connection dot (same status source as header).
                            Rectangle {
                                width: 18
                                height: 18
                                radius: 9
                                anchors.right: parent.right
                                anchors.bottom: parent.bottom
                                color: Theme.sidebar
                                Rectangle {
                                    anchors.centerIn: parent
                                    width: 12
                                    height: 12
                                    radius: 6
                                    color: appWindow.statusTone(bridge.statusState)
                                }
                            }

                            MouseArea {
                                anchors.fill: parent
                                hoverEnabled: true
                                cursorShape: Qt.PointingHandCursor
                                onClicked: bridge.navigate("settings")
                            }
                            Accessible.name: "Maya profile photo — change it in Settings"
                        }

                        Text {
                            id: profileName
                            anchors.horizontalCenter: parent.horizontalCenter
                            anchors.top: avatarRing.bottom
                            anchors.topMargin: 8
                            text: "Maya"
                            color: Theme.text
                            font.family: Theme.fontFamily
                            font.pixelSize: 17
                            font.weight: Font.DemiBold
                        }

                        Row {
                            anchors.horizontalCenter: parent.horizontalCenter
                            anchors.top: profileName.bottom
                            anchors.topMargin: 1
                            spacing: 4

                            Text {
                                text: "Always with you"
                                color: Theme.textMuted
                                font.family: Theme.fontFamily
                                font.pixelSize: 10
                                font.weight: Font.Medium
                            }
                            Text {
                                text: "♥"
                                color: Theme.violet
                                font.family: Theme.fontFamily
                                font.pixelSize: 11
                            }
                        }
                    }

                    // navigation
                    Repeater {
                        model: bridge.navItems
                        delegate: Rectangle {
                            id: navItem
                            required property var modelData
                            readonly property bool active: bridge.page === modelData.key
                            readonly property bool hovered: navArea.containsMouse

                            Layout.fillWidth: true
                            Layout.preferredHeight: 40
                            radius: 12
                            color: {
                                if (active) {
                                    return "transparent"
                                }
                                if (hovered) {
                                    return Qt.rgba(Theme.violet.r, Theme.violet.g, Theme.violet.b, 0.14)
                                }
                                return "transparent"
                            }
                            gradient: navItem.active ? navActiveGradient : null
                            border.width: 1
                            border.color: active
                                          ? Qt.rgba(Theme.white.r, Theme.white.g, Theme.white.b,
                                                    Theme.dark ? 0.34 : 0.30)
                                          : (hovered
                                             ? Qt.rgba(Theme.violet.r, Theme.violet.g, Theme.violet.b, 0.34)
                                             : "transparent")
                            Behavior on border.color { ColorAnimation { duration: 110 } }

                            Gradient {
                                id: navActiveGradient
                                GradientStop { position: 0.0; color: Theme.violet }
                                GradientStop { position: 1.0; color: Theme.blue }
                            }

                            // Soft outer glow for the active pill.
                            Rectangle {
                                visible: navItem.active
                                anchors.fill: parent
                                anchors.margins: -3
                                radius: parent.radius + 3
                                color: "transparent"
                                border.width: 3
                                border.color: Qt.rgba(Theme.violet.r, Theme.violet.g, Theme.violet.b,
                                                      Theme.dark ? 0.20 : 0.12)
                                z: -1
                            }

                            RowLayout {
                                anchors.fill: parent
                                anchors.leftMargin: 13
                                anchors.rightMargin: 11
                                spacing: 10

                                Icon {
                                    name: navItem.modelData.icon
                                    glyphSize: 17
                                    token: navItem.active ? "white" : "textMuted"
                                    opacity: navItem.active ? 1.0 : 0.88
                                }
                                Text {
                                    Layout.fillWidth: true
                                    text: navItem.modelData.label
                                    color: navItem.active ? Theme.white : Theme.textMuted
                                    font.family: Theme.fontFamily
                                    font.pixelSize: 13
                                    font.weight: navItem.active ? Font.DemiBold : Font.Medium
                                    elide: Text.ElideRight
                                }
                            }

                            MouseArea {
                                id: navArea
                                anchors.fill: parent
                                hoverEnabled: true
                                cursorShape: Qt.PointingHandCursor
                                onClicked: bridge.navigate(navItem.modelData.key)
                            }
                        }
                    }

                    Item { Layout.fillHeight: true }

                    // status footer (live engine status + version)
                    Rectangle {
                        Layout.fillWidth: true
                        Layout.preferredHeight: 64
                        radius: 16
                        color: Theme.glassStrong
                        border.width: 1
                        border.color: Qt.rgba(Theme.violet.r, Theme.violet.g, Theme.violet.b,
                                              Theme.dark ? 0.55 : 0.38)

                        Rectangle {
                            anchors.left: parent.left
                            anchors.right: parent.right
                            anchors.top: parent.top
                            anchors.margins: 1
                            height: parent.height * 0.55
                            radius: parent.radius - 1
                            gradient: Gradient {
                                GradientStop {
                                    position: 0.0
                                    color: Qt.rgba(Theme.violet.r, Theme.violet.g, Theme.violet.b,
                                                   Theme.dark ? 0.14 : 0.08)
                                }
                                GradientStop {
                                    position: 1.0
                                    color: Qt.rgba(Theme.violet.r, Theme.violet.g, Theme.violet.b, 0.0)
                                }
                            }
                        }

                        ColumnLayout {
                            anchors.fill: parent
                            anchors.leftMargin: 11
                            anchors.rightMargin: 10
                            anchors.topMargin: 10
                            anchors.bottomMargin: 8
                            spacing: 5

                            RowLayout {
                                Layout.fillWidth: true
                                spacing: 8

                                Rectangle {
                                    width: 18
                                    height: 18
                                    radius: 9
                                    color: "transparent"
                                    Rectangle {
                                        anchors.centerIn: parent
                                        width: 9
                                        height: 9
                                        radius: 5
                                        color: appWindow.statusTone(bridge.statusState)
                                    }
                                }
                                Text {
                                    Layout.fillWidth: true
                                    text: bridge.statusText
                                    color: Theme.text
                                    font.family: Theme.fontFamily
                                    font.pixelSize: 11
                                    font.weight: Font.Medium
                                    elide: Text.ElideRight
                                }
                            }
                            Text {
                                Layout.fillWidth: true
                                Layout.leftMargin: 26
                                text: "Offline-first · v" + bridge.version
                                color: Theme.textMuted
                                opacity: 0.84
                                font.family: Theme.fontFamily
                                font.pixelSize: 10
                                elide: Text.ElideRight
                            }
                        }
                    }
                }
            }

            // -- main column --------------------------------------------
            ColumnLayout {
                Layout.fillWidth: true
                Layout.fillHeight: true
                Layout.leftMargin: 16
                Layout.rightMargin: 12
                Layout.topMargin: 4
                Layout.bottomMargin: 4
                spacing: 8

                // header: the default Chat page uses the clean mockup top bar
                // (Screenshot 2027-01-01 032721.png); every other page keeps
                // the existing header with theme + gear controls.
                Item {
                    id: headerArea
                    objectName: "headerArea"
                    Layout.fillWidth: true
                    Layout.preferredHeight: 52

                    readonly property bool onChat: bridge.page === "chat"

                    // -- Chat page top bar (logo + wordmark, live status) ----
                    RowLayout {
                        id: chatHeaderBar
                        objectName: "chatHeaderBar"
                        visible: headerArea.onChat
                        anchors.fill: parent
                        spacing: 10

                        NeonLogo {
                            objectName: "chatHeaderLogo"
                            size: 42
                            Layout.alignment: Qt.AlignVCenter
                        }

                        // "MAYA AI" wordmark: MAYA in light text, AI in cyan.
                        Row {
                            objectName: "chatHeaderWordmark"
                            Layout.alignment: Qt.AlignVCenter
                            spacing: 7

                            Text {
                                objectName: "chatHeaderWordmarkMaya"
                                text: "MAYA"
                                color: Theme.text
                                font.family: Theme.fontFamily
                                font.pixelSize: 25
                                font.weight: Font.Bold
                                font.letterSpacing: 0.9
                            }
                            Text {
                                objectName: "chatHeaderWordmarkAi"
                                text: "AI"
                                color: Theme.cyan
                                font.family: Theme.fontFamily
                                font.pixelSize: 25
                                font.weight: Font.Bold
                                font.letterSpacing: 0.9
                            }
                        }

                        Item { Layout.fillWidth: true }

                        // Right: green dot + Online, Wi-Fi, thin divider,
                        // date and time (no extra controls on this bar).
                        Row {
                            id: chatStatusRow
                            objectName: "chatHeaderStatusRow"
                            Layout.alignment: Qt.AlignVCenter
                            spacing: 11

                            // Live connection dot from bridge.statusState.
                            Item {
                                width: 10
                                height: 20
                                anchors.verticalCenter: parent.verticalCenter

                                Rectangle {
                                    anchors.centerIn: parent
                                    width: 16
                                    height: 16
                                    radius: 8
                                    color: Qt.rgba(appWindow.statusTone(bridge.statusState).r,
                                                   appWindow.statusTone(bridge.statusState).g,
                                                   appWindow.statusTone(bridge.statusState).b, 0.16)
                                }
                                Rectangle {
                                    objectName: "chatHeaderStatusDot"
                                    anchors.centerIn: parent
                                    width: 8
                                    height: 8
                                    radius: 4
                                    color: appWindow.statusTone(bridge.statusState)
                                }
                            }
                            Text {
                                objectName: "chatHeaderStatusLabel"
                                anchors.verticalCenter: parent.verticalCenter
                                text: appWindow.statusLabel
                                color: Theme.text
                                font.family: Theme.fontFamily
                                font.pixelSize: 13
                                font.weight: Font.DemiBold
                            }
                            Icon {
                                objectName: "chatHeaderWifiIcon"
                                anchors.verticalCenter: parent.verticalCenter
                                name: "wifi"
                                glyphSize: 17
                                token: bridge.statusState === "ok" ? "cyan" : "textMuted"
                            }
                            Rectangle {
                                objectName: "chatHeaderDivider"
                                width: 1
                                height: 18
                                anchors.verticalCenter: parent.verticalCenter
                                color: Theme.glassBorderStrong
                            }
                            Text {
                                objectName: "chatHeaderDate"
                                anchors.verticalCenter: parent.verticalCenter
                                text: Qt.formatDateTime(appWindow.now, "ddd, dd MMM yyyy")
                                color: Theme.text
                                font.family: Theme.fontFamily
                                font.pixelSize: 13
                                font.weight: Font.Medium
                            }
                            Text {
                                objectName: "chatHeaderTime"
                                anchors.verticalCenter: parent.verticalCenter
                                text: Qt.formatDateTime(appWindow.now, "hh:mm AP")
                                color: Theme.text
                                font.family: Theme.fontFamily
                                font.pixelSize: 13
                                font.weight: Font.DemiBold
                            }

                            // Chat quick menu: personas, new chat and chat lock.
                            Rectangle {
                                id: chatMenuButton
                                objectName: "chatSettingsButton"
                                width: 32
                                height: 32
                                radius: 16
                                anchors.verticalCenter: parent.verticalCenter
                                color: chatMenuArea.containsMouse || chatMenuPopup.opened
                                       ? Qt.rgba(Theme.primary.r, Theme.primary.g, Theme.primary.b, 0.22)
                                       : "transparent"
                                border.width: 1
                                border.color: chatMenuArea.containsMouse || chatMenuPopup.opened
                                              ? Theme.cyan : "transparent"
                                Behavior on color { ColorAnimation { duration: 110 } }

                                Icon {
                                    anchors.centerIn: parent
                                    name: "gear"
                                    glyphSize: 18
                                    token: chatMenuArea.containsMouse || chatMenuPopup.opened
                                           ? "cyan" : "text"
                                }
                                MouseArea {
                                    id: chatMenuArea
                                    objectName: "chatSettingsButtonArea"
                                    anchors.fill: parent
                                    hoverEnabled: true
                                    cursorShape: Qt.PointingHandCursor
                                    Accessible.name: "Chat menu"
                                    onClicked: {
                                        if (chatMenuPopup.opened) {
                                            chatMenuPopup.close()
                                        } else {
                                            chatMenuPopup.open()
                                        }
                                    }
                                }
                            }
                        }

                        Popup {
                            id: chatMenuPopup
                            objectName: "chatMenuPopup"
                            width: 232
                            padding: 6
                            modal: false
                            focus: true
                            closePolicy: Popup.CloseOnEscape | Popup.CloseOnPressOutside
                            x: Math.max(0, chatHeaderBar.width - width - 4)
                            y: chatHeaderBar.height + 6

                            background: Rectangle {
                                radius: 16
                                color: Theme.surfaceHigh
                                border.width: 1
                                border.color: Theme.glassBorderStrong
                            }

                            contentItem: Column {
                                spacing: 2

                                MButton {
                                    objectName: "chatMenuMaya"
                                    width: chatMenuPopup.width - 12
                                    small: true
                                    subtle: true
                                    text: "Maya"
                                    checked: bridge.chatPersona === "maya"
                                    enabled: !bridge.chatBusy
                                    onClicked: {
                                        bridge.setPersona("maya")
                                        chatMenuPopup.close()
                                    }
                                }
                                MButton {
                                    objectName: "chatMenuTeacher"
                                    width: chatMenuPopup.width - 12
                                    small: true
                                    subtle: true
                                    iconName: "book"
                                    text: "English Teacher"
                                    checked: bridge.chatPersona === "teacher"
                                    enabled: !bridge.chatBusy
                                    onClicked: {
                                        bridge.setPersona("teacher")
                                        chatMenuPopup.close()
                                    }
                                }
                                MButton {
                                    objectName: "chatMenuNewChat"
                                    width: chatMenuPopup.width - 12
                                    small: true
                                    subtle: true
                                    iconName: "chat"
                                    text: "New Chat"
                                    enabled: !bridge.chatBusy
                                    onClicked: {
                                        bridge.newChat()
                                        chatMenuPopup.close()
                                    }
                                }
                                MButton {
                                    objectName: "chatMenuLock"
                                    width: chatMenuPopup.width - 12
                                    small: true
                                    subtle: true
                                    iconName: "lock"
                                    text: "Chat Lock"
                                    onClicked: {
                                        bridge.lockNow()
                                        chatMenuPopup.close()
                                    }
                                }
                            }
                        }
                    }

                    // Subtle neon rule under the Chat page top bar.
                    Rectangle {
                        objectName: "chatHeaderRule"
                        visible: headerArea.onChat
                        anchors.left: parent.left
                        anchors.right: parent.right
                        anchors.bottom: parent.bottom
                        height: 1
                        gradient: Gradient {
                            orientation: Gradient.Horizontal
                            GradientStop { position: 0.0; color: "transparent" }
                            GradientStop {
                                position: 0.18
                                color: Qt.rgba(Theme.cyan.r, Theme.cyan.g, Theme.cyan.b, 0.10)
                            }
                            GradientStop {
                                position: 0.5
                                color: Qt.rgba(Theme.cyan.r, Theme.cyan.g, Theme.cyan.b,
                                               Theme.dark ? 0.42 : 0.30)
                            }
                            GradientStop {
                                position: 0.82
                                color: Qt.rgba(Theme.cyan.r, Theme.cyan.g, Theme.cyan.b, 0.10)
                            }
                            GradientStop { position: 1.0; color: "transparent" }
                        }
                    }

                    // -- all other pages: existing header (unchanged) --------
                    RowLayout {
                        id: standardHeaderBar
                        objectName: "standardHeaderBar"
                        visible: !headerArea.onChat
                        anchors.fill: parent
                        spacing: 10

                        NeonLogo {
                            size: 42
                            Layout.alignment: Qt.AlignVCenter
                        }

                        Column {
                            Layout.fillWidth: true
                            Layout.leftMargin: 2
                            spacing: 0

                            Row {
                                spacing: 5
                                Text {
                                    text: "MAYA"
                                    color: Theme.text
                                    font.family: Theme.fontFamily
                                    font.pixelSize: 23
                                    font.weight: Font.Bold
                                    font.letterSpacing: 0.7
                                }
                                Text {
                                    text: "AI"
                                    color: Theme.cyan
                                    font.family: Theme.fontFamily
                                    font.pixelSize: 23
                                    font.weight: Font.Bold
                                    font.letterSpacing: 0.7
                                }
                            }
                            Text {
                                text: "Your Intelligent Assistant"
                                color: Theme.textMuted
                                font.family: Theme.fontFamily
                                font.pixelSize: 11
                                font.weight: Font.Medium
                            }
                        }

                        // theme cycle button (kept subtle, outside the status pill)
                        Rectangle {
                            Layout.preferredWidth: 38
                            Layout.preferredHeight: 38
                            Layout.alignment: Qt.AlignVCenter
                            radius: 19
                            color: themeArea.containsMouse || themeArea.pressed
                                   ? Qt.rgba(Theme.primary.r, Theme.primary.g, Theme.primary.b, 0.20)
                                   : Theme.glass
                            border.width: 1
                            border.color: themeArea.containsMouse ? Theme.cyan : Theme.glassBorder
                            Behavior on color { ColorAnimation { duration: 110 } }

                            Icon {
                                anchors.centerIn: parent
                                name: Theme.dark ? "sun" : "moon"
                                glyphSize: 17
                                token: themeArea.containsMouse ? "cyan" : "textMuted"
                            }
                            MouseArea {
                                id: themeArea
                                objectName: "standardThemeButton"
                                anchors.fill: parent
                                hoverEnabled: true
                                cursorShape: Qt.PointingHandCursor
                                onClicked: appWindow.cycleTheme()
                            }
                        }

                        // Online · date/time · gear pill
                        Rectangle {
                            Layout.preferredHeight: 42
                            Layout.preferredWidth: statusRow.implicitWidth + 28
                            Layout.alignment: Qt.AlignVCenter
                            radius: 21
                            color: Theme.glassStrong
                            border.width: 1
                            border.color: Theme.glassBorder

                            Row {
                                id: statusRow
                                anchors.centerIn: parent
                                spacing: 10

                                Item {
                                    width: 12
                                    height: 20
                                    anchors.verticalCenter: parent.verticalCenter
                                    Rectangle {
                                        anchors.centerIn: parent
                                        width: 18
                                        height: 18
                                        radius: 9
                                        color: Qt.rgba(appWindow.statusTone(bridge.statusState).r,
                                                       appWindow.statusTone(bridge.statusState).g,
                                                       appWindow.statusTone(bridge.statusState).b, 0.16)
                                    }
                                    Rectangle {
                                        objectName: "standardStatusDot"
                                        anchors.centerIn: parent
                                        width: 8
                                        height: 8
                                        radius: 4
                                        color: appWindow.statusTone(bridge.statusState)
                                    }
                                }
                                Text {
                                    objectName: "standardStatusLabel"
                                    anchors.verticalCenter: parent.verticalCenter
                                    text: appWindow.statusLabel
                                    color: appWindow.statusTone(bridge.statusState)
                                    font.family: Theme.fontFamily
                                    font.pixelSize: 12
                                    font.weight: Font.DemiBold
                                }
                                Rectangle {
                                    width: 1
                                    height: 18
                                    anchors.verticalCenter: parent.verticalCenter
                                    color: Theme.glassBorderStrong
                                }
                                Text {
                                    objectName: "standardDate"
                                    anchors.verticalCenter: parent.verticalCenter
                                    text: Qt.formatDateTime(appWindow.now, "ddd, dd MMM yyyy · hh:mm AP")
                                    color: Theme.text
                                    font.family: Theme.fontFamily
                                    font.pixelSize: 12
                                    font.weight: Font.Medium
                                }
                                Rectangle {
                                    width: 30
                                    height: 30
                                    anchors.verticalCenter: parent.verticalCenter
                                    radius: 15
                                    color: gearArea.containsMouse ? Qt.rgba(Theme.primary.r, Theme.primary.g, Theme.primary.b, 0.20)
                                                                  : "transparent"

                                    Icon {
                                        anchors.centerIn: parent
                                        name: "gear"
                                        glyphSize: 18
                                        token: gearArea.containsMouse ? "cyan" : "text"
                                    }
                                    MouseArea {
                                        id: gearArea
                                        objectName: "standardSettingsButton"
                                        anchors.fill: parent
                                        hoverEnabled: true
                                        cursorShape: Qt.PointingHandCursor
                                        onClicked: bridge.navigate("settings")
                                    }
                                }
                            }
                        }
                    }
                }

                // pages (with optional per-page wallpaper behind the content)
                Item {
                    id: pageArea
                    objectName: "pageArea"

                    readonly property string wallpaperSource: {
                        var map = bridge.wallpaperSources
                        if (map && bridge.page) {
                            return String(map[bridge.page] || "")
                        }
                        return ""
                    }

                    Layout.fillWidth: true
                    Layout.fillHeight: true

                    // -- per-page wallpaper (content area only) ----------
                    Rectangle {
                        id: pageWallpaper
                        objectName: "pageWallpaper"
                        anchors.fill: parent
                        radius: 18
                        clip: true
                        color: "transparent"
                        visible: pageArea.wallpaperSource.length > 0
                                 && pageWallpaperImage.status === Image.Ready

                        Image {
                            id: pageWallpaperImage
                            objectName: "pageWallpaperImage"
                            anchors.fill: parent
                            source: pageArea.wallpaperSource
                            fillMode: Image.PreserveAspectCrop
                            asynchronous: false
                            cache: true
                            smooth: true
                        }

                        // Subtle dark/light-aware veil keeps glass cards readable.
                        Rectangle {
                            objectName: "pageWallpaperOverlay"
                            anchors.fill: parent
                            gradient: Gradient {
                                GradientStop {
                                    position: 0.0
                                    color: Theme.dark
                                           ? Qt.rgba(0.008, 0.03, 0.09, 0.60)
                                           : Qt.rgba(0.93, 0.96, 1.0, 0.72)
                                }
                                GradientStop {
                                    position: 0.5
                                    color: Theme.dark
                                           ? Qt.rgba(0.008, 0.03, 0.10, 0.46)
                                           : Qt.rgba(0.94, 0.97, 1.0, 0.62)
                                }
                                GradientStop {
                                    position: 1.0
                                    color: Theme.dark
                                           ? Qt.rgba(0.004, 0.015, 0.055, 0.64)
                                           : Qt.rgba(0.90, 0.95, 1.0, 0.74)
                                }
                            }
                        }
                    }

                    Loader {
                        id: pageLoader
                        anchors.fill: parent
                        clip: false
                        asynchronous: false
                        opacity: status === Loader.Ready ? 1.0 : 0.0
                        Behavior on opacity { NumberAnimation { duration: 150 } }

                        source: {
                            switch (bridge.page) {
                            case "voice":
                                return "pages/VoicePage.qml"
                            case "monitor":
                                return "pages/MonitorPage.qml"
                            case "world_explorer":
                                return "pages/WorldExplorerPage.qml"
                            case "phone_remote":
                                return "pages/PhoneRemotePage.qml"
                            case "teacher":
                                return "pages/TeacherPage.qml"
                            case "security":
                                return "pages/SecurityPage.qml"
                            case "settings":
                                return "pages/SettingsPage.qml"
                            default:
                                return "pages/ChatPage.qml"
                            }
                        }
                    }
                }
            }
        }
    }

    // -- toast host ----------------------------------------------------
    Rectangle {
        id: toastBox
        z: 50
        visible: opacity > 0.01
        opacity: appWindow.toastMessage.length > 0 ? 1.0 : 0.0
        anchors.right: parent.right
        anchors.bottom: parent.bottom
        anchors.rightMargin: 32
        anchors.bottomMargin: 30
        width: Math.min(440, toastLabel.implicitWidth + 68)
        height: Math.max(46, toastLabel.implicitHeight + 22)
        radius: 15
        color: Theme.glassStrong
        border.width: 1
        border.color: Qt.rgba(appWindow.toastTone(appWindow.toastKind).r,
                              appWindow.toastTone(appWindow.toastKind).g,
                              appWindow.toastTone(appWindow.toastKind).b, 0.58)
        Behavior on opacity { NumberAnimation { duration: 160 } }

        RowLayout {
            anchors.fill: parent
            anchors.leftMargin: 15
            anchors.rightMargin: 16
            spacing: 10

            Rectangle {
                width: 18
                height: 18
                radius: 9
                color: Qt.rgba(appWindow.toastTone(appWindow.toastKind).r,
                               appWindow.toastTone(appWindow.toastKind).g,
                               appWindow.toastTone(appWindow.toastKind).b, 0.18)
                Rectangle {
                    anchors.centerIn: parent
                    width: 8
                    height: 8
                    radius: 4
                    color: appWindow.toastTone(appWindow.toastKind)
                }
            }
            Text {
                id: toastLabel
                Layout.fillWidth: true
                text: appWindow.toastMessage
                color: Theme.text
                font.family: Theme.fontFamily
                font.pixelSize: 12
                elide: Text.ElideRight
                maximumLineCount: 2
            }
        }
    }

    // -- Maya DP crop dialog -------------------------------------------
    AvatarCropDialog {
        anchors.fill: parent
        z: 180
    }

    // -- wallpapers 16:9 crop dialog -----------------------------------
    WallpaperCropDialog {
        anchors.fill: parent
        z: 185
    }

    // -- lock overlay --------------------------------------------------
    LockOverlay {
        anchors.fill: parent
        z: 200
    }
}
