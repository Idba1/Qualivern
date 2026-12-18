package com.qualivern.app

import android.os.Build
import androidx.compose.foundation.isSystemInDarkTheme
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.material3.*
import androidx.compose.runtime.*
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.graphics.colorspace.ColorSpaces
import androidx.compose.ui.graphics.luminance
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.text.TextStyle
import androidx.compose.ui.text.font.FontWeight.Companion.Medium
import androidx.compose.ui.text.font.FontWeight.Companion.SemiBold
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp

data class Accent(val light: Color, val dark: Color, val tint: Color, val nightTint: Color) {
    fun base(night: Boolean) = if (night) dark else light
}

val presets = linkedMapOf(
    "indigo" to Accent(Color(0xFF3730A3), Color(0xFFA5B4FC), Color(0xFFF0F2F8), Color(0xFF1A2239)),
    "blue" to Accent(Color(0xFF1D4ED8), Color(0xFF93C5FD), Color(0xFFEFF3FB), Color(0xFF182339)),
    "teal" to Accent(Color(0xFF0F766E), Color(0xFF5EEAD4), Color(0xFFEFF5F6), Color(0xFF152636)),
    "forest" to Accent(Color(0xFF166534), Color(0xFF86EFAC), Color(0xFFEFF4F4), Color(0xFF172633)),
    "plum" to Accent(Color(0xFF7E22CE), Color(0xFFD8B4FE), Color(0xFFF3F1FA), Color(0xFF1D2239)),
    "rose" to Accent(Color(0xFF9F1239), Color(0xFFFDA4AF), Color(0xFFF4F1F4), Color(0xFF202133)),
    "amber" to Accent(Color(0xFF92400E), Color(0xFFFCD34D), Color(0xFFF4F3F2), Color(0xFF20242C)),
    "slate" to Accent(Color(0xFF334155), Color(0xFFCBD5E1), Color(0xFFF0F3F5), Color(0xFF1C2437)),
)

data class StatusColors(
    val pass: Color, val fail: Color, val warning: Color, val pending: Color, val validation: Color,
)

data class ThemeTokens(val scheme: ColorScheme, val status: StatusColors, val fallback: Boolean)

val LocalStatus = staticCompositionLocalOf<StatusColors> { error("Missing workspace theme") }

private fun contrast(a: Color, b: Color): Float {
    val first = a.luminance()
    val second = b.luminance()
    return (maxOf(first, second) + .05f) / (minOf(first, second) + .05f)
}

private fun tint(accent: Color, canvas: Color, amount: Float) = Color(
    canvas.red + (accent.red - canvas.red) * amount,
    canvas.green + (accent.green - canvas.green) * amount,
    canvas.blue + (accent.blue - canvas.blue) * amount,
)

fun Appearance.night(systemDark: Boolean) = mode == "dark" || (mode == "system" && systemDark)

fun Appearance.resolve(night: Boolean, device: Color?): ThemeTokens {
    val card = if (night) Color(0xFF182235) else Color.White
    val canvas = if (night) Color(0xFF0F172A) else Color(0xFFF8FAFC)
    val text = if (night) Color(0xFFF8FAFC) else Color(0xFF0F172A)
    val muted = if (night) Color(0xFFCBD5E1) else Color(0xFF475569)
    val subtle = if (night) Color(0xFF243248) else Color(0xFFF1F5F9)
    val border = if (night) Color(0xFF94A3B8) else Color(0xFF64748B)
    val divider = if (night) Color(0xFF334155) else Color(0xFFE2E8F0)
    val onPrimary = if (night) Color(0xFF0F172A) else Color.White
    val status = if (night) StatusColors(
        Color(0xFF86EFAC), Color(0xFFFDA4AF), Color(0xFFFCD34D), muted, Color(0xFFFCA5A5),
    ) else StatusColors(Color(0xFF14532D), Color(0xFFBA1A1A), Color(0xFF92400E), muted, Color(0xFF93000A))

    val preset = presets[accent] ?: presets.getValue("indigo")
    val dynamic = device?.convert(ColorSpaces.Srgb)?.takeIf { candidate ->
        if (!deviceColor || candidate.alpha != 1f) return@takeIf false
        val foregrounds = listOf(text, candidate, muted, status.pass, status.fail, status.warning, status.validation)
        val backgrounds = listOf(canvas, card, subtle, tint(candidate, canvas, if (night) .07f else .04f))
        contrast(candidate, onPrimary) >= 4.5f && backgrounds.all { bg ->
            contrast(border, bg) >= 3f && foregrounds.all { contrast(it, bg) >= 4.5f }
        }
    }
    val primary = dynamic ?: preset.base(night)
    val softTint = if (dynamic != null) tint(dynamic, canvas, if (night) .07f else .04f)
        else if (night) preset.nightTint else preset.tint
    val page = when (background) {
        "soft_tint" -> softTint
        "minimal" -> card
        else -> canvas
    }
    val base = if (night) darkColorScheme() else lightColorScheme()
    return ThemeTokens(
        base.copy(
            primary = primary, onPrimary = onPrimary, secondary = muted,
            primaryContainer = softTint, onPrimaryContainer = primary,
            surface = card, onSurface = text, background = page, onBackground = text,
            surfaceVariant = subtle, onSurfaceVariant = muted, surfaceContainer = card,
            surfaceContainerHigh = card, surfaceContainerHighest = subtle,
            secondaryContainer = softTint, onSecondaryContainer = primary,
            outline = border, outlineVariant = divider, error = status.validation, surfaceTint = card,
        ),
        status, deviceColor && dynamic == null,
    )
}

@Composable
fun rememberTheme(preference: Appearance): ThemeTokens {
    val night = preference.night(isSystemInDarkTheme())
    val context = LocalContext.current
    val dynamic = if (preference.deviceColor && Build.VERSION.SDK_INT >= 31) {
        if (night) dynamicDarkColorScheme(context).primary else dynamicLightColorScheme(context).primary
    } else null
    return remember(preference, night, dynamic) { preference.resolve(night, dynamic) }
}

private val typography = Typography(
    headlineMedium = TextStyle(fontSize = 28.sp, lineHeight = 36.sp, fontWeight = androidx.compose.ui.text.font.FontWeight.Bold),
    headlineSmall = TextStyle(fontSize = 24.sp, lineHeight = 32.sp, fontWeight = SemiBold),
    titleLarge = TextStyle(fontSize = 18.sp, lineHeight = 24.sp, fontWeight = SemiBold),
    titleMedium = TextStyle(fontSize = 15.sp, lineHeight = 20.sp, fontWeight = SemiBold),
    titleSmall = TextStyle(fontSize = 14.sp, lineHeight = 20.sp, fontWeight = SemiBold),
    bodyLarge = TextStyle(fontSize = 16.sp, lineHeight = 24.sp),
    bodyMedium = TextStyle(fontSize = 14.sp, lineHeight = 20.sp),
    bodySmall = TextStyle(fontSize = 13.sp, lineHeight = 18.sp),
    labelLarge = TextStyle(fontSize = 13.sp, lineHeight = 18.sp, fontWeight = Medium),
    labelMedium = TextStyle(fontSize = 12.sp, lineHeight = 16.sp, fontWeight = Medium),
)

@Composable
fun QualivernTheme(tokens: ThemeTokens, content: @Composable () -> Unit) {
    CompositionLocalProvider(LocalStatus provides tokens.status) {
        MaterialTheme(
            colorScheme = tokens.scheme,
            typography = typography,
            shapes = Shapes(
                extraSmall = RoundedCornerShape(4.dp), small = RoundedCornerShape(6.dp),
                medium = RoundedCornerShape(8.dp), large = RoundedCornerShape(12.dp),
            ),
            content = content,
        )
    }
}
