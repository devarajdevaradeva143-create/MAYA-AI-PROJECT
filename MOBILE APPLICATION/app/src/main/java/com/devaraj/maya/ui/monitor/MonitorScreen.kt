package com.devaraj.maya.ui.monitor

import androidx.compose.foundation.Canvas
import androidx.compose.foundation.background
import androidx.compose.foundation.border
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.ColumnScope
import androidx.compose.foundation.layout.ExperimentalLayoutApi
import androidx.compose.foundation.layout.FlowRow
import androidx.compose.foundation.layout.PaddingValues
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.width
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.shape.CircleShape
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.foundation.verticalScroll
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.DisposableEffect
import androidx.compose.runtime.remember
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.draw.drawBehind
import androidx.compose.ui.geometry.Offset
import androidx.compose.ui.graphics.Brush
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.graphics.Path
import androidx.compose.ui.graphics.StrokeCap
import androidx.compose.ui.graphics.StrokeJoin
import androidx.compose.ui.graphics.drawscope.Stroke
import androidx.compose.ui.text.TextStyle
import androidx.compose.ui.text.drawText
import androidx.compose.ui.text.font.FontFamily
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.text.rememberTextMeasurer
import androidx.compose.ui.text.style.TextOverflow
import androidx.compose.ui.unit.Dp
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import androidx.lifecycle.Lifecycle
import androidx.lifecycle.LifecycleEventObserver
import androidx.lifecycle.compose.LocalLifecycleOwner
import java.util.Locale

// --- neon System Monitor palette (mirrors WINDOWS APPLICATION theme.py) -----

private val MonitorBgTop = Color(0xFF131A2C)
private val MonitorBgMid = Color(0xFF0B1120)
private val MonitorBgBottom = Color(0xFF060A14)
private val MonitorCyan = Color(0xFF00E5FF)
private val MonitorCpu = Color(0xFF33C2E4)
private val MonitorRam = Color(0xFF986AD7)
private val MonitorStorage = Color(0xFFE7A433)
private val MonitorGpu = Color(0xFF39A48A)
private val MonitorNet = Color(0xFFD0407B)
private val MonitorTextSoft = Color(0xFFCFE7FF)
private val MonitorTextDim = Color(0xFF9FC6EA)
private val MonitorTitle = Color(0xFFE8F1FF)
private val MonitorAxis = Color(0xFF7E97B8)
private val MonitorCardBg = Color(0xD10F1A30)
private val MonitorCardBorder = Color(0x14FFFFFF)
private val MonitorError = Color(0xFFF87171)

private const val POLL_SECONDS = 2.0f

/**
 * Monitoring — "System Monitor v2.5" neon dashboard (same design family as
 * the Windows app): five live stat cards, one unified 60 s chart with legend
 * chips, this phone's compact stats and a status footer.
 *
 * Every reading is real telemetry from `/pc/status`; unknown values show an
 * em dash and are never invented.
 */
@OptIn(ExperimentalLayoutApi::class)
@Composable
fun MonitorScreen(
    state: MonitorUiState,
    onStart: () -> Unit,
    onStop: () -> Unit,
    modifier: Modifier = Modifier,
) {
    val lifecycleOwner = LocalLifecycleOwner.current
    DisposableEffect(lifecycleOwner) {
        val observer = LifecycleEventObserver { _, event ->
            when (event) {
                Lifecycle.Event.ON_START -> onStart()
                Lifecycle.Event.ON_STOP -> onStop()
                else -> Unit
            }
        }
        lifecycleOwner.lifecycle.addObserver(observer)
        // The composable is usually created while the activity is already
        // RESUMED, so the observer never receives a past ON_START event.
        // Start polling immediately in that case.
        if (lifecycleOwner.lifecycle.currentState.isAtLeast(Lifecycle.State.STARTED)) {
            onStart()
        }
        onDispose {
            lifecycleOwner.lifecycle.removeObserver(observer)
            onStop()
        }
    }

    val laptop = state.laptop
    val host = state.laptopName?.takeIf { it.isNotBlank() }
    val cpuPct = laptop?.cpu?.percent
    val ramPct = laptop?.ram?.percent
    val tempC = laptop?.temps?.cpuC
    val disk = primaryDisk(laptop)
    val storagePct = disk?.percent
    val gpuPct = laptop?.gpu?.percent
    val gpuShort = shortGpuName(laptop?.gpu?.name)
    val net = laptop?.network
    val adapter = net?.adapter?.takeIf { it.isNotBlank() }
    val down = net?.downMbps
    val up = net?.upMbps
    val netTotal = if (down != null && up != null && down.isFinite() && up.isFinite()) {
        down + up
    } else {
        null
    }

    val legendCpu = "CPU: ${fmtPercent(cpuPct)}"
    val legendRam = ramLegend(laptop?.ram, ramPct)
    val legendSsd = if (disk != null) {
        "SSD: ${disk.mount?.takeIf { it.isNotBlank() } ?: "?"} (${fmtPercent(storagePct)})"
    } else {
        "SSD: —"
    }
    val legendGpu = "GPU: $gpuShort (${fmtPercent(gpuPct)})"
    val legendNet = when {
        netTotal != null -> "NET: ${adapter ?: "Net"} @ ${fmtMbps(netTotal)}"
        adapter != null -> "NET: $adapter @ measuring…"
        else -> "NET: —"
    }

    val hasChartData = state.cpuHistory.isNotEmpty() ||
        state.ramHistory.isNotEmpty() ||
        state.storageHistory.isNotEmpty() ||
        state.gpuHistory.isNotEmpty() ||
        state.netHistory.isNotEmpty()

    Box(
        modifier = modifier
            .fillMaxSize()
            .background(Brush.verticalGradient(listOf(MonitorBgTop, MonitorBgMid, MonitorBgBottom)))
            .drawBehind {
                // Subtle neon glows behind the glass panels.
                val cyanCenter = Offset(size.width * 0.88f, size.height * 0.05f)
                val cyanRadius = size.width * 0.75f
                drawCircle(
                    brush = Brush.radialGradient(
                        colors = listOf(Color(0x2600E5FF), Color.Transparent),
                        center = cyanCenter,
                        radius = cyanRadius,
                    ),
                    radius = cyanRadius,
                    center = cyanCenter,
                )
                val purpleCenter = Offset(size.width * 0.05f, size.height * 0.72f)
                val purpleRadius = size.width * 0.65f
                drawCircle(
                    brush = Brush.radialGradient(
                        colors = listOf(Color(0x1F986AD7), Color.Transparent),
                        center = purpleCenter,
                        radius = purpleRadius,
                    ),
                    radius = purpleRadius,
                    center = purpleCenter,
                )
            },
    ) {
        Column(
            modifier = Modifier
                .fillMaxSize()
                .verticalScroll(rememberScrollState())
                .padding(horizontal = 16.dp, vertical = 14.dp),
            verticalArrangement = Arrangement.spacedBy(10.dp),
        ) {
            // --- header -------------------------------------------------
            Row(verticalAlignment = Alignment.Bottom) {
                Text(
                    text = "SYSTEM MONITOR",
                    color = Color.White,
                    fontSize = 20.sp,
                    fontWeight = FontWeight.Bold,
                    letterSpacing = 1.5.sp,
                )
                Spacer(Modifier.width(8.dp))
                Text(
                    text = "// ${host ?: "—"}",
                    color = MonitorTextDim,
                    fontSize = 12.sp,
                    fontWeight = FontWeight.SemiBold,
                    maxLines = 1,
                    overflow = TextOverflow.Ellipsis,
                    modifier = Modifier.padding(bottom = 2.dp),
                )
            }

            // --- this phone (compact single row) ------------------------
            val phone = state.phone
            GlassPanel {
                Row(verticalAlignment = Alignment.CenterVertically) {
                    Text(
                        text = "THIS PHONE",
                        color = MonitorTitle,
                        fontSize = 11.sp,
                        fontWeight = FontWeight.Bold,
                        letterSpacing = 1.sp,
                    )
                    Spacer(Modifier.width(8.dp))
                    Text(
                        text = "Live",
                        color = MonitorTextDim,
                        fontSize = 10.sp,
                    )
                }
                Spacer(Modifier.height(8.dp))
                Row(horizontalArrangement = Arrangement.spacedBy(6.dp)) {
                    PhoneStatCard(
                        title = "CPU",
                        value = fmtPhonePercent(phone.cpuPercent),
                        accent = MonitorNet,
                        modifier = Modifier.weight(1f),
                    )
                    PhoneStatCard(
                        title = "Battery",
                        value = fmtPhonePercent(phone.batteryPercent),
                        accent = MonitorCpu,
                        modifier = Modifier.weight(1f),
                    )
                    PhoneStatCard(
                        title = "Storage",
                        value = fmtPhonePercent(phone.storageUsedPercent),
                        accent = MonitorStorage,
                        modifier = Modifier.weight(1f),
                    )
                }
                Spacer(Modifier.height(6.dp))
                Row(horizontalArrangement = Arrangement.spacedBy(6.dp)) {
                    PhoneStatCard(
                        title = "RAM",
                        value = fmtPhonePercent(phone.ramUsedPercent),
                        accent = MonitorRam,
                        modifier = Modifier.weight(1f),
                    )
                    PhoneStatCard(
                        title = "Uptime",
                        value = phone.uptimeHours?.let { "${it}h" } ?: "—",
                        accent = MonitorGpu,
                        modifier = Modifier.weight(1f),
                    )
                }

                // Same 60 s unified chart style, for this phone's own history.
                val hasPhoneChart = state.phoneCpuHistory.isNotEmpty() ||
                    state.phoneBatteryHistory.isNotEmpty() ||
                    state.phoneRamHistory.isNotEmpty() ||
                    state.phoneStorageHistory.isNotEmpty()
                Spacer(Modifier.height(10.dp))
                Box(contentAlignment = Alignment.Center) {
                    UnifiedChart(
                        series = listOf(
                            ChartSeries(state.phoneBatteryHistory, MonitorCpu),
                            ChartSeries(state.phoneCpuHistory, MonitorNet),
                            ChartSeries(state.phoneRamHistory, MonitorRam),
                            ChartSeries(state.phoneStorageHistory, MonitorStorage),
                        ),
                        height = 150.dp,
                    )
                    if (!hasPhoneChart) {
                        Text(
                            text = "Collecting phone history…",
                            color = MonitorAxis,
                            fontSize = 10.sp,
                        )
                    }
                }
                Spacer(Modifier.height(8.dp))
                FlowRow(
                    horizontalArrangement = Arrangement.spacedBy(6.dp),
                    verticalArrangement = Arrangement.spacedBy(6.dp),
                ) {
                    LegendChip(MonitorCpu, phoneLegend("Battery", phone.batteryPercent))
                    LegendChip(MonitorNet, phoneLegend("CPU", phone.cpuPercent))
                    LegendChip(MonitorRam, phoneLegend("RAM", phone.ramUsedPercent))
                    LegendChip(MonitorStorage, phoneLegend("Storage", phone.storageUsedPercent))
                }
            }


            if (state.laptop == null) {
                GlassPanel {
                    Text(
                        text = "LAPTOP NOT CONNECTED",
                        color = MonitorTitle,
                        fontSize = 11.sp,
                        fontWeight = FontWeight.Bold,
                        letterSpacing = 1.sp,
                    )
                    Spacer(Modifier.height(6.dp))
                    Text(
                        text = state.laptopError ?: "Connect your laptop to see live system stats.",
                        color = MonitorTextDim,
                        fontSize = 11.sp,
                        lineHeight = 16.sp,
                    )
                }
            } else {
                if (state.laptopError != null) {
                    Box(
                        modifier = Modifier
                            .fillMaxWidth()
                            .clip(RoundedCornerShape(10.dp))
                            .background(Color(0x33F87171))
                            .border(1.dp, Color(0x66F87171), RoundedCornerShape(10.dp))
                            .padding(horizontal = 12.dp, vertical = 8.dp),
                    ) {
                        Text(
                            text = state.laptopError,
                            color = Color(0xFFFCA5A5),
                            fontSize = 11.sp,
                            fontWeight = FontWeight.Medium,
                        )
                    }
                }

                // --- hardware summary band ----------------------------------
                val bandText = bandParts(state)
                GlassPanel(
                    radius = 12.dp,
                    contentPadding = PaddingValues(horizontal = 12.dp, vertical = 9.dp),
                ) {
                    Text(
                        text = bandText,
                        color = MonitorTextSoft,
                        fontSize = 11.sp,
                        fontWeight = FontWeight.SemiBold,
                        lineHeight = 16.sp,
                        maxLines = 2,
                        overflow = TextOverflow.Ellipsis,
                    )
                }

                // --- five stat cards ----------------------------------------
                Row(horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                    StatCard(
                        title = "CPU",
                        value = fmtPercent(cpuPct),
                        detail = fmtCpuDetail(laptop?.cpu, tempC),
                        accent = MonitorCpu,
                        modifier = Modifier.weight(1f),
                    )
                    StatCard(
                        title = fmtRamTitle(laptop?.ram),
                        value = fmtPercent(ramPct),
                        detail = fmtRamDetail(laptop?.ram),
                        accent = MonitorRam,
                        modifier = Modifier.weight(1f),
                    )
                }
                Row(horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                    StatCard(
                        title = fmtStorageTitle(disk),
                        value = fmtPercent(storagePct),
                        detail = fmtStorageDetail(disk),
                        accent = MonitorStorage,
                        modifier = Modifier.weight(1f),
                    )
                    StatCard(
                        title = "GPU — $gpuShort",
                        value = fmtPercent(gpuPct),
                        detail = "—",
                        accent = MonitorGpu,
                        modifier = Modifier.weight(1f),
                    )
                }
                StatCard(
                    title = if (adapter != null) "NETWORK — $adapter" else "NETWORK",
                    value = netTotal?.let { fmtMbps(it) } ?: "—",
                    detail = netDetail(true, down, up, adapter),
                    accent = MonitorNet,
                    modifier = Modifier.fillMaxWidth(),
                )

                // --- unified 60 s chart -------------------------------------
                GlassPanel {
                    Text(
                        text = "UNIFIED REAL-TIME SYSTEM PERFORMANCE (LAST 60 SECONDS)",
                        color = MonitorTitle,
                        fontSize = 11.sp,
                        fontWeight = FontWeight.Bold,
                        letterSpacing = 0.8.sp,
                        lineHeight = 15.sp,
                    )
                    Spacer(Modifier.height(8.dp))
                    Box(contentAlignment = Alignment.Center) {
                        UnifiedChart(
                            series = listOf(
                                ChartSeries(state.gpuHistory, MonitorGpu),
                                ChartSeries(state.ramHistory, MonitorRam),
                                ChartSeries(state.storageHistory, MonitorStorage),
                                ChartSeries(state.cpuHistory, MonitorCpu),
                                ChartSeries(state.netHistory, MonitorNet),
                            ),
                        )
                        if (!hasChartData) {
                            Text(
                                text = "Waiting for laptop telemetry…",
                                color = MonitorAxis,
                                fontSize = 10.sp,
                            )
                        }
                    }
                    Spacer(Modifier.height(8.dp))
                    FlowRow(
                        horizontalArrangement = Arrangement.spacedBy(6.dp),
                        verticalArrangement = Arrangement.spacedBy(6.dp),
                    ) {
                        LegendChip(MonitorCpu, legendCpu)
                        LegendChip(MonitorRam, legendRam)
                        LegendChip(MonitorStorage, legendSsd)
                        LegendChip(MonitorGpu, legendGpu)
                        LegendChip(MonitorNet, legendNet)
                    }
                }

                // --- events stream ------------------------------------------
                GlassPanel {
                    Text(
                        text = "EVENTS",
                        color = MonitorTitle,
                        fontSize = 11.sp,
                        fontWeight = FontWeight.Bold,
                        letterSpacing = 1.sp,
                    )
                    Spacer(Modifier.height(4.dp))
                    Text(
                        text = if (state.eventsConnected) {
                            "Events stream: live"
                        } else {
                            "Events stream: offline (polling)"
                        },
                        color = MonitorTextDim,
                        fontSize = 10.sp,
                    )
                    if (state.events.isEmpty()) {
                        Spacer(Modifier.height(4.dp))
                        Text(
                            text = "No events yet.",
                            color = MonitorTextDim,
                            fontSize = 10.sp,
                        )
                    } else {
                        Spacer(Modifier.height(4.dp))
                        state.events.take(15).forEach { event ->
                            Text(
                                text = event,
                                color = MonitorTextSoft,
                                fontSize = 10.sp,
                                lineHeight = 14.sp,
                                maxLines = 3,
                                overflow = TextOverflow.Ellipsis,
                            )
                        }
                    }
                }

                // --- status footer ------------------------------------------
                val footerText = buildString {
                    append("System Status: ")
                    append(systemStatus(cpuPct, ramPct, tempC))
                    append("  •  ")
                    append(host ?: "—")
                    append("  •  Power: ")
                    append(fmtPower(laptop?.battery))
                    append("  •  Uptime: ")
                    append(fmtUptime(laptop?.uptimeS))
                    append("  •  Poll Rate: ")
                    append(String.format(Locale.US, "%.1fs", POLL_SECONDS))
                }
                GlassPanel(
                    radius = 12.dp,
                    contentPadding = PaddingValues(horizontal = 12.dp, vertical = 8.dp),
                ) {
                    Text(
                        text = footerText,
                        color = MonitorTextDim,
                        fontSize = 10.sp,
                        fontWeight = FontWeight.SemiBold,
                        lineHeight = 14.sp,
                    )
                }

            }        }
    }
}

// --- pieces -----------------------------------------------------------------

@Composable
private fun GlassPanel(
    modifier: Modifier = Modifier,
    radius: Dp = 16.dp,
    contentPadding: PaddingValues = PaddingValues(14.dp),
    content: @Composable ColumnScope.() -> Unit,
) {
    Column(
        modifier = modifier
            .fillMaxWidth()
            .clip(RoundedCornerShape(radius))
            .background(MonitorCardBg)
            .border(1.dp, MonitorCardBorder, RoundedCornerShape(radius))
            .padding(contentPadding),
        content = content,
    )
}

@Composable
private fun StatCard(
    title: String,
    value: String,
    detail: String,
    accent: Color,
    modifier: Modifier = Modifier,
) {
    Column(
        modifier = modifier
            .clip(RoundedCornerShape(16.dp))
            .background(MonitorCardBg)
            .border(1.dp, accent.copy(alpha = 0.32f), RoundedCornerShape(16.dp))
            .padding(horizontal = 12.dp, vertical = 10.dp),
    ) {
        Row(verticalAlignment = Alignment.CenterVertically) {
            Text(text = "●", color = accent, fontSize = 10.sp)
            Spacer(Modifier.width(5.dp))
            Text(
                text = title,
                color = MonitorTextSoft,
                fontSize = 10.sp,
                fontWeight = FontWeight.SemiBold,
                letterSpacing = 0.3.sp,
                maxLines = 1,
                overflow = TextOverflow.Ellipsis,
            )
        }
        Spacer(Modifier.height(4.dp))
        Text(
            text = value,
            color = accent,
            fontSize = 24.sp,
            fontWeight = FontWeight.Bold,
            maxLines = 1,
        )
        Spacer(Modifier.height(2.dp))
        Text(
            text = detail,
            color = MonitorTextDim,
            fontSize = 10.sp,
            lineHeight = 13.sp,
            maxLines = 2,
            overflow = TextOverflow.Ellipsis,
        )
    }
}

@Composable
private fun PhoneStatCard(
    title: String,
    value: String,
    accent: Color,
    modifier: Modifier = Modifier,
) {
    Column(
        modifier = modifier
            .clip(RoundedCornerShape(12.dp))
            .background(MonitorCardBg)
            .border(1.dp, accent.copy(alpha = 0.32f), RoundedCornerShape(12.dp))
            .padding(horizontal = 8.dp, vertical = 8.dp),
    ) {
        Row(verticalAlignment = Alignment.CenterVertically) {
            Text(text = "●", color = accent, fontSize = 8.sp)
            Spacer(Modifier.width(4.dp))
            Text(
                text = title,
                color = MonitorTextSoft,
                fontSize = 9.sp,
                fontWeight = FontWeight.SemiBold,
                maxLines = 1,
                overflow = TextOverflow.Ellipsis,
            )
        }
        Spacer(Modifier.height(3.dp))
        Text(
            text = value,
            color = accent,
            fontSize = 18.sp,
            fontWeight = FontWeight.Bold,
            maxLines = 1,
        )
    }
}

@Composable
private fun LegendChip(color: Color, text: String) {
    Row(
        modifier = Modifier
            .clip(RoundedCornerShape(50))
            .background(Color(0xCD081122))
            .border(1.dp, color.copy(alpha = 0.45f), RoundedCornerShape(50))
            .padding(horizontal = 8.dp, vertical = 4.dp),
        verticalAlignment = Alignment.CenterVertically,
    ) {
        Box(
            modifier = Modifier
                .width(6.dp)
                .height(6.dp)
                .background(color, CircleShape),
        )
        Spacer(Modifier.width(5.dp))
        Text(
            text = text,
            color = MonitorTextSoft,
            fontSize = 10.sp,
            fontWeight = FontWeight.Medium,
            maxLines = 1,
        )
    }
}

// --- chart ------------------------------------------------------------------

private data class ChartSeries(val values: List<Float>, val color: Color)

@Composable
private fun UnifiedChart(
    series: List<ChartSeries>,
    modifier: Modifier = Modifier,
    height: Dp = 200.dp,
) {
    val textMeasurer = rememberTextMeasurer()
    val axisStyle = remember {
        TextStyle(color = MonitorAxis, fontSize = 9.sp, fontFamily = FontFamily.Monospace)
    }
    Canvas(
        modifier = modifier
            .fillMaxWidth()
            .height(height),
    ) {
        val plotLeft = 34.dp.toPx()
        val plotRight = size.width - 5.dp.toPx()
        val plotTop = 8.dp.toPx()
        val plotBottom = size.height - 22.dp.toPx()
        val plotW = (plotRight - plotLeft).coerceAtLeast(1f)
        val plotH = (plotBottom - plotTop).coerceAtLeast(1f)
        val gridColor = Color(0x14FFFFFF)
        val vGridColor = Color(0x0CFFFFFF)

        // Horizontal grid + Y labels (0% .. 100%; labels every 20%).
        for (tick in 0..100 step 10) {
            val y = plotBottom - (tick / 100f) * plotH
            drawLine(gridColor, Offset(plotLeft, y), Offset(plotRight, y), strokeWidth = 1f)
            if (tick % 20 == 0) {
                val layout = textMeasurer.measure("$tick%", axisStyle)
                drawText(
                    textLayoutResult = layout,
                    topLeft = Offset(
                        plotLeft - 6.dp.toPx() - layout.size.width,
                        y - layout.size.height / 2f,
                    ),
                )
            }
        }

        // Vertical grid + X labels (60s ago .. Now).
        for (seconds in 60 downTo 0 step 10) {
            val x = plotRight - (seconds / 60f) * plotW
            drawLine(vGridColor, Offset(x, plotTop), Offset(x, plotBottom), strokeWidth = 1f)
            val label = when (seconds) {
                60 -> "60s ago"
                0 -> "Now"
                else -> "${seconds}s"
            }
            val layout = textMeasurer.measure(label, axisStyle)
            val labelX = when (seconds) {
                60 -> x
                0 -> x - layout.size.width
                else -> x - layout.size.width / 2f
            }
            drawText(
                textLayoutResult = layout,
                topLeft = Offset(labelX, plotBottom + 6.dp.toPx()),
            )
        }

        // Live diamond marker at the right edge.
        val d = 4.dp.toPx()
        val diamond = Path().apply {
            moveTo(plotRight, plotBottom - d)
            lineTo(plotRight + d, plotBottom)
            lineTo(plotRight, plotBottom + d)
            lineTo(plotRight - d, plotBottom)
            close()
        }
        drawPath(diamond, MonitorCyan)

        // Series points: right-aligned so "now" ends at the plot's right edge.
        val stepS = 60f / (HISTORY_MAX - 1)
        val rendered = series.mapNotNull { item ->
            if (item.values.isEmpty()) return@mapNotNull null
            val n = item.values.size
            val points = item.values.mapIndexed { index, value ->
                val ageS = (n - 1 - index) * stepS
                Offset(
                    x = plotRight - (ageS / 60f) * plotW,
                    y = plotBottom - (value.coerceIn(0f, 100f) / 100f) * plotH,
                )
            }
            item to points
        }

        // Subtle gradient fills first, then crisp lines on top.
        for ((item, points) in rendered) {
            if (points.size < 2) continue
            val fill = Path().apply {
                moveTo(points.first().x, plotBottom)
                points.forEach { lineTo(it.x, it.y) }
                lineTo(points.last().x, plotBottom)
                close()
            }
            drawPath(
                path = fill,
                brush = Brush.verticalGradient(
                    colors = listOf(item.color.copy(alpha = 0.17f), Color.Transparent),
                    startY = plotTop,
                    endY = plotBottom,
                ),
            )
        }
        for ((item, points) in rendered) {
            if (points.size == 1) {
                drawCircle(item.color, radius = 3.dp.toPx(), center = points.first())
                continue
            }
            val line = Path().apply {
                moveTo(points.first().x, points.first().y)
                for (i in 1 until points.size) {
                    lineTo(points[i].x, points[i].y)
                }
            }
            drawPath(
                path = line,
                color = item.color,
                style = Stroke(
                    width = 2.dp.toPx(),
                    cap = StrokeCap.Round,
                    join = StrokeJoin.Round,
                ),
            )
        }
    }
}

// --- text helpers -----------------------------------------------------------

private fun bandParts(state: MonitorUiState): String {
    val laptop = state.laptop
    val parts = mutableListOf<String>()
    state.laptopName?.takeIf { it.isNotBlank() }?.let { parts += it }
    if (laptop != null) {
        laptop.cpu?.cores?.let { if (it > 0) parts += "CPU: $it cores" }
        laptop.ram?.totalGb?.let { if (it.isFinite()) parts += "${fmt1(it)} GB RAM" }
        parts += shortGpuName(laptop.gpu?.name)
        val npuName = laptop.npu?.name?.takeIf { it.isNotBlank() && it != "Unknown NPU" }
        if (npuName != null) {
            var npuPart = "$npuName NPU"
            val tops = laptop.npu?.tops
            if (tops != null && tops.isFinite()) {
                npuPart += " (${String.format(Locale.US, "%.0f", tops)} TOPS)"
            }
            parts += npuPart
        }
    }
    return parts.joinToString("  •  ").ifBlank { "—" }
}

private fun ramLegend(ram: com.devaraj.maya.data.remote.PcStatusRam?, ramPct: Double?): String {
    val used = ram?.usedGb
    val total = ram?.totalGb
    return if (used != null && total != null && used.isFinite() && total.isFinite()) {
        "RAM: ${fmt1(used)} GB / ${String.format(Locale.US, "%.0f", total)} GB (${fmtPercent(ramPct)})"
    } else {
        "RAM: ${fmtPercent(ramPct)}"
    }
}

private fun netDetail(
    hasLaptop: Boolean,
    down: Double?,
    up: Double?,
    adapter: String?,
): String = when {
    down != null && up != null && down.isFinite() && up.isFinite() -> buildString {
        append("↓ ${fmt1(down)} · ↑ ${fmt1(up)} Mbps")
        if (adapter != null) append(" · $adapter")
    }
    adapter != null -> "$adapter · Measuring…"
    hasLaptop -> "Measuring…"
    else -> "—"
}
