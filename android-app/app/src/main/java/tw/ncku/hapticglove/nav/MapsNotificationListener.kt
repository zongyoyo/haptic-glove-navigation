package tw.ncku.hapticglove.nav

import android.app.Notification
import android.service.notification.NotificationListenerService
import android.service.notification.StatusBarNotification
import tw.ncku.hapticglove.core.GoogleMapsParser
import tw.ncku.hapticglove.core.MapsNotification
import tw.ncku.hapticglove.core.NavEvent

/**
 * 監聽 Google Maps 的導航通知（提案中的 NotificationListenerService 做法）。
 * 解析規則在 core 模組的 GoogleMapsParser；這裡只負責把通知轉成純文字欄位。
 */
class MapsNotificationListener : NotificationListenerService() {

    override fun onListenerConnected() {
        NavHub.setListenerConnected(true)
        // 開啟 App 前就已經在導航的話，先讀一次目前的通知
        runCatching { activeNotifications }.getOrNull()
            ?.filter { it.packageName == GoogleMapsParser.MAPS_PACKAGE }
            ?.forEach(::handle)
    }

    override fun onListenerDisconnected() {
        NavHub.setListenerConnected(false)
    }

    override fun onNotificationPosted(sbn: StatusBarNotification) {
        if (sbn.packageName == GoogleMapsParser.MAPS_PACKAGE) handle(sbn)
    }

    override fun onNotificationRemoved(sbn: StatusBarNotification) {
        if (sbn.packageName == GoogleMapsParser.MAPS_PACKAGE && isNavigation(sbn.notification)) {
            NavHub.publish(NavEvent.Ended, NavSource.MAPS)
        }
    }

    private fun handle(sbn: StatusBarNotification) {
        val n = sbn.notification
        val extras = n.extras
        fun text(key: String) = extras.getCharSequence(key)?.toString()

        val maps = MapsNotification(
            title = text(Notification.EXTRA_TITLE) ?: text(Notification.EXTRA_TITLE_BIG),
            text = text(Notification.EXTRA_TEXT),
            bigText = text(Notification.EXTRA_BIG_TEXT),
            subText = text(Notification.EXTRA_SUB_TEXT),
        )
        val nav = isNavigation(n)
        val event = if (nav) GoogleMapsParser.parse(maps) else null

        NavHub.logRaw(
            RawMapsNotification(
                atMillis = sbn.postTime,
                isNavigation = nav,
                extrasDump = dumpExtras(n),
                parsed = event?.toString() ?: "（未解析）",
            )
        )
        if (event != null) NavHub.publish(event, NavSource.MAPS)
    }

    private fun isNavigation(n: Notification): Boolean =
        n.category == "navigation" || // Notification.CATEGORY_NAVIGATION（API 28 才有常數，字串本身各版本通用）
            (n.flags and Notification.FLAG_ONGOING_EVENT) != 0

    /** 把所有文字類 extras 列出來，方便對照真機通知內容調整解析規則。 */
    private fun dumpExtras(n: Notification): String = buildString {
        append("category=").append(n.category).append(" channel=").append(n.channelId)
        append(" ongoing=").append((n.flags and Notification.FLAG_ONGOING_EVENT) != 0).append('\n')
        val extras = n.extras
        for (key in extras.keySet().sorted()) {
            @Suppress("DEPRECATION")
            val v = extras.get(key)
            when (v) {
                is CharSequence -> append(key).append(" = ").append(v).append('\n')
                is Array<*> -> if (v.isArrayOf<CharSequence>()) {
                    append(key).append(" = ").append(v.joinToString(" | ")).append('\n')
                }
            }
        }
    }
}
