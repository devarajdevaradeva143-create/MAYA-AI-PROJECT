package com.devaraj.maya.service

import android.content.Context
import android.graphics.ImageFormat
import android.graphics.SurfaceTexture
import android.hardware.display.DisplayManager
import android.hardware.display.VirtualDisplay
import android.media.Image
import android.media.ImageReader
import android.media.projection.MediaProjection
import android.media.projection.MediaProjectionManager
import android.os.Build
import android.os.Handler
import android.os.HandlerThread
import android.util.Log
import androidx.annotation.RequiresApi
import com.devaraj.maya.R
import kotlinx.coroutines.CoroutineScope
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.channels.BufferOverflow
import kotlinx.coroutines.flow.MutableSharedFlow
import kotlinx.coroutines.flow.SharedFlow
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.launch
import java.io.ByteArrayOutputStream
import java.nio.ByteBuffer
import java.nio.ByteOrder
import java.util.concurrent.atomic.AtomicBoolean
import java.util.concurrent.atomic.AtomicInteger

/**
 * Captures the phone screen via MediaProjection and emits JPEG frames.
 * Runs on a dedicated handler thread to avoid blocking the main thread.
 */
class ScreenCaptureService private constructor(
    private val context: Context,
    private val mediaProjection: MediaProjection,
    private val width: Int,
    private val height: Int,
    private val dpi: Int,
    private val quality: Int = 70,
) {

    companion object {
        private const val TAG = "ScreenCaptureService"
        private const val MAX_DIMENSION = 1920
        private const val FRAME_INTERVAL_MS = 66 // ~15 fps

        @Volatile
        private var instance: ScreenCaptureService? = null

        /** True while frames are actually being captured; observed by the Settings UI. */
        private val _running = MutableStateFlow(false)
        val running: StateFlow<Boolean> = _running

        fun start(
            context: Context,
            mediaProjection: MediaProjection,
            width: Int = 1280,
            height: Int = 720,
            dpi: Int = 240,
        ): ScreenCaptureService? {
            if (instance != null) {
                instance?.stop()
            }
            val displayMetrics = context.resources.displayMetrics
            val w = width.coerceAtMost(MAX_DIMENSION)
            val h = height.coerceAtMost(MAX_DIMENSION)
            val service = ScreenCaptureService(context, mediaProjection, w, h, dpi)
            instance = service
            if (!service.startCapture()) {
                instance = null
                return null
            }
            return service
        }

        fun getInstance(): ScreenCaptureService? = instance

        fun stop() {
            instance?.stop()
            instance = null
        }

        fun isRunning(): Boolean = instance?.isCapturing?.get() == true
    }

    private val handlerThread = HandlerThread("ScreenCapture", android.os.Process.THREAD_PRIORITY_BACKGROUND).apply { start() }
    private val handler = Handler(handlerThread.looper)
    private val imageReader = ImageReader.newInstance(width, height, 0x1, 3) // RGBA_8888 = 1
    private var virtualDisplay: VirtualDisplay? = null
    private val isCapturing = AtomicBoolean(false)
    // Android 14+ allows one projection per app; an old one must be stopped
    // before a new consent result can be used.
    private val projectionClosed = AtomicBoolean(false)
    val isCapturingValue: Boolean get() = isCapturing.get()
    private val frameCount = AtomicInteger(0)
    private var lastFrameTime = 0L

    // Frame output for WebSocket consumers (broadcast).
    private val _frames = MutableSharedFlow<ByteArray>(
        replay = 1,
        extraBufferCapacity = 2,
        onBufferOverflow = BufferOverflow.DROP_OLDEST,
    )
    val frames: SharedFlow<ByteArray> = _frames

    // State flow for monitoring
    private val _state = MutableStateFlow(CaptureState.IDLE)
    val state: StateFlow<CaptureState> = _state

    // Android 14+ refuses createVirtualDisplay() unless a callback is registered,
    // and the system ends the session through this callback when the user stops it.
    private val projectionCallback = object : MediaProjection.Callback() {
        override fun onStop() {
            Log.w(TAG, "MediaProjection stopped by the system")
            stop()
            // Drop the dead instance so /phone/remote/status reports the truth.
            if (instance === this@ScreenCaptureService) {
                instance = null
            }
        }
    }

    private fun startCapture(): Boolean {
        if (isCapturing.getAndSet(true)) return true
        _state.value = CaptureState.STARTING

        runCatching { mediaProjection.registerCallback(projectionCallback, handler) }
            .onFailure { Log.w(TAG, "Could not register MediaProjection callback", it) }

        imageReader.setOnImageAvailableListener({ reader ->
            handler.post { onImageAvailable(reader) }
        }, handler)

        // VIRTUAL_DISPLAY_FLAG_SECURE is deliberately not set: it needs the
        // system-only CAPTURE_SECURE_VIDEO_OUTPUT permission and makes
        // createVirtualDisplay() throw SecurityException for normal apps.
        virtualDisplay = try {
            mediaProjection.createVirtualDisplay(
                "MayaScreenCapture",
                width,
                height,
                dpi,
                // AUTO_MIRROR only: PUBLIC/SECURE need system permissions and make
                // the system end the projection right after it starts.
                DisplayManager.VIRTUAL_DISPLAY_FLAG_AUTO_MIRROR,
                imageReader.surface,
                object : VirtualDisplay.Callback() {
                    override fun onStopped() {
                        Log.w(TAG, "VirtualDisplay onStopped by system")
                    }
                },
                handler,
            )
        } catch (e: Exception) {
            Log.e(TAG, "createVirtualDisplay failed", e)
            isCapturing.set(false)
            cleanup()
            _state.value = CaptureState.IDLE
            return false
        }

        if (virtualDisplay == null) {
            Log.e(TAG, "Failed to create VirtualDisplay")
            isCapturing.set(false)
            cleanup()
            _state.value = CaptureState.IDLE
            return false
        }

        _state.value = CaptureState.RUNNING
        _running.value = true
        Log.w(TAG, "Screen capture started: ${width}x${height}@${dpi}dpi")
        return true
    }

    @RequiresApi(Build.VERSION_CODES.Q)
    private fun onImageAvailable(reader: ImageReader) {
        if (!isCapturing.get()) return

        val now = System.currentTimeMillis()
        if (now - lastFrameTime < FRAME_INTERVAL_MS) {
            reader.acquireLatestImage()?.close()
            return
        }
        lastFrameTime = now

        val image = reader.acquireLatestImage() ?: return
        try {
            val jpeg = imageToJpeg(image)
            if (jpeg != null && jpeg.isNotEmpty()) {
                frameCount.incrementAndGet()
                _frames.tryEmit(jpeg)
            }
        } finally {
            image.close()
        }
    }

    private fun imageToJpeg(image: Image): ByteArray? {
        val planes = image.planes
        if (planes.size != 1) {
            Log.w(TAG, "Unexpected plane count: ${planes.size}")
            return null
        }

        val buffer = planes[0].buffer
        val pixelStride = planes[0].pixelStride
        val rowStride = planes[0].rowStride
        val w = image.width
        val h = image.height

        if (pixelStride != 4) {
            Log.w(TAG, "Unexpected pixel stride: $pixelStride")
            return null
        }

        val bitmap = android.graphics.Bitmap.createBitmap(w, h, android.graphics.Bitmap.Config.ARGB_8888)
        // A virtual display may pad each row (rowStride > width * 4). Copying the
        // buffer straight into the bitmap then smears every row diagonally, so
        // repack rows when padding is present.
        if (rowStride == w * pixelStride) {
            buffer.position(0)
            bitmap.copyPixelsFromBuffer(buffer)
        } else {
            val rowBytes = w * pixelStride
            val row = ByteArray(rowBytes)
            val pixels = IntArray(w * h)
            for (y in 0 until h) {
                buffer.position(y * rowStride)
                val available = minOf(rowBytes, buffer.remaining())
                buffer.get(row, 0, available)
                if (available < rowBytes) {
                    row.fill(0, available, rowBytes)
                }
                ByteBuffer.wrap(row).order(ByteOrder.LITTLE_ENDIAN).asIntBuffer()
                    .get(pixels, y * w, w)
            }
            bitmap.setPixels(pixels, 0, w, 0, 0, w, h)
        }

        val outputStream = ByteArrayOutputStream()
        val success = bitmap.compress(android.graphics.Bitmap.CompressFormat.JPEG, quality, outputStream)
        bitmap.recycle()

        return if (success) outputStream.toByteArray() else null
    }

    fun stop() {
        Log.d(TAG, "stop() called")
        _running.value = false
        val wasCapturing = isCapturing.getAndSet(false)
        if (wasCapturing) {
            _state.value = CaptureState.STOPPING
        }
        cleanup()
        _state.value = CaptureState.IDLE
        if (wasCapturing) {
            Log.d(TAG, "Screen capture stopped. Frames captured: ${frameCount.get()}")
        }
    }

    /**
     * Releases every projection resource exactly once. Safe to call from both
     * the failure paths in [startCapture] and [stop], and safe to call twice.
     */
    private fun cleanup() {
        runCatching { mediaProjection.unregisterCallback(projectionCallback) }
            .onFailure { Log.w(TAG, "Could not unregister MediaProjection callback", it) }

        try {
            virtualDisplay?.release()
        } catch (e: Exception) {
            Log.w(TAG, "Error releasing VirtualDisplay", e)
        }
        virtualDisplay = null

        try {
            imageReader.setOnImageAvailableListener(null, null)
            imageReader.close()
        } catch (e: Exception) {
            Log.w(TAG, "Error closing ImageReader", e)
        }

        // Android 14+ rejects a second projection while the previous one is
        // alive, so end it explicitly before the user can start a new one.
        if (projectionClosed.compareAndSet(false, true)) {
            runCatching { mediaProjection.stop() }
                .onFailure { Log.w(TAG, "Error stopping MediaProjection", it) }
        }

        handlerThread.quitSafely()
    }

    fun getFrameCount(): Int = frameCount.get()

    enum class CaptureState { IDLE, STARTING, RUNNING, STOPPING }
}
