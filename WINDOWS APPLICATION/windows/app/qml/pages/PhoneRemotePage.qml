import QtQuick
import QtQuick.Controls
import QtQuick.Layouts
import "../components"

Item {
    id: page
    objectName: "phoneRemotePage"

    property real pressX: 0
    property real pressY: 0
    property bool dragging: false
    property bool typeDialogOpen: false

    // Pairing gate: while the phone is not connected to the laptop, show the
    // QR + PIN pairing page. Once a phone is paired (or a session is running),
    // show the remote-control page (screen + files), like the classic shell.
    readonly property bool remoteMode: bridge.serverRunning
        && (bridge.devices.length > 0
            || bridge.remoteSessionActive
            || bridge.remoteApprovalPending
            || bridge.remoteNeedScreenShare)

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

    function ensurePairing() {
        if (!page.remoteMode && bridge.serverRunning) {
            bridge.ensurePairingReady()
        }
    }

    function sendTypedText() {
        if (typeDialogField.text.length > 0) {
            bridge.sendRemoteText(typeDialogField.text)
            typeDialogField.text = ""
        }
        page.typeDialogOpen = false
    }

    function remoteEntryPath(entry) {
        if (!entry) {
            return ""
        }
        return String(entry.path || entry.name || "")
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

            // ==== Pairing page: server + QR + PIN while phone is disconnected ====
            ColumnLayout {
                visible: !page.remoteMode
                Layout.fillWidth: true
                spacing: 14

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

                        Text {
                            visible: !bridge.serverRunning
                            Layout.fillWidth: true
                            text: "Start the phone server to show the pairing QR code and PIN."
                            color: Theme.textMuted
                            font.family: Theme.fontFamily
                            font.pixelSize: 12
                            wrapMode: Text.WordWrap
                        }

                        Rectangle {
                            Layout.fillWidth: true
                            Layout.preferredHeight: 1
                            visible: bridge.serverRunning
                            color: Qt.rgba(Theme.text.r, Theme.text.g, Theme.text.b, 0.10)
                        }

                        // pairing row: PIN panel + QR panel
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
                                        objectName: "phonePairingPin"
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
                                            objectName: "phonePairingQr"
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

                // paired devices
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
                                  : "No paired phones yet. Pair with the QR code or PIN above."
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
            }

            // ==== Remote page (old classic layout): screen + keys + files ====
            ColumnLayout {
                visible: page.remoteMode
                Layout.fillWidth: true
                spacing: 14

                // Session control bar
                GlassCard {
                    Layout.fillWidth: true
                    Layout.preferredHeight: 130
                    pad: 18

                    ColumnLayout {
                        anchors.fill: parent
                        spacing: 10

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
                                text: "Start Session"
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
                                text: "Stop Session"
                                iconName: "stop"
                                onClicked: bridge.stopRemoteSession()
                            }
                        }
                    }
                }

                // Screen-share hint banner (auto retry)
                GlassCard {
                    visible: bridge.remoteNeedScreenShare
                    Layout.fillWidth: true
                    Layout.preferredHeight: 162
                    pad: 18

                    ColumnLayout {
                        anchors.fill: parent
                        spacing: 10

                        Text {
                            objectName: "phoneScreenShareHint"
                            Layout.fillWidth: true
                            text: bridge.remoteHintText
                            color: Theme.text
                            font.family: Theme.fontFamily
                            font.pixelSize: 12
                            wrapMode: Text.WordWrap
                        }
                        RowLayout {
                            Layout.fillWidth: true
                            spacing: 8
                            MButton {
                                small: true
                                text: "Check again"
                                iconName: "history"
                                busy: bridge.remoteRetryBusy
                                onClicked: bridge.retryRemoteSessionNow()
                            }
                            MButton {
                                small: true
                                subtle: true
                                text: "Cancel"
                                onClicked: bridge.cancelRemoteRetry()
                            }
                            Item { Layout.fillWidth: true }
                        }
                    }
                }

                // Approval banner (Allow / Deny)
                GlassCard {
                    visible: bridge.remoteApprovalPending
                    Layout.fillWidth: true
                    Layout.preferredHeight: 140
                    pad: 18

                    ColumnLayout {
                        anchors.fill: parent
                        spacing: 8

                        Text {
                            text: "Waiting for phone approval..."
                            color: Theme.text
                            font.family: Theme.fontFamily
                            font.pixelSize: 13
                            font.weight: Font.DemiBold
                        }
                        Text {
                            Layout.fillWidth: true
                            text: "Phone-la 'Allow remote control' accept pannunga. Expires in "
                                  + bridge.remoteApprovalSeconds + "s."
                            color: Theme.textMuted
                            font.family: Theme.fontFamily
                            font.pixelSize: 11
                            wrapMode: Text.WordWrap
                        }
                        RowLayout {
                            Layout.fillWidth: true
                            spacing: 8
                            MButton {
                                small: true
                                primary: true
                                text: "Allow"
                                onClicked: bridge.allowRemoteApproval()
                            }
                            MButton {
                                small: true
                                subtle: true
                                text: "Deny"
                                onClicked: bridge.denyRemoteApproval()
                            }
                            Item { Layout.fillWidth: true }
                        }
                    }
                }

                // Main content: left Phone Screen, right Phone Files
                RowLayout {
                    Layout.fillWidth: true
                    Layout.preferredHeight: Math.max(650, 256 + Math.max(1, bridge.remoteFiles.length) * 50)
                    spacing: 14

                    // Left: Phone Screen + controls
                    GlassCard {
                        Layout.fillWidth: true
                        Layout.fillHeight: true
                        Layout.minimumWidth: 380
                        pad: 18

                        ColumnLayout {
                            anchors.fill: parent
                            spacing: 10

                            RowLayout {
                                Layout.fillWidth: true
                                spacing: 8
                                Text {
                                    text: "Phone Screen"
                                    color: Theme.text
                                    font.family: Theme.fontFamily
                                    font.pixelSize: 14
                                    font.weight: Font.DemiBold
                                }
                                Item { Layout.fillWidth: true }
                                Text {
                                    text: bridge.remoteSessionActive
                                          ? "Tap or drag to control the phone"
                                          : "No active session"
                                    color: Theme.textMuted
                                    font.family: Theme.fontFamily
                                    font.pixelSize: 10
                                }
                            }

                            Rectangle {
                                Layout.preferredWidth: 300
                                Layout.preferredHeight: 430
                                Layout.alignment: Qt.AlignHCenter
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
                                    text: bridge.remoteSessionActive
                                          ? "Waiting for the phone screen…"
                                          : "No active session"
                                    color: "#9A9A9A"
                                    font.family: Theme.fontFamily
                                    font.pixelSize: 11
                                    width: parent.width - 40
                                    horizontalAlignment: Text.AlignHCenter
                                    wrapMode: Text.WordWrap
                                }

                                MouseArea {
                                    anchors.fill: parent
                                    enabled: bridge.remoteHasFrame && bridge.remoteSessionActive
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

                            GridLayout {
                                Layout.fillWidth: true
                                columns: 6
                                rowSpacing: 6
                                columnSpacing: 6

                                Repeater {
                                    model: page.keyButtons()
                                    delegate: MButton {
                                        required property var modelData
                                        Layout.fillWidth: true
                                        small: true
                                        subtle: true
                                        text: modelData
                                        enabled: bridge.remoteSessionActive
                                        onClicked: bridge.sendRemoteKey(page.keyValue(modelData))
                                    }
                                }
                            }

                            RowLayout {
                                Layout.fillWidth: true
                                spacing: 8

                                MButton {
                                    text: "Type Text..."
                                    iconName: "send"
                                    small: true
                                    enabled: bridge.remoteSessionActive
                                    onClicked: {
                                        typeDialogField.text = ""
                                        page.typeDialogOpen = true
                                        typeDialogField.forceActiveFocus()
                                    }
                                }
                                Item { Layout.fillWidth: true }
                            }
                        }
                    }

                    // Right: Phone Files browser
                    GlassCard {
                        Layout.fillWidth: true
                        Layout.fillHeight: true
                        Layout.preferredWidth: 420
                        Layout.minimumWidth: 320
                        pad: 18

                        ColumnLayout {
                            anchors.fill: parent
                            spacing: 8

                            RowLayout {
                                Layout.fillWidth: true
                                spacing: 8
                                Text {
                                    text: "Phone Files"
                                    color: Theme.text
                                    font.family: Theme.fontFamily
                                    font.pixelSize: 14
                                    font.weight: Font.DemiBold
                                }
                                Pill {
                                    text: String(bridge.remoteFiles.length)
                                }
                                Item { Layout.fillWidth: true }
                            }

                            Text {
                                Layout.fillWidth: true
                                text: bridge.remoteCurrentPath.length > 0
                                      ? bridge.remoteCurrentPath
                                      : "/"
                                color: Theme.textMuted
                                font.family: "Cascadia Mono"
                                font.pixelSize: 10
                                elide: Text.ElideMiddle
                            }

                            RowLayout {
                                Layout.fillWidth: true
                                spacing: 8

                                MButton {
                                    small: true
                                    subtle: true
                                    text: "↑ Up"
                                    enabled: bridge.remoteSessionActive && bridge.remoteCanGoUp
                                    onClicked: bridge.remoteFileGoUp()
                                }
                                MButton {
                                    small: true
                                    subtle: true
                                    text: "↻ Refresh"
                                    enabled: bridge.remoteSessionActive && !bridge.remoteFilesBusy
                                    onClicked: bridge.refreshRemoteFiles()
                                }
                                MButton {
                                    small: true
                                    subtle: true
                                    text: "↑ Upload"
                                    busy: bridge.remoteUploadBusy
                                    enabled: bridge.remoteSessionActive && !bridge.remoteUploadBusy
                                    onClicked: bridge.chooseRemoteUpload()
                                }
                                Item { Layout.fillWidth: true }
                            }

                            Text {
                                visible: bridge.remoteFilesError.length > 0
                                Layout.fillWidth: true
                                text: bridge.remoteFilesError.length > 0
                                      ? "File error: " + bridge.remoteFilesError
                                      : ""
                                color: Theme.error
                                font.family: Theme.fontFamily
                                font.pixelSize: 11
                                wrapMode: Text.WordWrap
                            }

                            Text {
                                visible: bridge.remoteFilesBusy
                                Layout.fillWidth: true
                                text: "Loading files…"
                                color: Theme.textMuted
                                font.family: Theme.fontFamily
                                font.pixelSize: 11
                            }

                            Text {
                                visible: bridge.remoteSessionActive
                                         && !bridge.remoteFilesBusy
                                         && bridge.remoteFilesError.length === 0
                                         && bridge.remoteFiles.length === 0
                                Layout.fillWidth: true
                                text: "Empty folder (or not shared by the phone)"
                                color: Theme.textMuted
                                font.family: Theme.fontFamily
                                font.pixelSize: 11
                                wrapMode: Text.WordWrap
                            }

                            Repeater {
                                model: bridge.remoteFiles
                                delegate: Rectangle {
                                    id: fileRow
                                    required property var modelData
                                    readonly property bool isDir: !!(modelData && modelData.is_dir)
                                    readonly property string entryName: modelData && modelData.name
                                                                         ? String(modelData.name)
                                                                         : "?"
                                    readonly property string entryPath: page.remoteEntryPath(modelData)
                                    Layout.fillWidth: true
                                    Layout.preferredHeight: 44
                                    radius: 10
                                    color: Qt.rgba(Theme.text.r, Theme.text.g, Theme.text.b, 0.04)
                                    border.width: 1
                                    border.color: Qt.rgba(Theme.text.r, Theme.text.g, Theme.text.b, 0.08)

                                    MouseArea {
                                        anchors.fill: parent
                                        onDoubleClicked: {
                                            if (fileRow.isDir) {
                                                bridge.openRemotePath(fileRow.entryPath)
                                            } else {
                                                bridge.chooseRemoteDownload(fileRow.entryPath)
                                            }
                                        }
                                    }

                                    RowLayout {
                                        anchors.fill: parent
                                        anchors.leftMargin: 10
                                        anchors.rightMargin: 8
                                        spacing: 8

                                        Icon {
                                            name: fileRow.isDir ? "folder" : "file"
                                            glyphSize: 16
                                        }
                                        Text {
                                            Layout.fillWidth: true
                                            text: fileRow.entryName
                                            color: Theme.text
                                            font.family: Theme.fontFamily
                                            font.pixelSize: 12
                                            elide: Text.ElideMiddle
                                        }
                                        Text {
                                            text: (modelData && modelData.size) ? modelData.size + " B" : "—"
                                            color: Theme.textMuted
                                            font.family: Theme.fontFamily
                                            font.pixelSize: 10
                                        }
                                        Text {
                                            text: fileRow.isDir ? "Folder" : "File"
                                            color: Theme.textMuted
                                            font.family: Theme.fontFamily
                                            font.pixelSize: 10
                                        }
                                        MButton {
                                            small: true
                                            subtle: true
                                            text: fileRow.isDir ? "Open" : "Save"
                                            onClicked: {
                                                if (fileRow.isDir) {
                                                    bridge.openRemotePath(fileRow.entryPath)
                                                } else {
                                                    bridge.chooseRemoteDownload(fileRow.entryPath)
                                                }
                                            }
                                        }
                                    }
                                }
                            }
                        }
                    }
                }
            }

            Item { Layout.preferredHeight: 4 }
        }
    }

    // Type Text dialog (old "Type Text..." QInputDialog replacement)
    Rectangle {
        anchors.fill: parent
        z: 200
        visible: page.typeDialogOpen
        color: Qt.rgba(0, 0, 0, 0.45)
        radius: 18

        MouseArea {
            anchors.fill: parent
            onClicked: page.typeDialogOpen = false
        }

        GlassCard {
            width: Math.min(460, parent.width - 48)
            height: 200
            anchors.centerIn: parent
            pad: 20

            MouseArea {
                anchors.fill: parent
                onPressed: function(mouse) { mouse.accepted = true }
            }

            ColumnLayout {
                anchors.fill: parent
                spacing: 10

                Text {
                    text: "Type Text"
                    color: Theme.text
                    font.family: Theme.fontFamily
                    font.pixelSize: 15
                    font.weight: Font.DemiBold
                }
                Text {
                    text: "Enter text to send:"
                    color: Theme.textMuted
                    font.family: Theme.fontFamily
                    font.pixelSize: 11
                }
                MTextField {
                    id: typeDialogField
                    Layout.fillWidth: true
                    placeholderText: "Type text on phone…"
                    onAccepted: page.sendTypedText()
                }
                RowLayout {
                    Layout.fillWidth: true
                    spacing: 8
                    Item { Layout.fillWidth: true }
                    MButton {
                        small: true
                        subtle: true
                        text: "Cancel"
                        onClicked: page.typeDialogOpen = false
                    }
                    MButton {
                        small: true
                        primary: true
                        text: "Send"
                        iconName: "send"
                        enabled: typeDialogField.text.length > 0
                        onClicked: page.sendTypedText()
                    }
                }
            }
        }
    }

    // Poll for the paired phone while on the pairing page; once it pairs,
    // remoteMode flips and the old remote page appears automatically.
    Timer {
        interval: 1500
        repeat: true
        running: page.visible && !page.remoteMode
        onTriggered: {
            bridge.refreshServerState()
            bridge.refreshDevices()
            page.ensurePairing()
        }
    }

    Component.onCompleted: {
        bridge.refreshServerState()
        bridge.refreshDevices()
        page.ensurePairing()
    }

    Connections {
        target: bridge
        function onServerChanged() {
            page.ensurePairing()
        }
        function onDevicesChanged() {
            page.ensurePairing()
        }
        function onSettingsChanged() {
            if (!hostField.activeFocus) {
                hostField.text = bridge.phoneHost
            }
        }
    }
}
