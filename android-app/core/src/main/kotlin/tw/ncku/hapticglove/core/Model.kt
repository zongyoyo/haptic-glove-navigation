package tw.ncku.hapticglove.core

/** 哪隻手要提示。數值即 BLE 封包裡的 handMask。 */
enum class Hand(val mask: Int) {
    NONE(0), LEFT(1), RIGHT(2), BOTH(3)
}

/**
 * 轉彎方向。code 即 BLE 封包裡的 direction 欄位，韌體端要用同一張表。
 * hand：台灣靠右行駛，迴轉往左，因此 UTURN 給左手。
 */
enum class Direction(val code: Int, val hand: Hand, val label: String, val arrow: String) {
    UNKNOWN(0, Hand.BOTH, "未知", "?"),
    STRAIGHT(1, Hand.BOTH, "直行", "↑"),
    LEFT(2, Hand.LEFT, "左轉", "←"),
    RIGHT(3, Hand.RIGHT, "右轉", "→"),
    SLIGHT_LEFT(4, Hand.LEFT, "微靠左", "↖"),
    SLIGHT_RIGHT(5, Hand.RIGHT, "微靠右", "↗"),
    SHARP_LEFT(6, Hand.LEFT, "大角度左轉", "↙"),
    SHARP_RIGHT(7, Hand.RIGHT, "大角度右轉", "↘"),
    KEEP_LEFT(8, Hand.LEFT, "靠左", "⇖"),
    KEEP_RIGHT(9, Hand.RIGHT, "靠右", "⇗"),
    UTURN(10, Hand.LEFT, "迴轉", "↶"),
    ROUNDABOUT(11, Hand.BOTH, "圓環", "⟳");

    companion object {
        fun fromCode(code: Int): Direction = entries.firstOrNull { it.code == code } ?: UNKNOWN
    }
}

/** 從導航來源（Google Maps 通知或模擬路線）得到的事件。 */
sealed interface NavEvent {
    /** 下一個轉彎點。distanceMeters 為 null 表示通知裡沒有距離。instruction 已去掉距離字樣。 */
    data class Maneuver(
        val direction: Direction,
        val distanceMeters: Int?,
        val instruction: String,
    ) : NavEvent

    /** 抵達目的地。 */
    data object Arrived : NavEvent

    /** 偏離路線、正在重新規劃。 */
    data object Rerouting : NavEvent

    /** 導航結束（通知被移除、模擬停止）。 */
    data object Ended : NavEvent
}
