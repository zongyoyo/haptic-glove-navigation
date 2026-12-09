package tw.ncku.hapticglove.glove

import android.annotation.SuppressLint
import android.bluetooth.BluetoothDevice
import android.bluetooth.BluetoothGatt
import android.bluetooth.BluetoothGattCallback
import android.bluetooth.BluetoothGattCharacteristic
import android.bluetooth.BluetoothGattDescriptor
import android.bluetooth.BluetoothManager
import android.bluetooth.BluetoothProfile
import android.bluetooth.BluetoothStatusCodes
import android.content.Context
import android.os.Build
import android.os.SystemClock
import android.util.Log
import kotlinx.coroutines.CoroutineScope
import kotlinx.coroutines.Job
import kotlinx.coroutines.delay
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.flow.asStateFlow
import kotlinx.coroutines.launch
import tw.ncku.hapticglove.core.GloveProtocol
import java.util.UUID

/**
 * 以 GATT client 連到左手手套（ESP32）。
 *
 * 左手手套同時是手機的 BLE HID 鍵盤（媒體鍵），App 再用同一條連線寫入導航指令：
 * 手套已經以 HID 配對、連上手機時通常不會再廣播，所以要能直接用 MAC 位址連線（見 GloveScanner 的已配對清單）。
 *
 * 寫入策略：GATT 同時只能有一個操作，指令一次只送一包；送出中又有新指令時只保留最新的一包。
 */
@SuppressLint("MissingPermission") // 呼叫前已用 BlePermissions 檢查
class BleGloveClient(private val context: Context, private val scope: CoroutineScope) {

    enum class Status(val label: String) {
        DISCONNECTED("未連線"),
        CONNECTING("連線中…"),
        DISCOVERING("讀取服務中…"),
        READY("已連線"),
        NO_SERVICE("已連線，但找不到手套服務"),
    }

    data class ConnState(val status: Status, val address: String? = null, val name: String? = null)

    private val _state = MutableStateFlow(ConnState(Status.DISCONNECTED))
    val state: StateFlow<ConnState> = _state.asStateFlow()

    /** 手套回報的電量（%），沒有回報時為 null。 */
    private val _battery = MutableStateFlow<Int?>(null)
    val battery: StateFlow<Int?> = _battery.asStateFlow()

    private val serviceUuid = UUID.fromString(GloveProtocol.SERVICE_UUID)
    private val cmdUuid = UUID.fromString(GloveProtocol.CMD_CHAR_UUID)
    private val statusUuid = UUID.fromString(GloveProtocol.STATUS_CHAR_UUID)
    private val cccdUuid = UUID.fromString("00002902-0000-1000-8000-00805f9b34fb")

    private val lock = Any()
    private var gatt: BluetoothGatt? = null
    private var cmdChar: BluetoothGattCharacteristic? = null
    private var targetAddress: String? = null
    private var wantConnected = false
    private var reconnectJob: Job? = null
    /** 這次連線是否已經清過 Android 的 GATT 快取（每次連線最多清一次）。 */
    private var cacheRefreshed = false

    private var writeInFlightSince = 0L
    private var pending: ByteArray? = null

    fun connect(address: String) {
        if (!BlePermissions.canConnect(context)) return
        synchronized(lock) {
            wantConnected = true
            if (targetAddress != address) closeGatt()
            targetAddress = address
        }
        open()
    }

    fun disconnect() {
        synchronized(lock) {
            wantConnected = false
            reconnectJob?.cancel()
            closeGatt()
        }
        _state.value = ConnState(Status.DISCONNECTED)
        _battery.value = null
    }

    /** 送出一包指令；未連線時直接丟掉（心跳會在連上後補送最新狀態）。 */
    fun send(packet: ByteArray) {
        synchronized(lock) {
            if (_state.value.status != Status.READY || cmdChar == null) return
            val busy = writeInFlightSince != 0L && SystemClock.elapsedRealtime() - writeInFlightSince < WRITE_TIMEOUT_MS
            if (busy) {
                pending = packet
            } else {
                writeLocked(packet)
            }
        }
    }

    private fun open() {
        val address = synchronized(lock) { targetAddress } ?: return
        val adapter = context.getSystemService(BluetoothManager::class.java)?.adapter ?: return
        if (!adapter.isEnabled) {
            _state.value = ConnState(Status.DISCONNECTED, address)
            scheduleReconnect()
            return
        }
        val device: BluetoothDevice = adapter.getRemoteDevice(address)
        _state.value = ConnState(Status.CONNECTING, address, device.name)
        synchronized(lock) {
            closeGatt()
            // API 37 起標為 deprecated，但新 API 不支援 minSdk 26，舊版仍可正常使用
            @Suppress("DEPRECATION")
            gatt = device.connectGatt(context, false, callback, BluetoothDevice.TRANSPORT_LE)
        }
    }

    private fun closeGatt() {
        gatt?.let {
            it.disconnect()
            it.close()
        }
        gatt = null
        cmdChar = null
        writeInFlightSince = 0L
        pending = null
    }

    private fun scheduleReconnect() {
        if (!synchronized(lock) { wantConnected }) return
        reconnectJob?.cancel()
        reconnectJob = scope.launch {
            delay(RECONNECT_DELAY_MS)
            if (synchronized(lock) { wantConnected }) open()
        }
    }

    private fun writeLocked(packet: ByteArray) {
        val g = gatt ?: return
        val c = cmdChar ?: return
        val type = if (c.properties and BluetoothGattCharacteristic.PROPERTY_WRITE_NO_RESPONSE != 0) {
            BluetoothGattCharacteristic.WRITE_TYPE_NO_RESPONSE
        } else {
            BluetoothGattCharacteristic.WRITE_TYPE_DEFAULT
        }
        val ok = if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.TIRAMISU) {
            g.writeCharacteristic(c, packet, type) == BluetoothStatusCodes.SUCCESS
        } else {
            @Suppress("DEPRECATION")
            run {
                c.writeType = type
                c.value = packet
                g.writeCharacteristic(c)
            }
        }
        writeInFlightSince = if (ok) SystemClock.elapsedRealtime() else 0L
        if (!ok) Log.w(TAG, "writeCharacteristic 失敗")
    }

    private val callback = object : BluetoothGattCallback() {
        override fun onConnectionStateChange(g: BluetoothGatt, status: Int, newState: Int) {
            if (newState == BluetoothProfile.STATE_CONNECTED) {
                _state.value = _state.value.copy(status = Status.DISCOVERING, name = g.device.name)
                cacheRefreshed = false
                g.requestConnectionPriority(BluetoothGatt.CONNECTION_PRIORITY_HIGH)
                g.discoverServices()
            } else if (newState == BluetoothProfile.STATE_DISCONNECTED) {
                Log.i(TAG, "斷線 status=$status")
                synchronized(lock) {
                    if (gatt === g) closeGatt() else g.close()
                }
                _state.value = ConnState(Status.DISCONNECTED, targetAddress)
                _battery.value = null
                scheduleReconnect()
            }
        }

        override fun onServicesDiscovered(g: BluetoothGatt, status: Int) {
            val service = g.getService(serviceUuid)
            val cmd = service?.getCharacteristic(cmdUuid)
            if (cmd == null) {
                // 已配對的裝置，Android 會沿用配對當時快取的服務清單；手套韌體更新後清單可能是舊的。
                // 先清一次快取再重新探索，還是找不到才回報。
                if (!cacheRefreshed && refreshGattCache(g)) {
                    cacheRefreshed = true
                    Log.i(TAG, "找不到手套服務，清除 GATT 快取後重新探索")
                    scope.launch {
                        delay(600)
                        g.discoverServices()
                    }
                    return
                }
                Log.w(TAG, "找不到服務 ${GloveProtocol.SERVICE_UUID}")
                _state.value = _state.value.copy(status = Status.NO_SERVICE)
                return
            }
            synchronized(lock) { cmdChar = cmd }

            val statusChar = service.getCharacteristic(statusUuid)
            if (statusChar != null && enableNotify(g, statusChar)) {
                // 等 onDescriptorWrite 完成再標成 READY，避免和第一包指令搶 GATT
                return
            }
            _state.value = _state.value.copy(status = Status.READY)
        }

        override fun onDescriptorWrite(g: BluetoothGatt, descriptor: BluetoothGattDescriptor, status: Int) {
            _state.value = _state.value.copy(status = Status.READY)
        }

        override fun onCharacteristicWrite(g: BluetoothGatt, characteristic: BluetoothGattCharacteristic, status: Int) {
            synchronized(lock) {
                writeInFlightSince = 0L
                val next = pending
                pending = null
                if (next != null) writeLocked(next)
            }
        }

        override fun onCharacteristicChanged(g: BluetoothGatt, characteristic: BluetoothGattCharacteristic, value: ByteArray) {
            onStatus(characteristic, value)
        }

        @Deprecated("Android 12 以下使用")
        @Suppress("DEPRECATION")
        override fun onCharacteristicChanged(g: BluetoothGatt, characteristic: BluetoothGattCharacteristic) {
            if (Build.VERSION.SDK_INT < Build.VERSION_CODES.TIRAMISU) onStatus(characteristic, characteristic.value ?: return)
        }
    }

    /** 呼叫隱藏 API BluetoothGatt.refresh() 清除服務快取；不支援時回傳 false。 */
    @SuppressLint("DiscouragedPrivateApi")
    private fun refreshGattCache(g: BluetoothGatt): Boolean = runCatching {
        g.javaClass.getMethod("refresh").invoke(g) as Boolean
    }.getOrDefault(false)

    private fun enableNotify(g: BluetoothGatt, c: BluetoothGattCharacteristic): Boolean {
        if (!g.setCharacteristicNotification(c, true)) return false
        val d = c.getDescriptor(cccdUuid) ?: return false
        val value = BluetoothGattDescriptor.ENABLE_NOTIFICATION_VALUE
        return if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.TIRAMISU) {
            g.writeDescriptor(d, value) == BluetoothStatusCodes.SUCCESS
        } else {
            @Suppress("DEPRECATION")
            run {
                d.value = value
                g.writeDescriptor(d)
            }
        }
    }

    private fun onStatus(c: BluetoothGattCharacteristic, value: ByteArray) {
        if (c.uuid != statusUuid || value.size < 2) return
        val pct = value[1].toInt() and 0xFF
        _battery.value = if (pct == 0xFF) null else pct
    }

    private companion object {
        const val TAG = "BleGloveClient"
        const val RECONNECT_DELAY_MS = 2000L
        const val WRITE_TIMEOUT_MS = 500L
    }
}
