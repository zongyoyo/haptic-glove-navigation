package tw.ncku.hapticglove.glove

import android.annotation.SuppressLint
import android.bluetooth.BluetoothManager
import android.bluetooth.le.ScanCallback
import android.bluetooth.le.ScanResult
import android.bluetooth.le.ScanSettings
import android.content.Context
import android.os.ParcelUuid
import kotlinx.coroutines.CoroutineScope
import kotlinx.coroutines.Job
import kotlinx.coroutines.delay
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.flow.asStateFlow
import kotlinx.coroutines.flow.update
import kotlinx.coroutines.launch
import tw.ncku.hapticglove.core.GloveProtocol

/**
 * 找手套：列出已配對裝置（手套以 HID 連著手機時不會廣播），再掃描 10 秒附近的 BLE 裝置。
 * 有廣播手套服務 UUID、或名稱含 "glove" 的排在最前面。
 */
@SuppressLint("MissingPermission")
class GloveScanner(private val context: Context, private val scope: CoroutineScope) {

    data class Found(
        val address: String,
        val name: String?,
        val bonded: Boolean,
        val rssi: Int?,
        val looksLikeGlove: Boolean,
    )

    private val _results = MutableStateFlow<List<Found>>(emptyList())
    val results: StateFlow<List<Found>> = _results.asStateFlow()

    private val _scanning = MutableStateFlow(false)
    val scanning: StateFlow<Boolean> = _scanning.asStateFlow()

    private val serviceUuid = ParcelUuid.fromString(GloveProtocol.SERVICE_UUID)
    private var stopJob: Job? = null

    fun start() {
        val adapter = context.getSystemService(BluetoothManager::class.java)?.adapter ?: return
        if (!adapter.isEnabled) return

        if (BlePermissions.canConnect(context)) {
            _results.value = adapter.bondedDevices.orEmpty().map {
                Found(it.address, it.name, bonded = true, rssi = null, looksLikeGlove = isGloveName(it.name))
            }.sortedForDisplay()
        }

        if (!BlePermissions.canScan(context)) return
        val scanner = adapter.bluetoothLeScanner ?: return
        stop()
        val settings = ScanSettings.Builder().setScanMode(ScanSettings.SCAN_MODE_LOW_LATENCY).build()
        scanner.startScan(null, settings, callback)
        _scanning.value = true
        stopJob = scope.launch {
            delay(SCAN_MS)
            stop()
        }
    }

    fun stop() {
        stopJob?.cancel()
        if (_scanning.value && BlePermissions.canScan(context)) {
            context.getSystemService(BluetoothManager::class.java)?.adapter?.bluetoothLeScanner?.stopScan(callback)
        }
        _scanning.value = false
    }

    private val callback = object : ScanCallback() {
        override fun onScanResult(callbackType: Int, result: ScanResult) {
            val name = result.scanRecord?.deviceName ?: result.device.name ?: return
            val hasService = result.scanRecord?.serviceUuids?.contains(serviceUuid) == true
            val found = Found(result.device.address, name, bonded = false, rssi = result.rssi,
                looksLikeGlove = hasService || isGloveName(name))
            _results.update { list ->
                val existing = list.firstOrNull { it.address == found.address }
                val merged = if (existing != null) {
                    existing.copy(rssi = found.rssi, looksLikeGlove = existing.looksLikeGlove || found.looksLikeGlove)
                } else found
                (list.filterNot { it.address == found.address } + merged).sortedForDisplay()
            }
        }
    }

    private fun isGloveName(name: String?) =
        name != null && (name.contains("glove", ignoreCase = true) || name.contains("手套"))

    private fun List<Found>.sortedForDisplay() =
        sortedWith(compareByDescending<Found> { it.looksLikeGlove }.thenByDescending { it.bonded }.thenByDescending { it.rssi ?: -999 })

    private companion object {
        const val SCAN_MS = 10_000L
    }
}
