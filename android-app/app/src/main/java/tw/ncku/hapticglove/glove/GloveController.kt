package tw.ncku.hapticglove.glove

import android.annotation.SuppressLint
import android.content.Context
import android.content.Intent
import android.os.SystemClock
import kotlinx.coroutines.CoroutineScope
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.Job
import kotlinx.coroutines.SupervisorJob
import kotlinx.coroutines.delay
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.flow.asStateFlow
import kotlinx.coroutines.flow.filterNotNull
import kotlinx.coroutines.isActive
import kotlinx.coroutines.launch
import tw.ncku.hapticglove.core.CueEngine
import tw.ncku.hapticglove.core.CueStage
import tw.ncku.hapticglove.core.Direction
import tw.ncku.hapticglove.core.GloveCommand
import tw.ncku.hapticglove.core.GloveProtocol
import tw.ncku.hapticglove.core.Hand
import tw.ncku.hapticglove.core.NavEvent
import tw.ncku.hapticglove.core.SimRoute
import tw.ncku.hapticglove.nav.NavHub
import tw.ncku.hapticglove.nav.NavSource

/**
 * App 的核心流程：NavHub 的導航事件 → CueEngine 算出提示階段 → 編成封包 → BLE 送到左手手套。
 * 另外每秒重送一次目前狀態當心跳，讓韌體在手機斷線時能自己停止提示。
 */
@SuppressLint("StaticFieldLeak") // 只保存 applicationContext，不會洩漏 Activity
object GloveController {

    private val scope = CoroutineScope(SupervisorJob() + Dispatchers.Main.immediate)
    private lateinit var appContext: Context

    lateinit var ble: BleGloveClient
        private set
    lateinit var scanner: GloveScanner
        private set

    private val engine = CueEngine()

    private val _command = MutableStateFlow(GloveCommand.IDLE)
    /** 目前送給手套的指令（含測試指令）。 */
    val command: StateFlow<GloveCommand> = _command.asStateFlow()

    private val _lastPacket = MutableStateFlow("")
    val lastPacket: StateFlow<String> = _lastPacket.asStateFlow()

    private val _simRunning = MutableStateFlow(false)
    val simRunning: StateFlow<Boolean> = _simRunning.asStateFlow()

    private val _simSpeedKmh = MutableStateFlow(30f)
    val simSpeedKmh: StateFlow<Float> = _simSpeedKmh.asStateFlow()

    private var seq = 0
    private var simJob: Job? = null
    /** 模擬偏離持續到這個時間點（elapsedRealtime）；期間模擬路線暫停。 */
    private var simOffRouteUntil = 0L
    private var manual: GloveCommand? = null
    private var manualUntil = 0L
    private var testManeuverId = 200

    fun init(context: Context) {
        if (::appContext.isInitialized) return
        appContext = context.applicationContext
        ble = BleGloveClient(appContext, scope)
        scanner = GloveScanner(appContext, scope)

        scope.launch {
            NavHub.latest.filterNotNull().collect { input ->
                engine.onEvent(input.event)
                sendNow()
            }
        }
        scope.launch {
            while (isActive) {
                delay(GloveProtocol.HEARTBEAT_MS)
                sendNow()
            }
        }
    }

    // ---- 連線 ----

    fun connect(address: String) {
        prefs().edit().putString(KEY_LAST_ADDRESS, address).apply()
        appContext.startForegroundService(Intent(appContext, GloveService::class.java))
        ble.connect(address)
    }

    fun disconnect() {
        ble.disconnect()
        appContext.stopService(Intent(appContext, GloveService::class.java))
    }

    val lastAddress: String? get() = prefs().getString(KEY_LAST_ADDRESS, null)

    // ---- 資料來源 ----

    fun useMaps() {
        stopSim()
        NavHub.setMode(NavSource.MAPS)
        engine.reset()
        sendNow()
    }

    fun setSimSpeed(kmh: Float) {
        _simSpeedKmh.value = kmh
    }

    fun startSim() {
        simJob?.cancel()
        NavHub.setMode(NavSource.SIM)
        engine.reset()
        val route = SimRoute.demo(_simSpeedKmh.value.toDouble())
        _simRunning.value = true
        simOffRouteUntil = 0L
        simJob = scope.launch {
            val start = SystemClock.elapsedRealtime()
            var last = start
            var pausedMs = 0L
            while (isActive) {
                val now = SystemClock.elapsedRealtime()
                val dt = now - last
                last = now
                if (now < simOffRouteUntil) {
                    // 偏離中：路線時間暫停、不送新的轉彎，讓手套完整播完偏離提示（心跳會持續重送偏離狀態）
                    pausedMs += dt
                    delay(SIM_TICK_MS)
                    continue
                }
                val event = route.eventAt(now - start - pausedMs)
                NavHub.publish(event, NavSource.SIM)
                if (event == NavEvent.Arrived) {
                    delay(4000)
                    NavHub.publish(NavEvent.Ended, NavSource.SIM)
                    break
                }
                delay(SIM_TICK_MS)
            }
            _simRunning.value = false
        }
    }

    fun stopSim() {
        if (simJob?.isActive == true) {
            simJob?.cancel()
            NavHub.publish(NavEvent.Ended, NavSource.SIM)
        }
        _simRunning.value = false
    }

    /**
     * 模擬偏離路線（只在模擬進行中有效）：維持偏離狀態 [SIM_OFF_ROUTE_MS]，
     * 像 Google Maps 重新規劃路線需要幾秒，之後從原本的位置繼續路線。
     */
    fun simulateOffRoute() {
        if (simJob?.isActive != true) return
        simOffRouteUntil = SystemClock.elapsedRealtime() + SIM_OFF_ROUTE_MS
        NavHub.publish(NavEvent.Rerouting, NavSource.SIM)
    }

    // ---- 震動測試 ----

    /** 直接送某個階段給指定的手，4 秒後回到導航狀態。給韌體調震動節奏用。 */
    fun test(stage: CueStage, hand: Hand) {
        val direction = when (hand) {
            Hand.LEFT -> Direction.LEFT
            Hand.RIGHT -> Direction.RIGHT
            else -> Direction.STRAIGHT
        }
        val distance = when (stage) {
            CueStage.PREVIEW -> 400
            CueStage.APPROACH -> 120
            CueStage.NEXT_TURN -> 30
            else -> null
        }
        testManeuverId = if (testManeuverId >= 255) 200 else testManeuverId + 1
        manual = GloveCommand(stage, direction, distance, hand, testManeuverId)
        manualUntil = SystemClock.elapsedRealtime() + TEST_HOLD_MS
        sendNow()
    }

    private fun sendNow() {
        val now = SystemClock.elapsedRealtime()
        val cmd = manual?.takeIf { now < manualUntil } ?: engine.current.also { manual = null }
        _command.value = cmd
        val packet = GloveProtocol.encode(cmd, seq)
        seq = (seq + 1) and 0xFF
        _lastPacket.value = GloveProtocol.toHex(packet)
        ble.send(packet)
    }

    private fun prefs() = appContext.getSharedPreferences("glove", Context.MODE_PRIVATE)

    private const val KEY_LAST_ADDRESS = "last_address"
    private const val SIM_TICK_MS = 500L
    private const val SIM_OFF_ROUTE_MS = 3000L
    private const val TEST_HOLD_MS = 4000L
}
