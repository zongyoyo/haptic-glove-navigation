package tw.ncku.hapticglove.nav

import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.flow.asStateFlow
import kotlinx.coroutines.flow.update
import tw.ncku.hapticglove.core.NavEvent

enum class NavSource(val label: String) { MAPS("Google Maps"), SIM("模擬路線") }

data class NavInput(val event: NavEvent, val source: NavSource, val atMillis: Long)

/** 一則 Google Maps 通知的原始內容，給「通知紀錄」畫面調整解析規則用。 */
data class RawMapsNotification(
    val atMillis: Long,
    val isNavigation: Boolean,
    val extrasDump: String,
    val parsed: String,
)

/** 導航資料的集中點：通知監聽與模擬路線都把事件丟進來，GloveController 從這裡讀。 */
object NavHub {
    private val _mode = MutableStateFlow(NavSource.MAPS)
    val mode: StateFlow<NavSource> = _mode.asStateFlow()

    private val _latest = MutableStateFlow<NavInput?>(null)
    val latest: StateFlow<NavInput?> = _latest.asStateFlow()

    private val _listenerConnected = MutableStateFlow(false)
    val listenerConnected: StateFlow<Boolean> = _listenerConnected.asStateFlow()

    private val _rawLog = MutableStateFlow<List<RawMapsNotification>>(emptyList())
    val rawLog: StateFlow<List<RawMapsNotification>> = _rawLog.asStateFlow()

    fun setMode(mode: NavSource) {
        _mode.value = mode
    }

    /** 只有目前選用的來源送來的事件會生效。 */
    fun publish(event: NavEvent, source: NavSource) {
        if (source != _mode.value) return
        _latest.value = NavInput(event, source, System.currentTimeMillis())
    }

    fun setListenerConnected(connected: Boolean) {
        _listenerConnected.value = connected
    }

    fun logRaw(entry: RawMapsNotification) {
        _rawLog.update { (listOf(entry) + it).take(MAX_LOG) }
    }

    fun clearLog() {
        _rawLog.value = emptyList()
    }

    private const val MAX_LOG = 50
}
