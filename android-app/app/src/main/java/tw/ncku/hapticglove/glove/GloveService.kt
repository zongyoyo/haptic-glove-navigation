package tw.ncku.hapticglove.glove

import android.app.Notification
import android.app.NotificationChannel
import android.app.NotificationManager
import android.app.PendingIntent
import android.app.Service
import android.content.Intent
import android.content.pm.ServiceInfo
import android.os.Build
import android.os.IBinder
import tw.ncku.hapticglove.MainActivity

/**
 * 前景服務：讓 App 在背景（切到 Google Maps、螢幕關閉）時不被系統收掉，BLE 連線與心跳持續運作。
 * 實際的連線邏輯都在 GloveController，這裡只負責常駐通知。
 */
class GloveService : Service() {

    override fun onBind(intent: Intent?): IBinder? = null

    override fun onStartCommand(intent: Intent?, flags: Int, startId: Int): Int {
        val nm = getSystemService(NotificationManager::class.java)
        nm.createNotificationChannel(
            NotificationChannel(CHANNEL_ID, "手套連線", NotificationManager.IMPORTANCE_LOW)
        )
        val open = PendingIntent.getActivity(
            this, 0, Intent(this, MainActivity::class.java), PendingIntent.FLAG_IMMUTABLE,
        )
        val notification = Notification.Builder(this, CHANNEL_ID)
            .setContentTitle("觸覺手套導航運作中")
            .setContentText("正在把導航提示傳到手套")
            .setSmallIcon(android.R.drawable.stat_sys_data_bluetooth)
            .setContentIntent(open)
            .setOngoing(true)
            .build()

        if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.Q) {
            startForeground(NOTIFICATION_ID, notification, ServiceInfo.FOREGROUND_SERVICE_TYPE_CONNECTED_DEVICE)
        } else {
            startForeground(NOTIFICATION_ID, notification)
        }
        // 程序被系統殺掉後不自動重啟：重啟後連線狀態已遺失，留著通知只會誤導使用者
        return START_NOT_STICKY
    }

    private companion object {
        const val CHANNEL_ID = "glove_connection"
        const val NOTIFICATION_ID = 1
    }
}
