package tw.ncku.hapticglove.ui

import android.net.Uri
import android.widget.VideoView
import androidx.compose.foundation.background
import androidx.compose.foundation.clickable
import androidx.compose.foundation.interaction.MutableInteractionSource
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.runtime.Composable
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.remember
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.viewinterop.AndroidView
import kotlinx.coroutines.delay
import tw.ncku.hapticglove.R

/** 開機動畫的底色（影片外露出的區域）。要和影片背景一致才不會看到色塊。 */
val BootSplashBackground = Color.Black

/**
 * 開機動畫：播放 res/raw/boot_logo.mp4（6 秒、無聲），播完或點一下就進入 App。
 * 影片讀不到時直接跳過；另有逾時保險，避免卡在開機畫面。
 */
@Composable
fun BootSplash(onFinished: () -> Unit) {
    val finish = remember { var done = false; { if (!done) { done = true; onFinished() } } }

    LaunchedEffect(Unit) {
        delay(8_000) // 影片 6 秒，多留 2 秒緩衝
        finish()
    }

    Box(
        Modifier
            .fillMaxSize()
            .background(BootSplashBackground)
            .clickable(interactionSource = remember { MutableInteractionSource() }, indication = null) { finish() },
        contentAlignment = Alignment.Center,
    ) {
        AndroidView(
            factory = { context ->
                VideoView(context).apply {
                    setVideoURI(Uri.parse("android.resource://${context.packageName}/${R.raw.boot_logo}"))
                    setOnPreparedListener { mp ->
                        mp.setVolume(0f, 0f)
                        start()
                    }
                    setOnCompletionListener { finish() }
                    setOnErrorListener { _, _, _ -> finish(); true }
                }
            },
            onRelease = { it.stopPlayback() },
        )
    }
}
