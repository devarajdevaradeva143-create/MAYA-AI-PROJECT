package com.devaraj.maya.ui.voice

import android.app.Application
import android.content.Intent
import android.os.Bundle
import android.os.SystemClock
import android.speech.RecognitionListener
import android.speech.RecognizerIntent
import android.speech.SpeechRecognizer
import android.speech.tts.TextToSpeech
import android.speech.tts.UtteranceProgressListener
import android.util.Log
import androidx.lifecycle.ViewModel
import androidx.lifecycle.ViewModelProvider
import androidx.lifecycle.viewModelScope
import com.devaraj.maya.data.cloud.GeminiRepository
import com.devaraj.maya.data.cloud.GeminiTtsRepository
import com.devaraj.maya.data.model.OnDeviceModelManager
import com.devaraj.maya.data.persona.PersonaPrompts
import com.devaraj.maya.data.prefs.SettingsStore
import com.devaraj.maya.data.remote.ApiClient
import com.devaraj.maya.data.remote.ChatMessageDto
import com.devaraj.maya.data.remote.ChatRequest
import com.devaraj.maya.data.remote.ConnectionRepository
import com.devaraj.maya.data.remote.ConnectionState
import com.devaraj.maya.data.repo.ChatRepository
import com.devaraj.maya.domain.model.AiSource
import com.devaraj.maya.domain.model.MessageRole
import com.devaraj.maya.domain.model.OperatingMode
import com.devaraj.maya.service.WakeForegroundService
import com.devaraj.maya.voice.GeminiVoicePlayer
import com.devaraj.maya.voice.PiperTts
import com.devaraj.maya.voice.SentenceBuffer
import com.devaraj.maya.voice.SpeechText
import java.util.Locale
import kotlin.coroutines.resume
import kotlinx.coroutines.CancellationException
import kotlinx.coroutines.Deferred
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.Job
import kotlinx.coroutines.async
import kotlinx.coroutines.channels.Channel
import kotlinx.coroutines.coroutineScope
import kotlinx.coroutines.delay
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.flow.asStateFlow
import kotlinx.coroutines.flow.update
import kotlinx.coroutines.launch
import kotlinx.coroutines.suspendCancellableCoroutine
import kotlinx.coroutines.withContext
import kotlin.text.isNotBlank

enum class VoicePhase {
    Idle,
    Listening,
    Transcribing,
    Thinking,
    Speaking,
    Error,
}

data class VoiceUiState(
    val phase: VoicePhase = VoicePhase.Idle,
    val transcript: String = "",
    val reply: String = "",
    val recent: List<String> = emptyList(),
    val errorResId: Int? = null,
    val recognizerAvailable: Boolean = true,
    /** "auto", "en" or "ta". */
    val sttLanguage: String = "auto",
    /** "system" or "piper". */
    val ttsEngine: String = "system",
    /** Speech output volume, 0f..1f. */
    val ttsVolume: Float = 1.0f,
    val operatingMode: OperatingMode = OperatingMode.AI,
    val piperAvailable: Boolean = false,
    /** True while a hands-free session is running (auto re-listens after each reply). */
    val handsFree: Boolean = false,
)

class VoiceViewModel(
    private val app: Application,
    private val chatRepository: ChatRepository,
    private val connectionRepository: ConnectionRepository,
    private val apiClient: ApiClient,
    private val settingsStore: SettingsStore,
    private val piperTts: PiperTts?,
    private val geminiRepository: GeminiRepository?,
    private val onDeviceModel: OnDeviceModelManager?,
    private val geminiTts: GeminiTtsRepository?,
    private val geminiVoicePlayer: GeminiVoicePlayer?,
) : ViewModel() {

    private data class PendingSpeak(val text: String, val generation: Int)

    private val _state = MutableStateFlow(VoiceUiState())
    val state: StateFlow<VoiceUiState> = _state.asStateFlow()

    private var speechRecognizer: SpeechRecognizer? = null
    private var tts: TextToSpeech? = null
    private var ttsReady = false
    private var ttsInitFailed = false
    private var activeConversationId: String? = null
    private var pendingSpeak: PendingSpeak? = null
    private var currentTtsEngine: String = "system"
    private var currentTtsSpeed: Float = 1.0f
    private var currentTtsVolume: Float = 1.0f
    private var currentGeminiKey: String = ""
    private var currentSttLanguage: String = "auto"
    private var wakeMicPaused = false
    private var listenGeneration = 0
    private var turnGeneration = 0
    private var listenStartedAt = 0L
    private var turnStartedAt = 0L
    private var conversationActive = false
    private var autoListenJob: Job? = null
    private var turnJob: Job? = null
    private var systemUtteranceId: String? = null
    private var utteranceCounter = 0
    private var rmsLogTick = 0

    private fun log(message: String) {
        Log.d("MayaVoice", message)
    }

    init {
        _state.update {
            it.copy(
                recognizerAvailable = SpeechRecognizer.isRecognitionAvailable(app),
                piperAvailable = piperTts?.isLoaded == true,
            )
        }
        initTts()
        viewModelScope.launch {
            settingsStore.settings.collect { s ->
                currentTtsEngine = s.ttsEngine
                currentTtsSpeed = s.ttsSpeed
                currentTtsVolume = s.ttsVolume
                currentGeminiKey = s.geminiApiKey
                currentSttLanguage = s.sttLanguage
                _state.update {
                    it.copy(
                        sttLanguage = s.sttLanguage,
                        ttsEngine = s.ttsEngine,
                        ttsVolume = s.ttsVolume,
                        operatingMode = s.operatingMode,
                    )
                }
            }
        }
        viewModelScope.launch {
            val conversation = chatRepository.latestConversation() ?: chatRepository.ensureConversation()
            activeConversationId = conversation.id
        }
    }

    private fun initTts() {
        tts = TextToSpeech(app) { status ->
            ttsReady = status == TextToSpeech.SUCCESS
            ttsInitFailed = !ttsReady
            if (!ttsReady) {
                // Never leave the orb stuck on "Speaking..." / listening when
                // the engine could not start (disabled engine, missing data).
                pendingSpeak = null
                if (conversationActive) {
                    stop()
                    _state.update {
                        it.copy(
                            phase = VoicePhase.Error,
                            errorResId = com.devaraj.maya.R.string.voice_error_tts_unavailable,
                        )
                    }
                }
            } else {
                tts?.setOnUtteranceProgressListener(object : UtteranceProgressListener() {
                    override fun onStart(utteranceId: String?) {}
                    override fun onDone(utteranceId: String?) {
                        handleSystemUtteranceEnded(utteranceId)
                    }

                    @Deprecated("Deprecated in Java")
                    override fun onError(utteranceId: String?) {
                        handleSystemUtteranceEnded(utteranceId)
                    }

                    override fun onError(utteranceId: String?, errorCode: Int) {
                        handleSystemUtteranceEnded(utteranceId)
                    }
                })
                val queued = pendingSpeak
                pendingSpeak = null
                if (queued != null && queued.generation == turnGeneration) {
                    speakSystem(queued.text, queued.generation)
                }
            }
        }
    }

    /**
     * Starts a hands-free conversation. Maya listens, answers, and then
     * listens again automatically until the user taps Stop, leaves the
     * voice page, or a turn fails.
     */
    fun startListening() {
        if (_state.value.phase == VoicePhase.Listening) return
        autoListenJob?.cancel()
        autoListenJob = null
        turnJob?.cancel()
        turnJob = null
        turnGeneration++
        systemUtteranceId = null
        pendingSpeak = null
        stopSpeakingInternal()
        conversationActive = true
        _state.update { it.copy(handsFree = true) }
        beginListening()
    }

    private fun beginListening() {
        if (!conversationActive) return
        if (!SpeechRecognizer.isRecognitionAvailable(app)) {
            failTurn(turnGeneration, com.devaraj.maya.R.string.voice_error_stt_unavailable)
            _state.update { it.copy(recognizerAvailable = false) }
            return
        }
        val intent = buildSttIntent()

        // The background wake listener keeps the mic open. Pause it for the
        // whole conversation so the recognizer hears the user instead of
        // silence; it is resumed by endConversation()/stop().
        val pausedNow = pauseWakeMic()

        val generation = ++listenGeneration
        listenStartedAt = SystemClock.elapsedRealtime()
        log("start mode=$currentSttLanguage lang=${intent.getStringExtra(RecognizerIntent.EXTRA_LANGUAGE)} wakePaused=$pausedNow")
        _state.update {
            it.copy(phase = VoicePhase.Listening, transcript = "", reply = "", errorResId = null)
        }
        viewModelScope.launch {
            if (pausedNow) delay(300) // let AudioRecord release the mic
            if (generation != listenGeneration) return@launch
            try {
                speechRecognizer?.destroy()
                speechRecognizer = SpeechRecognizer.createSpeechRecognizer(app).apply {
                    setRecognitionListener(createListener(generation))
                    startListening(intent)
                }
            } catch (e: Exception) {
                log("recognizer create failed: ${e.message}")
                failTurn(turnGeneration, com.devaraj.maya.R.string.voice_error_stt_unavailable)
            }
        }
    }

    /** Pauses the wake listener's mic for a conversation. True only when it just paused. */
    private fun pauseWakeMic(): Boolean {
        if (wakeMicPaused) return false
        if (!WakeForegroundService.isRunning) return false
        wakeMicPaused = true
        WakeForegroundService.pauseMic()
        return true
    }

    /** Give the mic back to the wake listener after the voice session. */
    private fun resumeWakeMic() {
        if (!wakeMicPaused) return
        wakeMicPaused = false
        WakeForegroundService.resumeMic()
    }

    /** Ends a hands-free conversation, cancelling pending auto-listen. */
    private fun endConversation() {
        conversationActive = false
        autoListenJob?.cancel()
        autoListenJob = null
        resumeWakeMic()
        _state.update { if (it.handsFree) it.copy(handsFree = false) else it }
    }

    fun setSttLanguage(mode: String) {
        if (mode != "auto" && mode != "en" && mode != "ta") return
        currentSttLanguage = mode
        _state.update { it.copy(sttLanguage = mode) }
        viewModelScope.launch { settingsStore.setSttLanguage(mode) }
    }

    fun setTtsEngine(engine: String) {
        if (engine != "system" && engine != "piper") return
        currentTtsEngine = engine
        _state.update { it.copy(ttsEngine = engine) }
        viewModelScope.launch { settingsStore.setTtsEngine(engine) }
    }

    fun setTtsVolume(volume: Float) {
        val level = volume.coerceIn(0f, 1f)
        currentTtsVolume = level
        _state.update { it.copy(ttsVolume = level) }
        viewModelScope.launch { settingsStore.setTtsVolume(level) }
    }

    fun setOperatingMode(mode: OperatingMode) {
        _state.update { it.copy(operatingMode = mode) }
        viewModelScope.launch { settingsStore.setOperatingMode(mode) }
    }

    /**
     * Build the recognizer request for the selected language.
     *
     * Auto keeps the phone language as the base and asks the recognizer to
     * detect/switch to Tamil or Indian English. Tamil mode pins `ta-IN`
     * directly, which is the reliable path when the phone locale is English.
     */
    private fun buildSttIntent(): Intent {
        val deviceTag = Locale.getDefault().toLanguageTag()
        val intent = Intent(RecognizerIntent.ACTION_RECOGNIZE_SPEECH).apply {
            putExtra(RecognizerIntent.EXTRA_LANGUAGE_MODEL, RecognizerIntent.LANGUAGE_MODEL_FREE_FORM)
            putExtra(RecognizerIntent.EXTRA_PARTIAL_RESULTS, true)
            putExtra(RecognizerIntent.EXTRA_MAX_RESULTS, 1)
            // Tamil usually needs the online model on phones that only have
            // the device language installed on-device.
            putExtra(RecognizerIntent.EXTRA_PREFER_OFFLINE, false)
        }
        when (currentSttLanguage) {
            "ta" -> intent.putExtra(RecognizerIntent.EXTRA_LANGUAGE, "ta-IN")
            "en" -> intent.putExtra(RecognizerIntent.EXTRA_LANGUAGE, deviceTag)
            else -> {
                val allowed = arrayListOf(deviceTag, "ta-IN", "en-IN")
                    .filter { it.isNotBlank() }
                    .distinct()
                intent.putExtra(RecognizerIntent.EXTRA_LANGUAGE, deviceTag)
                intent.putExtra(RecognizerIntent.EXTRA_ENABLE_LANGUAGE_DETECTION, true)
                intent.putExtra(
                    RecognizerIntent.EXTRA_ENABLE_LANGUAGE_SWITCH,
                    RecognizerIntent.LANGUAGE_SWITCH_BALANCED,
                )
                intent.putStringArrayListExtra(
                    RecognizerIntent.EXTRA_LANGUAGE_DETECTION_ALLOWED_LANGUAGES,
                    ArrayList(allowed),
                )
                intent.putStringArrayListExtra(
                    RecognizerIntent.EXTRA_LANGUAGE_SWITCH_ALLOWED_LANGUAGES,
                    ArrayList(allowed),
                )
            }
        }
        return intent
    }

    /** Ends the conversation immediately (Stop button, page left, app in background). */
    fun stop() {
        listenGeneration++
        turnGeneration++
        autoListenJob?.cancel()
        autoListenJob = null
        turnJob?.cancel()
        turnJob = null
        systemUtteranceId = null
        pendingSpeak = null
        try { speechRecognizer?.stopListening() } catch (_: Exception) {}
        try { speechRecognizer?.cancel() } catch (_: Exception) {}
        stopSpeakingInternal()
        conversationActive = false
        resumeWakeMic()
        _state.update { s ->
            s.copy(
                phase = VoicePhase.Idle,
                errorResId = null,
                handsFree = false,
            )
        }
    }

    fun stopSpeaking() {
        systemUtteranceId = null
        stopSpeakingInternal()
        _state.update { s -> if (s.phase == VoicePhase.Speaking) s.copy(phase = VoicePhase.Idle) else s }
    }

    private fun stopSpeakingInternal() {
        try { tts?.stop() } catch (_: Exception) {}
        piperTts?.stop()
        geminiVoicePlayer?.stop()
    }

    /**
     * One listener per recognizer instance. Callbacks from a recognizer that
     * was already destroyed/restarted (stale generation) are ignored so they
     * can never fail or corrupt the current turn.
     */
    private fun createListener(generation: Int): RecognitionListener = object : RecognitionListener {
        private fun active(): Boolean = generation == listenGeneration && conversationActive

        override fun onReadyForSpeech(params: Bundle?) {
            if (!active()) return
            log("ready t=${SystemClock.elapsedRealtime() - listenStartedAt}ms")
            _state.update { it.copy(phase = VoicePhase.Listening, errorResId = null) }
        }

        override fun onBeginningOfSpeech() {
            if (!active()) return
            log("speech start t=${SystemClock.elapsedRealtime() - listenStartedAt}ms")
        }

        override fun onRmsChanged(rmsdB: Float) {
            if (!active()) return
            if (rmsLogTick++ % 25 == 0) log("rms=$rmsdB")
        }

        override fun onBufferReceived(buffer: ByteArray?) {}
        override fun onEndOfSpeech() {
            if (!active()) return
            log("speech end t=${SystemClock.elapsedRealtime() - listenStartedAt}ms")
            _state.update { it.copy(phase = VoicePhase.Transcribing) }
        }

        override fun onError(error: Int) {
            if (!active()) return
            log("error=$error t=${SystemClock.elapsedRealtime() - listenStartedAt}ms")
            listenGeneration++
            // In hands-free mode silence is not an error: just listen again
            // until the user speaks or taps Stop.
            if (error == SpeechRecognizer.ERROR_NO_MATCH ||
                error == SpeechRecognizer.ERROR_SPEECH_TIMEOUT
            ) {
                log("no speech detected, re-listening")
                scheduleAutoListen(turnGeneration, SILENCE_RETRY_DELAY_MS)
                return
            }
            val res = when (error) {
                SpeechRecognizer.ERROR_INSUFFICIENT_PERMISSIONS -> com.devaraj.maya.R.string.voice_mic_permission_body
                SpeechRecognizer.ERROR_AUDIO -> com.devaraj.maya.R.string.voice_error_audio
                SpeechRecognizer.ERROR_RECOGNIZER_BUSY -> com.devaraj.maya.R.string.voice_error_mic_busy
                SpeechRecognizer.ERROR_NETWORK,
                SpeechRecognizer.ERROR_NETWORK_TIMEOUT -> com.devaraj.maya.R.string.voice_error_network
                SpeechRecognizer.ERROR_LANGUAGE_NOT_SUPPORTED,
                SpeechRecognizer.ERROR_LANGUAGE_UNAVAILABLE -> if (currentSttLanguage == "ta") {
                    com.devaraj.maya.R.string.voice_error_tamil_unavailable
                } else {
                    com.devaraj.maya.R.string.voice_error_language
                }
                else -> com.devaraj.maya.R.string.voice_error_generic
            }
            failTurn(turnGeneration, res)
        }

        override fun onLanguageDetection(results: Bundle) {
            if (!active()) return
            val language = results.getString(SpeechRecognizer.DETECTED_LANGUAGE)
            val confidence = results.getInt(
                SpeechRecognizer.LANGUAGE_DETECTION_CONFIDENCE_LEVEL,
                SpeechRecognizer.LANGUAGE_DETECTION_CONFIDENCE_LEVEL_UNKNOWN,
            )
            log("language detected=$language confidence=$confidence")
        }

        override fun onResults(results: Bundle?) {
            if (!active()) return
            listenGeneration++
            val text = results
                ?.getStringArrayList(SpeechRecognizer.RESULTS_RECOGNITION)
                ?.firstOrNull()
                ?.trim()
                .orEmpty()
            log("results=${text.take(100)} stt=${SystemClock.elapsedRealtime() - listenStartedAt}ms")
            if (text.isBlank()) {
                log("blank result, re-listening")
                scheduleAutoListen(turnGeneration, SILENCE_RETRY_DELAY_MS)
                return
            }
            onTranscriptFinal(text)
        }

        override fun onPartialResults(partialResults: Bundle?) {
            if (!active()) return
            val text = partialResults
                ?.getStringArrayList(SpeechRecognizer.RESULTS_RECOGNITION)
                ?.firstOrNull()
                ?.trim()
                .orEmpty()
            if (text.isNotBlank()) {
                log("partial=${text.take(100)}")
                _state.update { it.copy(transcript = text) }
            }
        }

        override fun onEvent(eventType: Int, params: Bundle?) {}
    }

    private fun onTranscriptFinal(text: String) {
        _state.update {
            it.copy(
                transcript = text,
                phase = VoicePhase.Thinking,
                errorResId = null,
                recent = (listOf(text) + it.recent).distinct().take(10),
            )
        }
        sendToMaya(text)
    }

    private fun sendToMaya(text: String) {
        val gen = ++turnGeneration
        turnJob?.cancel()
        turnStartedAt = SystemClock.elapsedRealtime()
        turnJob = viewModelScope.launch {
            try {
                val conversationId = activeConversationId ?: chatRepository.ensureConversation().id.also {
                    activeConversationId = it
                }
                chatRepository.addUserMessage(conversationId, text)
                val history = chatRepository.historyForRequest(conversationId).mapNotNull { msg ->
                    when (msg.role) {
                        MessageRole.USER -> ChatMessageDto("user", msg.content)
                        MessageRole.MAYA -> ChatMessageDto("assistant", msg.content)
                        MessageRole.ASSISTANT -> ChatMessageDto("assistant", msg.content)
                        else -> null
                    }
                }

                val connection = connectionRepository.state.value
                val modelReady = onDeviceModel?.status?.value?.valid == true
                val geminiReady = geminiRepository != null && currentGeminiKey.isNotBlank()
                log("send connected=${connection is ConnectionState.Connected} model=$modelReady gemini=$geminiReady")

                when {
                    connection is ConnectionState.Connected -> {
                        val replyText = withContext(Dispatchers.IO) {
                            val response = apiClient.api(connection.device.host, connection.device.port).chat(
                                ChatRequest(
                                    conversationId = conversationId,
                                    persona = "maya",
                                    messages = history,
                                ),
                            )
                            val cleaned = response.reply.trim()
                            chatRepository.addMayaMessage(
                                conversationId = conversationId,
                                text = cleaned,
                                model = response.model,
                                source = AiSource.LAPTOP,
                            )
                            cleaned
                        }
                        deliverReply(gen, replyText, AiSource.LAPTOP)
                    }
                    modelReady -> {
                        val replyText = withContext(Dispatchers.IO) {
                            val prompt = buildVoicePrompt(history)
                            val result = onDeviceModel!!.generate(prompt, 1024)
                            val reply = result.getOrDefault("").trim()
                            if (reply.isNotBlank()) {
                                chatRepository.addMayaMessage(
                                    conversationId = conversationId,
                                    text = reply,
                                    source = AiSource.PHONE,
                                )
                            }
                            reply
                        }
                        deliverReply(gen, replyText, AiSource.PHONE)
                    }
                    geminiReady -> {
                        val messages = history.mapNotNull { msg ->
                            when (msg.role) {
                                "user" -> GeminiRepository.GeminiMessage("user", msg.content)
                                "assistant" -> if (msg.content.isNotBlank()) {
                                    GeminiRepository.GeminiMessage("assistant", msg.content)
                                } else null
                                else -> null
                            }
                        }
                        val usePiper = currentTtsEngine == "piper" && piperTts?.isLoaded == true
                        if (messages.isEmpty()) {
                            failTurn(gen, com.devaraj.maya.R.string.voice_error_generic)
                        } else if (!usePiper && geminiTts != null && geminiVoicePlayer != null) {
                            streamCloudReply(gen, conversationId, messages)
                        } else {
                            val reply = withContext(Dispatchers.IO) {
                                geminiRepository!!.chat(
                                    messages = messages,
                                    systemPrompt = PersonaPrompts.forVoice(),
                                    maxTokens = 1024,
                                )
                            }
                            withContext(Dispatchers.IO) {
                                chatRepository.addMayaMessage(
                                    conversationId = conversationId,
                                    text = reply.text,
                                    model = reply.model,
                                    source = AiSource.CLOUD,
                                )
                            }
                            deliverReply(gen, reply.text.trim(), AiSource.CLOUD)
                        }
                    }
                    else -> failTurn(gen, com.devaraj.maya.R.string.voice_error_no_connection)
                }
            } catch (ce: CancellationException) {
                throw ce
            } catch (e: Exception) {
                log("send failed: ${e.message}")
                failTurn(gen, com.devaraj.maya.R.string.voice_error_generic)
            }
        }
    }

    private fun deliverReply(gen: Int, replyText: String, source: AiSource) {
        if (gen != turnGeneration) return
        val elapsed = SystemClock.elapsedRealtime() - turnStartedAt
        log("reply source=$source len=${replyText.length} in ${elapsed}ms")
        if (replyText.isBlank()) {
            failTurn(gen, com.devaraj.maya.R.string.voice_error_generic)
            return
        }
        _state.update { it.copy(reply = replyText) }
        speak(replyText, source, gen)
    }

    /**
     * Streams a Gemini reply and speaks it sentence by sentence.
     *
     * The first completed sentence goes to Gemini TTS while the rest of the
     * reply is still generating, and the next clip is synthesised while the
     * current one plays — so audio starts much sooner than waiting for the
     * whole reply and then for a whole-reply TTS request.
     */
    private suspend fun streamCloudReply(
        gen: Int,
        conversationId: String,
        messages: List<GeminiRepository.GeminiMessage>,
    ) {
        val ttsRepo = geminiTts ?: return
        val player = geminiVoicePlayer ?: return
        val sentences = Channel<String>(Channel.UNLIMITED)
        val fullText = StringBuilder()
        var spokenAny = false
        var fallbackText: String? = null

        coroutineScope {
            val producer = launch(Dispatchers.IO) {
                val buffer = SentenceBuffer()
                try {
                    val reply = geminiRepository!!.chatStream(
                        messages = messages,
                        systemPrompt = PersonaPrompts.forVoice(),
                        maxTokens = 1024,
                        onDelta = { delta ->
                            synchronized(fullText) { fullText.append(delta) }
                            for (sentence in buffer.append(delta)) {
                                val clean = SpeechText.strip(sentence)
                                if (clean.isNotBlank()) sentences.trySend(clean)
                            }
                            val partial = synchronized(fullText) { fullText.toString().trim() }
                            _state.update { s ->
                                if (s.phase == VoicePhase.Thinking) s.copy(reply = partial) else s
                            }
                        },
                    )
                    val tail = SpeechText.strip(buffer.flush())
                    if (tail.isNotBlank()) sentences.trySend(tail)
                    val finalText = synchronized(fullText) { fullText.toString().trim() }
                    log(
                        "cloud stream done model=${reply.model} len=${finalText.length} " +
                            "in ${SystemClock.elapsedRealtime() - turnStartedAt}ms",
                    )
                    if (finalText.isNotBlank() && gen == turnGeneration) {
                        chatRepository.addMayaMessage(
                            conversationId = conversationId,
                            text = finalText,
                            model = reply.model,
                            source = AiSource.CLOUD,
                        )
                    }
                } catch (ce: CancellationException) {
                    throw ce
                } catch (t: Throwable) {
                    log("cloud stream failed: ${t.message}")
                    // Keep whatever was already generated so the user still
                    // gets an answer when the connection drops mid-reply.
                    val tail = SpeechText.strip(buffer.flush())
                    if (tail.isNotBlank()) sentences.trySend(tail)
                    val partial = synchronized(fullText) { fullText.toString().trim() }
                    if (partial.isNotBlank() && gen == turnGeneration) {
                        runCatching {
                            chatRepository.addMayaMessage(
                                conversationId = conversationId,
                                text = partial,
                                source = AiSource.CLOUD,
                            )
                        }
                    }
                } finally {
                    sentences.close()
                }
            }

            var current = sentences.receiveCatching().getOrNull()
            var currentWav = current?.let { sentence ->
                async(Dispatchers.IO) { runCatching { ttsRepo.synthesize(sentence) } }
            }
            try {
                while (current != null) {
                    if (gen != turnGeneration) break
                    val wavResult = currentWav!!.await()
                    val wav = wavResult.getOrNull()
                    if (wav == null || wav.isEmpty()) {
                        log("gemini tts failed: ${wavResult.exceptionOrNull()?.message}")
                        fallbackText = collectRemaining(current, null, sentences)
                        break
                    }
                    if (!spokenAny) {
                        spokenAny = true
                        log("first audio in ${SystemClock.elapsedRealtime() - turnStartedAt}ms")
                        _state.update { s ->
                            if (s.phase == VoicePhase.Thinking) {
                                s.copy(phase = VoicePhase.Speaking, errorResId = null)
                            } else {
                                s
                            }
                        }
                    }
                    var next: String? = null
                    var nextWav: Deferred<Result<ByteArray>>? = null
                    // Play the current clip while the next sentence is received
                    // and synthesised in parallel, so audio starts immediately
                    // and never waits for the next sentence.
                    val played = coroutineScope {
                        val playback = async { playClip(player, wav) }
                        val upcoming = sentences.receiveCatching().getOrNull()
                        next = upcoming
                        if (upcoming != null) {
                            nextWav = async(Dispatchers.IO) {
                                runCatching { ttsRepo.synthesize(upcoming) }
                            }
                        }
                        val ok = playback.await()
                        if (!ok) nextWav?.cancel()
                        ok
                    }
                    if (!played) {
                        fallbackText = collectRemaining(current, next, sentences)
                        break
                    }
                    current = next
                    currentWav = nextWav
                }
            } finally {
                if (gen != turnGeneration) {
                    producer.cancel()
                    currentWav?.cancel()
                }
            }
            // Wait for the stream to finish so the chat row is saved and any
            // failure is known before deciding how the turn ends.
            producer.join()
        }

        if (gen != turnGeneration) return
        val fallback = fallbackText
        if (fallback != null) {
            val clean = SpeechText.strip(fallback)
            log("gemini tts fallback to system voice len=${clean.length}")
            if (clean.isNotBlank()) {
                speakSystem(clean, gen)
            } else {
                onReplySpoken(gen)
            }
            return
        }
        if (!spokenAny) {
            val reply = synchronized(fullText) { fullText.toString().trim() }
            if (reply.isBlank()) {
                failTurn(gen, com.devaraj.maya.R.string.voice_error_generic)
            } else {
                // Text existed but had nothing speakable (for example only emoji).
                onReplySpoken(gen)
            }
            return
        }
        log("reply source=CLOUD spoken in ${SystemClock.elapsedRealtime() - turnStartedAt}ms")
        onReplySpoken(gen)
    }

    /** Collects the current sentence plus every not-yet-spoken sentence. */
    private suspend fun collectRemaining(
        current: String?,
        next: String?,
        channel: Channel<String>,
    ): String {
        val parts = ArrayList<String>()
        if (!current.isNullOrBlank()) parts.add(current)
        if (!next.isNullOrBlank()) parts.add(next)
        while (true) {
            val item = channel.receiveCatching().getOrNull() ?: break
            if (item.isNotBlank()) parts.add(item)
        }
        return parts.joinToString(" ")
    }

    private suspend fun playClip(player: GeminiVoicePlayer, wav: ByteArray): Boolean =
        suspendCancellableCoroutine { cont ->
            val started = player.play(
                wav = wav,
                volume = currentTtsVolume,
                onDone = {
                    if (cont.isActive) cont.resume(true)
                },
                onError = {
                    if (cont.isActive) cont.resume(false)
                },
            )
            if (!started && cont.isActive) cont.resume(false)
            cont.invokeOnCancellation { player.stop() }
        }

    private fun buildVoicePrompt(history: List<ChatMessageDto>): String {
        val sb = StringBuilder()
        sb.append("You are Maya, a helpful personal AI assistant. Reply concisely in the same language as the user.\n\n")
        for (msg in history) {
            val role = if (msg.role == "user") "User" else "Maya"
            sb.append("$role: ${msg.content}\n")
        }
        sb.append("Maya: ")
        return sb.toString()
    }

    private fun speak(text: String, source: AiSource, gen: Int) {
        if (gen != turnGeneration) return
        val clean = SpeechText.strip(text)
        log("speak source=$source len=${clean.length}")
        if (clean.isBlank()) {
            onReplySpoken(gen)
            return
        }

        val usePiper = currentTtsEngine == "piper" && piperTts?.isLoaded == true

        if (usePiper) {
            _state.update { it.copy(phase = VoicePhase.Speaking, errorResId = null) }
            val ok = piperTts?.speak(clean, currentTtsSpeed) ?: false
            if (!ok) {
                speakSystem(clean, gen)
            } else {
                // Piper is still a stub without a completion callback; assume
                // a speaking duration so the hands-free loop keeps going.
                val estimate = (clean.length * 70L).coerceIn(800L, 20000L)
                viewModelScope.launch {
                    delay(estimate)
                    onReplySpoken(gen)
                }
            }
            return
        }

        speakSystem(clean, gen)
    }

    /**
     * Pick a TTS language that matches the reply. Tamil script needs `ta-IN`;
     * everything else uses the phone's current locale. If the engine lacks the
     * requested language we fall back to the default locale instead of
     * silently producing no audio.
     */
    private fun applyTtsLanguage(text: String): Boolean {
        val engine = tts ?: return false
        val desired = if (text.any { it.code in 0x0B80..0x0BFF }) {
            Locale.forLanguageTag("ta-IN")
        } else {
            Locale.getDefault()
        }
        val result = try {
            engine.setLanguage(desired)
        } catch (_: Exception) {
            TextToSpeech.LANG_NOT_SUPPORTED
        }
        if (result != TextToSpeech.LANG_MISSING_DATA && result != TextToSpeech.LANG_NOT_SUPPORTED) {
            return true
        }
        val fallback = try {
            engine.setLanguage(Locale.getDefault())
        } catch (_: Exception) {
            TextToSpeech.LANG_NOT_SUPPORTED
        }
        return fallback != TextToSpeech.LANG_MISSING_DATA && fallback != TextToSpeech.LANG_NOT_SUPPORTED
    }

    private fun speakSystem(text: String, gen: Int) {
        if (gen != turnGeneration) return
        val engine = tts
        if (!ttsReady || engine == null) {
            if (ttsInitFailed || engine == null) {
                pendingSpeak = null
                failTurn(gen, com.devaraj.maya.R.string.voice_error_tts_unavailable)
                return
            }
            // TTS is still initialising; queue the first reply.
            pendingSpeak = PendingSpeak(text, gen)
            _state.update { it.copy(phase = VoicePhase.Speaking, errorResId = null) }
            return
        }
        if (!applyTtsLanguage(text)) {
            failTurn(gen, com.devaraj.maya.R.string.voice_error_tts_unavailable)
            return
        }
        _state.update { it.copy(phase = VoicePhase.Speaking, errorResId = null) }
        try {
            engine.setSpeechRate(currentTtsSpeed.coerceIn(0.5f, 2.0f))
        } catch (_: Exception) {
            // Some engines reject speech-rate changes; keep the default rate.
        }
        val params = Bundle().apply {
            putFloat(TextToSpeech.Engine.KEY_PARAM_VOLUME, currentTtsVolume.coerceIn(0f, 1f))
        }
        val utteranceId = "maya-voice-${++utteranceCounter}"
        systemUtteranceId = utteranceId
        val result = try {
            engine.speak(text, TextToSpeech.QUEUE_FLUSH, params, utteranceId)
        } catch (_: Exception) {
            TextToSpeech.ERROR
        }
        if (result == TextToSpeech.ERROR) {
            systemUtteranceId = null
            failTurn(gen, com.devaraj.maya.R.string.voice_error_tts_unavailable)
        }
    }

    private fun handleSystemUtteranceEnded(utteranceId: String?) {
        if (utteranceId == null || utteranceId != systemUtteranceId) return
        systemUtteranceId = null
        log("tts done in ${SystemClock.elapsedRealtime() - turnStartedAt}ms")
        onReplySpoken(turnGeneration)
    }

    /** Called when Maya finished speaking (or there was nothing to say). */
    private fun onReplySpoken(gen: Int) {
        if (gen != turnGeneration) return
        if (!conversationActive) {
            _state.update { s ->
                if (s.phase == VoicePhase.Speaking || s.phase == VoicePhase.Thinking) {
                    s.copy(phase = VoicePhase.Idle)
                } else {
                    s
                }
            }
            return
        }
        log("reply done in ${SystemClock.elapsedRealtime() - turnStartedAt}ms, re-listening")
        scheduleAutoListen(gen)
    }

    private fun scheduleAutoListen(gen: Int, delayMs: Long = AUTO_LISTEN_DELAY_MS) {
        autoListenJob?.cancel()
        autoListenJob = viewModelScope.launch {
            delay(delayMs)
            if (gen == turnGeneration && conversationActive) {
                beginListening()
            }
        }
    }

    /** A turn could not complete: show the error and end the hands-free loop. */
    private fun failTurn(gen: Int, errorResId: Int) {
        if (gen != turnGeneration) return
        log("turn failed resId=$errorResId")
        endConversation()
        _state.update { s ->
            s.copy(phase = VoicePhase.Error, errorResId = errorResId, handsFree = false)
        }
    }

    fun clearError() {
        _state.update { if (it.phase == VoicePhase.Error) it.copy(phase = VoicePhase.Idle, errorResId = null) else it.copy(errorResId = null) }
    }

    override fun onCleared() {
        conversationActive = false
        autoListenJob?.cancel()
        turnJob?.cancel()
        resumeWakeMic()
        try { speechRecognizer?.destroy() } catch (_: Exception) {}
        try { tts?.stop() } catch (_: Exception) {}
        try { tts?.shutdown() } catch (_: Exception) {}
        piperTts?.shutdown()
        geminiVoicePlayer?.release()
        super.onCleared()
    }

    class Factory(
        private val app: Application,
        private val chatRepository: ChatRepository,
        private val connectionRepository: ConnectionRepository,
        private val apiClient: ApiClient,
        private val settingsStore: SettingsStore,
        private val piperTts: PiperTts?,
        private val geminiRepository: GeminiRepository?,
        private val onDeviceModel: OnDeviceModelManager?,
        private val geminiTts: GeminiTtsRepository?,
        private val geminiVoicePlayer: GeminiVoicePlayer?,
    ) : ViewModelProvider.Factory {
        @Suppress("UNCHECKED_CAST")
        override fun <T : ViewModel> create(modelClass: Class<T>): T {
            require(modelClass.isAssignableFrom(VoiceViewModel::class.java)) {
                "Unknown ViewModel: ${modelClass.name}"
            }
            return VoiceViewModel(
                app, chatRepository, connectionRepository, apiClient,
                settingsStore, piperTts, geminiRepository, onDeviceModel,
                geminiTts, geminiVoicePlayer,
            ) as T
        }
    }

    private companion object {
        /** Brief pause after a clip ends so the mic never picks up the tail. */
        const val AUTO_LISTEN_DELAY_MS = 350L

        /** Short gap before re-opening the mic after silence/no-match. */
        const val SILENCE_RETRY_DELAY_MS = 150L
    }
}
