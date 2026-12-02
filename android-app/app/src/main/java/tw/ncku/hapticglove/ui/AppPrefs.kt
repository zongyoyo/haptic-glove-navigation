package tw.ncku.hapticglove.ui

import android.content.Context

/** UI 用的小設定。 */
object AppPrefs {
    private fun prefs(context: Context) = context.getSharedPreferences("ui", Context.MODE_PRIVATE)

    /** 使用者看過使用說明了沒（沒看過時首頁顯示提示卡）。 */
    fun helpSeen(context: Context): Boolean = prefs(context).getBoolean("help_seen", false)

    fun setHelpSeen(context: Context) {
        prefs(context).edit().putBoolean("help_seen", true).apply()
    }
}
