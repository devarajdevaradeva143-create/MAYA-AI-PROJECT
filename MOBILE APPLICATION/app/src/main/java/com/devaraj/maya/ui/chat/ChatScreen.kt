package com.devaraj.maya.ui.chat

import android.content.ClipData
import android.content.ClipboardManager
import android.content.Context
import android.content.Intent
import android.os.Build
import android.widget.Toast
import androidx.compose.foundation.background
import androidx.compose.foundation.border
import androidx.compose.foundation.clickable
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.PaddingValues
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.imePadding
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.layout.width
import androidx.compose.foundation.lazy.LazyColumn
import androidx.compose.foundation.lazy.items
import androidx.compose.foundation.lazy.rememberLazyListState
import androidx.compose.foundation.shape.CircleShape
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.foundation.text.KeyboardActions
import androidx.compose.foundation.text.KeyboardOptions
import androidx.compose.foundation.text.selection.SelectionContainer
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.automirrored.filled.Send
import androidx.compose.material.icons.filled.AutoAwesome
import androidx.compose.material.icons.filled.Check
import androidx.compose.material.icons.filled.Close
import androidx.compose.material.icons.filled.Refresh
import androidx.compose.material.icons.filled.Stop
import androidx.compose.material.icons.outlined.ContentCopy
import androidx.compose.material.icons.outlined.Edit
import androidx.compose.material.icons.outlined.ErrorOutline
import androidx.compose.material.icons.outlined.Info
import androidx.compose.material.icons.outlined.Lightbulb
import androidx.compose.material.icons.outlined.Mic
import androidx.compose.material.icons.outlined.Share
import androidx.compose.material3.Icon
import androidx.compose.material3.IconButton
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.OutlinedTextField
import androidx.compose.material3.Text
import androidx.compose.material3.TextButton
import androidx.compose.runtime.Composable
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.saveable.rememberSaveable
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.draw.drawBehind
import androidx.compose.ui.draw.shadow
import androidx.compose.ui.graphics.Brush
import androidx.compose.ui.graphics.SolidColor
import androidx.compose.ui.graphics.vector.ImageVector
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.res.stringResource
import androidx.compose.ui.semantics.Role
import androidx.compose.ui.text.AnnotatedString
import androidx.compose.ui.text.SpanStyle
import androidx.compose.ui.text.buildAnnotatedString
import androidx.compose.ui.text.font.FontFamily
import androidx.compose.ui.text.font.FontStyle
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.text.input.ImeAction
import androidx.compose.ui.text.style.TextAlign
import androidx.compose.ui.unit.dp
import androidx.core.net.toUri
import com.devaraj.maya.R
import com.devaraj.maya.domain.model.AiSource
import com.devaraj.maya.domain.model.Message
import com.devaraj.maya.domain.model.MessageRole
import com.devaraj.maya.domain.model.MessageStatus
import com.devaraj.maya.ui.connection.reasonText
import com.devaraj.maya.ui.theme.GlassCard
import com.devaraj.maya.ui.theme.glassBorderBrush
import com.devaraj.maya.ui.theme.isNeonDark
import com.devaraj.maya.ui.theme.neonTextFieldColors

@Composable
fun ChatScreen(
    state: ChatUiState,
    onSend: (String) -> Unit,
    onStop: () -> Unit,
    onRetry: () -> Unit,
    onNewChat: () -> Unit,
    onPersonaChange: (String) -> Unit,
    onDismissError: () -> Unit,
    onSendToWhatsApp: (String) -> String = { "" },
    onEditMessage: (String, String) -> Unit = { _, _ -> },
    onOpenChat: (String) -> Unit = {},
    onDeleteChatById: (String) -> Unit = {},
    menuRequest: Int = 0,
    onMenuConsumed: () -> Unit = {},
    modifier: Modifier = Modifier,
) {
    var input by rememberSaveable { mutableStateOf("") }
    var showMenu by rememberSaveable { mutableStateOf(false) }
    var editingMessageId by rememberSaveable { mutableStateOf<String?>(null) }
    var selectedMessageId by remember { mutableStateOf<String?>(null) }
    var lastConversationId by remember { mutableStateOf(state.conversationId) }
    val listState = rememberLazyListState()
    val context = LocalContext.current

    LaunchedEffect(menuRequest) {
        if (menuRequest > 0) {
            showMenu = true
            onMenuConsumed()
        }
    }

    LaunchedEffect(state.conversationId) {
        if (state.conversationId != lastConversationId) {
            lastConversationId = state.conversationId
            editingMessageId = null
            selectedMessageId = null
            input = ""
        }
    }

    LaunchedEffect(state.streaming) {
        if (state.streaming) {
            editingMessageId = null
            selectedMessageId = null
        }
    }

    val copyMessage: (Message) -> Unit = { message ->
        val clipboard = context.getSystemService(Context.CLIPBOARD_SERVICE) as ClipboardManager
        clipboard.setPrimaryClip(ClipData.newPlainText("Maya message", message.content))
        if (Build.VERSION.SDK_INT < Build.VERSION_CODES.TIRAMISU) {
            Toast.makeText(context, context.getString(R.string.chat_copied), Toast.LENGTH_SHORT).show()
        }
    }

    val startEdit: (Message) -> Unit = { message ->
        if (!state.streaming && message.role == MessageRole.USER) {
            editingMessageId = message.id
            input = message.content
            selectedMessageId = null
        }
    }

    val openWhatsApp: (Message) -> Unit = { message ->
        val url = onSendToWhatsApp(message.content)
        try {
            val intent = Intent(Intent.ACTION_VIEW, url.toUri())
            intent.addFlags(Intent.FLAG_ACTIVITY_NEW_TASK)
            context.startActivity(intent)
        } catch (e: Exception) {
            Toast.makeText(context, "WhatsApp not available", Toast.LENGTH_SHORT).show()
        }
    }

    val submit: () -> Unit = {
        val text = input
        val editId = editingMessageId
        if (editId != null) {
            if (text.isNotBlank() && !state.streaming) {
                onEditMessage(editId, text)
                editingMessageId = null
                input = ""
            }
        } else {
            // Keep the draft when there is no AI source so the user does
            // not lose what they typed.
            if (state.canSend) input = ""
            onSend(text)
        }
    }

    if (showMenu) {
        ChatMenuScreen(
            state = state,
            onBack = { showMenu = false },
            onSelectPersona = onPersonaChange,
            onNewChat = {
                onNewChat()
                showMenu = false
            },
            onOpenChat = { id ->
                onOpenChat(id)
                showMenu = false
            },
            onDeleteChat = onDeleteChatById,
            modifier = modifier,
        )
        return
    }

    LaunchedEffect(state.messages.size, state.messages.lastOrNull()?.content?.length) {
        if (state.messages.isNotEmpty()) {
            listState.scrollToItem(state.messages.lastIndex)
        }
    }

    Column(
        modifier = modifier
            .fillMaxSize()
            .imePadding(),
    ) {
        if (!state.connected && !state.cloudReady) {
            Row(
                verticalAlignment = Alignment.CenterVertically,
                modifier = Modifier
                    .fillMaxWidth()
                    .padding(horizontal = 12.dp, vertical = 4.dp)
                    .clip(RoundedCornerShape(16.dp))
                    .background(MaterialTheme.colorScheme.primary.copy(alpha = 0.10f))
                    .border(
                        1.dp,
                        MaterialTheme.colorScheme.primary.copy(alpha = 0.25f),
                        RoundedCornerShape(16.dp),
                    )
                    .padding(horizontal = 12.dp, vertical = 10.dp),
            ) {
                Icon(
                    imageVector = Icons.Outlined.Info,
                    contentDescription = null,
                    tint = MaterialTheme.colorScheme.primary,
                    modifier = Modifier.size(16.dp),
                )
                Spacer(modifier = Modifier.width(8.dp))
                Text(
                    text = stringResource(
                        if (state.phoneModelReady) {
                            R.string.chat_offline_phone_banner
                        } else {
                            R.string.chat_offline_banner
                        },
                    ),
                    style = MaterialTheme.typography.bodyMedium,
                    color = MaterialTheme.colorScheme.onSurfaceVariant,
                    modifier = Modifier.weight(1f),
                )
            }
        }

        LazyColumn(
            state = listState,
            modifier = Modifier
                .weight(1f)
                .fillMaxWidth(),
            contentPadding = PaddingValues(
                horizontal = 12.dp,
                vertical = 8.dp,
            ),
        ) {
            if (state.messages.isEmpty()) {
                item {
                    EmptyChatHero(
                        onPrompt = { input = it },
                    )
                }
            }
            items(state.messages, key = { it.id }) { message ->
                val selected = selectedMessageId == message.id
                val isAssistant = message.role == MessageRole.MAYA ||
                    message.role == MessageRole.ASSISTANT
                MessageBubble(
                    message = message,
                    selected = selected,
                    onPress = {
                        selectedMessageId = if (selected) null else message.id
                    },
                    onCopy = if (message.content.isNotBlank()) {
                        {
                            copyMessage(message)
                            selectedMessageId = null
                        }
                    } else {
                        null
                    },
                    onEdit = if (message.role == MessageRole.USER && !state.streaming) {
                        { startEdit(message) }
                    } else {
                        null
                    },
                    onWhatsApp = if (isAssistant && message.content.isNotBlank()) {
                        {
                            selectedMessageId = null
                            openWhatsApp(message)
                        }
                    } else {
                        null
                    },
                    onRetry = if (message.status == MessageStatus.FAILED) {
                        {
                            selectedMessageId = null
                            onRetry()
                        }
                    } else {
                        null
                    },
                )
            }
        }

        state.errorReason?.let { reason ->
            ErrorBar(
                message = reasonText(reason),
                detail = state.errorMessage,
                onRetry = onRetry,
                onDismiss = onDismissError,
            )
        }

        if (!state.canSend) {
            Text(
                text = stringResource(R.string.chat_no_source_hint),
                style = MaterialTheme.typography.labelSmall,
                color = MaterialTheme.colorScheme.onSurfaceVariant,
                modifier = Modifier.padding(horizontal = 16.dp, vertical = 4.dp),
            )
        }

        if (editingMessageId != null) {
            Row(
                verticalAlignment = Alignment.CenterVertically,
                modifier = Modifier
                    .fillMaxWidth()
                    .padding(start = 16.dp, end = 8.dp, top = 4.dp),
            ) {
                Icon(
                    imageVector = Icons.Outlined.Edit,
                    contentDescription = null,
                    tint = MaterialTheme.colorScheme.primary,
                    modifier = Modifier.size(16.dp),
                )
                Spacer(modifier = Modifier.width(8.dp))
                Text(
                    text = stringResource(R.string.chat_editing),
                    style = MaterialTheme.typography.labelMedium,
                    color = MaterialTheme.colorScheme.onSurfaceVariant,
                    modifier = Modifier.weight(1f),
                )
                IconButton(
                    onClick = {
                        editingMessageId = null
                        input = ""
                    },
                    modifier = Modifier.size(32.dp),
                ) {
                    Icon(
                        imageVector = Icons.Filled.Close,
                        contentDescription = stringResource(R.string.chat_edit_cancel),
                        tint = MaterialTheme.colorScheme.onSurfaceVariant,
                        modifier = Modifier.size(18.dp),
                    )
                }
            }
        }

        Composer(
            input = input,
            onInputChange = { input = it },
            streaming = state.streaming,
            editing = editingMessageId != null,
            onSend = submit,
            onStop = onStop,
        )
    }
}

@Composable
private fun EmptyChatHero(onPrompt: (String) -> Unit) {
    val context = LocalContext.current
    val primary = MaterialTheme.colorScheme.primary
    val secondary = MaterialTheme.colorScheme.secondary
    Column(
        horizontalAlignment = Alignment.CenterHorizontally,
        modifier = Modifier
            .fillMaxWidth()
            .padding(vertical = 24.dp, horizontal = 6.dp),
    ) {
        Box(
            contentAlignment = Alignment.Center,
            modifier = Modifier
                .size(92.dp)
                .drawBehind {
                    drawCircle(
                        brush = Brush.radialGradient(
                            listOf(primary.copy(alpha = 0.40f), androidx.compose.ui.graphics.Color.Transparent),
                        ),
                        radius = size.minDimension / 2f,
                    )
                },
        ) {
            Box(
                contentAlignment = Alignment.Center,
                modifier = Modifier
                    .size(64.dp)
                    .shadow(14.dp, CircleShape, spotColor = primary)
                    .clip(CircleShape)
                    .background(Brush.linearGradient(listOf(primary, secondary))),
            ) {
                Icon(
                    imageVector = Icons.Filled.AutoAwesome,
                    contentDescription = null,
                    tint = MaterialTheme.colorScheme.onPrimary,
                    modifier = Modifier.size(30.dp),
                )
            }
        }
        Spacer(modifier = Modifier.size(14.dp))
        Text(
            text = stringResource(R.string.chat_greeting),
            style = MaterialTheme.typography.titleLarge,
            fontWeight = FontWeight.SemiBold,
            color = MaterialTheme.colorScheme.onBackground,
            textAlign = TextAlign.Center,
        )
        Spacer(modifier = Modifier.size(6.dp))
        Text(
            text = stringResource(R.string.chat_prompt_hint),
            style = MaterialTheme.typography.bodyMedium,
            color = MaterialTheme.colorScheme.onSurfaceVariant,
            textAlign = TextAlign.Center,
        )
        Spacer(modifier = Modifier.size(16.dp))
        GlassCard(
            shape = RoundedCornerShape(24.dp),
            contentPadding = PaddingValues(14.dp),
        ) {
            Row(verticalAlignment = Alignment.CenterVertically) {
                Icon(
                    imageVector = Icons.Outlined.Lightbulb,
                    contentDescription = null,
                    tint = primary,
                    modifier = Modifier.size(18.dp),
                )
                Spacer(modifier = Modifier.width(8.dp))
                Text(
                    text = "Try Saying",
                    style = MaterialTheme.typography.titleMedium,
                    color = MaterialTheme.colorScheme.onSurface,
                )
            }
            Spacer(modifier = Modifier.size(10.dp))
            PromptItem(
                text = stringResource(R.string.chat_prompt_explain),
                onClick = { onPrompt(context.getString(R.string.chat_prompt_explain)) },
            )
            Spacer(modifier = Modifier.size(8.dp))
            PromptItem(
                text = stringResource(R.string.chat_prompt_message),
                onClick = { onPrompt(context.getString(R.string.chat_prompt_message)) },
            )
            Spacer(modifier = Modifier.size(8.dp))
            PromptItem(
                text = stringResource(R.string.chat_prompt_translate),
                onClick = { onPrompt(context.getString(R.string.chat_prompt_translate)) },
            )
        }
    }
}

@Composable
private fun PromptItem(text: String, onClick: () -> Unit) {
    val dark = isNeonDark()
    val shape = RoundedCornerShape(16.dp)
    Row(
        verticalAlignment = Alignment.CenterVertically,
        modifier = Modifier
            .fillMaxWidth()
            .clip(shape)
            .background(
                color = MaterialTheme.colorScheme.surface.copy(alpha = if (dark) 0.35f else 0.70f),
                shape = shape,
            )
            .border(
                width = 1.dp,
                color = MaterialTheme.colorScheme.primary.copy(alpha = if (dark) 0.22f else 0.18f),
                shape = shape,
            )
            .clickable(role = Role.Button, onClick = onClick)
            .padding(horizontal = 12.dp, vertical = 11.dp),
    ) {
        Icon(
            imageVector = Icons.Outlined.Mic,
            contentDescription = null,
            tint = MaterialTheme.colorScheme.primary,
            modifier = Modifier.size(16.dp),
        )
        Spacer(modifier = Modifier.width(10.dp))
        Text(
            text = text,
            style = MaterialTheme.typography.bodyMedium,
            color = MaterialTheme.colorScheme.onSurface,
            modifier = Modifier.weight(1f),
        )
    }
}

@Composable
private fun MessageBubble(
    message: Message,
    selected: Boolean,
    onPress: () -> Unit,
    onCopy: (() -> Unit)?,
    onEdit: (() -> Unit)?,
    onWhatsApp: (() -> Unit)?,
    onRetry: (() -> Unit)?,
) {
    val isUser = message.role == MessageRole.USER
    val dark = isNeonDark()
    val shape = RoundedCornerShape(
        topStart = 20.dp,
        topEnd = 20.dp,
        bottomStart = if (isUser) 20.dp else 6.dp,
        bottomEnd = if (isUser) 6.dp else 20.dp,
    )
    Column(
        modifier = Modifier
            .fillMaxWidth()
            .padding(vertical = 4.dp),
        horizontalAlignment = if (isUser) Alignment.End else Alignment.Start,
    ) {
        val baseText = buildString {
            append(message.content)
            if (message.status == MessageStatus.STREAMING) append("▌")
        }
        val rendered = parseSimpleMarkdown(baseText.ifBlank { "…" })
        if (isUser) {
            Box(
                modifier = Modifier
                    .fillMaxWidth(0.85f)
                    .clip(shape)
                    .background(
                        brush = Brush.linearGradient(
                            listOf(
                                MaterialTheme.colorScheme.primary,
                                MaterialTheme.colorScheme.secondary,
                            ),
                        ),
                        shape = shape,
                    )
                    .clickable(onClick = onPress)
                    .padding(horizontal = 14.dp, vertical = 10.dp),
            ) {
                SelectionContainer {
                    Text(
                        text = rendered,
                        style = MaterialTheme.typography.bodyLarge,
                        color = MaterialTheme.colorScheme.onPrimary,
                    )
                }
            }
        } else {
            Box(
                modifier = Modifier
                    .fillMaxWidth(0.85f)
                    .clip(shape)
                    .background(
                        color = if (dark) {
                            androidx.compose.ui.graphics.Color(0xCC122A4D)
                        } else {
                            MaterialTheme.colorScheme.surface
                        },
                        shape = shape,
                    )
                    .border(1.dp, glassBorderBrush(dark), shape)
                    .clickable(onClick = onPress)
                    .padding(horizontal = 14.dp, vertical = 10.dp),
            ) {
                SelectionContainer {
                    Text(
                        text = rendered,
                        style = MaterialTheme.typography.bodyLarge,
                        color = MaterialTheme.colorScheme.onSurface,
                    )
                }
            }
        }

        Row(verticalAlignment = Alignment.CenterVertically) {
            Text(
                text = when {
                    isUser -> stringResource(R.string.chat_you)
                    message.source == AiSource.LAPTOP -> stringResource(R.string.chat_source_laptop)
                    message.source == AiSource.PHONE -> stringResource(R.string.chat_source_phone)
                    message.source == AiSource.CLOUD -> stringResource(R.string.chat_source_cloud)
                    else -> ""
                },
                style = MaterialTheme.typography.labelSmall,
                color = MaterialTheme.colorScheme.onSurfaceVariant,
            )
            if (selected) {
                onCopy?.let {
                    MessageActionIcon(
                        imageVector = Icons.Outlined.ContentCopy,
                        contentDescription = stringResource(R.string.chat_copy),
                        onClick = it,
                    )
                }
                onEdit?.let {
                    MessageActionIcon(
                        imageVector = Icons.Outlined.Edit,
                        contentDescription = stringResource(R.string.chat_edit),
                        onClick = it,
                    )
                }
                onWhatsApp?.let {
                    MessageActionIcon(
                        imageVector = Icons.Outlined.Share,
                        contentDescription = stringResource(R.string.chat_send_whatsapp),
                        onClick = it,
                    )
                }
                onRetry?.let {
                    MessageActionIcon(
                        imageVector = Icons.Filled.Refresh,
                        contentDescription = stringResource(R.string.chat_retry),
                        onClick = it,
                    )
                }
            }
        }
    }
}

@Composable
private fun MessageActionIcon(
    imageVector: ImageVector,
    contentDescription: String,
    onClick: () -> Unit,
) {
    IconButton(
        onClick = onClick,
        modifier = Modifier.size(34.dp),
    ) {
        Icon(
            imageVector = imageVector,
            contentDescription = contentDescription,
            tint = MaterialTheme.colorScheme.primary,
            modifier = Modifier.size(18.dp),
        )
    }
}

@Composable
private fun ErrorBar(
    message: String,
    detail: String?,
    onRetry: () -> Unit,
    onDismiss: () -> Unit,
) {
    val shape = RoundedCornerShape(16.dp)
    val error = MaterialTheme.colorScheme.error
    Row(
        verticalAlignment = Alignment.CenterVertically,
        modifier = Modifier
            .fillMaxWidth()
            .padding(horizontal = 12.dp, vertical = 4.dp)
            .clip(shape)
            .background(error.copy(alpha = 0.14f), shape)
            .border(1.dp, error.copy(alpha = 0.45f), shape)
            .padding(start = 12.dp, top = 8.dp, bottom = 8.dp),
    ) {
        Icon(
            imageVector = Icons.Outlined.ErrorOutline,
            contentDescription = null,
            tint = error,
            modifier = Modifier.size(18.dp),
        )
        Spacer(modifier = Modifier.width(8.dp))
        Column(modifier = Modifier.weight(1f)) {
            Text(
                text = message,
                style = MaterialTheme.typography.bodyMedium,
                color = MaterialTheme.colorScheme.onErrorContainer,
            )
            if (!detail.isNullOrBlank() && detail != message) {
                Text(
                    text = detail,
                    style = MaterialTheme.typography.labelSmall,
                    color = MaterialTheme.colorScheme.onErrorContainer.copy(alpha = 0.85f),
                )
            }
        }
        TextButton(onClick = onRetry) {
            Text(text = stringResource(R.string.chat_retry))
        }
        IconButton(onClick = onDismiss) {
            Icon(
                imageVector = Icons.Filled.Close,
                contentDescription = null,
                tint = MaterialTheme.colorScheme.onErrorContainer,
            )
        }
    }
}

@Composable
private fun Composer(
    input: String,
    onInputChange: (String) -> Unit,
    streaming: Boolean,
    editing: Boolean,
    onSend: () -> Unit,
    onStop: () -> Unit,
) {
    val primary = MaterialTheme.colorScheme.primary
    val secondary = MaterialTheme.colorScheme.secondary
    Row(
        verticalAlignment = Alignment.Bottom,
        modifier = Modifier
            .fillMaxWidth()
            .padding(horizontal = 12.dp, vertical = 8.dp),
    ) {
        OutlinedTextField(
            value = input,
            onValueChange = { newValue ->
                if (newValue.endsWith("\n") && newValue.trim().isNotEmpty() && !streaming) {
                    // ChatScreen clears the draft only when a source exists.
                    onSend()
                } else {
                    onInputChange(newValue)
                }
            },
            placeholder = { Text(text = stringResource(R.string.chat_composer_hint)) },
            modifier = Modifier.weight(1f),
            maxLines = 4,
            shape = RoundedCornerShape(22.dp),
            colors = neonTextFieldColors(),
            keyboardOptions = KeyboardOptions(imeAction = ImeAction.Send),
            keyboardActions = KeyboardActions(
                onSend = {
                    if (input.isNotBlank() && !streaming) onSend()
                },
            ),
        )

        Spacer(modifier = Modifier.width(6.dp))

        if (streaming) {
            IconButton(
                onClick = onStop,
                modifier = Modifier
                    .size(48.dp)
                    .clip(CircleShape)
                    .background(MaterialTheme.colorScheme.error.copy(alpha = 0.18f), CircleShape)
                    .border(1.dp, MaterialTheme.colorScheme.error.copy(alpha = 0.55f), CircleShape),
            ) {
                Icon(
                    imageVector = Icons.Filled.Stop,
                    contentDescription = stringResource(R.string.chat_stop),
                    tint = MaterialTheme.colorScheme.error,
                )
            }
        } else {
            val canSend = input.isNotBlank()
            IconButton(
                onClick = onSend,
                enabled = canSend,
                modifier = Modifier
                    .size(48.dp)
                    .clip(CircleShape)
                    .background(
                        brush = if (canSend) {
                            Brush.linearGradient(listOf(primary, secondary))
                        } else {
                            SolidColor(MaterialTheme.colorScheme.surfaceVariant.copy(alpha = 0.65f))
                        },
                        shape = CircleShape,
                    )
                    .border(
                        width = 1.dp,
                        color = if (canSend) primary.copy(alpha = 0.6f) else primary.copy(alpha = 0.22f),
                        shape = CircleShape,
                    ),
            ) {
                Icon(
                    imageVector = if (editing) Icons.Filled.Check else Icons.AutoMirrored.Filled.Send,
                    contentDescription = stringResource(
                        if (editing) R.string.chat_update else R.string.chat_send,
                    ),
                    tint = if (canSend) {
                        MaterialTheme.colorScheme.onPrimary
                    } else {
                        MaterialTheme.colorScheme.onSurfaceVariant
                    },
                )
            }
        }
    }
}

// ---- simple markdown (bold / italic / inline code) ----
private val MD_REGEX = Regex("""\*\*(.+?)\*\*|\*(.+?)\*|`([^`]+)`""")

fun parseSimpleMarkdown(input: String): AnnotatedString = buildAnnotatedString {
    // Convert markdown bullets to bullet char.
    val normalized = input.lines().joinToString("\n") { line ->
        val trimmed = line.trimStart()
        if (trimmed.startsWith("- ") || trimmed.startsWith("* ")) {
            line.replaceFirst(Regex("^\\s*[-*] "), "• ")
        } else line
    }
    var last = 0
    for (m in MD_REGEX.findAll(normalized)) {
        if (m.range.first > last) {
            append(normalized.substring(last, m.range.first))
        }
        val (bold, italic, code) = m.destructured
        when {
            bold.isNotEmpty() -> { pushStyle(SpanStyle(fontWeight = FontWeight.Bold)); append(bold); pop() }
            italic.isNotEmpty() -> { pushStyle(SpanStyle(fontStyle = FontStyle.Italic)); append(italic); pop() }
            code.isNotEmpty() -> { pushStyle(SpanStyle(fontFamily = FontFamily.Monospace)); append(code); pop() }
        }
        last = m.range.last + 1
    }
    if (last < normalized.length) append(normalized.substring(last))
}
