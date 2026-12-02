package tw.ncku.hapticglove

import android.os.Bundle
import androidx.activity.ComponentActivity
import androidx.activity.compose.setContent
import androidx.activity.enableEdgeToEdge
import tw.ncku.hapticglove.ui.AppRoot
import tw.ncku.hapticglove.ui.theme.HapticGloveTheme

class MainActivity : ComponentActivity() {
    override fun onCreate(savedInstanceState: Bundle?) {
        enableEdgeToEdge()
        super.onCreate(savedInstanceState)
        setContent {
            HapticGloveTheme {
                AppRoot()
            }
        }
    }
}
