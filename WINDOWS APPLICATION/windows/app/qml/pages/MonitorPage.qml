import QtQuick
import QtQuick.Layouts
import QtQuick.Controls
import "../components"

// System Monitor v2.5 — laptop dashboard in the blue-neon glass family.
// Real telemetry only: missing readings render as an em dash, never a fake %.
Item {
    id: page
    objectName: "monitorPage"

    readonly property int maxSamples: 30
    readonly property var snapshot: bridge.monitorSnapshot || ({})
    readonly property var cards: page.buildCards(page.snapshot)
    readonly property var legendItems: page.buildLegend(page.snapshot)
    readonly property string bandText: page.summaryBand(page.snapshot)
    readonly property string statusLine: page.footerText(page.snapshot)

    property var cpuHistory: []
    property var ramHistory: []
    property var storageHistory: []
    property var gpuHistory: []
    property var npuHistory: []
    property var netHistory: []
    property int lastTs: 0

    // -- formatting helpers ------------------------------------------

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

    function colorCss(color, alpha) {
        return "rgba(" + Math.round(color.r * 255) + ","
                + Math.round(color.g * 255) + ","
                + Math.round(color.b * 255) + "," + alpha + ")"
    }

    function accentFor(key) {
        switch (key) {
        case "cpu":
            return Theme.cyan
        case "ram":
            return Theme.violet
        case "storage":
            return Theme.warning
        case "gpu":
            return Theme.success
        case "npu":
            return Theme.error
        default:
            return Theme.secondary
        }
    }

    function shortCpuName(name) {
        var text = String(name || "")
        text = text.replace(/\s+w\/\s+.*$/i, "")
        text = text.replace(/^\s*AMD\s+/i, "")
        return text.replace(/\s+/g, " ").trim() || "CPU"
    }

    function shortGpuName(name) {
        var text = String(name || "")
        text = text.replace(/\((?:TM|R)\)/gi, "")
        text = text.replace(/\bGraphics\b/gi, "")
        return text.replace(/\s+/g, " ").trim() || "GPU"
    }

    function formatUptime(seconds) {
        var n = numOrNull(seconds)
        if (n === null) {
            return "—"
        }
        n = Math.max(0, Math.floor(n))
        var h = Math.floor(n / 3600)
        var m = Math.floor((n % 3600) / 60)
        var s = n % 60
        return (h < 10 ? "0" : "") + h + "h "
                + (m < 10 ? "0" : "") + m + "m "
                + (s < 10 ? "0" : "") + s + "s"
    }

    function systemStatus(cpuPct, ramPct, tempC) {
        if (tempC !== null && tempC >= 85) {
            return "Hot"
        }
        if (cpuPct !== null && cpuPct >= 90) {
            return "High load"
        }
        if (ramPct !== null && ramPct >= 92) {
            return "High memory"
        }
        return "Stable"
    }

    function powerText(battery) {
        var pct = numOrNull(battery.percent)
        var plugged = battery.plugged
        var text = "—"
        if (pct !== null) {
            text = "Battery (" + Math.round(pct) + "%)"
            if (plugged === true) {
                return text + " / AC Connected"
            }
            if (plugged === false) {
                return text + " / On Battery"
            }
            return text
        }
        if (plugged === true) {
            return "AC Connected"
        }
        if (plugged === false) {
            return "On Battery"
        }
        return text
    }

    function storageInfo(snap) {
        var disks = (snap && snap.disks) || []
        var totalGb = 0
        var usedGb = 0
        for (var i = 0; i < disks.length; i++) {
            totalGb += numOrNull(disks[i].total_gb) || 0
            usedGb += numOrNull(disks[i].used_gb) || 0
        }
        var percent = totalGb > 0 ? (usedGb / totalGb) * 100 : null
        var label = "Storage"
        var detail = "No disk telemetry"
        if (disks.length === 1) {
            var mount = String(disks[0].mount || "Disk").replace(/[\\/]+$/, "") || "Disk"
            var used = numOrNull(disks[0].used_gb)
            var total = numOrNull(disks[0].total_gb)
            if (used !== null && total !== null) {
                label = mount + " " + total.toFixed(1) + " GB"
                detail = used.toFixed(1) + " / " + total.toFixed(1) + " GB used"
            } else {
                label = mount
                detail = mount
            }
        } else if (disks.length > 1) {
            label = disks.length + " drives"
            detail = usedGb.toFixed(1) + " / " + totalGb.toFixed(1) + " GB used"
        }
        return {
            percent: percent,
            label: label,
            detail: detail
        }
    }

    // -- card + summary models ---------------------------------------

    function buildCards(snap) {
        snap = snap || ({})
        var cpu = snap.cpu || ({})
        var ram = snap.ram || ({})
        var gpu = snap.gpu || ({})
        var npu = snap.npu || ({})
        var battery = snap.battery || ({})
        var temps = snap.temps || ({})
        var network = snap.network || ({})
        var storage = page.storageInfo(snap)

        var cpuTitle = "CPU"
        var cpuName = page.shortCpuName(bridge.cpuName)
        if (cpuName && cpuName !== "CPU") {
            cpuTitle += " — " + cpuName
        }
        var cpuDetails = []
        if (numOrNull(cpu.cores) !== null) {
            cpuDetails.push(Math.round(Number(cpu.cores)) + " cores")
        }
        var freq = numOrNull(cpu.freq_mhz)
        if (freq !== null) {
            cpuDetails.push((freq / 1000).toFixed(1) + " GHz")
        }
        var temp = numOrNull(temps.cpu_c)
        if (temp !== null) {
            cpuDetails.push(temp.toFixed(0) + "°C")
        }

        var ramUsed = numOrNull(ram.used_gb)
        var ramTotal = numOrNull(ram.total_gb)
        var ramTitle = "RAM"
        if (ramTotal !== null) {
            ramTitle += " — " + ramTotal.toFixed(1) + " GB"
        }
        var ramDetail = (ramUsed !== null && ramTotal !== null)
                ? ramUsed.toFixed(1) + " / " + ramTotal.toFixed(1) + " GB used"
                : "Memory"

        var gpuNameRaw = String(gpu.name || "").trim()
        var gpuMissing = gpuNameRaw.length === 0 || gpuNameRaw === "Unknown GPU"
        var gpuPct = numOrNull(gpu.percent)
        var gpuTitle = gpuMissing ? "GPU" : "GPU — " + page.shortGpuName(gpuNameRaw)
        var gpuDetail = gpuMissing
                ? "No GPU detected"
                : (gpuPct === null ? "usage N/A" : "GPU engine load")

        var npuNameRaw = String(npu.name || "").trim()
        var npuMissing = npuNameRaw.length === 0 || npuNameRaw === "Unknown NPU"
        var npuPct = numOrNull(npu.percent)
        var npuTops = numOrNull(npu.tops)
        var npuTitle = npuMissing ? "NPU" : "NPU — " + npuNameRaw
        var npuDetail = "No NPU detected"
        if (!npuMissing) {
            var npuDetails = []
            if (npuTops !== null) {
                npuDetails.push(npuTops.toFixed(0) + " TOPS")
            }
            if (npuPct === null) {
                npuDetails.push("usage N/A")
            }
            npuDetail = npuDetails.length > 0 ? npuDetails.join(" · ") : "Ready"
        }

        var netDown = numOrNull(network.down_mbps)
        var netUp = numOrNull(network.up_mbps)
        var adapter = network.adapter ? String(network.adapter) : ""
        var netTitle = adapter.length > 0 ? "NETWORK — " + adapter : "NETWORK"
        var netValue = netDown === null ? "—" : netDown.toFixed(2) + " Mbps"
        var netDetail = "No network telemetry"
        if (netDown !== null && netUp !== null) {
            netDetail = "↓ " + netDown.toFixed(2) + " · ↑ " + netUp.toFixed(2) + " Mbps"
        } else if (adapter.length > 0) {
            netDetail = adapter + " · measuring…"
        }

        return [
            {
                key: "cpu",
                title: cpuTitle,
                value: page.pctText(cpu.percent),
                detail: cpuDetails.join(" · ") || "—",
                fraction: page.frac(cpu.percent)
            },
            {
                key: "ram",
                title: ramTitle,
                value: page.pctText(ram.percent),
                detail: ramDetail,
                fraction: page.frac(ram.percent)
            },
            {
                key: "storage",
                title: "STORAGE — " + storage.label,
                value: page.pctText(storage.percent),
                detail: storage.detail,
                fraction: page.frac(storage.percent)
            },
            {
                key: "gpu",
                title: gpuTitle,
                value: page.pctText(gpuPct),
                detail: gpuDetail,
                fraction: page.frac(gpuPct)
            },
            {
                key: "npu",
                title: npuTitle,
                value: page.pctText(npuPct),
                detail: npuDetail,
                fraction: page.frac(npuPct)
            },
            {
                key: "net",
                title: netTitle,
                value: netValue,
                detail: netDetail,
                fraction: -1
            }
        ]
    }

    function buildLegend(snap) {
        snap = snap || ({})
        var cpu = snap.cpu || ({})
        var ram = snap.ram || ({})
        var gpu = snap.gpu || ({})
        var npu = snap.npu || ({})
        var network = snap.network || ({})
        var storage = page.storageInfo(snap)
        var netDown = numOrNull(network.down_mbps)
        return [
            { key: "cpu", label: "CPU", value: page.pctText(cpu.percent) },
            { key: "ram", label: "RAM", value: page.pctText(ram.percent) },
            { key: "storage", label: "SSD", value: page.pctText(storage.percent) },
            { key: "gpu", label: "GPU", value: page.pctText(gpu.percent) },
            { key: "npu", label: "NPU", value: page.pctText(npu.percent) },
            {
                key: "net",
                label: "NET",
                value: netDown === null ? "—" : netDown.toFixed(2) + " Mbps"
            }
        ]
    }

    function summaryBand(snap) {
        snap = snap || ({})
        var cpu = snap.cpu || ({})
        var ram = snap.ram || ({})
        var gpu = snap.gpu || ({})
        var npu = snap.npu || ({})
        var network = snap.network || ({})
        var parts = [bridge.hostName, page.shortCpuName(bridge.cpuName)]
        var ramTotal = numOrNull(ram.total_gb)
        if (ramTotal !== null) {
            parts.push(ramTotal.toFixed(1) + " GB RAM")
        }
        var gpuName = String(gpu.name || "").trim()
        if (gpuName.length > 0 && gpuName !== "Unknown GPU") {
            parts.push(page.shortGpuName(gpuName))
        }
        var npuName = String(npu.name || "").trim()
        if (npuName.length > 0 && npuName !== "Unknown NPU") {
            var npuText = npuName + " NPU"
            var npuTops = numOrNull(npu.tops)
            if (npuTops !== null) {
                npuText += " (" + npuTops.toFixed(0) + " TOPS)"
            }
            parts.push(npuText)
        }
        if (network.adapter) {
            parts.push(String(network.adapter))
        }
        return parts.join("  •  ")
    }

    function footerText(snap) {
        snap = snap || ({})
        var cpu = snap.cpu || ({})
        var ram = snap.ram || ({})
        var temps = snap.temps || ({})
        var battery = snap.battery || ({})
        var status = page.systemStatus(
                    numOrNull(cpu.percent),
                    numOrNull(ram.percent),
                    numOrNull(temps.cpu_c))
        return "System Status: " + status
                + "  •  " + bridge.hostName
                + "  •  Power: " + page.powerText(battery)
                + "  •  Uptime: " + page.formatUptime(snap.uptime_s)
                + "  •  Poll Rate: 2.0s"
    }

    // -- history samples + chart -------------------------------------

    function trimPush(values, sample) {
        var next = values.slice(-(page.maxSamples - 1))
        next.push(sample)
        return next
    }

    function netSample(snap) {
        var network = (snap && snap.network) || ({})
        var down = numOrNull(network.down_mbps)
        var up = numOrNull(network.up_mbps)
        var link = numOrNull(network.link_mbps)
        if (down === null || up === null || link === null || link <= 0) {
            return null
        }
        return Math.max(0, Math.min(100, (down + up) / link * 100))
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
        var gpu = snap.gpu || ({})
        var npu = snap.npu || ({})
        cpuHistory = trimPush(cpuHistory, numOrNull(cpu.percent))
        ramHistory = trimPush(ramHistory, numOrNull(ram.percent))
        storageHistory = trimPush(storageHistory, page.storageInfo(snap).percent)
        gpuHistory = trimPush(gpuHistory, numOrNull(gpu.percent))
        npuHistory = trimPush(npuHistory, numOrNull(npu.percent))
        netHistory = trimPush(netHistory, page.netSample(snap))
        chartCanvas.requestPaint()
    }

    function chartSeries() {
        return [
            { key: "storage", color: page.accentFor("storage"), values: page.storageHistory },
            { key: "ram", color: page.accentFor("ram"), values: page.ramHistory },
            { key: "gpu", color: page.accentFor("gpu"), values: page.gpuHistory },
            { key: "cpu", color: page.accentFor("cpu"), values: page.cpuHistory },
            { key: "net", color: page.accentFor("net"), values: page.netHistory },
            { key: "npu", color: page.accentFor("npu"), values: page.npuHistory }
        ]
    }

    function strokeSeries(ctx, vals, offset, left, top, plotW, plotH, span, style, width) {
        ctx.beginPath()
        ctx.strokeStyle = style
        ctx.lineWidth = width
        ctx.lineJoin = "round"
        ctx.lineCap = "round"
        var started = false
        for (var i = 0; i < vals.length; i++) {
            var value = page.numOrNull(vals[i])
            if (value === null) {
                started = false
                continue
            }
            var x = left + plotW * (offset + i) / span
            var y = top + plotH * (1 - Math.max(0, Math.min(100, value)) / 100)
            if (started) {
                ctx.lineTo(x, y)
            } else {
                ctx.moveTo(x, y)
                started = true
            }
        }
        ctx.stroke()
    }

    function fillSeries(ctx, vals, offset, left, top, plotW, plotH, span, color) {
        if (vals.length < 2) {
            return
        }
        var baseline = top + plotH
        var segment = []
        for (var i = 0; i <= vals.length; i++) {
            var value = i < vals.length ? page.numOrNull(vals[i]) : null
            if (value === null) {
                if (segment.length > 1) {
                    ctx.beginPath()
                    ctx.moveTo(segment[0].x, baseline)
                    for (var k = 0; k < segment.length; k++) {
                        ctx.lineTo(segment[k].x, segment[k].y)
                    }
                    ctx.lineTo(segment[segment.length - 1].x, baseline)
                    ctx.closePath()
                    ctx.fillStyle = page.colorCss(color, 0.10)
                    ctx.fill()
                }
                segment = []
                continue
            }
            segment.push({
                x: left + plotW * (offset + i) / span,
                y: top + plotH * (1 - Math.max(0, Math.min(100, value)) / 100)
            })
        }
    }

    function drawLatestDot(ctx, vals, offset, left, top, plotW, plotH, span, color) {
        for (var i = vals.length - 1; i >= 0; i--) {
            var value = page.numOrNull(vals[i])
            if (value === null) {
                continue
            }
            var x = left + plotW * (offset + i) / span
            var y = top + plotH * (1 - Math.max(0, Math.min(100, value)) / 100)
            ctx.beginPath()
            ctx.arc(x, y, 3, 0, Math.PI * 2)
            ctx.fillStyle = page.colorCss(color, 1.0)
            ctx.fill()
            return
        }
    }

    function paintChart(ctx, w, h) {
        if (!ctx || w <= 0 || h <= 0) {
            return
        }
        ctx.clearRect(0, 0, w, h)
        var left = 42
        var right = 6
        var top = 8
        var bottom = 8
        var plotW = w - left - right
        var plotH = h - top - bottom
        if (plotW <= 4 || plotH <= 4) {
            return
        }
        ctx.lineWidth = 1
        ctx.font = "9px sans-serif"
        ctx.textBaseline = "middle"
        for (var g = 0; g <= 4; g++) {
            var pct = g * 25
            var gy = top + plotH * (1 - pct / 100)
            ctx.beginPath()
            ctx.strokeStyle = g % 4 === 0
                    ? page.colorCss(Theme.text, 0.18)
                    : page.colorCss(Theme.text, 0.08)
            ctx.moveTo(left, gy)
            ctx.lineTo(w - right, gy)
            ctx.stroke()
            ctx.fillStyle = page.colorCss(Theme.textMuted, 0.82)
            ctx.fillText(pct + "%", 2, Math.min(h - 5, Math.max(6, gy)))
        }
        var count = page.cpuHistory.length
        if (count === 0) {
            return
        }
        var span = Math.max(1, page.maxSamples - 1)
        var series = page.chartSeries()
        for (var s = 0; s < series.length; s++) {
            var def = series[s]
            var vals = def.values || []
            if (vals.length === 0) {
                continue
            }
            var offset = page.maxSamples - vals.length
            page.fillSeries(ctx, vals, offset, left, top, plotW, plotH, span, def.color)
            page.strokeSeries(ctx, vals, offset, left, top, plotW, plotH, span,
                              page.colorCss(def.color, 0.16), 5)
            page.strokeSeries(ctx, vals, offset, left, top, plotW, plotH, span,
                              page.colorCss(def.color, 0.95), 2)
            page.drawLatestDot(ctx, vals, offset, left, top, plotW, plotH, span, def.color)
        }
    }

    Component.onCompleted: {
        recordSample()
        bridge.refreshMonitor()
    }

    Connections {
        target: bridge
        function onMonitorChanged() { page.recordSample() }
    }

    Connections {
        target: Theme
        function onChanged() { chartCanvas.requestPaint() }
    }

    Timer {
        interval: 2000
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
            spacing: 10

            // -- title strip -------------------------------------------
            GlassCard {
                Layout.fillWidth: true
                pad: 13
                implicitHeight: 56

                RowLayout {
                    anchors.fill: parent
                    spacing: 12

                    Rectangle {
                        width: 8
                        height: 8
                        radius: 4
                        color: bridge.monitorError.length > 0 ? Theme.error : Theme.success
                    }
                    Text {
                        text: "SYSTEM MONITOR v2.5 // " + String(bridge.hostName || "").toUpperCase()
                        color: Theme.text
                        font.family: Theme.fontFamily
                        font.pixelSize: 12
                        font.weight: Font.Bold
                        font.letterSpacing: 1.2
                        elide: Text.ElideRight
                    }
                    Text {
                        visible: bridge.monitorUpdatedAt > 0
                        text: "updated "
                              + Qt.formatDateTime(new Date(bridge.monitorUpdatedAt), "hh:mm:ss")
                        color: Theme.textMuted
                        font.family: Theme.fontFamily
                        font.pixelSize: 10
                    }
                    Text {
                        visible: bridge.monitorError.length > 0
                        text: bridge.monitorError
                        color: Theme.error
                        font.family: Theme.fontFamily
                        font.pixelSize: 10
                        elide: Text.ElideRight
                        Layout.fillWidth: true
                    }
                    Item { Layout.fillWidth: true }
                    Pill {
                        text: bridge.monitorBusy ? "Refreshing…" : "Auto · 2s"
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

            // -- hardware summary band ---------------------------------
            GlassCard {
                Layout.fillWidth: true
                pad: 9
                implicitHeight: 38

                Text {
                    anchors.fill: parent
                    text: page.bandText
                    color: Theme.text
                    font.family: Theme.fontFamily
                    font.pixelSize: 11
                    font.weight: Font.Medium
                    verticalAlignment: Text.AlignVCenter
                    elide: Text.ElideRight
                }
            }

            // -- live stat cards (CPU / RAM / Storage / GPU / NPU / Network)
            GridLayout {
                Layout.fillWidth: true
                columns: page.width >= 1100 ? 6 : (page.width >= 720 ? 3 : 2)
                columnSpacing: 10
                rowSpacing: 10

                Repeater {
                    model: page.cards
                    delegate: GlassCard {
                        id: statCard
                        required property var modelData
                        Layout.fillWidth: true
                        Layout.preferredHeight: 126
                        pad: 14

                        readonly property color accent: page.accentFor(statCard.modelData.key)

                        ColumnLayout {
                            anchors.fill: parent
                            spacing: 5

                            RowLayout {
                                Layout.fillWidth: true
                                spacing: 7

                                Rectangle {
                                    width: 8
                                    height: 8
                                    radius: 4
                                    color: statCard.accent
                                }
                                Text {
                                    Layout.fillWidth: true
                                    text: String(statCard.modelData.title).toUpperCase()
                                    color: Theme.textMuted
                                    font.family: Theme.fontFamily
                                    font.pixelSize: 10
                                    font.weight: Font.DemiBold
                                    font.letterSpacing: 1.2
                                    elide: Text.ElideRight
                                }
                            }
                            Text {
                                text: statCard.modelData.value
                                color: statCard.accent
                                font.family: Theme.fontFamily
                                font.pixelSize: 25
                                font.weight: Font.DemiBold
                            }
                            Text {
                                Layout.fillWidth: true
                                text: statCard.modelData.detail
                                color: Theme.textMuted
                                font.family: Theme.fontFamily
                                font.pixelSize: 10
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
                                    color: statCard.accent
                                }
                            }
                        }
                    }
                }
            }

            // -- unified real-time chart -------------------------------
            GlassCard {
                Layout.fillWidth: true
                Layout.preferredHeight: 316
                pad: 18

                ColumnLayout {
                    anchors.fill: parent
                    spacing: 8

                    RowLayout {
                        Layout.fillWidth: true
                        spacing: 12

                        Text {
                            text: "UNIFIED REAL-TIME SYSTEM PERFORMANCE (LAST 60 SECONDS)"
                            color: Theme.text
                            font.family: Theme.fontFamily
                            font.pixelSize: 11
                            font.weight: Font.DemiBold
                            font.letterSpacing: 1.2
                        }
                        Item { Layout.fillWidth: true }
                        Text {
                            text: "CPU / RAM / SSD / GPU / NPU / NET"
                            color: Theme.textMuted
                            font.family: Theme.fontFamily
                            font.pixelSize: 10
                        }
                    }

                    Flow {
                        Layout.fillWidth: true
                        spacing: 10

                        Repeater {
                            model: page.legendItems
                            delegate: Row {
                                required property var modelData
                                spacing: 5

                                Rectangle {
                                    width: 8
                                    height: 8
                                    radius: 2
                                    color: page.accentFor(modelData.key)
                                    anchors.verticalCenter: parent.verticalCenter
                                }
                                Text {
                                    text: modelData.label + " " + modelData.value
                                    color: Theme.textMuted
                                    font.family: Theme.fontFamily
                                    font.pixelSize: 10
                                    font.weight: Font.Medium
                                }
                            }
                        }
                    }

                    Item {
                        id: chartArea
                        Layout.fillWidth: true
                        Layout.fillHeight: true

                        Canvas {
                            id: chartCanvas
                            anchors.fill: parent
                            onPaint: page.paintChart(getContext("2d"), width, height)
                        }

                        Text {
                            anchors.centerIn: parent
                            visible: page.cpuHistory.length === 0
                            text: "Collecting samples…"
                            color: Theme.textMuted
                            font.family: Theme.fontFamily
                            font.pixelSize: 11
                        }
                    }

                    RowLayout {
                        Layout.fillWidth: true
                        Text {
                            text: "60s ago"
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

            // -- status footer -----------------------------------------
            GlassCard {
                Layout.fillWidth: true
                pad: 9
                implicitHeight: 34

                Text {
                    anchors.fill: parent
                    text: page.statusLine
                    color: Theme.textMuted
                    font.family: Theme.fontFamily
                    font.pixelSize: 10
                    verticalAlignment: Text.AlignVCenter
                    elide: Text.ElideRight
                }
            }

            Item { Layout.preferredHeight: 4 }
        }
    }
}
