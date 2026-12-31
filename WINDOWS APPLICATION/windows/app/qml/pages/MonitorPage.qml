import QtQuick
import QtQuick.Layouts
import QtQuick.Controls
import "../components"

Item {
    id: page

    readonly property var snapshot: bridge.monitorSnapshot || ({})
    readonly property var cards: page.buildCards(page.snapshot)
    property var cpuHistory: []
    property var ramHistory: []
    property int lastTs: 0

    function numOrNull(value) {
        if (value === null || value === undefined || value === "") {
            return null
        }
        var n = Number(value)
        return isNaN(n) ? null : n
    }

    function pctText(value) {
        var n = numOrNull(value)
        return n === null ? "—" : Math.round(n) + "%"
    }

    function frac(value) {
        var n = numOrNull(value)
        if (n === null) {
            return -1
        }
        return Math.max(0, Math.min(1, n / 100))
    }

    function formatUptime(seconds) {
        var n = numOrNull(seconds)
        if (n === null) {
            return "—"
        }
        n = Math.floor(n)
        var d = Math.floor(n / 86400)
        var h = Math.floor((n % 86400) / 3600)
        var m = Math.floor((n % 3600) / 60)
        if (d > 0) {
            return d + "d " + h + "h " + m + "m"
        }
        if (h > 0) {
            return h + "h " + m + "m"
        }
        return m + "m"
    }

    function formatTimeLeft(seconds) {
        var n = numOrNull(seconds)
        if (n === null) {
            return ""
        }
        var mins = Math.round(n / 60)
        return Math.floor(mins / 60) + "h " + (mins % 60) + "m left"
    }

    function buildCards(snap) {
        snap = snap || ({})
        var cpu = snap.cpu || ({})
        var ram = snap.ram || ({})
        var gpu = snap.gpu || ({})
        var npu = snap.npu || ({})
        var battery = snap.battery || ({})
        var temps = snap.temps || ({})
        var network = snap.network || ({})
        var disks = snap.disks || []

        var totalGb = 0
        var usedGb = 0
        for (var i = 0; i < disks.length; i++) {
            totalGb += numOrNull(disks[i].total_gb) || 0
            usedGb += numOrNull(disks[i].used_gb) || 0
        }
        var storagePercent = totalGb > 0 ? (usedGb / totalGb) * 100 : null
        var storageDetail = disks.length === 0
                ? "No disk telemetry"
                : (disks.length === 1
                   ? (disks[0].mount || "") + " · " + (disks[0].used_gb || 0) + " / " + (disks[0].total_gb || 0) + " GB"
                   : disks.length + " drives · " + usedGb.toFixed(0) + " / " + totalGb.toFixed(0) + " GB")

        var cpuDetail = (cpu.cores ? cpu.cores + " cores" : "CPU")
        if (numOrNull(cpu.freq_mhz) !== null) {
            cpuDetail += " · " + (numOrNull(cpu.freq_mhz) / 1000).toFixed(2) + " GHz"
        }
        var ramDetail = (numOrNull(ram.used_gb) !== null && numOrNull(ram.total_gb) !== null)
                ? ram.used_gb + " / " + ram.total_gb + " GB"
                : "Memory"

        var batteryDetail = "No battery info"
        if (battery.plugged === true) {
            batteryDetail = "Plugged in"
        } else if (battery.plugged === false) {
            batteryDetail = "On battery"
        }
        var left = page.formatTimeLeft(battery.seconds_left)
        if (left.length > 0) {
            batteryDetail += " · " + left
        }

        var gpuDetail = gpu.name || "Unknown GPU"
        var npuDetail = npu.name || "Unknown NPU"
        if (numOrNull(npu.tops) !== null) {
            npuDetail += " · " + npu.tops + " TOPS"
        }

        var netDown = numOrNull(network.down_mbps)
        var netUp = numOrNull(network.up_mbps)
        var netValue = netDown === null ? "—" : netDown.toFixed(2) + " Mbps"
        var netDetail = "download"
        if (netUp !== null) {
            netDetail += " · up " + netUp.toFixed(2) + " Mbps"
        }
        if (network.adapter) {
            netDetail += " · " + network.adapter
        }

        var temp = numOrNull(temps.cpu_c)

        return [
            {
                title: "CPU",
                value: page.pctText(cpu.percent),
                detail: cpuDetail,
                fraction: page.frac(cpu.percent),
                icon: "chip"
            },
            {
                title: "Memory",
                value: page.pctText(ram.percent),
                detail: ramDetail,
                fraction: page.frac(ram.percent),
                icon: "server"
            },
            {
                title: "GPU",
                value: page.pctText(gpu.percent),
                detail: gpuDetail,
                fraction: page.frac(gpu.percent),
                icon: "bolt"
            },
            {
                title: "NPU",
                value: page.pctText(npu.percent),
                detail: npuDetail,
                fraction: page.frac(npu.percent),
                icon: "chip"
            },
            {
                title: "Storage",
                value: page.pctText(storagePercent),
                detail: storageDetail,
                fraction: page.frac(storagePercent),
                icon: "folder"
            },
            {
                title: "Network",
                value: netValue,
                detail: netDetail,
                fraction: -1,
                icon: "globe"
            },
            {
                title: "Battery",
                value: page.pctText(battery.percent),
                detail: batteryDetail,
                fraction: page.frac(battery.percent),
                icon: "power"
            },
            {
                title: "Temperature",
                value: temp === null ? "—" : temp.toFixed(0) + "°C",
                detail: "Uptime " + page.formatUptime(snap.uptime_s),
                fraction: temp === null ? -1 : Math.max(0, Math.min(1, temp / 100)),
                icon: "timer"
            }
        ]
    }

    function recordSample() {
        var snap = bridge.monitorSnapshot || ({})
        var ts = Number(snap.ts || 0)
        if (ts === 0 || ts === lastTs) {
            return
        }
        lastTs = ts
        var cpu = snap.cpu || ({})
        var ram = snap.ram || ({})
        var nextCpu = cpuHistory.slice(-39)
        var nextRam = ramHistory.slice(-39)
        nextCpu.push(numOrNull(cpu.percent) || 0)
        nextRam.push(numOrNull(ram.percent) || 0)
        cpuHistory = nextCpu
        ramHistory = nextRam
    }

    Component.onCompleted: {
        recordSample()
        bridge.refreshMonitor()
    }

    Connections {
        target: bridge
        function onMonitorChanged() { page.recordSample() }
    }

    Timer {
        interval: 2500
        running: true
        repeat: true
        triggeredOnStart: false
        onTriggered: {
            if (!bridge.monitorBusy) {
                bridge.refreshMonitor()
            }
        }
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

            // -- live header ------------------------------------------
            GlassCard {
                Layout.fillWidth: true
                pad: 14
                implicitHeight: 58

                RowLayout {
                    anchors.fill: parent
                    spacing: 12

                    Rectangle {
                        width: 8
                        height: 8
                        radius: 4
                        color: bridge.monitorError.length > 0 ? "transparent" : Theme.text
                        border.width: bridge.monitorError.length > 0 ? 1 : 0
                        border.color: Theme.textMuted
                    }
                    Text {
                        text: "LIVE TELEMETRY"
                        color: Theme.text
                        font.family: Theme.fontFamily
                        font.pixelSize: 12
                        font.weight: Font.Bold
                        font.letterSpacing: 1.6
                    }
                    Text {
                        visible: bridge.monitorUpdatedAt > 0
                        text: "updated "
                              + Qt.formatDateTime(new Date(bridge.monitorUpdatedAt), "hh:mm:ss")
                        color: Theme.textMuted
                        font.family: Theme.fontFamily
                        font.pixelSize: 11
                    }
                    Text {
                        visible: bridge.monitorError.length > 0
                        text: bridge.monitorError
                        color: Theme.textMuted
                        font.family: Theme.fontFamily
                        font.pixelSize: 11
                        elide: Text.ElideRight
                        Layout.fillWidth: true
                    }
                    Item { Layout.fillWidth: true }
                    Pill {
                        text: bridge.monitorBusy ? "Refreshing…" : "Auto · 2.5s"
                        state: bridge.monitorBusy ? "neutral" : "ok"
                    }
                    MButton {
                        small: true
                        text: "Refresh"
                        iconName: "history"
                        enabled: !bridge.monitorBusy
                        onClicked: bridge.refreshMonitor()
                    }
                }
            }

            // -- stat cards -------------------------------------------
            GridLayout {
                Layout.fillWidth: true
                columns: 4
                columnSpacing: 12
                rowSpacing: 12

                Repeater {
                    model: page.cards
                    delegate: GlassCard {
                        id: statCard
                        required property var modelData
                        Layout.fillWidth: true
                        Layout.preferredHeight: 132
                        pad: 16

                        ColumnLayout {
                            anchors.fill: parent
                            spacing: 4

                            RowLayout {
                                Layout.fillWidth: true
                                spacing: 6
                                Icon {
                                    name: statCard.modelData.icon
                                    glyphSize: 14
                                    token: "textMuted"
                                }
                                Text {
                                    text: String(statCard.modelData.title).toUpperCase()
                                    color: Theme.textMuted
                                    font.family: Theme.fontFamily
                                    font.pixelSize: 10
                                    font.weight: Font.DemiBold
                                    font.letterSpacing: 1.3
                                }
                                Item { Layout.fillWidth: true }
                            }
                            Text {
                                text: statCard.modelData.value
                                color: Theme.text
                                font.family: Theme.fontFamily
                                font.pixelSize: 25
                                font.weight: Font.DemiBold
                            }
                            Text {
                                Layout.fillWidth: true
                                text: statCard.modelData.detail
                                color: Theme.textMuted
                                font.family: Theme.fontFamily
                                font.pixelSize: 11
                                elide: Text.ElideRight
                            }
                            Item { Layout.fillHeight: true }
                            Rectangle {
                                visible: statCard.modelData.fraction >= 0
                                Layout.fillWidth: true
                                Layout.preferredHeight: 4
                                radius: 2
                                color: Qt.rgba(Theme.text.r, Theme.text.g, Theme.text.b, 0.10)

                                Rectangle {
                                    width: parent.width * Math.max(0.0, Math.min(1.0, statCard.modelData.fraction))
                                    height: parent.height
                                    radius: 2
                                    color: Theme.primary
                                }
                            }
                        }
                    }
                }
            }

            // -- history chart ----------------------------------------
            GlassCard {
                Layout.fillWidth: true
                Layout.preferredHeight: 190
                pad: 18

                ColumnLayout {
                    anchors.fill: parent
                    spacing: 8

                    RowLayout {
                        Layout.fillWidth: true
                        spacing: 12

                        Text {
                            text: "UTILISATION · LAST 40 SAMPLES"
                            color: Theme.text
                            font.family: Theme.fontFamily
                            font.pixelSize: 11
                            font.weight: Font.DemiBold
                            font.letterSpacing: 1.3
                        }
                        Item { Layout.fillWidth: true }
                        Row {
                            spacing: 6
                            Rectangle { width: 8; height: 8; radius: 2; color: Theme.primary; anchors.verticalCenter: parent.verticalCenter }
                            Text { text: "CPU"; color: Theme.textMuted; font.family: Theme.fontFamily; font.pixelSize: 11 }
                        }
                        Row {
                            spacing: 6
                            Rectangle { width: 8; height: 8; radius: 2; color: Theme.textMuted; opacity: 0.65; anchors.verticalCenter: parent.verticalCenter }
                            Text { text: "Memory"; color: Theme.textMuted; font.family: Theme.fontFamily; font.pixelSize: 11 }
                        }
                    }

                    Item {
                        id: chartArea
                        Layout.fillWidth: true
                        Layout.fillHeight: true

                        // subtle horizontal grid lines
                        Repeater {
                            model: 4
                            delegate: Rectangle {
                                required property int index
                                x: 0
                                width: chartArea.width
                                y: chartArea.height * index / 3
                                height: 1
                                color: Qt.rgba(Theme.text.r, Theme.text.g, Theme.text.b, index === 3 ? 0.16 : 0.06)
                            }
                        }

                        Text {
                            anchors.centerIn: parent
                            visible: page.cpuHistory.length === 0
                            text: "Collecting samples…"
                            color: Theme.textMuted
                            font.family: Theme.fontFamily
                            font.pixelSize: 11
                        }

                        Row {
                            anchors.right: parent.right
                            anchors.bottom: parent.bottom
                            height: parent.height
                            spacing: 2

                            Repeater {
                                model: page.cpuHistory
                                delegate: Item {
                                    id: sampleSlot
                                    required property var modelData
                                    required property int index
                                    width: Math.max(3, (chartArea.width - 2 * 39) / 40)
                                    height: chartArea.height

                                    Row {
                                        anchors.bottom: parent.bottom
                                        width: parent.width
                                        spacing: 1

                                        Rectangle {
                                            width: Math.max(1, (sampleSlot.width - 1) / 2)
                                            height: Math.max(2, sampleSlot.height * (Number(sampleSlot.modelData) || 0) / 100)
                                            radius: 1
                                            color: Theme.primary
                                            opacity: 0.85
                                        }
                                        Rectangle {
                                            width: Math.max(1, (sampleSlot.width - 1) / 2)
                                            height: {
                                                var ram = page.ramHistory[sampleSlot.index]
                                                return Math.max(2, sampleSlot.height * (Number(ram) || 0) / 100)
                                            }
                                            radius: 1
                                            color: Theme.textMuted
                                            opacity: 0.65
                                        }
                                    }
                                }
                            }
                        }
                    }

                    RowLayout {
                        Layout.fillWidth: true
                        Text {
                            text: "older"
                            color: Theme.textMuted
                            opacity: 0.7
                            font.family: Theme.fontFamily
                            font.pixelSize: 10
                        }
                        Item { Layout.fillWidth: true }
                        Text {
                            text: "now"
                            color: Theme.textMuted
                            opacity: 0.7
                            font.family: Theme.fontFamily
                            font.pixelSize: 10
                        }
                    }
                }
            }

            // -- disks + paired phones --------------------------------
            RowLayout {
                Layout.fillWidth: true
                spacing: 12

                GlassCard {
                    Layout.fillWidth: true
                    Layout.preferredHeight: Math.max(120, diskColumn.implicitHeight + 36)
                    pad: 18

                    Column {
                        id: diskColumn
                        anchors.left: parent.left
                        anchors.right: parent.right
                        anchors.top: parent.top
                        spacing: 12

                        Text {
                            text: "DISKS"
                            color: Theme.text
                            font.family: Theme.fontFamily
                            font.pixelSize: 11
                            font.weight: Font.DemiBold
                            font.letterSpacing: 1.3
                        }
                        Text {
                            visible: !(page.snapshot.disks && page.snapshot.disks.length > 0)
                            text: "No disk telemetry available."
                            color: Theme.textMuted
                            font.family: Theme.fontFamily
                            font.pixelSize: 11
                        }
                        Repeater {
                            model: page.snapshot.disks || []
                            delegate: RowLayout {
                                required property var modelData
                                width: diskColumn.width
                                spacing: 12

                                Text {
                                    text: modelData.mount || "Disk"
                                    color: Theme.text
                                    font.family: Theme.fontFamily
                                    font.pixelSize: 12
                                    font.weight: Font.Medium
                                    Layout.preferredWidth: 90
                                    elide: Text.ElideRight
                                }
                                Rectangle {
                                    Layout.fillWidth: true
                                    Layout.preferredHeight: 6
                                    radius: 3
                                    color: Qt.rgba(Theme.text.r, Theme.text.g, Theme.text.b, 0.10)

                                    Rectangle {
                                        width: parent.width * Math.max(0, Math.min(1, (Number(modelData.percent) || 0) / 100))
                                        height: parent.height
                                        radius: 3
                                        color: Theme.primary
                                    }
                                }
                                Text {
                                    text: (modelData.used_gb || 0) + " / " + (modelData.total_gb || 0) + " GB"
                                    color: Theme.textMuted
                                    font.family: Theme.fontFamily
                                    font.pixelSize: 11
                                    Layout.preferredWidth: 112
                                    horizontalAlignment: Text.AlignRight
                                }
                            }
                        }
                    }
                }

                GlassCard {
                    visible: !!(page.snapshot.phone_devices && page.snapshot.phone_devices.length > 0)
                    Layout.fillWidth: true
                    Layout.preferredHeight: Math.max(120, phoneColumn.implicitHeight + 36)
                    pad: 18

                    Column {
                        id: phoneColumn
                        anchors.left: parent.left
                        anchors.right: parent.right
                        anchors.top: parent.top
                        spacing: 12

                        Text {
                            text: "PAIRED PHONES"
                            color: Theme.text
                            font.family: Theme.fontFamily
                            font.pixelSize: 11
                            font.weight: Font.DemiBold
                            font.letterSpacing: 1.3
                        }
                        Repeater {
                            model: page.snapshot.phone_devices || []
                            delegate: Column {
                                required property var modelData
                                width: phoneColumn.width
                                spacing: 4

                                Text {
                                    text: modelData.name || "Phone"
                                    color: Theme.text
                                    font.family: Theme.fontFamily
                                    font.pixelSize: 12
                                    font.weight: Font.Medium
                                }
                                Text {
                                    text: "Battery " + (modelData.battery_percent === null || modelData.battery_percent === undefined ? "—" : modelData.battery_percent + "%")
                                          + " · Storage " + (modelData.storage_used_percent === null || modelData.storage_used_percent === undefined ? "—" : modelData.storage_used_percent + "%")
                                          + " · RAM " + (modelData.ram_used_percent === null || modelData.ram_used_percent === undefined ? "—" : modelData.ram_used_percent + "%")
                                    color: Theme.textMuted
                                    font.family: Theme.fontFamily
                                    font.pixelSize: 11
                                }
                            }
                        }
                    }
                }
            }

            Item { Layout.preferredHeight: 4 }
        }
    }
}
