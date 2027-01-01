package com.devaraj.maya.ui.monitor

import com.devaraj.maya.data.remote.PcStatusBattery
import com.devaraj.maya.data.remote.PcStatusCpu
import com.devaraj.maya.data.remote.PcStatusDisk
import com.devaraj.maya.data.remote.PcStatusDto
import com.devaraj.maya.data.remote.PcStatusGpu
import com.devaraj.maya.data.remote.PcStatusNetwork
import com.devaraj.maya.data.remote.PcStatusRam
import kotlinx.serialization.json.Json
import org.junit.Assert.assertEquals
import org.junit.Assert.assertNull
import org.junit.Assert.assertTrue
import org.junit.Test

class MonitorFormatTest {

    @Test
    fun appendSample_capsAtSixtySecondWindow() {
        var history = emptyList<Float>()
        repeat(40) { i -> history = appendSample(history, i.toFloat()) }
        assertEquals(HISTORY_MAX, history.size)
        assertEquals(39f, history.last())
        assertEquals(10f, history.first())
    }

    @Test
    fun appendSample_ignoresMissingAndClamps() {
        assertEquals(emptyList<Float>(), appendSample(emptyList(), null))
        assertEquals(emptyList<Float>(), appendSample(emptyList(), Float.NaN))
        assertEquals(listOf(0f), appendSample(emptyList(), -5f))
        assertEquals(listOf(100f), appendSample(emptyList(), 140f))
    }

    @Test
    fun netUtil_percentOfLinkSpeedAndHonestFirstSnapshot() {
        val first = PcStatusDto(network = PcStatusNetwork(adapter = "Wi-Fi", linkMbps = 100.0))
        assertNull(netUtilPercent(first))

        val next = PcStatusDto(
            network = PcStatusNetwork(
                adapter = "Wi-Fi",
                downMbps = 2.0,
                upMbps = 1.0,
                linkMbps = 100.0,
            ),
        )
        assertEquals(3f, netUtilPercent(next)!!, 0.001f)
        assertNull(netUtilPercent(PcStatusDto(network = PcStatusNetwork(downMbps = 1.0, upMbps = 1.0, linkMbps = 0.0))))
    }

    @Test
    fun storagePercent_picksPrimaryDiskWithPercent() {
        val status = PcStatusDto(
            disks = listOf(
                PcStatusDisk(mount = "D:\\", totalGb = 100.0, usedGb = 10.0, percent = null),
                PcStatusDisk(mount = "C:\\", totalGb = 262.9, usedGb = 156.6, percent = 59.6),
            ),
        )
        assertEquals("C:\\", primaryDisk(status)?.mount)
        assertEquals(59.6f, storagePercent(status)!!, 0.001f)
        assertEquals("STORAGE — C:\\ 262.9 GB", fmtStorageTitle(primaryDisk(status)))
        assertEquals("156.6 / 262.9 GB used", fmtStorageDetail(primaryDisk(status)))
        assertNull(storagePercent(PcStatusDto()))
    }

    @Test
    fun gpuPercent_passesThroughRealPercentOnly() {
        assertEquals(3.5f, gpuPercent(PcStatusDto(gpu = PcStatusGpu(name = "AMD Radeon(TM) 840M Graphics", percent = 3.5)))!!, 0.001f)
        assertNull(gpuPercent(PcStatusDto(gpu = PcStatusGpu(name = "AMD Radeon(TM) 840M Graphics"))))
        assertEquals("AMD Radeon 840M", shortGpuName("AMD Radeon(TM) 840M Graphics"))
        assertEquals("GPU", shortGpuName(null))
    }

    @Test
    fun systemStatus_usesSameThresholdsAsDesktop() {
        assertEquals("Stable", systemStatus(10.0, 40.0, 50.0))
        assertEquals("Hot", systemStatus(10.0, 40.0, 85.0))
        assertEquals("High load", systemStatus(90.0, 40.0, 50.0))
        assertEquals("High memory", systemStatus(10.0, 92.0, 50.0))
        assertEquals("Stable", systemStatus(null, null, null))
    }

    @Test
    fun formatting_missingValuesShowEmDash() {
        assertEquals("—", fmtPercent(null))
        assertEquals("12.5%", fmtPercent(12.5))
        assertEquals("—", fmtMbps(null))
        assertEquals("0.2 Mbps", fmtMbps(0.2))
        assertEquals("—", fmtUptime(null))
        assertEquals("04h 25m 09s", fmtUptime(4 * 3600 + 25 * 60 + 9))
        assertEquals("—", fmtPower(null))
        assertEquals("Battery (53%) / On Battery", fmtPower(PcStatusBattery(percent = 53.0, plugged = false)))
        assertEquals("Battery (86%) / AC Connected", fmtPower(PcStatusBattery(percent = 86.4, plugged = true)))
        assertEquals("AC Connected", fmtPower(PcStatusBattery(plugged = true)))
    }

    @Test
    fun cpuAndRamDetails() {
        val cpu = PcStatusCpu(percent = 13.5, cores = 12, freqMhz = 2000)
        assertEquals("12 cores · 2.0 GHz · 31°C", fmtCpuDetail(cpu, 31.4))
        assertEquals("12 cores", fmtCpuDetail(PcStatusCpu(cores = 12), null))
        assertEquals("—", fmtCpuDetail(null, null))
        assertEquals("RAM — 13.8 GB", fmtRamTitle(PcStatusRam(totalGb = 13.8, usedGb = 9.1, percent = 66.0)))
        assertEquals("9.1 / 13.8 GB used", fmtRamDetail(PcStatusRam(totalGb = 13.8, usedGb = 9.1)))
        assertEquals("—", fmtRamDetail(null))
    }

    @Test
    fun phoneLegend_showsLiveValuesAndEmDashWhenUnknown() {
        assertEquals("70%", fmtPhonePercent(70))
        assertEquals("—", fmtPhonePercent(null))
        assertEquals("Battery: 70%", phoneLegend("Battery", 70))
        assertEquals("RAM: —", phoneLegend("RAM", null))
        assertEquals("Storage: 20%", phoneLegend("Storage", 20))
        assertEquals("CPU: 39%", phoneLegend("CPU", 39))
        assertEquals("CPU: —", phoneLegend("CPU", null))
    }

    @Test
    fun dto_parsesNetworkAndIgnoresUnknownFields() {
        val json = Json { ignoreUnknownKeys = true }
        val dto = json.decodeFromString(
            PcStatusDto.serializer(),
            """
            {
              "ts": 1760100000,
              "cpu": { "percent": 12.5, "cores": 12, "freq_mhz": 2000 },
              "network": {
                "adapter": "Wi-Fi",
                "down_mbps": 1.2,
                "up_mbps": 0.1,
                "link_mbps": 114
              },
              "phone_devices": [{ "device_id": "d1" }],
              "uptime_s": 360
            }
            """.trimIndent(),
        )
        assertEquals("Wi-Fi", dto.network?.adapter)
        assertEquals(1.2, dto.network?.downMbps!!, 0.0001)
        assertEquals(114.0, dto.network?.linkMbps!!, 0.0001)
        assertTrue(netUtilPercent(dto)!! > 1.0f)
    }
}
