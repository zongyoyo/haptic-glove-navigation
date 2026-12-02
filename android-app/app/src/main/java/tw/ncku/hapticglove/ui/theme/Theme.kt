package tw.ncku.hapticglove.ui.theme

import androidx.compose.foundation.isSystemInDarkTheme
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.Shapes
import androidx.compose.material3.Typography
import androidx.compose.material3.darkColorScheme
import androidx.compose.material3.lightColorScheme
import androidx.compose.runtime.Composable
import androidx.compose.runtime.Immutable
import androidx.compose.runtime.staticCompositionLocalOf
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.text.TextStyle
import androidx.compose.ui.text.font.FontFamily
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import tw.ncku.hapticglove.core.CueStage

/** 品牌色：沿用提案簡報（墨黑＋琥珀橘＋米白＋深棕）。 */
object Brand {
    val Ink = Color(0xFF1B1E22)
    val InkSoft = Color(0xFF2A2E34)
    val Amber = Color(0xFFF2A31B)
    val AmberDeep = Color(0xFF9A5300)
    val AmberTint = Color(0xFFFCE6BE)
    val Cream = Color(0xFFF2F0EB)
    val Paper = Color(0xFFFAF8F3)
    val Line = Color(0xFFDDD8CE)
    val Muted = Color(0xFF6B6760)

    // 提示階段的訊號色（簡報「導航輔助提示」上方色條）
    val SignalYellow = Color(0xFFF2C230)
    val SignalGreen = Color(0xFF34A05A)
    val SignalRed = Color(0xFFD64545)
    val SignalIdle = Color(0xFF8A867E)
    val SignalBlue = Color(0xFF3C78FF)
    val SignalOrange = Color(0xFFFF7A1A)
    /** 白燈在米白底上看不到，用淺灰代表 */
    val SignalWhite = Color(0xFFD3CEC4)
}

/** 依提示階段取訊號色。 */
fun CueStage.signalColor(): Color = when (this) {
    CueStage.PREVIEW, CueStage.APPROACH -> Brand.SignalYellow
    CueStage.NEXT_TURN, CueStage.ARRIVED -> Brand.SignalGreen
    CueStage.OFF_ROUTE -> Brand.SignalRed
    CueStage.IDLE -> Brand.SignalIdle
}

/** Material 色票以外、App 自己用的顏色。 */
@Immutable
data class ExtraColors(
    val heroBackground: Color,
    val heroContent: Color,
    val heroMuted: Color,
    val eyebrow: Color,
    val cardBorder: Color,
    val muted: Color,
)

private val LightExtra = ExtraColors(
    heroBackground = Brand.Ink,
    heroContent = Color(0xFFF7F4EE),
    heroMuted = Color(0xFFA9A49B),
    eyebrow = Brand.AmberDeep,
    cardBorder = Brand.Line,
    muted = Brand.Muted,
)

private val DarkExtra = ExtraColors(
    heroBackground = Color(0xFF0F1113),
    heroContent = Color(0xFFF7F4EE),
    heroMuted = Color(0xFF9A958C),
    eyebrow = Brand.Amber,
    cardBorder = Color(0xFF33373D),
    muted = Color(0xFFA9A49B),
)

val LocalExtraColors = staticCompositionLocalOf { LightExtra }

private val LightScheme = lightColorScheme(
    primary = Brand.Amber,
    onPrimary = Brand.Ink,
    primaryContainer = Brand.AmberTint,
    onPrimaryContainer = Brand.AmberDeep,
    secondary = Brand.AmberDeep,
    onSecondary = Color.White,
    secondaryContainer = Brand.AmberTint,
    onSecondaryContainer = Brand.AmberDeep,
    background = Brand.Cream,
    onBackground = Brand.Ink,
    surface = Brand.Cream,
    onSurface = Brand.Ink,
    surfaceVariant = Color(0xFFE8E4DC),
    onSurfaceVariant = Brand.Muted,
    surfaceContainerLowest = Color.White,
    surfaceContainerLow = Brand.Paper,
    surfaceContainer = Brand.Paper,
    surfaceContainerHigh = Color(0xFFF0ECE4),
    surfaceContainerHighest = Color(0xFFE8E4DC),
    outline = Color(0xFFB9B3A8),
    outlineVariant = Brand.Line,
    inverseSurface = Brand.Ink,
    inverseOnSurface = Brand.Cream,
    error = Brand.SignalRed,
)

private val DarkScheme = darkColorScheme(
    primary = Brand.Amber,
    onPrimary = Brand.Ink,
    primaryContainer = Color(0xFF4A3410),
    onPrimaryContainer = Brand.AmberTint,
    secondary = Brand.Amber,
    onSecondary = Brand.Ink,
    secondaryContainer = Color(0xFF3A2C14),
    onSecondaryContainer = Brand.AmberTint,
    background = Color(0xFF15171A),
    onBackground = Color(0xFFEDE9E2),
    surface = Color(0xFF15171A),
    onSurface = Color(0xFFEDE9E2),
    surfaceVariant = Color(0xFF2A2E34),
    onSurfaceVariant = Color(0xFFA9A49B),
    surfaceContainerLowest = Color(0xFF101214),
    surfaceContainerLow = Color(0xFF1C1F23),
    surfaceContainer = Color(0xFF1F2226),
    surfaceContainerHigh = Color(0xFF262A2F),
    surfaceContainerHighest = Color(0xFF2E3238),
    outline = Color(0xFF5A5E64),
    outlineVariant = Color(0xFF33373D),
    inverseSurface = Color(0xFFEDE9E2),
    inverseOnSurface = Brand.Ink,
    error = Color(0xFFEF6B6B),
)

private val base = Typography()

private val AppTypography = Typography(
    displayLarge = base.displayLarge.copy(fontWeight = FontWeight.Black, letterSpacing = (-1).sp),
    displayMedium = base.displayMedium.copy(fontWeight = FontWeight.Black, letterSpacing = (-0.5).sp),
    headlineLarge = base.headlineLarge.copy(fontWeight = FontWeight.Black),
    headlineMedium = base.headlineMedium.copy(fontWeight = FontWeight.Black),
    headlineSmall = base.headlineSmall.copy(fontWeight = FontWeight.Bold),
    titleLarge = base.titleLarge.copy(fontWeight = FontWeight.Bold),
    titleMedium = base.titleMedium.copy(fontWeight = FontWeight.Bold),
    titleSmall = base.titleSmall.copy(fontWeight = FontWeight.SemiBold),
    bodyLarge = base.bodyLarge.copy(lineHeight = 26.sp),
    bodyMedium = base.bodyMedium.copy(lineHeight = 22.sp),
    labelLarge = base.labelLarge.copy(fontWeight = FontWeight.Bold),
)

/** 簡報風格的小標（例如「03 功能一」）：小字、粗體、加字距。 */
val EyebrowStyle = TextStyle(fontSize = 12.sp, fontWeight = FontWeight.Bold, letterSpacing = 2.sp)

/** 大數字（距離、步驟編號）。 */
val NumeralStyle = TextStyle(fontFamily = FontFamily.SansSerif, fontWeight = FontWeight.Black)

private val AppShapes = Shapes(
    extraSmall = RoundedCornerShape(6.dp),
    small = RoundedCornerShape(10.dp),
    medium = RoundedCornerShape(16.dp),
    large = RoundedCornerShape(22.dp),
    extraLarge = RoundedCornerShape(28.dp),
)

@Composable
fun HapticGloveTheme(darkTheme: Boolean = isSystemInDarkTheme(), content: @Composable () -> Unit) {
    androidx.compose.runtime.CompositionLocalProvider(
        LocalExtraColors provides if (darkTheme) DarkExtra else LightExtra,
    ) {
        MaterialTheme(
            colorScheme = if (darkTheme) DarkScheme else LightScheme,
            typography = AppTypography,
            shapes = AppShapes,
            content = content,
        )
    }
}

object AppTheme {
    val extra: ExtraColors
        @Composable get() = LocalExtraColors.current
}
