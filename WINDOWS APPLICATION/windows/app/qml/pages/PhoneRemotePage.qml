import QtQuick
import QtQuick.Controls
import QtQuick.Layouts
import "../components"

Item {
    id: page

    property real pressX: 0
    property real pressY: 0
    property bool dragging: false

    function keyButtons() {
        return ["Back", "Home", "Recents", "Enter", "Esc", "Tab",
                "↑", "↓", "←", "→", "Space", "Del"]
    }

    function keyValue(label) {
        var map = {
            "Back": "back", "Home": "home", "Recents": "recents",
            "Enter": "enter", "Esc": "escape", "Tab": "tab",
            "↑": "up", "↓": "down", "←": "left", "→": "right",
            "Space": "space", "Del": "delete"
        }
        return map[label] || label.toLowerCase()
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

            // -- phone server & pairing -------------------------------
            GlassCard {
                Layout.fillWidth: true
                Layout.preferredHeight: bridge.serverRunning ? 330 : 128
                pad: 18

                ColumnLayout {
                    anchors.fill: parent
                    spacing: 12

                    RowLayout {
                        Layout.fillWidth: true
                        spacing: 10

                        Icon { name: "server"; glyphSize: 18 }
                        Column {
                            Layout.fillWidth: true
                            spacing: 2
                            Text {
                                text: "Phone server"
                                color: Theme.text
                                font.family: Theme.fontFamily
                                font.pixelSize: 14
                                font.weight: Font.DemiBold
                            }
                            Text {
                                text: bridge.serverRunning
                                      ? (bridge.serverAddress.length > 0
                                         ? "Running · " + bridge.serverAddress
                                         : bridge.serverStatusText)
                                      : bridge.serverStatusText
                                color: Theme.textMuted
                                font.family: Theme.fontFamily
                                font.pixelSize: 11
                                elide: Text.ElideRight
                                width: parent.width
                            }
                        }
                        Pill {
                            text: bridge.serverRunning ? "Online" : "Stopped"
                            state: bridge.serverRunning ? "ok" : "neutral"
                        }
                        MButton {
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
                            visible: bridge.serverRunning
                            small: true
                            danger: true
                            text: "Stop"
                            enabled: !bridge.serverBusy
                            onClicked: bridge.stopServer()
                        }
                    }

                    Rectangle {
                        Layout.fillWidth: true
                        Layout.preferredHeight: 1
                        visible: bridge.serverRunning
                        color: Qt.rgba(Theme.text.r, Theme.text.g, Theme.text.b, 0.10)
                    }

                    // pairing row
                    RowLayout {
                        visible: bridge.serverRunning
                        Layout.fillWidth: true
                        Layout.fillHeight: true
                        spacing: 16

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
                                    Layout.fillWidth: true
                                    text: bridge.pairingPin.length > 0 ? bridge.pairingPin : "— — — — — —"
                                    color: Theme.text
                                    font.family: "Cascadia Mono"
                                    font.pixelSize: 30
                                    font.weight: Font.Bold
                                    font.letterSpacing: bridge.pairingPin.length > 0 ? 8 : 4
                                }
                                Text {
                                    text: bridge.pairingPin.length > 0
                                          ? "Expires in " + bridge.pairingPinSeconds + "s · single use"
                                          : "Generate a 6-digit PIN for the Maya phone app."
                                    color: Theme.textMuted
                                    font.family: Theme.fontFamily
                                    font.pixelSize: 11
                                    wrapMode: Text.WordWrap
                                    Layout.fillWidth: true
                                }
                                Item { Layout.fillHeight: true }
                                MButton {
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
                                    width: 168
                                    height: 168
                                    radius: 12
                                    color: "#FFFFFF"
                                    border.width: 1
                                    border.color: Qt.rgba(Theme.text.r, Theme.text.g, Theme.text.b, 0.16)

                                    Image {
                                        anchors.fill: parent
                                        anchors.margins: 8
                                        visible: bridge.pairingQrActive
                                        source: bridge.pairingQrActive ? bridge.pairingQrSource : ""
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

            // -- paired devices ---------------------------------------
            GlassCard {
                Layout.fillWidth: true
                Layout.preferredHeight: Math.max(116, 86 + Math.max(1, bridge.devices.length) * 58)
                pad: 18

                ColumnLayout {
                    anchors.fill: parent
                    spacing: 10

                    RowLayout {
                        Layout.fillWidth: true
                        spacing: 8
                        Text {
                            text: "Paired devices"
                            color: Theme.text
                            font.family: Theme.fontFamily
                            font.pixelSize: 14
                            font.weight: Font.DemiBold
                        }
                        Pill {
                            text: String(bridge.devices.length)
                        }
                        Item { Layout.fillWidth: true }
                        MButton {
                            small: true
                            subtle: true
                            text: "Refresh"
                            iconName: "history"
                            enabled: !bridge.devicesBusy
                            onClicked: bridge.refreshDevices()
                        }
                    }

                    Text {
                        visible: bridge.devices.length === 0
                        Layout.fillWidth: true
                        text: bridge.devicesBusy
                              ? "Loading devices…"
                              : "No paired phones yet. Pair with a PIN or QR code above."
                        color: Theme.textMuted
                        font.family: Theme.fontFamily
                        font.pixelSize: 12
                    }

                    Repeater {
                        model: bridge.devices
                        delegate: Rectangle {
                            required property var modelData
                            Layout.fillWidth: true
                            Layout.preferredHeight: 50
                            radius: 12
                            color: Qt.rgba(Theme.text.r, Theme.text.g, Theme.text.b, 0.04)
                            border.width: 1
                            border.color: Qt.rgba(Theme.text.r, Theme.text.g, Theme.text.b, 0.08)

                            RowLayout {
                                anchors.fill: parent
                                anchors.leftMargin: 14
                                anchors.rightMargin: 10
                                spacing: 10

                                Icon { name: "phone"; glyphSize: 18 }
                                Column {
                                    Layout.fillWidth: true
                                    spacing: 1
                                    Text {
                                        text: modelData.name && modelData.name.length > 0
                                              ? modelData.name
                                              : "Android phone"
                                        color: Theme.text
                                        font.family: Theme.fontFamily
                                        font.pixelSize: 12
                                        font.weight: Font.Medium
                                        elide: Text.ElideRight
                                        width: parent.width
                                    }
                                    Text {
                                        text: (modelData.last_ip && modelData.last_ip.length > 0
                                               ? modelData.last_ip + " · " : "")
                                              + (modelData.app_version && modelData.app_version.length > 0
                                                 ? "v" + modelData.app_version : "paired")
                                        color: Theme.textMuted
                                        font.family: Theme.fontFamily
                                        font.pixelSize: 10
                                        elide: Text.ElideRight
                                        width: parent.width
                                    }
                                }
                                MButton {
                                    small: true
                                    danger: true
                                    text: "Revoke"
                                    onClicked: bridge.revokeDevice(modelData.device_id || "")
                                }
                            }
                        }
                    }
                }
            }

            // -- remote control ---------------------------------------
            GlassCard {
                Layout.fillWidth: true
                Layout.preferredHeight: bridge.remoteSessionActive ? 620 : 214
                pad: 18

                ColumnLayout {
                    anchors.fill: parent
                    spacing: 12

                    RowLayout {
                        Layout.fillWidth: true
                        spacing: 10

                        Icon { name: "phone"; glyphSize: 18 }
                        Column {
                            Layout.fillWidth: true
                            spacing: 2
                            Text {
                                text: "Phone Remote"
                                color: Theme.text
                                font.family: Theme.fontFamily
                                font.pixelSize: 14
                                font.weight: Font.DemiBold
                            }
                            Text {
                                Layout.fillWidth: true
                                text: bridge.remoteStatusText
                                color: Theme.textMuted
                                font.family: Theme.fontFamily
                                font.pixelSize: 11
                                elide: Text.ElideRight
                            }
                        }
                        Pill {
                            visible: bridge.remoteApprovalPending
                            text: "Approval · " + bridge.remoteApprovalSeconds + "s"
                            state: "warn"
                        }
                        Pill {
                            visible: bridge.remoteSessionActive
                            text: "Live"
                            state: "ok"
                        }
                    }

                    RowLayout {
                        Layout.fillWidth: true
                        spacing: 8

                        MTextField {
                            id: hostField
                            Layout.fillWidth: true
                            Layout.maximumWidth: 360
                            placeholderText: "Phone IP address (e.g. 192.168.1.42)"
                            text: bridge.phoneHost
                            enabled: !bridge.remoteSessionActive && !bridge.remoteStartBusy
                            onAccepted: bridge.startRemoteSession(hostField.text)
                        }
                        MButton {
                            visible: !bridge.remoteSessionActive
                            primary: true
                            text: "Connect"
                            iconName: "link"
                            busy: bridge.remoteStartBusy
                            enabled: hostField.text.trim().length > 0
                                     && !bridge.remoteStartBusy
                                     && !bridge.remoteApprovalPending
                            onClicked: bridge.startRemoteSession(hostField.text)
                        }
                        MButton {
                            visible: bridge.remoteSessionActive || bridge.remoteApprovalPending
                            danger: true
                            text: "Stop"
                            iconName: "stop"
                            onClicked: bridge.stopRemoteSession()
                        }
                    }

                    // active session view
                    RowLayout {
                        visible: bridge.remoteSessionActive
                        Layout.fillWidth: true
                        Layout.fillHeight: true
                        spacing: 18

                        // screen
                        Rectangle {
                            Layout.preferredWidth: 300
                            Layout.preferredHeight: 460
                            Layout.alignment: Qt.AlignHCenter | Qt.AlignTop
                            radius: 18
                            color: "#000000"
                            border.width: 1
                            border.color: Qt.rgba(Theme.text.r, Theme.text.g, Theme.text.b, 0.18)
                            clip: true

                            Image {
                                anchors.fill: parent
                                anchors.margins: 2
                                visible: bridge.remoteHasFrame
                                source: bridge.remoteHasFrame ? bridge.remoteFrameSource : ""
                                fillMode: Image.PreserveAspectFit
                                cache: false
                                smooth: true
                                asynchronous: false
                            }

                            Text {
                                anchors.centerIn: parent
                                visible: !bridge.remoteHasFrame
                                text: "Waiting for the phone screen…"
                                color: "#9A9A9A"
                                font.family: Theme.fontFamily
                                font.pixelSize: 11
                                width: parent.width - 40
                                horizontalAlignment: Text.AlignHCenter
                                wrapMode: Text.WordWrap
                            }

                            MouseArea {
                                anchors.fill: parent
                                enabled: bridge.remoteHasFrame
                                onPressed: function(mouse) {
                                    page.pressX = mouse.x / width
                                    page.pressY = mouse.y / height
                                    page.dragging = true
                                }
                                onReleased: function(mouse) {
                                    if (!page.dragging) {
                                        return
                                    }
                                    page.dragging = false
                                    var ex = Math.max(0, Math.min(1, mouse.x / width))
                                    var ey = Math.max(0, Math.min(1, mouse.y / height))
                                    var dx = ex - page.pressX
                                    var dy = ey - page.pressY
                                    if (Math.sqrt(dx * dx + dy * dy) < 0.025) {
                                        bridge.sendRemoteTap(ex, ey)
                                    } else {
                                        bridge.sendRemoteSwipe(page.pressX, page.pressY, ex, ey)
                                    }
                                }
                                onCanceled: page.dragging = false
                            }
                        }

                        // controls
                        ColumnLayout {
                            Layout.fillWidth: true
                            Layout.fillHeight: true
                            Layout.alignment: Qt.AlignTop
                            spacing: 10

                            Text {
                                text: "Tap or drag on the screen to control the phone."
                                color: Theme.textMuted
                                font.family: Theme.fontFamily
                                font.pixelSize: 11
                                wrapMode: Text.WordWrap
                                Layout.fillWidth: true
                            }

                            Flow {
                                Layout.fillWidth: true
                                spacing: 6
                                Repeater {
                                    model: page.keyButtons()
                                    delegate: MButton {
                                        required property var modelData
                                        small: true
                                        subtle: true
                                        text: modelData
                                        onClicked: bridge.sendRemoteKey(page.keyValue(modelData))
                                    }
                                }
                            }

                            RowLayout {
                                Layout.fillWidth: true
                                spacing: 8
                                MTextField {
                                    id: typeField
                                    Layout.fillWidth: true
                                    placeholderText: "Type text on phone…"
                                    onAccepted: {
                                        if (typeField.text.length > 0) {
                                            bridge.sendRemoteText(typeField.text)
                                            typeField.text = ""
                                        }
                                    }
                                }
                                MButton {
                                    small: true
                                    text: "Send"
                                    iconName: "send"
                                    enabled: typeField.text.length > 0
                                    onClicked: {
                                        bridge.sendRemoteText(typeField.text)
                                        typeField.text = ""
                                    }
                                }
                            }

                            Item { Layout.fillHeight: true }

                            Text {
                                Layout.fillWidth: true
                                text: "Session stays on your local Wi-Fi. Screen share must be enabled in the Maya phone app."
                                color: Theme.textMuted
                                opacity: 0.75
                                font.family: Theme.fontFamily
                                font.pixelSize: 10
                                wrapMode: Text.WordWrap
                            }
                        }
                    }
                }
            }

            Item { Layout.preferredHeight: 4 }
        }
    }

    Component.onCompleted: {
        bridge.refreshServerState()
        bridge.refreshDevices()
    }

    Connections {
        target: bridge
        function onSettingsChanged() {
            if (!hostField.activeFocus) {
                hostField.text = bridge.phoneHost
            }
        }
    }
}
