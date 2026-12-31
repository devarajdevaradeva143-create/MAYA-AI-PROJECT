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
    color: Theme.background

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

    // -- backdrop ------------------------------------------------------
    Rectangle {
        anchors.fill: parent
        gradient: Gradient {
            GradientStop {
                position: 0.0
                color: Theme.dark
                       ? Qt.rgba(0.075, 0.075, 0.075, 1.0)
                       : Qt.rgba(0.975, 0.975, 0.975, 1.0)
            }
            GradientStop {
                position: 1.0
                color: Theme.background
            }
        }

        Rectangle {
            width: Math.max(parent.width * 0.46, 420)
            height: width
            radius: width / 2
            x: parent.width - width * 0.62
            y: -width * 0.38
            color: Qt.rgba(Theme.text.r, Theme.text.g, Theme.text.b, Theme.dark ? 0.035 : 0.025)
        }
        Rectangle {
            width: Math.max(parent.width * 0.36, 320)
            height: width
            radius: width / 2
            x: -width * 0.42
            y: parent.height - width * 0.52
            color: Qt.rgba(Theme.text.r, Theme.text.g, Theme.text.b, Theme.dark ? 0.03 : 0.02)
        }
    }

    RowLayout {
        anchors.fill: parent
        spacing: 0

        // -- sidebar ---------------------------------------------------
        Rectangle {
            Layout.preferredWidth: 236
            Layout.fillHeight: true
            color: Qt.rgba(Theme.surface.r, Theme.surface.g, Theme.surface.b, Theme.dark ? 0.82 : 0.94)

            Rectangle {
                anchors.right: parent.right
                anchors.top: parent.top
                anchors.bottom: parent.bottom
                width: 1
                color: Qt.rgba(Theme.text.r, Theme.text.g, Theme.text.b, Theme.dark ? 0.10 : 0.08)
            }

            ColumnLayout {
                anchors.fill: parent
                anchors.leftMargin: 14
                anchors.rightMargin: 14
                anchors.topMargin: 18
                anchors.bottomMargin: 14
                spacing: 8

                // brand
                RowLayout {
                    Layout.fillWidth: true
                    Layout.leftMargin: 6
                    Layout.bottomMargin: 12
                    spacing: 10

                    Rectangle {
                        width: 38
                        height: 38
                        radius: 12
                        color: Theme.primary
                        Text {
                            anchors.centerIn: parent
                            text: "M"
                            color: Theme.background
                            font.family: Theme.fontFamily
                            font.pixelSize: 19
                            font.weight: Font.Bold
                        }
                    }
                    Column {
                        Layout.fillWidth: true
                        spacing: 0
                        Text {
                            text: "Maya AI"
                            color: Theme.text
                            font.family: Theme.fontFamily
                            font.pixelSize: 17
                            font.weight: Font.Bold
                            font.letterSpacing: 0.4
                        }
                        Text {
                            text: "LOCAL · PRIVATE"
                            color: Theme.textMuted
                            font.family: Theme.fontFamily
                            font.pixelSize: 9
                            font.weight: Font.DemiBold
                            font.letterSpacing: 1.5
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
                        Layout.preferredHeight: 44
                        radius: 12
                        color: {
                            if (active) {
                                return Qt.rgba(Theme.text.r, Theme.text.g, Theme.text.b, 0.13)
                            }
                            if (hovered) {
                                return Qt.rgba(Theme.text.r, Theme.text.g, Theme.text.b, 0.07)
                            }
                            return "transparent"
                        }
                        border.width: 1
                        border.color: active
                                      ? Qt.rgba(Theme.text.r, Theme.text.g, Theme.text.b, 0.22)
                                      : "transparent"
                        Behavior on color { ColorAnimation { duration: 100 } }

                        RowLayout {
                            anchors.fill: parent
                            anchors.leftMargin: 12
                            anchors.rightMargin: 10
                            spacing: 10

                            Icon {
                                name: navItem.modelData.icon
                                glyphSize: 17
                                token: navItem.active ? "text" : "textMuted"
                                opacity: navItem.active ? 1.0 : 0.85
                            }
                            Text {
                                Layout.fillWidth: true
                                text: navItem.modelData.label
                                color: Theme.text
                                opacity: navItem.active ? 1.0 : 0.78
                                font.family: Theme.fontFamily
                                font.pixelSize: 13
                                font.weight: navItem.active ? Font.DemiBold : Font.Medium
                                elide: Text.ElideRight
                            }
                            Rectangle {
                                width: 5
                                height: 5
                                radius: 3
                                color: Theme.primary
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
                    pad: 12

                    ColumnLayout {
                        anchors.fill: parent
                        spacing: 6

                        RowLayout {
                            Layout.fillWidth: true
                            spacing: 8

                            Rectangle {
                                width: 8
                                height: 8
                                radius: 4
                                color: bridge.statusState === "ok"
                                       ? Theme.text
                                       : (bridge.statusState === "error"
                                          ? "transparent"
                                          : Theme.textMuted)
                                opacity: bridge.statusState === "ok" ? 1.0 : 0.75
                                border.width: bridge.statusState === "error" ? 1 : 0
                                border.color: Theme.text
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
                            text: "Offline-first · v" + bridge.version
                            color: Theme.textMuted
                            opacity: 0.8
                            font.family: Theme.fontFamily
                            font.pixelSize: 10
                        }
                    }
                }
            }
        }

        // -- main column -----------------------------------------------
        ColumnLayout {
            Layout.fillWidth: true
            Layout.fillHeight: true
            Layout.leftMargin: 22
            Layout.rightMargin: 22
            Layout.topMargin: 16
            Layout.bottomMargin: 18
            spacing: 12

            // header
            RowLayout {
                Layout.fillWidth: true
                Layout.preferredHeight: 50
                spacing: 12

                Column {
                    Layout.fillWidth: true
                    spacing: 1
                    Text {
                        text: bridge.pageTitle
                        color: Theme.text
                        font.family: Theme.fontFamily
                        font.pixelSize: 22
                        font.weight: Font.DemiBold
                    }
                    Text {
                        width: parent.width
                        text: bridge.pageSubtitle
                        color: Theme.textMuted
                        font.family: Theme.fontFamily
                        font.pixelSize: 12
                        elide: Text.ElideRight
                    }
                }

                Text {
                    text: Qt.formatDateTime(appWindow.now, "ddd, dd MMM · hh:mm")
                    color: Theme.textMuted
                    font.family: Theme.fontFamily
                    font.pixelSize: 12
                    font.weight: Font.Medium
                    Layout.rightMargin: 4
                }

                Pill {
                    text: bridge.statusText
                    state: bridge.statusState
                }

                MButton {
                    small: true
                    subtle: true
                    iconName: Theme.dark ? "sun" : "moon"
                    text: bridge.themeMode === "system"
                          ? "System"
                          : (bridge.themeMode === "dark" ? "Dark" : "Light")
                    onClicked: appWindow.cycleTheme()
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

    // -- toast host ----------------------------------------------------
    Rectangle {
        id: toastBox
        z: 50
        visible: opacity > 0.01
        opacity: appWindow.toastMessage.length > 0 ? 1.0 : 0.0
        anchors.right: parent.right
        anchors.bottom: parent.bottom
        anchors.rightMargin: 24
        anchors.bottomMargin: 22
        width: Math.min(420, toastLabel.implicitWidth + 66)
        height: Math.max(46, toastLabel.implicitHeight + 22)
        radius: 14
        color: Theme.surfaceHigh
        border.width: 1
        border.color: appWindow.toastKind === "error"
                      ? Qt.rgba(Theme.text.r, Theme.text.g, Theme.text.b, 0.62)
                      : (appWindow.toastKind === "warn"
                         ? Qt.rgba(Theme.text.r, Theme.text.g, Theme.text.b, 0.40)
                         : Qt.rgba(Theme.text.r, Theme.text.g, Theme.text.b, 0.24))
        Behavior on opacity { NumberAnimation { duration: 160 } }

        RowLayout {
            anchors.fill: parent
            anchors.leftMargin: 14
            anchors.rightMargin: 16
            spacing: 10

            Rectangle {
                width: 8
                height: 8
                radius: 4
                color: appWindow.toastKind === "ok"
                       ? Theme.text
                       : (appWindow.toastKind === "error"
                          ? "transparent"
                          : Theme.textMuted)
                border.width: appWindow.toastKind === "error" ? 1 : 0
                border.color: Theme.text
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
