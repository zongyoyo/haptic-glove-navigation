package tw.ncku.hapticglove.ui

import android.graphics.Bitmap
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.Surface
import androidx.compose.runtime.Composable
import androidx.compose.ui.Modifier
import androidx.compose.ui.graphics.asAndroidBitmap
import androidx.compose.ui.test.captureToImage
import androidx.compose.ui.test.junit4.v2.createComposeRule
import androidx.compose.ui.test.onRoot
import org.junit.Rule
import org.junit.Test
import org.junit.runner.RunWith
import org.robolectric.RobolectricTestRunner
import org.robolectric.annotation.Config
import org.robolectric.annotation.GraphicsMode
import tw.ncku.hapticglove.core.CueStage
import tw.ncku.hapticglove.core.Direction
import tw.ncku.hapticglove.core.GloveCommand
import tw.ncku.hapticglove.core.Hand
import tw.ncku.hapticglove.glove.BleGloveClient
import tw.ncku.hapticglove.nav.NavSource
import tw.ncku.hapticglove.ui.screens.AboutScreen
import tw.ncku.hapticglove.ui.screens.GloveScreen
import tw.ncku.hapticglove.ui.screens.HelpScreen
import tw.ncku.hapticglove.ui.screens.HomeActions
import tw.ncku.hapticglove.ui.screens.HomeScreen
import tw.ncku.hapticglove.ui.screens.HomeUiState
import tw.ncku.hapticglove.ui.screens.TestScreen
import tw.ncku.hapticglove.ui.theme.HapticGloveTheme
import java.io.File

/**
 * 畫面截圖：在電腦上用 Robolectric 畫出各頁，存到 app/build/screenshots/，方便檢查版面與美術。
 *   .\gradlew.bat :app:testDebugUnitTest --tests "*ScreenshotTest*"
 */
@RunWith(RobolectricTestRunner::class)
@GraphicsMode(GraphicsMode.Mode.NATIVE)
@Config(sdk = [36], qualifiers = "w392dp-h860dp-xhdpi")
class ScreenshotTest {

    @get:Rule
    val rule = createComposeRule()

    private val ready = BleGloveClient.ConnState(BleGloveClient.Status.READY, "AA:BB:CC:DD:EE:01", "HapticGlove-L")

    private fun shot(name: String, dark: Boolean = false, content: @Composable () -> Unit) {
        rule.setContent {
            HapticGloveTheme(darkTheme = dark) {
                // 跟 App 裡的 Scaffold 一樣提供背景色與文字色
                Surface(Modifier.fillMaxSize(), color = MaterialTheme.colorScheme.background) { content() }
            }
        }
        rule.waitForIdle()
        val bitmap = rule.onRoot().captureToImage().asAndroidBitmap()
        val dir = File("build/screenshots").apply { mkdirs() }
        File(dir, "$name.png").outputStream().use { bitmap.compress(Bitmap.CompressFormat.PNG, 100, it) }
    }

    @Test fun home_active() = shot("01_home_active") {
        HomeScreen(
            HomeUiState(
                command = GloveCommand(CueStage.APPROACH, Direction.RIGHT, 120, Hand.RIGHT, 3),
                connection = ready, battery = 78, showFirstUseTip = true,
            ),
            HomeActions(),
        )
    }

    @Test fun home_setup_sim() = shot("02_home_setup_sim") {
        HomeScreen(
            HomeUiState(mode = NavSource.SIM, permissionsOk = false, notificationAccessOk = false),
            HomeActions(),
        )
    }

    @Test fun home_dark() = shot("03_home_dark", dark = true) {
        HomeScreen(
            HomeUiState(
                command = GloveCommand(CueStage.NEXT_TURN, Direction.UTURN, 40, Hand.LEFT, 4),
                mode = NavSource.SIM, connection = ready, battery = 15, simRunning = true,
            ),
            HomeActions(),
        )
    }

    @Test fun drawer() = shot("04_drawer") { AppRoot(initialDrawerOpen = true) }

    @Config(qualifiers = "w392dp-h3400dp-xhdpi")
    @Test fun help() = shot("05_help") { HelpScreen(onOpen = {}) }

    @Config(qualifiers = "w392dp-h1900dp-xhdpi")
    @Test fun test_screen() = shot("06_test") { TestScreen(connected = false) }

    @Config(qualifiers = "w392dp-h1900dp-xhdpi")
    @Test fun test_screen_dark() = shot("06b_test_dark", dark = true) { TestScreen(connected = true) }

    @Test fun glove() = shot("07_glove") {
        GloveScreen(connection = ready, battery = 78, lastPacket = "01 2A 02 03 78 00 02 03", lastAddress = ready.address)
    }

    @Config(qualifiers = "w392dp-h1100dp-xhdpi")
    @Test fun about() = shot("08_about") { AboutScreen() }
}
