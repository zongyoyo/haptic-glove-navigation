package tw.ncku.hapticglove.core

import kotlin.math.roundToInt

/** Google Maps 導航通知裡我們會用到的文字欄位（對應 Notification extras）。 */
data class MapsNotification(
    val title: String? = null,     // android.title
    val text: String? = null,      // android.text
    val bigText: String? = null,   // android.bigText
    val subText: String? = null,   // android.subText，通常是 ETA 與全程剩餘距離，不拿來當轉彎距離
)

/**
 * 解析 Google Maps 導航通知。
 *
 * Google Maps 的通知格式沒有公開規格、也會隨版本與語系改變，所以規則全部集中在這裡：
 * 拿到真機通知紀錄後，只要改這個檔案和對應的測試即可。
 *
 * 規則：
 * - 轉彎距離：依序在 title、text、bigText 找第一個「數字＋單位」；不看 subText（那是全程距離）。
 * - 方向：在 title＋text＋bigText 裡找最早出現的方向關鍵字（同位置取較長的那個，
 *   所以「稍微向左轉」會判成微靠左而不是左轉）。
 * - 抵達、重新規劃路線另外判斷，優先於轉彎。
 */
object GoogleMapsParser {

    const val MAPS_PACKAGE = "com.google.android.apps.maps"

    private val distanceRegex =
        Regex("""(\d+(?:[.,]\d+)?)\s*(公里|公尺|英里|英尺|km|mi|ft|yd|m|米)(?![A-Za-z])""", RegexOption.IGNORE_CASE)

    private val arrivedKeywords = listOf("已抵達", "抵達目的地", "已到達", "you have arrived", "you've arrived", "arrived at")
    private val reroutingKeywords = listOf("重新規劃", "重新計算路線", "rerouting", "recalculating")

    // 關鍵字 → 方向。比對時取最早出現者，同位置取較長者。
    private val directionKeywords: List<Pair<String, Direction>> = listOf(
        // 中文
        "迴轉" to Direction.UTURN,
        "回轉" to Direction.UTURN,
        "圓環" to Direction.ROUNDABOUT,
        "稍微向左" to Direction.SLIGHT_LEFT,
        "稍向左" to Direction.SLIGHT_LEFT,
        "微向左" to Direction.SLIGHT_LEFT,
        "向左前方" to Direction.SLIGHT_LEFT,
        "稍微向右" to Direction.SLIGHT_RIGHT,
        "稍向右" to Direction.SLIGHT_RIGHT,
        "微向右" to Direction.SLIGHT_RIGHT,
        "向右前方" to Direction.SLIGHT_RIGHT,
        "向左急轉" to Direction.SHARP_LEFT,
        "急左轉" to Direction.SHARP_LEFT,
        "大角度左轉" to Direction.SHARP_LEFT,
        "向右急轉" to Direction.SHARP_RIGHT,
        "急右轉" to Direction.SHARP_RIGHT,
        "大角度右轉" to Direction.SHARP_RIGHT,
        "靠左" to Direction.KEEP_LEFT,
        "左側出口" to Direction.KEEP_LEFT,
        "左側車道" to Direction.KEEP_LEFT,
        "靠右" to Direction.KEEP_RIGHT,
        "右側出口" to Direction.KEEP_RIGHT,
        "右側車道" to Direction.KEEP_RIGHT,
        "向左轉" to Direction.LEFT,
        "左轉" to Direction.LEFT,
        "向右轉" to Direction.RIGHT,
        "右轉" to Direction.RIGHT,
        "直行" to Direction.STRAIGHT,
        "繼續行駛" to Direction.STRAIGHT,
        "繼續沿" to Direction.STRAIGHT,
        // English
        "u-turn" to Direction.UTURN,
        "make a u" to Direction.UTURN,
        "roundabout" to Direction.ROUNDABOUT,
        "traffic circle" to Direction.ROUNDABOUT,
        "slight left" to Direction.SLIGHT_LEFT,
        "bear left" to Direction.SLIGHT_LEFT,
        "slight right" to Direction.SLIGHT_RIGHT,
        "bear right" to Direction.SLIGHT_RIGHT,
        "sharp left" to Direction.SHARP_LEFT,
        "sharp right" to Direction.SHARP_RIGHT,
        "keep left" to Direction.KEEP_LEFT,
        "stay left" to Direction.KEEP_LEFT,
        "exit on the left" to Direction.KEEP_LEFT,
        "keep right" to Direction.KEEP_RIGHT,
        "stay right" to Direction.KEEP_RIGHT,
        "exit on the right" to Direction.KEEP_RIGHT,
        "turn left" to Direction.LEFT,
        "turn right" to Direction.RIGHT,
        "continue" to Direction.STRAIGHT,
        "head " to Direction.STRAIGHT,
        "straight" to Direction.STRAIGHT,
    )

    /** 解析一則通知；看不出任何導航資訊時回傳 null（呼叫端保留上一個狀態）。 */
    fun parse(n: MapsNotification): NavEvent? {
        val fields = listOfNotNull(n.title, n.text, n.bigText).map { it.trim() }.filter { it.isNotEmpty() }
        if (fields.isEmpty()) return null
        val joined = fields.joinToString("\n")
        val lower = joined.lowercase()

        if (reroutingKeywords.any { lower.contains(it) }) return NavEvent.Rerouting
        if (arrivedKeywords.any { lower.contains(it) }) return NavEvent.Arrived

        val distance = fields.firstNotNullOfOrNull { parseDistanceMeters(it) }
        val direction = findDirection(lower)

        if (distance == null && direction == null) return null

        val instruction = fields
            .map { distanceRegex.replace(it, "").trim(' ', '·', '-', ',', '，', '後') }
            .filter { it.isNotEmpty() }
            .distinct()
            .joinToString(" ")

        return NavEvent.Maneuver(direction ?: Direction.UNKNOWN, distance, instruction)
    }

    /** 文字中第一個距離，換算成公尺。 */
    fun parseDistanceMeters(s: String): Int? {
        val m = distanceRegex.find(s) ?: return null
        val number = parseNumber(m.groupValues[1]) ?: return null
        val factor = when (m.groupValues[2].lowercase()) {
            "公里", "km" -> 1000.0
            "公尺", "米", "m" -> 1.0
            "英里", "mi" -> 1609.344
            "英尺", "ft" -> 0.3048
            "yd" -> 0.9144
            else -> return null
        }
        return (number * factor).roundToInt()
    }

    // "1,200" → 1200；"1,2" → 1.2（部分語系用逗號當小數點）
    private fun parseNumber(s: String): Double? {
        val normalized = if (Regex("""^\d{1,3},\d{3}$""").matches(s)) s.replace(",", "") else s.replace(',', '.')
        return normalized.toDoubleOrNull()
    }

    private fun findDirection(lower: String): Direction? {
        var best: Pair<Int, Pair<String, Direction>>? = null
        for (entry in directionKeywords) {
            val idx = lower.indexOf(entry.first)
            if (idx < 0) continue
            val cur = best
            if (cur == null || idx < cur.first || (idx == cur.first && entry.first.length > cur.second.first.length)) {
                best = idx to entry
            }
        }
        return best?.second?.second
    }
}
