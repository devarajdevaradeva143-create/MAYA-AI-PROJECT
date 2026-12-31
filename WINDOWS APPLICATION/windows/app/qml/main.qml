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

                Rectangle {
                    anchors.left: parent.left
                    anchors.right: parent.right
                    anchors.top: parent.top
                    anchors.topMargin: 1
                    height: 1
                    radius: 1
                    color: Qt.rgba(Theme.cyan.r, Theme.cyan.g, Theme.cyan.b, 0.28)
                    visible: false
                }

                ColumnLayout {
                    anchors.fill: parent
                    anchors.leftMargin: 11
                    anchors.rightMargin: 11
                    anchors.topMargin: 14
                    anchors.bottomMargin: 11
                    spacing: 6

                    RowLayout {
                        Layout.fillWidth: true
                        Layout.leftMargin: 6
                        Layout.bottomMargin: 4
                        spacing: 8

                        Rectangle {
                            width: 8
                            height: 8
                            radius: 4
                            color: Theme.cyan
                        }
                        Text {
                            text: "LOCAL · PRIVATE"
                            color: Theme.textMuted
                            font.family: Theme.fontFamily
                            font.pixelSize: 9
                            font.weight: Font.DemiBold
                            font.letterSpacing: 1.5
                        }
                        Item { Layout.fillWidth: true }
                    }

                    Text {
                        Layout.leftMargin: 6
                        Layout.bottomMargin: 2
                        text: "WORKSPACE"
                        color: Theme.textMuted
                        opacity: 0.72
                        font.family: Theme.fontFamily
                        font.pixelSize: 9
                        font.weight: Font.DemiBold
                        font.letterSpacing: 1.6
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
                            Layout.preferredHeight: 42
                            radius: 12
                            color: {
                                if (active) {
                                    return Qt.rgba(Theme.primary.r, Theme.primary.g, Theme.primary.b, 0.20)
                                }
                                if (hovered) {
                                    return Qt.rgba(Theme.primary.r, Theme.primary.g, Theme.primary.b, 0.09)
                                }
                                return "transparent"
                            }
                            border.width: 1
                            border.color: active
                                          ? Qt.rgba(Theme.cyan.r, Theme.cyan.g, Theme.cyan.b, 0.58)
                                          : (hovered
                                             ? Qt.rgba(Theme.cyan.r, Theme.cyan.g, Theme.cyan.b, 0.24)
                                             : "transparent")
                            Behavior on color { ColorAnimation { duration: 110 } }

                            Rectangle {
                                visible: navItem.active
                                anchors.left: parent.left
                                anchors.leftMargin: 1
                                anchors.verticalCenter: parent.verticalCenter
                                width: 3
                                height: 20
                                radius: 2
                                color: Theme.cyan
                            }

                            RowLayout {
                                anchors.fill: parent
                                anchors.leftMargin: 13
                                anchors.rightMargin: 11
                                spacing: 10

                                Icon {
                                    name: navItem.modelData.icon
                                    glyphSize: 17
                                    token: navItem.active ? "cyan" : "textMuted"
                                    opacity: navItem.active ? 1.0 : 0.86
                                }
                                Text {
                                    Layout.fillWidth: true
                                    text: navItem.modelData.label
                                    color: navItem.active ? Theme.text : Theme.textMuted
                                    font.family: Theme.fontFamily
                                    font.pixelSize: 13
                                    font.weight: navItem.active ? Font.DemiBold : Font.Medium
                                    elide: Text.ElideRight
                                }
                                Rectangle {
                                    width: 5
                                    height: 5
                                    radius: 3
                                    color: Theme.cyan
                                    visible: navItem.active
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

                    // status footer
                    GlassCard {
                        Layout.fillWidth: true
                        Layout.preferredHeight: 64
                        pad: 11
                        radius: 16
                        strong: true

                        ColumnLayout {
                            anchors.fill: parent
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
                                        width: 8
                                        height: 8
                                        radius: 4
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
                                opacity: 0.82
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

                // header (mockup: logo + MAYA AI, online/date pill + gear)
                RowLayout {
                    Layout.fillWidth: true
                    Layout.preferredHeight: 52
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
                                    anchors.centerIn: parent
                                    width: 8
                                    height: 8
                                    radius: 4
                                    color: appWindow.statusTone(bridge.statusState)
                                }
                            }
                            Text {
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
                                    anchors.fill: parent
                                    hoverEnabled: true
                                    cursorShape: Qt.PointingHandCursor
                                    onClicked: bridge.navigate("settings")
                                }
                            }
                        }
                    }
                }

                // pages
                Loader {
                    id: pageLoader
                    Layout.fillWidth: true
                    Layout.fillHeight: true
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

    // -- lock overlay --------------------------------------------------
    LockOverlay {
        anchors.fill: parent
        z: 200
    }
}
