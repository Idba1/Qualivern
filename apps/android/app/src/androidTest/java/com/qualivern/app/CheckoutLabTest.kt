package com.qualivern.app

import android.graphics.Bitmap
import android.os.Bundle
import android.util.Base64
import androidx.compose.material3.Button
import androidx.compose.material3.Text
import androidx.compose.runtime.mutableStateOf
import androidx.compose.ui.graphics.asAndroidBitmap
import androidx.compose.ui.test.captureToImage
import androidx.compose.ui.test.junit4.createComposeRule
import androidx.compose.ui.test.onNodeWithText
import androidx.compose.ui.test.onRoot
import androidx.compose.ui.test.performClick
import androidx.test.platform.app.InstrumentationRegistry
import java.io.ByteArrayOutputStream
import org.junit.Rule
import org.junit.Test

/** Isolated test content only. No account, device-wide screenshot, logcat or storage access. */
class CheckoutLabTest {
    @get:Rule val compose = createComposeRule()

    @Test fun checkout() {
        val paid = mutableStateOf(false)
        compose.setContent {
            if (paid.value) Text("Paid · Order #42")
            else Button(onClick = { paid.value = true }) { Text("Confirm payment") }
        }
        compose.onNodeWithText("Confirm payment").performClick()
        compose.waitForIdle()
        val bytes = ByteArrayOutputStream()
        compose.onRoot().captureToImage().asAndroidBitmap().compress(Bitmap.CompressFormat.PNG, 100, bytes)
        InstrumentationRegistry.getInstrumentation().sendStatus(2, Bundle().apply {
            putString("qv_checkout", Base64.encodeToString(bytes.toByteArray(), Base64.NO_WRAP))
        })
        compose.onNodeWithText("Paid · Order #42").assertExists()
    }
}
