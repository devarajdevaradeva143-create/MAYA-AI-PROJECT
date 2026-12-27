package com.devaraj.maya.ui.chat

import android.content.Context
import androidx.compose.ui.test.assertIsEnabled
import androidx.compose.ui.test.assertIsNotEnabled
import androidx.compose.ui.test.hasSetTextAction
import androidx.compose.ui.test.junit4.createComposeRule
import androidx.compose.ui.test.onNodeWithContentDescription
import androidx.compose.ui.test.onNodeWithText
import androidx.compose.ui.test.performClick
import androidx.compose.ui.test.performTextInput
import androidx.test.core.app.ApplicationProvider
import androidx.test.ext.junit.runners.AndroidJUnit4
import com.devaraj.maya.R
import com.devaraj.maya.data.remote.ConnectionState
import com.devaraj.maya.data.remote.HealthDto
import com.devaraj.maya.domain.model.AiSource
import com.devaraj.maya.domain.model.Device
import com.devaraj.maya.domain.model.Message
import com.devaraj.maya.domain.model.MessageRole
import com.devaraj.maya.domain.model.MessageStatus
import com.devaraj.maya.ui.theme.MayaTheme
import org.junit.Assert.assertEquals
import org.junit.Rule
import org.junit.Test
import org.junit.runner.RunWith

@RunWith(AndroidJUnit4::class)
class ChatScreenTest {

    @get:Rule
    val compose = createComposeRule()

    private val context: Context = ApplicationProvider.getApplicationContext()
    private val send = context.getString(R.string.chat_send)

    private val connected = ConnectionState.Connected(
        device = Device("dev-1", "Laptop", "10.0.0.5", 8420, lastSeen = 0),
        health = HealthDto(
            status = "ok",
            app = "maya",
            version = "1.0",
            api = 1,
            platform = "windows",
        ),
    )

    private fun setChat(
        onSend: (String) -> Unit = {},
        onEditMessage: (String, String) -> Unit = { _, _ -> },
        messages: List<Message> = emptyList(),
    ) {
        compose.setContent {
            MayaTheme(darkTheme = false) {
                ChatScreen(
                    state = ChatUiState(connection = connected, messages = messages),
                    onSend = onSend,
                    onEditMessage = onEditMessage,
                    onStop = {},
                    onRetry = {},
                    onNewChat = {},
                    onPersonaChange = {},
                    onDismissError = {},
                )
            }
        }
    }

    @Test
    fun sendIsDisabledUntilTextIsEntered() {
        setChat()

        compose.onNodeWithContentDescription(send).assertIsNotEnabled()
        compose.onNode(hasSetTextAction()).performTextInput("hello maya")
        compose.onNodeWithContentDescription(send).assertIsEnabled()
    }

    @Test
    fun sendDeliversComposerText() {
        var sent: String? = null
        setChat(onSend = { sent = it })

        compose.onNode(hasSetTextAction()).performTextInput("hi da")
        compose.onNodeWithContentDescription(send).performClick()

        compose.runOnIdle { assertEquals("hi da", sent) }
    }

    @Test
    fun tappingUserMessageShowsActionsAndEditUpdatesIt() {
        var edited: Pair<String, String>? = null
        val message = Message(
            id = "m1",
            conversationId = "c1",
            role = MessageRole.USER,
            content = "hello maya",
            status = MessageStatus.SENT,
            source = AiSource.NONE,
            createdAt = 1L,
        )
        setChat(messages = listOf(message), onEditMessage = { id, text -> edited = id to text })

        compose.onNodeWithText("hello maya").performClick()
        compose.onNodeWithContentDescription(context.getString(R.string.chat_copy)).assertExists()
        compose.onNodeWithContentDescription(context.getString(R.string.chat_edit)).performClick()
        compose.onNodeWithContentDescription(context.getString(R.string.chat_update)).assertExists()
        compose.onNodeWithContentDescription(context.getString(R.string.chat_update)).performClick()

        compose.runOnIdle { assertEquals("m1" to "hello maya", edited) }
    }
}
