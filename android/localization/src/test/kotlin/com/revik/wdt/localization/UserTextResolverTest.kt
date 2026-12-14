package com.revik.wdt.localization

import android.content.Context
import androidx.test.core.app.ApplicationProvider
import com.revik.wdt.presentation.text.UserText
import com.revik.wdt.protocol.ProtocolVersion
import com.revik.wdt.session.SessionStatus
import org.junit.runner.RunWith
import org.robolectric.RobolectricTestRunner
import org.robolectric.annotation.Config
import kotlin.test.Test
import kotlin.test.assertEquals

@RunWith(RobolectricTestRunner::class)
@Config(sdk = [34])
class UserTextResolverTest {
    private val context = ApplicationProvider.getApplicationContext<Context>()

    @Test
    fun `resolves the home placeholder in english by default`() {
        assertEquals("Nearby devices will appear here", UserTextResolver(context).resolve(UserText.HomePlaceholder))
    }

    @Test
    @Config(qualifiers = "ru")
    fun `resolves the home placeholder in russian`() {
        assertEquals(
            "Здесь появятся устройства поблизости",
            UserTextResolver(context).resolve(UserText.HomePlaceholder),
        )
    }

    @Test
    @Config(qualifiers = "uk")
    fun `resolves the home placeholder in ukrainian`() {
        assertEquals("Тут з’являться пристрої поблизу", UserTextResolver(context).resolve(UserText.HomePlaceholder))
    }

    @Test
    fun `resolves the idle session status in english by default`() {
        val userText = UserText.SessionStatusLabel(SessionStatus.Idle)

        assertEquals("Session idle", UserTextResolver(context).resolve(userText))
    }

    @Test
    @Config(qualifiers = "ru")
    fun `resolves the established session status in russian with the peer name and protocol`() {
        val userText = UserText.SessionStatusLabel(SessionStatus.Established("Laptop", ProtocolVersion.current))

        assertEquals("Подключено к Laptop по протоколу 1", UserTextResolver(context).resolve(userText))
    }

    @Test
    @Config(qualifiers = "uk")
    fun `resolves the connecting session status in ukrainian with the peer name`() {
        val userText = UserText.SessionStatusLabel(SessionStatus.Connecting("Phone"))

        assertEquals("Підключення до Phone", UserTextResolver(context).resolve(userText))
    }
}
