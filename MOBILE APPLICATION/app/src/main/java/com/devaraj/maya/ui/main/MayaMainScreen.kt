package com.devaraj.maya.ui.main

import androidx.activity.compose.BackHandler
import androidx.compose.animation.AnimatedVisibility
import androidx.compose.animation.fadeIn
import androidx.compose.animation.fadeOut
import androidx.compose.animation.slideInVertically
import androidx.compose.animation.slideOutVertically
import androidx.compose.foundation.background
import androidx.compose.foundation.border
import androidx.compose.foundation.clickable
import androidx.compose.foundation.gestures.awaitEachGesture
import androidx.compose.foundation.gestures.awaitFirstDown
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.consumeWindowInsets
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.navigationBarsPadding
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.layout.statusBarsPadding
import androidx.compose.foundation.pager.rememberPagerState
import androidx.compose.foundation.shape.CircleShape
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.outlined.Settings
import androidx.compose.material3.Icon
import androidx.compose.material3.IconButton
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.Scaffold
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.rememberCoroutineScope
import androidx.compose.runtime.saveable.rememberSaveable
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.geometry.Offset
import androidx.compose.ui.graphics.Brush
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.input.pointer.PointerInputChange
import androidx.compose.ui.input.pointer.changedToUpIgnoreConsumed
import androidx.compose.ui.input.pointer.pointerInput
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.res.stringResource
import androidx.compose.ui.semantics.Role
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import androidx.compose.runtime.DisposableEffect
import androidx.lifecycle.Lifecycle
import androidx.lifecycle.LifecycleEventObserver
import androidx.lifecycle.compose.LocalLifecycleOwner
import androidx.lifecycle.compose.collectAsStateWithLifecycle
import androidx.lifecycle.viewmodel.compose.viewModel
import com.devaraj.maya.MayaApp
import com.devaraj.maya.R
import com.devaraj.maya.data.prefs.ThemeMode
import com.devaraj.maya.data.remote.ConnectionState
import com.devaraj.maya.ui.laptop.ConnectionViewModel
import com.devaraj.maya.ui.navigation.MayaNavHost
import com.devaraj.maya.ui.navigation.Routes
import com.devaraj.maya.ui.navigation.bottomItems
import com.devaraj.maya.ui.pairing.PairingScreen
import com.devaraj.maya.ui.theme.MayaSuccess
import com.devaraj.maya.ui.theme.MayaSuccessLight
import com.devaraj.maya.ui.theme.MayaWarning
import com.devaraj.maya.ui.theme.MayaWarningLight
import com.devaraj.maya.ui.theme.NeonBadge
import com.devaraj.maya.ui.theme.glassBorderBrush
import com.devaraj.maya.ui.theme.isNeonDark
import kotlinx.coroutines.delay
import kotlinx.coroutines.flow.map
import kotlinx.coroutines.launch

@Composable
fun MayaMainScreen(
    themeMode: ThemeMode,
    onThemeChange: (ThemeMode) -> Unit,
    wakeRequest: Int = 0,
    onWakeConsumed: () -> Unit = {},
) {
    val context = LocalContext.current
    val app = context.applicationContext as MayaApp
    val connectionViewModel: ConnectionViewModel = viewModel(
        factory = remember(app) {
            ConnectionViewModel.Factory(
                connectionRepository = app.container.connectionRepository,
                pairingRepository = app.container.pairingRepository,
                settingsStore = app.container.settingsStore,
            )
        },
    )
    val connectionState by connectionViewModel.connection.collectAsStateWithLifecycle()
    val lifecycleOwner = LocalLifecycleOwner.current
    DisposableEffect(lifecycleOwner) {
        val observer = LifecycleEventObserver { _, event ->
            if (event == Lifecycle.Event.ON_RESUME) connectionViewModel.reconnectIfNeeded()
        }
        lifecycleOwner.lifecycle.addObserver(observer)
        if (lifecycleOwner.lifecycle.currentState.isAtLeast(Lifecycle.State.RESUMED)) {
            connectionViewModel.reconnectIfNeeded()
        }
        onDispose { lifecycleOwner.lifecycle.removeObserver(observer) }
    }
    val geminiApiKey by remember(app) {
        app.container.settingsStore.settings.map { it.geminiApiKey }
    }.collectAsStateWithLifecycle(initialValue = "")
    val phoneModelReady by remember(app) {
        app.container.onDeviceModel.status.map { it.valid }
    }.collectAsStateWithLifecycle(initialValue = false)

    val pagerState = rememberPagerState(initialPage = 0, pageCount = { bottomItems.size })
    val scope = rememberCoroutineScope()
    var showPairing by rememberSaveable { mutableStateOf(false) }
    var chatMenuRequest by rememberSaveable { mutableStateOf(0) }
    var navBarVisible by rememberSaveable { mutableStateOf(false) }
    var navBarTick by remember { mutableStateOf(0) }

    LaunchedEffect(navBarVisible, navBarTick) {
        if (navBarVisible) {
            delay(3500)
            navBarVisible = false
        }
    }

    BackHandler(enabled = showPairing) { showPairing = false }

    if (showPairing) {
        PairingScreen(
            onBack = { showPairing = false },
            onDone = {
                showPairing = false
                scope.launch { pagerState.scrollToPage(0) }
            },
        )
        return
    }

    val currentRoute = bottomItems.getOrNull(pagerState.currentPage)?.route ?: Routes.CHAT

    fun navigateTo(route: String) {
        val index = bottomItems.indexOfFirst { it.route == route }
        if (index >= 0 && index != pagerState.currentPage) {
            scope.launch { pagerState.animateScrollToPage(index) }
        }
    }

    BackHandler(enabled = pagerState.currentPage != 0 || navBarVisible) {
        if (navBarVisible) {
            navBarVisible = false
        } else {
            scope.launch { pagerState.animateScrollToPage(0) }
        }
    }

    LaunchedEffect(wakeRequest) {
        if (wakeRequest > 0) {
            val voiceIndex = bottomItems.indexOfFirst { it.route == Routes.VOICE }
            if (voiceIndex >= 0 && pagerState.currentPage != voiceIndex) {
                pagerState.animateScrollToPage(voiceIndex)
            }
        }
    }

    Scaffold(
        modifier = Modifier.fillMaxSize(),
        containerColor = Color.Transparent,
        topBar = {
            if (currentRoute == Routes.CHAT) {
                MayaTopBar(
                    state = connectionState,
                    geminiReady = geminiApiKey.isNotBlank(),
                    phoneModelReady = phoneModelReady,
                    onOpenMenu = { chatMenuRequest++ },
                )
            }
        },
        bottomBar = {
            AnimatedVisibility(
                visible = navBarVisible,
                enter = slideInVertically(initialOffsetY = { it }) + fadeIn(),
                exit = slideOutVertically(targetOffsetY = { it }) + fadeOut(),
            ) {
                MayaBottomBar(
                    currentRoute = currentRoute,
                    onSelect = { route ->
                        navBarTick++
                        navigateTo(route)
                    },
                )
            }
        },
    ) { padding ->
        MayaNavHost(
            pagerState = pagerState,
            themeMode = themeMode,
            onThemeChange = onThemeChange,
            onPair = { showPairing = true },
            wakeRequest = wakeRequest,
            onWakeConsumed = onWakeConsumed,
            chatMenuRequest = chatMenuRequest,
            onChatMenuConsumed = { chatMenuRequest = 0 },
            modifier = Modifier
                .padding(padding)
                .consumeWindowInsets(padding)
                .pointerInput(Unit) {
                    var lastTapTime = 0L
                    var lastTapPosition = Offset.Unspecified
                    awaitEachGesture {
                        val down = awaitFirstDown(requireUnconsumed = false)
                        if (down.isConsumed) {
                            lastTapTime = 0L
                            return@awaitEachGesture
                        }
                        var upChange: PointerInputChange? = null
                        var cancelled = false
                        while (true) {
                            val event = awaitPointerEvent()
                            val change = event.changes.firstOrNull { it.id == down.id }
                            if (change == null || change.isConsumed) {
                                cancelled = true
                                break
                            }
                            if (change.changedToUpIgnoreConsumed()) {
                                upChange = change
                                break
                            }
                            if ((change.position - down.position).getDistance() >
                                viewConfiguration.touchSlop
                            ) {
                                cancelled = true
                                break
                            }
                        }
                        if (!cancelled && upChange != null) {
                            val now = upChange.uptimeMillis
                            val isDoubleTap = lastTapTime != 0L &&
                                now - lastTapTime <= viewConfiguration.doubleTapTimeoutMillis &&
                                (upChange.position - lastTapPosition).getDistance() <= 140f
                            if (isDoubleTap) {
                                lastTapTime = 0L
                                navBarVisible = true
                                navBarTick++
                            } else {
                                lastTapTime = now
                                lastTapPosition = upChange.position
                            }
                        } else {
                            lastTapTime = 0L
                        }
                    }
                },
        )
    }
}

@Composable
private fun MayaTopBar(
    state: ConnectionState,
    geminiReady: Boolean,
    phoneModelReady: Boolean,
    onOpenMenu: () -> Unit,
) {
    val dark = isNeonDark()
    val shape = RoundedCornerShape(24.dp)
    Row(
        modifier = Modifier
            .fillMaxWidth()
            .statusBarsPadding()
            .padding(horizontal = 16.dp, vertical = 10.dp)
            .clip(shape)
            .background(
                color = if (dark) Color(0x990A1B38) else MaterialTheme.colorScheme.surface.copy(alpha = 0.92f),
                shape = shape,
            )
            .border(1.dp, glassBorderBrush(dark), shape)
            .padding(start = 18.dp, end = 6.dp, top = 10.dp, bottom = 10.dp),
        verticalAlignment = Alignment.CenterVertically,
    ) {
        Text(
            text = stringResource(R.string.app_name).uppercase(),
            style = MaterialTheme.typography.titleLarge.copy(
                fontWeight = FontWeight.ExtraBold,
                letterSpacing = 1.8.sp,
                brush = Brush.linearGradient(
                    listOf(Color(0xFFB8EEFF), Color(0xFF5CC8FF), Color(0xFF7C9CFF)),
                ),
            ),
        )
        Spacer(modifier = Modifier.weight(1f))
        ConnectionChip(
            state = state,
            geminiReady = geminiReady,
            phoneModelReady = phoneModelReady,
        )
        IconButton(onClick = onOpenMenu, modifier = Modifier.size(40.dp)) {
            Icon(
                imageVector = Icons.Outlined.Settings,
                contentDescription = "Chats",
                tint = MaterialTheme.colorScheme.onSurfaceVariant,
                modifier = Modifier.size(21.dp),
            )
        }
    }
}

@Composable
private fun MayaBottomBar(currentRoute: String, onSelect: (String) -> Unit) {
    val dark = isNeonDark()
    val shape = RoundedCornerShape(28.dp)
    Box(
        modifier = Modifier
            .fillMaxWidth()
            .navigationBarsPadding()
            .padding(horizontal = 12.dp, vertical = 8.dp),
    ) {
        Row(
            modifier = Modifier
                .fillMaxWidth()
                .clip(shape)
                .background(
                    color = if (dark) Color(0xE60A1830) else MaterialTheme.colorScheme.surface.copy(alpha = 0.96f),
                    shape = shape,
                )
                .border(1.dp, glassBorderBrush(dark), shape)
                .padding(horizontal = 4.dp, vertical = 8.dp),
            verticalAlignment = Alignment.CenterVertically,
        ) {
            bottomItems.forEach { item ->
                val selected = currentRoute == item.route
                Column(
                    horizontalAlignment = Alignment.CenterHorizontally,
                    modifier = Modifier
                        .weight(1f)
                        .clip(RoundedCornerShape(16.dp))
                        .clickable(role = Role.Tab) { onSelect(item.route) }
                        .padding(vertical = 2.dp),
                ) {
                    Box(
                        modifier = Modifier
                            .size(36.dp)
                            .clip(CircleShape)
                            .background(
                                brush = if (selected) {
                                    Brush.linearGradient(
                                        listOf(
                                            MaterialTheme.colorScheme.primary,
                                            MaterialTheme.colorScheme.secondary,
                                        ),
                                    )
                                } else {
                                    Brush.linearGradient(
                                        listOf(
                                            MaterialTheme.colorScheme.surfaceVariant.copy(alpha = 0.55f),
                                            MaterialTheme.colorScheme.surfaceVariant.copy(alpha = 0.55f),
                                        ),
                                    )
                                },
                                shape = CircleShape,
                            )
                            .border(
                                width = 1.dp,
                                color = if (selected) {
                                    Color.White.copy(alpha = 0.28f)
                                } else {
                                    MaterialTheme.colorScheme.primary.copy(alpha = 0.22f)
                                },
                                shape = CircleShape,
                            ),
                        contentAlignment = Alignment.Center,
                    ) {
                        Icon(
                            imageVector = item.icon,
                            contentDescription = stringResource(item.label),
                            tint = if (selected) {
                                MaterialTheme.colorScheme.onPrimary
                            } else {
                                MaterialTheme.colorScheme.onSurfaceVariant
                            },
                            modifier = Modifier.size(19.dp),
                        )
                    }
                    Spacer(modifier = Modifier.size(2.dp))
                    Text(
                        text = stringResource(item.label),
                        style = MaterialTheme.typography.labelSmall,
                        fontWeight = if (selected) FontWeight.SemiBold else FontWeight.Medium,
                        color = if (selected) {
                            MaterialTheme.colorScheme.primary
                        } else {
                            MaterialTheme.colorScheme.onSurfaceVariant
                        },
                        maxLines = 1,
                    )
                }
            }
        }
    }
}

@Composable
private fun ConnectionChip(
    state: ConnectionState,
    geminiReady: Boolean,
    phoneModelReady: Boolean,
) {
    val dark = isNeonDark()
    val laptopConnected = state is ConnectionState.Connected
    val checking = state is ConnectionState.Checking
    // Gemini (cloud) is the active source only when the laptop is not
    // connected and no phone model takes priority. Laptop / phone model
    // run locally, so they show as Offline.
    val usingGemini = !laptopConnected && geminiReady && !phoneModelReady
    val dotColor = when {
        usingGemini -> if (dark) MayaSuccess else MayaSuccessLight
        checking -> if (dark) MayaWarning else MayaWarningLight
        else -> MaterialTheme.colorScheme.onSurfaceVariant
    }
    val label = when {
        usingGemini -> R.string.connection_online
        laptopConnected -> R.string.connection_offline
        checking -> R.string.connection_checking
        else -> R.string.connection_offline
    }
    NeonBadge(
        text = stringResource(label),
        color = dotColor,
        modifier = Modifier.padding(end = 2.dp),
    )
}
