package com.devaraj.maya.ui.pairing

import androidx.compose.foundation.background
import androidx.compose.foundation.border
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.PaddingValues
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.layout.systemBarsPadding
import androidx.compose.foundation.layout.width
import androidx.compose.foundation.lazy.LazyColumn
import androidx.compose.foundation.lazy.items
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.shape.CircleShape
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.foundation.text.KeyboardOptions
import androidx.compose.foundation.verticalScroll
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.automirrored.outlined.ArrowBack
import androidx.compose.material.icons.filled.CheckCircle
import androidx.compose.material.icons.outlined.Computer
import androidx.compose.material.icons.outlined.QrCodeScanner
import androidx.compose.material3.CircularProgressIndicator
import androidx.compose.material3.Icon
import androidx.compose.material3.IconButton
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.OutlinedTextField
import androidx.compose.material3.Surface
import androidx.compose.material3.Text
import androidx.compose.material3.TextButton
import androidx.compose.runtime.Composable
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.draw.drawBehind
import androidx.compose.ui.draw.shadow
import androidx.compose.ui.graphics.Brush
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.platform.LocalClipboardManager
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.res.stringResource
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.text.input.KeyboardType
import androidx.compose.ui.text.input.PasswordVisualTransformation
import androidx.compose.ui.text.style.TextAlign
import androidx.compose.ui.unit.dp
import androidx.lifecycle.compose.collectAsStateWithLifecycle
import androidx.lifecycle.viewmodel.compose.viewModel
import com.devaraj.maya.MayaApp
import com.devaraj.maya.R
import com.devaraj.maya.data.discovery.DiscoveredLaptop
import com.devaraj.maya.data.discovery.LaptopDiscovery
import com.devaraj.maya.p2p.P2pState
import com.devaraj.maya.ui.connection.reasonText
import com.devaraj.maya.ui.theme.GlassCard
import com.devaraj.maya.ui.theme.GlassPanel
import com.devaraj.maya.ui.theme.NeonBadge
import com.devaraj.maya.ui.theme.NeonPrimaryButton
import com.devaraj.maya.ui.theme.NeonSecondaryButton
import com.devaraj.maya.ui.theme.isNeonDark
import com.devaraj.maya.ui.theme.neonTextFieldColors
import com.journeyapps.barcodescanner.ScanContract
import com.journeyapps.barcodescanner.ScanOptions

@Composable
fun PairingScreen(
    onDone: () -> Unit,
    onBack: () -> Unit,
) {
    val context = LocalContext.current
    val app = context.applicationContext as MayaApp
    val factory = remember(app) {
        PairingViewModel.Factory(
            pairingRepository = app.container.pairingRepository,
            connectionRepository = app.container.connectionRepository,
            deviceIdentity = app.container.deviceIdentity,
            discovery = LaptopDiscovery(app),
            settingsStore = app.container.settingsStore,
            context = app.applicationContext,
        )
    }
    val viewModel: PairingViewModel = viewModel(factory = factory)
    val state by viewModel.state.collectAsStateWithLifecycle()

    val scanLauncher = androidx.activity.compose.rememberLauncherForActivityResult(
        contract = ScanContract(),
    ) { result -> result.contents?.let(viewModel::claimQr) }

    LaunchedEffect(Unit) {
        viewModel.startDiscovery()
    }

    LaunchedEffect(state.pin, state.step) {
        if (state.step == PairingStep.PIN && state.pin.length == PairingViewModel.PIN_LENGTH) {
            viewModel.submitPin()
        }
    }

    Surface(modifier = Modifier.fillMaxSize(), color = Color.Transparent) {
        Column(
            modifier = Modifier
                .fillMaxSize()
                .systemBarsPadding()
                .padding(horizontal = 18.dp, vertical = 10.dp),
        ) {
            Row(verticalAlignment = Alignment.CenterVertically) {
                if (state.step != PairingStep.CLAIMING) {
                    IconButton(
                        onClick = {
                            viewModel.reset()
                            onBack()
                        },
                    ) {
                        Icon(
                            imageVector = Icons.AutoMirrored.Outlined.ArrowBack,
                            contentDescription = stringResource(R.string.pairing_back),
                            tint = MaterialTheme.colorScheme.onBackground,
                        )
                    }
                }
                Text(
                    text = stringResource(R.string.pairing_title),
                    style = MaterialTheme.typography.titleLarge,
                    fontWeight = FontWeight.Bold,
                    color = MaterialTheme.colorScheme.onBackground,
                    modifier = Modifier.padding(start = 4.dp),
                )
            }

            when (state.step) {
                PairingStep.FIND -> FindLaptopSection(
                    state = state,
                    onHostChange = viewModel::onHostChange,
                    onPortChange = viewModel::onPortChange,
                    onSelect = viewModel::selectLaptop,
                    onContinue = viewModel::continueWithManualHost,
                    onCreateP2pOffer = viewModel::createP2pOffer,
                    onPasteP2pOffer = viewModel::acceptP2pOffer,
                    onPasteP2pAnswer = viewModel::acceptP2pAnswer,
                    onCloseP2p = viewModel::closeP2p,
                    onForgetPeer = viewModel::forgetP2pPeer,
                    onStartTunnel = viewModel::startP2pTunnel,
                    onStopTunnel = viewModel::stopP2pTunnel,
                    onP2pTurnHostChange = viewModel::onP2pTurnHostChange,
                    onP2pTurnUsernameChange = viewModel::onP2pTurnUsernameChange,
                    onP2pTurnCredentialChange = viewModel::onP2pTurnCredentialChange,
                    onHelperUrlChange = viewModel::onP2pHelperUrlChange,
                    onHelperRoomChange = viewModel::onP2pHelperRoomChange,
                    onNewHelperRoom = viewModel::newP2pHelperRoom,
                    onHelperOffer = viewModel::createOfferViaHelper,
                    onHelperAnswer = viewModel::acceptOfferViaHelper,
                    onScan = {
                        scanLauncher.launch(
                            ScanOptions().apply {
                                setDesiredBarcodeFormats(ScanOptions.QR_CODE)
                                setPrompt("Scan the Maya QR code")
                                setBeepEnabled(false)
                                setOrientationLocked(true)
                                setCaptureActivity(PortraitCaptureActivity::class.java)
                            },
                        )
                    },
                )

                PairingStep.PIN -> PinSection(
                    state = state,
                    onPinChange = viewModel::onPinChange,
                    onPair = viewModel::submitPin,
                    onBack = viewModel::backToFind,
                )

                PairingStep.CLAIMING -> Box(
                    modifier = Modifier.fillMaxSize(),
                    contentAlignment = Alignment.Center,
                ) {
                    GlassCard(
                        shape = RoundedCornerShape(24.dp),
                        contentPadding = PaddingValues(horizontal = 28.dp, vertical = 24.dp),
                    ) {
                        Column(horizontalAlignment = Alignment.CenterHorizontally) {
                            CircularProgressIndicator(
                                color = MaterialTheme.colorScheme.primary,
                                trackColor = MaterialTheme.colorScheme.primary.copy(alpha = 0.18f),
                            )
                            Text(
                                text = stringResource(R.string.pairing_pairing),
                                style = MaterialTheme.typography.bodyLarge,
                                color = MaterialTheme.colorScheme.onSurface,
                                modifier = Modifier.padding(top = 16.dp),
                            )
                        }
                    }
                }

                PairingStep.SUCCESS -> SuccessSection(
                    laptopName = state.paired?.name.orEmpty(),
                    onDone = {
                        viewModel.reset()
                        onDone()
                    },
                )
            }
        }
    }
}

@Composable
private fun FindLaptopSection(
    state: PairingUiState,
    onHostChange: (String) -> Unit,
    onPortChange: (String) -> Unit,
    onSelect: (DiscoveredLaptop) -> Unit,
    onContinue: () -> Unit,
    onCreateP2pOffer: () -> Unit,
    onPasteP2pOffer: (String) -> Unit,
    onPasteP2pAnswer: (String) -> Unit,
    onCloseP2p: () -> Unit,
    onForgetPeer: () -> Unit,
    onStartTunnel: () -> Unit,
    onStopTunnel: () -> Unit,
    onP2pTurnHostChange: (String) -> Unit,
    onP2pTurnUsernameChange: (String) -> Unit,
    onP2pTurnCredentialChange: (String) -> Unit,
    onHelperUrlChange: (String) -> Unit,
    onHelperRoomChange: (String) -> Unit,
    onNewHelperRoom: () -> Unit,
    onHelperOffer: () -> Unit,
    onHelperAnswer: () -> Unit,
    onScan: () -> Unit,
) {
    Column(
        modifier = Modifier
            .fillMaxSize()
            .verticalScroll(rememberScrollState())
            .padding(bottom = 24.dp),
    ) {
        Text(
            text = stringResource(R.string.pairing_find_title),
            style = MaterialTheme.typography.headlineMedium,
            fontWeight = FontWeight.Bold,
            color = MaterialTheme.colorScheme.onBackground,
            modifier = Modifier.padding(top = 10.dp),
        )
        Text(
            text = stringResource(R.string.pairing_find_hint),
            style = MaterialTheme.typography.bodyMedium,
            color = MaterialTheme.colorScheme.onSurfaceVariant,
            modifier = Modifier.padding(top = 6.dp),
        )

        if (state.discovering) {
            Row(
                verticalAlignment = Alignment.CenterVertically,
                modifier = Modifier.padding(top = 14.dp),
            ) {
                CircularProgressIndicator(
                    modifier = Modifier.size(18.dp),
                    strokeWidth = 2.dp,
                    color = MaterialTheme.colorScheme.primary,
                )
                Text(
                    text = stringResource(R.string.pairing_searching),
                    style = MaterialTheme.typography.bodyMedium,
                    color = MaterialTheme.colorScheme.onSurfaceVariant,
                    modifier = Modifier.padding(start = 10.dp),
                )
            }
        }

        Column(modifier = Modifier.padding(top = 8.dp)) {
            state.laptops.forEach { laptop ->
                LaptopRow(laptop = laptop, onClick = { onSelect(laptop) })
            }
            if (state.laptops.isEmpty() && !state.discovering) {
                Text(
                    text = stringResource(R.string.pairing_no_laptops),
                    style = MaterialTheme.typography.bodyMedium,
                    color = MaterialTheme.colorScheme.onSurfaceVariant,
                    modifier = Modifier.padding(vertical = 12.dp),
                )
            }
        }

        state.errorMessage?.let { message ->
            ErrorCard(
                message = state.errorReason?.let { reasonText(it) } ?: message,
                detail = state.errorMessage,
            )
        }

        GlassCard(
            shape = RoundedCornerShape(22.dp),
            contentPadding = PaddingValues(14.dp),
            modifier = Modifier.padding(top = 10.dp),
        ) {
            Text(
                text = stringResource(R.string.pairing_manual_title),
                style = MaterialTheme.typography.titleMedium,
                fontWeight = FontWeight.SemiBold,
                color = MaterialTheme.colorScheme.onSurface,
            )
            Row(
                verticalAlignment = Alignment.CenterVertically,
                horizontalArrangement = Arrangement.spacedBy(8.dp),
                modifier = Modifier
                    .fillMaxWidth()
                    .padding(top = 8.dp),
            ) {
                OutlinedTextField(
                    value = state.host,
                    onValueChange = onHostChange,
                    label = { Text(stringResource(R.string.pairing_host)) },
                    singleLine = true,
                    shape = RoundedCornerShape(14.dp),
                    colors = neonTextFieldColors(),
                    keyboardOptions = KeyboardOptions(keyboardType = KeyboardType.Uri),
                    modifier = Modifier.weight(1f),
                )
                OutlinedTextField(
                    value = state.port,
                    onValueChange = onPortChange,
                    label = { Text(stringResource(R.string.pairing_port)) },
                    singleLine = true,
                    shape = RoundedCornerShape(14.dp),
                    colors = neonTextFieldColors(),
                    keyboardOptions = KeyboardOptions(keyboardType = KeyboardType.Number),
                    modifier = Modifier.width(108.dp),
                )
            }

            NeonPrimaryButton(
                onClick = onContinue,
                enabled = state.host.isNotBlank(),
                modifier = Modifier
                    .fillMaxWidth()
                    .padding(top = 10.dp),
                contentPadding = PaddingValues(horizontal = 18.dp, vertical = 12.dp),
            ) {
                Text(text = stringResource(R.string.pairing_continue))
            }

            NeonSecondaryButton(
                onClick = onScan,
                modifier = Modifier
                    .fillMaxWidth()
                    .padding(top = 8.dp),
                contentPadding = PaddingValues(horizontal = 18.dp, vertical = 10.dp),
            ) {
                Icon(
                    imageVector = Icons.Outlined.QrCodeScanner,
                    contentDescription = null,
                    modifier = Modifier.size(18.dp),
                )
                Spacer(modifier = Modifier.width(8.dp))
                Text(text = stringResource(R.string.pairing_scan_qr))
            }
        }

        P2pSection(
            state = state,
            onCreateOffer = onCreateP2pOffer,
            onPasteOffer = onPasteP2pOffer,
            onPasteAnswer = onPasteP2pAnswer,
            onDisconnect = onCloseP2p,
            onForgetPeer = onForgetPeer,
            onStartTunnel = onStartTunnel,
            onStopTunnel = onStopTunnel,
            onTurnHostChange = onP2pTurnHostChange,
            onTurnUsernameChange = onP2pTurnUsernameChange,
            onTurnCredentialChange = onP2pTurnCredentialChange,
            onHelperUrlChange = onHelperUrlChange,
            onHelperRoomChange = onHelperRoomChange,
            onNewHelperRoom = onNewHelperRoom,
            onHelperOffer = onHelperOffer,
            onHelperAnswer = onHelperAnswer,
        )
    }
}

@Suppress("DEPRECATION") // LocalClipboardManager.getText remains the simplest synchronous paste path.
@Composable
private fun P2pSection(
    state: PairingUiState,
    onCreateOffer: () -> Unit,
    onPasteOffer: (String) -> Unit,
    onPasteAnswer: (String) -> Unit,
    onDisconnect: () -> Unit,
    onForgetPeer: () -> Unit,
    onStartTunnel: () -> Unit,
    onStopTunnel: () -> Unit,
    onTurnHostChange: (String) -> Unit,
    onTurnUsernameChange: (String) -> Unit,
    onTurnCredentialChange: (String) -> Unit,
    onHelperUrlChange: (String) -> Unit,
    onHelperRoomChange: (String) -> Unit,
    onNewHelperRoom: () -> Unit,
    onHelperOffer: () -> Unit,
    onHelperAnswer: () -> Unit,
) {
    val clipboard = LocalClipboardManager.current
    val pastedText: () -> String = {
        clipboard.getText()?.text?.toString()?.trim().orEmpty()
    }
    val relayExpanded = remember { mutableStateOf(false) }

    GlassCard(
        shape = RoundedCornerShape(22.dp),
        contentPadding = PaddingValues(14.dp),
        modifier = Modifier
            .fillMaxWidth()
            .padding(top = 12.dp),
    ) {
        Text(
            text = "Internet P2P (direct)",
            style = MaterialTheme.typography.titleMedium,
            fontWeight = FontWeight.SemiBold,
            color = MaterialTheme.colorScheme.onSurface,
        )
        Text(
            text = "STUN only unless you configure TURN. Paste the offer or answer from the other device.",
            style = MaterialTheme.typography.bodySmall,
            color = MaterialTheme.colorScheme.onSurfaceVariant,
            modifier = Modifier.padding(top = 4.dp),
        )

        Row(
            verticalAlignment = Alignment.CenterVertically,
            modifier = Modifier.padding(top = 8.dp),
        ) {
            Text(
                text = "State: ${state.p2pState.name}",
                style = MaterialTheme.typography.labelLarge,
                color = MaterialTheme.colorScheme.onSurface,
            )
            if (state.p2pTurnConfigured) {
                Spacer(modifier = Modifier.width(8.dp))
                NeonBadge(
                    text = "TURN relay",
                    color = MaterialTheme.colorScheme.secondary,
                    showDot = false,
                )
            }
        }
        if (state.p2pSas.isNotBlank()) {
            Text(
                text = "SAS: ${state.p2pSas}  (compare with the laptop)",
                style = MaterialTheme.typography.labelLarge,
                color = MaterialTheme.colorScheme.primary,
                modifier = Modifier.padding(top = 4.dp),
            )
            if (state.p2pPeerFingerprint.isNotBlank()) {
                Text(
                    text = "Peer fingerprint: ${state.p2pPeerFingerprint}",
                    style = MaterialTheme.typography.bodySmall,
                    color = MaterialTheme.colorScheme.onSurfaceVariant,
                )
            }
        }

        Row(
            horizontalArrangement = Arrangement.spacedBy(8.dp),
            modifier = Modifier.padding(top = 8.dp),
        ) {
            P2pSecondaryButton(
                text = "Create offer",
                onClick = onCreateOffer,
                modifier = Modifier.weight(1f),
            )
            P2pSecondaryButton(
                text = "Paste offer",
                onClick = { onPasteOffer(pastedText()) },
                modifier = Modifier.weight(1f),
            )
        }
        Row(
            horizontalArrangement = Arrangement.spacedBy(8.dp),
            modifier = Modifier.padding(top = 6.dp),
        ) {
            P2pSecondaryButton(
                text = "Paste answer",
                onClick = { onPasteAnswer(pastedText()) },
                modifier = Modifier.weight(1f),
            )
            P2pSecondaryButton(
                text = "Disconnect",
                onClick = onDisconnect,
                enabled = state.p2pState != P2pState.NEW,
                modifier = Modifier.weight(1f),
            )
        }

        if (state.p2pState == P2pState.CONNECTED) {
            Text(
                text = "Tunnel: this phone listens on 127.0.0.1:18420 and forwards to the laptop API (8420). " +
                    "The laptop listens on 127.0.0.1:18421 and forwards to this phone's server (8421).",
                style = MaterialTheme.typography.bodySmall,
                color = MaterialTheme.colorScheme.onSurfaceVariant,
                modifier = Modifier.padding(top = 8.dp),
            )
            Row(
                horizontalArrangement = Arrangement.spacedBy(8.dp),
                modifier = Modifier.padding(top = 6.dp),
            ) {
                P2pSecondaryButton(
                    text = "Start tunnel",
                    onClick = onStartTunnel,
                    modifier = Modifier.weight(1f),
                )
                P2pSecondaryButton(
                    text = "Stop tunnel",
                    onClick = onStopTunnel,
                    modifier = Modifier.weight(1f),
                )
            }
        }

        TextButton(
            onClick = onForgetPeer,
            modifier = Modifier.padding(top = 2.dp),
        ) {
            Text(
                text = "Forget pinned peer key",
                color = MaterialTheme.colorScheme.onSurfaceVariant,
            )
        }

        OutlinedTextField(
            value = state.p2pPayload,
            onValueChange = {},
            label = { Text(text = "Offer / answer / payload") },
            readOnly = true,
            minLines = 2,
            maxLines = 4,
            shape = RoundedCornerShape(14.dp),
            colors = neonTextFieldColors(),
            modifier = Modifier.fillMaxWidth().padding(top = 6.dp),
        )

        Text(
            text = "Optional WSS helper (offer/answer only)",
            style = MaterialTheme.typography.titleSmall,
            fontWeight = FontWeight.SemiBold,
            color = MaterialTheme.colorScheme.onSurface,
            modifier = Modifier.padding(top = 10.dp),
        )
        OutlinedTextField(
            value = state.p2pHelperUrl,
            onValueChange = onHelperUrlChange,
            label = { Text(text = "Helper URL") },
            placeholder = { Text(text = "wss://helper.example.com") },
            singleLine = true,
            shape = RoundedCornerShape(14.dp),
            colors = neonTextFieldColors(),
            modifier = Modifier.fillMaxWidth().padding(top = 4.dp),
        )
        OutlinedTextField(
            value = state.p2pHelperRoom,
            onValueChange = onHelperRoomChange,
            label = { Text(text = "Room id") },
            singleLine = true,
            shape = RoundedCornerShape(14.dp),
            colors = neonTextFieldColors(),
            modifier = Modifier.fillMaxWidth().padding(top = 4.dp),
        )
        Row(
            horizontalArrangement = Arrangement.spacedBy(6.dp),
            modifier = Modifier.padding(top = 6.dp),
        ) {
            P2pSecondaryButton(
                text = "New room",
                onClick = onNewHelperRoom,
                modifier = Modifier.weight(1f),
            )
            P2pSecondaryButton(
                text = "Offer",
                onClick = onHelperOffer,
                modifier = Modifier.weight(1f),
            )
            P2pSecondaryButton(
                text = "Answer",
                onClick = onHelperAnswer,
                modifier = Modifier.weight(1f),
            )
        }

        state.p2pError?.let { message ->
            ErrorCard(message = "P2P error", detail = message)
        }

        TextButton(onClick = { relayExpanded.value = !relayExpanded.value }) {
            Text(
                text = if (state.p2pTurnConfigured) {
                    "TURN relay: configured"
                } else {
                    "TURN relay: off (optional)"
                },
                color = MaterialTheme.colorScheme.primary,
            )
        }
        if (relayExpanded.value) {
            OutlinedTextField(
                value = state.p2pTurnHost,
                onValueChange = onTurnHostChange,
                label = { Text(text = "TURN host") },
                placeholder = { Text(text = "turn.example.com:3478") },
                singleLine = true,
                enabled = state.p2pTurnEditable,
                shape = RoundedCornerShape(14.dp),
                colors = neonTextFieldColors(),
                modifier = Modifier.fillMaxWidth(),
            )
            OutlinedTextField(
                value = state.p2pTurnUsername,
                onValueChange = onTurnUsernameChange,
                label = { Text(text = "TURN username") },
                singleLine = true,
                enabled = state.p2pTurnEditable,
                shape = RoundedCornerShape(14.dp),
                colors = neonTextFieldColors(),
                modifier = Modifier.fillMaxWidth().padding(top = 4.dp),
            )
            OutlinedTextField(
                value = state.p2pTurnCredential,
                onValueChange = onTurnCredentialChange,
                label = { Text(text = "TURN credential") },
                singleLine = true,
                enabled = state.p2pTurnEditable,
                shape = RoundedCornerShape(14.dp),
                colors = neonTextFieldColors(),
                visualTransformation = PasswordVisualTransformation(),
                keyboardOptions = KeyboardOptions(keyboardType = KeyboardType.Password),
                modifier = Modifier.fillMaxWidth().padding(top = 4.dp),
            )
            if (!state.p2pTurnEditable) {
                Text(
                    text = "Disconnect to change relay settings.",
                    style = MaterialTheme.typography.bodySmall,
                    color = MaterialTheme.colorScheme.onSurfaceVariant,
                    modifier = Modifier.padding(top = 4.dp),
                )
            }
        }
    }
}

@Composable
private fun P2pSecondaryButton(
    text: String,
    onClick: () -> Unit,
    modifier: Modifier = Modifier,
    enabled: Boolean = true,
) {
    NeonSecondaryButton(
        onClick = onClick,
        enabled = enabled,
        modifier = modifier,
        contentPadding = PaddingValues(horizontal = 8.dp, vertical = 9.dp),
    ) {
        Text(
            text = text,
            style = MaterialTheme.typography.labelLarge,
            fontWeight = FontWeight.SemiBold,
            maxLines = 1,
        )
    }
}

@Composable
private fun LaptopRow(laptop: DiscoveredLaptop, onClick: () -> Unit) {
    GlassCard(
        onClick = onClick,
        shape = RoundedCornerShape(20.dp),
        contentPadding = PaddingValues(14.dp),
        modifier = Modifier
            .fillMaxWidth()
            .padding(vertical = 4.dp),
    ) {
        Row(verticalAlignment = Alignment.CenterVertically) {
            Box(
                contentAlignment = Alignment.Center,
                modifier = Modifier
                    .size(42.dp)
                    .clip(RoundedCornerShape(14.dp))
                    .background(MaterialTheme.colorScheme.primary.copy(alpha = 0.16f)),
            ) {
                Icon(
                    imageVector = Icons.Outlined.Computer,
                    contentDescription = null,
                    tint = MaterialTheme.colorScheme.primary,
                    modifier = Modifier.size(22.dp),
                )
            }
            Column(modifier = Modifier.padding(start = 12.dp)) {
                Text(
                    text = laptop.name,
                    style = MaterialTheme.typography.titleMedium,
                    fontWeight = FontWeight.SemiBold,
                    color = MaterialTheme.colorScheme.onSurface,
                )
                Text(
                    text = "${laptop.host}:${laptop.port}",
                    style = MaterialTheme.typography.bodyMedium,
                    color = MaterialTheme.colorScheme.onSurfaceVariant,
                )
            }
        }
    }
}

@Composable
private fun PinSection(
    state: PairingUiState,
    onPinChange: (String) -> Unit,
    onPair: () -> Unit,
    onBack: () -> Unit,
) {
    Column(
        modifier = Modifier.fillMaxSize(),
        horizontalAlignment = Alignment.CenterHorizontally,
    ) {
        Text(
            text = stringResource(R.string.pairing_pin_title),
            style = MaterialTheme.typography.headlineMedium,
            fontWeight = FontWeight.Bold,
            color = MaterialTheme.colorScheme.onBackground,
            modifier = Modifier.padding(top = 24.dp),
        )
        Text(
            text = "${state.host}:${state.port}",
            style = MaterialTheme.typography.bodyLarge,
            color = MaterialTheme.colorScheme.onSurfaceVariant,
            modifier = Modifier.padding(top = 8.dp),
        )
        Text(
            text = stringResource(R.string.pairing_pin_hint),
            style = MaterialTheme.typography.bodyMedium,
            color = MaterialTheme.colorScheme.onSurfaceVariant,
            textAlign = TextAlign.Center,
            modifier = Modifier.padding(top = 12.dp, bottom = 24.dp),
        )

        PinInput(pin = state.pin, onPinChange = onPinChange)

        state.errorMessage?.let { message ->
            ErrorCard(
                message = state.errorReason?.let { reasonText(it) } ?: message,
                detail = state.errorMessage,
            )
        }

        NeonPrimaryButton(
            onClick = onPair,
            enabled = state.pin.length == PairingViewModel.PIN_LENGTH,
            modifier = Modifier
                .fillMaxWidth()
                .padding(top = 24.dp),
        ) {
            Text(text = stringResource(R.string.pairing_pair))
        }
        TextButton(onClick = onBack) {
            Text(
                text = stringResource(R.string.pairing_back),
                color = MaterialTheme.colorScheme.onSurfaceVariant,
            )
        }
    }
}

@Composable
private fun SuccessSection(laptopName: String, onDone: () -> Unit) {
    val primary = MaterialTheme.colorScheme.primary
    Column(
        modifier = Modifier.fillMaxSize(),
        horizontalAlignment = Alignment.CenterHorizontally,
        verticalArrangement = Arrangement.Center,
    ) {
        Box(
            contentAlignment = Alignment.Center,
            modifier = Modifier
                .size(120.dp)
                .drawBehind {
                    drawCircle(
                        brush = Brush.radialGradient(
                            listOf(primary.copy(alpha = 0.38f), Color.Transparent),
                        ),
                        radius = size.minDimension / 2f,
                    )
                },
        ) {
            Box(
                contentAlignment = Alignment.Center,
                modifier = Modifier
                    .size(78.dp)
                    .shadow(14.dp, CircleShape, spotColor = primary)
                    .clip(CircleShape)
                    .background(
                        Brush.linearGradient(
                            listOf(Color(0xFF38BDF8), Color(0xFF3B82F6), Color(0xFF22D3EE)),
                        ),
                        CircleShape,
                    )
                    .border(1.dp, Color.White.copy(alpha = 0.3f), CircleShape),
            ) {
                Icon(
                    imageVector = Icons.Filled.CheckCircle,
                    contentDescription = null,
                    tint = Color.White,
                    modifier = Modifier.size(40.dp),
                )
            }
        }
        Text(
            text = stringResource(R.string.pairing_success_title, laptopName),
            style = MaterialTheme.typography.headlineMedium,
            fontWeight = FontWeight.Bold,
            color = MaterialTheme.colorScheme.onBackground,
            textAlign = TextAlign.Center,
            modifier = Modifier.padding(top = 24.dp),
        )
        NeonPrimaryButton(
            onClick = onDone,
            modifier = Modifier
                .fillMaxWidth()
                .padding(top = 32.dp),
        ) {
            Text(text = stringResource(R.string.pairing_start_chat))
        }
    }
}

@Composable
private fun ErrorCard(message: String, detail: String?) {
    val error = MaterialTheme.colorScheme.error
    val dark = isNeonDark()
    val shape = RoundedCornerShape(16.dp)
    Column(
        modifier = Modifier
            .fillMaxWidth()
            .padding(top = 12.dp)
            .clip(shape)
            .background(error.copy(alpha = if (dark) 0.14f else 0.09f), shape)
            .border(1.dp, error.copy(alpha = if (dark) 0.45f else 0.35f), shape)
            .padding(horizontal = 14.dp, vertical = 11.dp),
    ) {
        Text(
            text = message,
            style = MaterialTheme.typography.bodyMedium,
            color = if (dark) Color(0xFFFCA5A5) else MaterialTheme.colorScheme.onErrorContainer,
        )
        if (!detail.isNullOrBlank() && detail != message) {
            Text(
                text = detail,
                style = MaterialTheme.typography.labelSmall,
                color = if (dark) Color(0xFFFCA5A5).copy(alpha = 0.85f) else MaterialTheme.colorScheme.onErrorContainer,
                modifier = Modifier.padding(top = 4.dp),
            )
        }
    }
}
