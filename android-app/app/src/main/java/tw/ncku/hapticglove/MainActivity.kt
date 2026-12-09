package tw.ncku.hapticglove

import android.graphics.Color
import android.os.Bundle
import androidx.activity.ComponentActivity
import androidx.activity.SystemBarStyle
import androidx.activity.compose.setContent
import androidx.activity.enableEdgeToEdge
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.saveable.rememberSaveable
import androidx.compose.runtime.setValue
import androidx.compose.ui.Modifier
import tw.ncku.hapticglove.ui.AppRoot
import tw.ncku.hapticglove.ui.BootSplash
import tw.ncku.hapticglove.ui.theme.HapticGloveTheme

class MainActivity : ComponentActivity() {
    override fun onCreate(savedInstanceState: Bundle?) {
        val firstLaunch = savedInstanceState == null
        applySystemBars(splash = firstLaunch)
        super.onCreate(savedInstanceState)
        setContent {
            HapticGloveTheme {
                // 開機動畫只在冷啟動播一次；旋轉螢幕等重建畫面時不重播
                var showSplash by rememberSaveable { mutableStateOf(firstLaunch) }
                LaunchedEffect(showSplash) { applySystemBars(splash = showSplash) }
                // 主畫面一直在下面，開機動畫疊在上面；動畫淡出時就會露出主畫面
                Box(Modifier.fillMaxSize()) {
                    AppRoot()
                    if (showSplash) {
                        BootSplash(
                            onFadeStart = { applySystemBars(splash = false) },
                            onFinished = { showSplash = false },
                        )
                    }
                }
            }
        }
    }

    /** 開機動畫是黑底，狀態列圖示用白色；之後跟著系統淺色／深色設定。 */
    private fun applySystemBars(splash: Boolean) {
        if (splash) {
            val dark = SystemBarStyle.dark(Color.TRANSPARENT)
            enableEdgeToEdge(statusBarStyle = dark, navigationBarStyle = dark)
        } else {
            enableEdgeToEdge()
        }
    }
}
