package tw.ncku.hapticglove.ui

import android.graphics.SurfaceTexture
import android.media.MediaPlayer
import android.view.Surface
import android.view.TextureView
import androidx.compose.animation.core.Animatable
import androidx.compose.animation.core.FastOutSlowInEasing
import androidx.compose.animation.core.tween
import androidx.compose.foundation.background
import androidx.compose.foundation.clickable
import androidx.compose.foundation.interaction.MutableInteractionSource
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.aspectRatio
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.runtime.Composable
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableFloatStateOf
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.rememberUpdatedState
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.graphics.graphicsLayer
import androidx.compose.ui.viewinterop.AndroidView
import kotlinx.coroutines.delay
import tw.ncku.hapticglove.R

/** 開機動畫的底色（影片外露出的區域）。要和影片背景一致才不會看到色塊。 */
val BootSplashBackground = Color.Black

private const val FADE_MS = 700
private const val TIMEOUT_MS = 8_000L // 影片 6 秒，多留 2 秒緩衝

/**
 * 開機動畫：播放 res/raw/boot_logo.mp4（6 秒、無聲）。
 * - 正常播完：停在最後一格，[FADE_MS] 毫秒淡出，露出下面的主畫面。
 * - 點一下：直接跳過（不淡出）。
 * - 影片讀不到、App 被切到背景、或逾時：直接跳過。
 *
 * 用 TextureView 而不是 VideoView：VideoView 是 SurfaceView，無法套用透明度做淡出。
 *
 * @param onFadeStart 開始淡出時呼叫（用來把狀態列切回主畫面的樣式）。
 */
@Composable
fun BootSplash(onFadeStart: () -> Unit = {}, onFinished: () -> Unit) {
    val finished by rememberUpdatedState(onFinished)
    val fadeStarted by rememberUpdatedState(onFadeStart)
    val alpha = remember { Animatable(1f) }
    var fading by remember { mutableStateOf(false) }
    var aspect by remember { mutableFloatStateOf(1080f / 1920f) }
    val state = remember { object { var done = false; var player: MediaPlayer? = null } }

    fun finishNow() {
        if (state.done) return
        state.done = true
        finished()
    }

    LaunchedEffect(fading) {
        if (!fading) return@LaunchedEffect
        fadeStarted()
        alpha.animateTo(0f, tween(FADE_MS, easing = FastOutSlowInEasing))
        finishNow()
    }
    LaunchedEffect(Unit) {
        delay(TIMEOUT_MS)
        if (!fading) finishNow()
    }

    Box(
        Modifier
            .fillMaxSize()
            .graphicsLayer { this.alpha = alpha.value }
            .background(BootSplashBackground)
            .clickable(interactionSource = remember { MutableInteractionSource() }, indication = null) {
                if (!fading) finishNow()
            },
        contentAlignment = Alignment.Center,
    ) {
        AndroidView(
            modifier = Modifier.aspectRatio(aspect),
            factory = { context ->
                TextureView(context).apply {
                    isOpaque = false // 需要跟著外層一起淡出
                    surfaceTextureListener = object : TextureView.SurfaceTextureListener {
                        override fun onSurfaceTextureAvailable(st: SurfaceTexture, w: Int, h: Int) {
                            val mp = MediaPlayer.create(context, R.raw.boot_logo)
                            if (mp == null) {
                                finishNow()
                                return
                            }
                            state.player = mp
                            mp.setSurface(Surface(st))
                            mp.setVolume(0f, 0f)
                            if (mp.videoWidth > 0 && mp.videoHeight > 0) {
                                aspect = mp.videoWidth.toFloat() / mp.videoHeight
                            }
                            mp.setOnCompletionListener { fading = true } // 停在最後一格開始淡出
                            mp.setOnErrorListener { _, _, _ -> finishNow(); true }
                            mp.start()
                        }

                        override fun onSurfaceTextureSizeChanged(st: SurfaceTexture, w: Int, h: Int) {}

                        override fun onSurfaceTextureDestroyed(st: SurfaceTexture): Boolean {
                            state.player?.release()
                            state.player = null
                            if (!fading) finishNow() // 例如播放中被切到背景
                            return true
                        }

                        override fun onSurfaceTextureUpdated(st: SurfaceTexture) {}
                    }
                }
            },
            onRelease = {
                state.player?.release()
                state.player = null
            },
        )
    }
}
