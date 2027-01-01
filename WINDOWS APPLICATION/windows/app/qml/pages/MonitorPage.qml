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
    property var phoneHistory: ({})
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

    function prettyPhoneName(name) {
        var text = String(name || "").trim()
        if (text.length === 0) {
            return "Phone"
        }
        var parts = text.split(/\s+/)
        if (parts.length >= 2 && parts[0].toLowerCase() === parts[1].toLowerCase()) {
            return parts.slice(1).join(" ")
        }
        return text
    }

    function phoneUpdatedText(device) {
        var raw = device ? (device.updated || device.last_seen) : null
        var stamp = page.numOrNull(raw)
        if (stamp === null || stamp <= 0) {
            return "No stats yet"
        }
        var age = Math.max(0, Math.floor(Date.now() / 1000 - stamp))
        if (age < 60) {
            return "Updated just now"
        }
        if (age < 3600) {
            return "Updated " + Math.floor(age / 60) + " min ago"
        }
        if (age < 86400) {
            return "Updated " + Math.floor(age / 3600) + " h ago"
        }
        return "Updated " + Math.floor(age / 86400) + " d ago"
    }

    function phoneTiles(device) {
        device = device || ({})
        var battery = page.numOrNull(device.battery_percent)
        var storage = page.numOrNull(device.storage_used_percent)
        var ram = page.numOrNull(device.ram_used_percent)
        var cpu = page.numOrNull(device.cpu_percent)
        var uptime = page.numOrNull(device.uptime_hours)
        return [
            {
                key: "cpu",
                title: "CPU",
                value: page.pctText(cpu),
                accent: "net",
                fraction: page.frac(cpu)
            },
            {
                key: "battery",
                title: "Battery",
                value: page.pctText(battery),
                accent: "cpu",
                fraction: page.frac(battery)
            },
            {
                key: "storage",
                title: "Storage",
                value: page.pctText(storage),
                accent: "storage",
                fraction: page.frac(storage)
            },
            {
                key: "ram",
                title: "RAM",
                value: page.pctText(ram),
                accent: "ram",
                fraction: page.frac(ram)
            },
            {
                key: "uptime",
                title: "Uptime",
                value: uptime === null ? "—" : Math.round(uptime) + "h",
                accent: "gpu",
                fraction: -1
            }
        ]
    }

    function phoneLegendItems(device) {
        device = device || ({})
        return [
            {
                key: "cpu",
                label: "CPU",
                value: page.pctText(page.numOrNull(device.cpu_percent)),
                accent: "net"
            },
            {
                key: "battery",
                label: "Battery",
                value: page.pctText(page.numOrNull(device.battery_percent)),
                accent: "cpu"
            },
            {
                key: "ram",
                label: "RAM",
                value: page.pctText(page.numOrNull(device.ram_used_percent)),
                accent: "ram"
            },
            {
                key: "storage",
                label: "Storage",
                value: page.pctText(page.numOrNull(device.storage_used_percent)),
                accent: "storage"
            }
        ]
    }

    function historyNumbers(history) {
        var battery = []
        var ram = []
        var storage = []
        var cpu = []
        if (Array.isArray(history)) {
            for (var i = 0; i < history.length; i++) {
                var sample = history[i] || ({})
                battery.push(page.numOrNull(sample.battery_percent))
                ram.push(page.numOrNull(sample.ram_used_percent))
                storage.push(page.numOrNull(sample.storage_used_percent))
                cpu.push(page.numOrNull(sample.cpu_percent))
            }
        }
        return { battery: battery, ram: ram, storage: storage, cpu: cpu }
    }

    function pushPhoneSample(history, device) {
        var limit = page.maxSamples - 1
        var battery = (history.battery || []).slice(-limit)
        battery.push(page.numOrNull(device.battery_percent))
        var ram = (history.ram || []).slice(-limit)
        ram.push(page.numOrNull(device.ram_used_percent))
        var storage = (history.storage || []).slice(-limit)
        storage.push(page.numOrNull(device.storage_used_percent))
        var cpu = (history.cpu || []).slice(-limit)
        cpu.push(page.numOrNull(device.cpu_percent))
        return { battery: battery, ram: ram, storage: storage, cpu: cpu }
    }

    function syncPhoneHistory(history, devices) {
        var next = {}
        devices = devices || []
        var seen = {}
        for (var i = 0; i < devices.length; i++) {
            var device = devices[i] || ({})
            var id = String(device.device_id || device.name || ("phone" + i))
            seen[id] = true
            var stamp = page.numOrNull(device.updated) || 0
            var prev = history[id]
            // Phone did not report new stats since the last poll: keep the
            // graph as-is instead of planting duplicate samples.
            if (prev && stamp > 0 && prev.updated === stamp) {
                next[id] = prev
                continue
            }
            if (!prev || ((prev.battery || []).length === 0
                    && (prev.ram || []).length === 0
                    && (prev.storage || []).length === 0
                    && (prev.cpu || []).length === 0)) {
                var seed = page.historyNumbers(device.history)
                if (seed.battery.length > 0) {
                    prev = seed
                }
            }
            var entry = page.pushPhoneSample(prev || ({}), device)
            entry.updated = stamp
            next[id] = entry
        }
        // Keep history for phones briefly missing from a snapshot so the
        // 60 s graph does not reset while switching pages.
        for (var key in history) {
            if (!seen[key] && Object.prototype.hasOwnProperty.call(history, key)) {
                next[key] = history[key]
            }
        }
        return next
    }

    function phoneSeries(hist) {
        hist = hist || ({})
        return [
            { key: "storage", color: page.accentFor("storage"), values: hist.storage || [] },
            { key: "ram", color: page.accentFor("ram"), values: hist.ram || [] },
            { key: "battery", color: page.accentFor("cpu"), values: hist.battery || [] },
            { key: "cpu", color: page.accentFor("net"), values: hist.cpu || [] }
        ]
    }

    function phoneHasData(hist) {
        hist = hist || ({})
        var keys = ["battery", "ram", "storage", "cpu"]
        for (var k = 0; k < keys.length; k++) {
            var values = hist[keys[k]] || []
            for (var i = 0; i < values.length; i++) {
                if (page.numOrNull(values[i]) !== null) {
                    return true
                }
            }
        }
        return false
    }

    function paintPhoneChart(ctx, w, h, hist) {
        if (!ctx || w <= 0 || h <= 0) {
            return
        }
        ctx.clearRect(0, 0, w, h)
        var left = 34
        var right = 6
        var top = 6
        var bottom = 6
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
                    ? page.colorCss(Theme.text, 0.14)
                    : page.colorCss(Theme.text, 0.06)
            ctx.moveTo(left, gy)
            ctx.lineTo(w - right, gy)
            ctx.stroke()
            ctx.fillStyle = page.colorCss(Theme.textMuted, 0.8)
            ctx.fillText(pct + "%", 2, Math.min(h - 5, Math.max(6, gy)))
        }
        var series = page.phoneSeries(hist)
        var span = Math.max(1, page.maxSamples - 1)
        for (var s = 0; s < series.length; s++) {
            var vals = series[s].values || []
            if (vals.length === 0) {
                continue
            }
            var offset = page.maxSamples - vals.length
            page.fillSeries(ctx, vals, offset, left, top, plotW, plotH, span, series[s].color)
            page.strokeSeries(ctx, vals, offset, left, top, plotW, plotH, span,
                              page.colorCss(series[s].color, 0.16), 5)
            page.strokeSeries(ctx, vals, offset, left, top, plotW, plotH, span,
                              page.colorCss(series[s].color, 0.95), 2)
            page.drawLatestDot(ctx, vals, offset, left, top, plotW, plotH, span, series[s].color)
        }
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
        phoneHistory = page.syncPhoneHistory(phoneHistory, snap.phone_devices || [])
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
        contentWidth: availableWidth
        ScrollBar.horizontal.policy: ScrollBar.AlwaysOff
        ScrollBar.vertical: ScrollBar {
            id: verticalBar
            policy: ScrollBar.AsNeeded
            contentItem: Rectangle {
                implicitWidth: 6
                radius: 3
                color: Theme.cyan
                opacity: 0.55
            }
            background: Rectangle {
                implicitWidth: 6
                radius: 3
                color: Qt.rgba(Theme.text.r, Theme.text.g, Theme.text.b, 0.06)
            }
        }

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
                columns: page.width >= 1100 ? 6 : (page.width >= 660 ? 3 : 2)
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
                            Layout.fillWidth: true
                            text: "UNIFIED REAL-TIME SYSTEM PERFORMANCE (LAST 60 SECONDS)"
                            color: Theme.text
                            font.family: Theme.fontFamily
                            font.pixelSize: 11
                            font.weight: Font.DemiBold
                            font.letterSpacing: 1.2
                            elide: Text.ElideRight
                        }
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

            // -- disks -------------------------------------------------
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

            // -- paired phones (laptop first, phone box second) ---------
            GlassCard {
                id: phonePanel
                objectName: "monitorPhonePanel"
                visible: !!(page.snapshot.phone_devices && page.snapshot.phone_devices.length > 0)
                Layout.fillWidth: true
                Layout.preferredHeight: Math.max(160, phonePanelColumn.implicitHeight + 36)
                pad: 18

                ColumnLayout {
                    id: phonePanelColumn
                    anchors.left: parent.left
                    anchors.right: parent.right
                    anchors.top: parent.top
                    spacing: 12

                    RowLayout {
                        Layout.fillWidth: true
                        spacing: 8

                        Rectangle {
                            width: 8
                            height: 8
                            radius: 4
                            color: Theme.cyan
                        }
                        Text {
                            text: "PAIRED PHONES"
                            color: Theme.text
                            font.family: Theme.fontFamily
                            font.pixelSize: 11
                            font.weight: Font.DemiBold
                            font.letterSpacing: 1.3
                        }
                        Item { Layout.fillWidth: true }
                        Text {
                            text: (page.snapshot.phone_devices || []).length === 1
                                  ? "1 device"
                                  : ((page.snapshot.phone_devices || []).length + " devices")
                            color: Theme.textMuted
                            font.family: Theme.fontFamily
                            font.pixelSize: 10
                        }
                    }

                    Repeater {
                        model: page.snapshot.phone_devices || []
                        delegate: ColumnLayout {
                            id: phoneDelegate
                            required property var modelData
                            required property int index
                            readonly property string deviceId: String(modelData.device_id || modelData.name || ("phone" + index))
                            readonly property var hist: page.phoneHistory[deviceId] || ({})
                            Layout.fillWidth: true
                            spacing: 10

                            onHistChanged: phoneChart.requestPaint()

                            RowLayout {
                                Layout.fillWidth: true
                                spacing: 10

                                Rectangle {
                                    width: 6
                                    height: 6
                                    radius: 3
                                    color: Theme.cyan
                                    Layout.alignment: Qt.AlignVCenter
                                }
                                Text {
                                    text: page.prettyPhoneName(phoneDelegate.modelData.name)
                                    color: Theme.text
                                    font.family: Theme.fontFamily
                                    font.pixelSize: 13
                                    font.weight: Font.DemiBold
                                }
                                Text {
                                    text: page.phoneUpdatedText(phoneDelegate.modelData)
                                    color: Theme.textMuted
                                    font.family: Theme.fontFamily
                                    font.pixelSize: 10
                                }
                                Item { Layout.fillWidth: true }
                                Repeater {
                                    model: page.phoneLegendItems(phoneDelegate.modelData)
                                    delegate: Row {
                                        required property var modelData
                                        spacing: 5

                                        Rectangle {
                                            width: 8
                                            height: 8
                                            radius: 2
                                            color: page.accentFor(modelData.accent)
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

                            RowLayout {
                                Layout.fillWidth: true
                                spacing: 10

                                Repeater {
                                    model: page.phoneTiles(phoneDelegate.modelData)
                                    delegate: Rectangle {
                                        id: phoneTile
                                        required property var modelData
                                        Layout.fillWidth: true
                                        Layout.preferredHeight: 62
                                        radius: 10
                                        color: Qt.rgba(Theme.text.r, Theme.text.g, Theme.text.b, 0.05)
                                        border.width: 1
                                        border.color: Qt.rgba(Theme.text.r, Theme.text.g, Theme.text.b, 0.09)
                                        readonly property color accent: page.accentFor(phoneTile.modelData.accent)

                                        ColumnLayout {
                                            anchors.fill: parent
                                            anchors.leftMargin: 12
                                            anchors.rightMargin: 12
                                            anchors.topMargin: 7
                                            anchors.bottomMargin: 7
                                            spacing: 2

                                            Text {
                                                text: String(phoneTile.modelData.title).toUpperCase()
                                                color: Theme.textMuted
                                                font.family: Theme.fontFamily
                                                font.pixelSize: 9
                                                font.weight: Font.DemiBold
                                                font.letterSpacing: 1.1
                                            }
                                            RowLayout {
                                                Layout.fillWidth: true
                                                spacing: 8

                                                Text {
                                                    text: phoneTile.modelData.value
                                                    color: phoneTile.accent
                                                    font.family: Theme.fontFamily
                                                    font.pixelSize: 19
                                                    font.weight: Font.DemiBold
                                                }
                                                Item { Layout.fillWidth: true }
                                                Rectangle {
                                                    visible: phoneTile.modelData.fraction >= 0
                                                    Layout.preferredWidth: 42
                                                    Layout.preferredHeight: 4
                                                    radius: 2
                                                    color: Qt.rgba(Theme.text.r, Theme.text.g, Theme.text.b, 0.10)

                                                    Rectangle {
                                                        width: parent.width * Math.max(0, Math.min(1, phoneTile.modelData.fraction))
                                                        height: parent.height
                                                        radius: 2
                                                        color: phoneTile.accent
                                                    }
                                                }
                                            }
                                        }
                                    }
                                }
                            }

                            Item {
                                Layout.fillWidth: true
                                Layout.preferredHeight: 124

                                Canvas {
                                    id: phoneChart
                                    anchors.fill: parent
                                    onWidthChanged: requestPaint()
                                    onHeightChanged: requestPaint()
                                    onPaint: page.paintPhoneChart(getContext("2d"), width, height, phoneDelegate.hist)
                                }
                                Text {
                                    anchors.centerIn: parent
                                    visible: !page.phoneHasData(phoneDelegate.hist)
                                    text: "Waiting for phone telemetry…"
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
