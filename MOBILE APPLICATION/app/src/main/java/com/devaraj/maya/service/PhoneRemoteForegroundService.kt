package com.devaraj.maya.service

import android.app.ActivityManager
import android.app.Notification
import android.app.NotificationChannel
import android.app.NotificationManager
import android.app.PendingIntent
import android.app.Service
import android.content.Context
import android.content.Intent
import android.content.pm.ServiceInfo
import android.os.Build
import android.os.IBinder
import android.util.Log
import androidx.core.app.NotificationCompat
import androidx.core.app.ServiceCompat
import com.devaraj.maya.MainActivity
import com.devaraj.maya.R
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.StateFlow

/**
 * Persistent notification shown while remote control session is active.
 * "Remote control active — Tap to stop"
 */
class PhoneRemoteForegroundService : Service() {

    companion object {
        private const val TAG = "PhoneRemoteService"
        private const val CHANNEL_ID = "maya_phone_remote"
        private const val NOTIFICATION_ID = 4102
        const val ACTION_START = "com.devaraj.maya.action.PHONE_REMOTE_START"
        const val ACTION_STOP = "com.devaraj.maya.action.PHONE_REMOTE_STOP"

        private val _running = MutableStateFlow(false)
        val running: StateFlow<Boolean> = _running

        @Volatile
        var isRunning = false
            private set

        private fun setRunning(value: Boolean) {
            isRunning = value
            _running.value = value
        }

        fun start(context: Context) {
            // The static flag can survive a service that Android quietly demoted
            // or killed (e.g. after a long time in the background). Trusting it
            // would skip startForeground(), and getMediaProjection() then throws
            // "...requires a foreground service of type MEDIA_PROJECTION".
            // Ask the system whether we are really foreground before skipping.
            if (isForegroundNow(context)) return
            // Re-sending ACTION_START calls startForeground() again, which can
            // drop an active MediaProjection on some devices. We only reach this
            // point when the service is NOT foreground, so no live projection
            // can be attached to it.
            setRunning(false)
            val intent = Intent(context, PhoneRemoteForegroundService::class.java).setAction(ACTION_START)
            runCatching {
                if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.O) {
                    context.startForegroundService(intent)
                } else {
                    context.startService(intent)
                }
            }
        }

        /**
         * True only when Android reports this service as a running foreground
         * service. The cached [isRunning] flag alone is not reliable: a demoted
         * or killed service leaves it behind.
         *
         * The manifest declares only `mediaProjection` for this service, so a
         * plain foreground check is enough. (`RunningServiceInfo` exposes no
         * foregroundServiceType field; its `service` is a ComponentName.)
         */
        private fun isForegroundNow(context: Context): Boolean {
            val manager = context.getSystemService(ActivityManager::class.java)
                ?: return isRunning
            return try {
                manager.getRunningServices(Int.MAX_VALUE).any { info ->
                    info.foreground &&
                        info.service.packageName == context.packageName &&
                        info.service.className == PhoneRemoteForegroundService::class.java.name
                }
            } catch (e: Exception) {
                Log.w(TAG, "Could not check foreground state; using cached flag", e)
                isRunning
            }
        }

        fun stop(context: Context) {
            runCatching {
                context.stopService(Intent(context, PhoneRemoteForegroundService::class.java))
            }
        }
    }

    override fun onBind(intent: Intent?): IBinder? = null

    override fun onStartCommand(intent: Intent?, flags: Int, startId: Int): Int {
        Log.w(TAG, "onStartCommand action=${intent?.action} startId=$startId isRunning=$isRunning")
        when (intent?.action) {
            ACTION_STOP -> {
                PhoneRemoteHttpServer.getInstance()?.stopAllSessions()
                // The notification's "Stop" must end sharing too; otherwise the
                // MediaProjection outlives its foreground service and is killed
                // by the system moments later.
                ScreenCaptureService.stop()
                setRunning(false)
                stopForeground(STOP_FOREGROUND_REMOVE)
                stopSelf()
            }
            else -> {
                // startForeground() must always be reached after startForegroundService():
                // skipping it makes the system throw ForegroundServiceDidNotStartInTime and
                // tear the service (and any active MediaProjection) down.
                // Android 12+ blocks foreground starts from the background unless
                // the app holds a system-bound service (e.g. accessibility). Never
                // let that rejection crash the app; just stop quietly instead.
                try {
                    ServiceCompat.startForeground(
                        this,
                        NOTIFICATION_ID,
                        buildNotification(),
                        ServiceInfo.FOREGROUND_SERVICE_TYPE_MEDIA_PROJECTION,
                    )
                    setRunning(true)
                } catch (e: Exception) {
                    Log.e(TAG, "startForeground rejected; stopping service", e)
                    setRunning(false)
                    stopSelf()
                }
            }
        }
        return START_STICKY
    }

    override fun onDestroy() {
        Log.w(TAG, "onDestroy")
        setRunning(false)
        super.onDestroy()
    }

    private fun buildNotification(): Notification {
        createChannel()
        val openApp = PendingIntent.getActivity(
            this,
            0,
            Intent(this, MainActivity::class.java).apply {
                flags = Intent.FLAG_ACTIVITY_SINGLE_TOP or Intent.FLAG_ACTIVITY_CLEAR_TOP
            },
            PendingIntent.FLAG_IMMUTABLE or PendingIntent.FLAG_UPDATE_CURRENT,
        )
        val stop = PendingIntent.getService(
            this,
            1,
            Intent(this, PhoneRemoteForegroundService::class.java).setAction(ACTION_STOP),
            PendingIntent.FLAG_IMMUTABLE or PendingIntent.FLAG_UPDATE_CURRENT,
        )
        return NotificationCompat.Builder(this, CHANNEL_ID)
            .setSmallIcon(R.drawable.ic_stat_maya)
            .setContentTitle(getString(R.string.phone_remote_notification_title))
            .setContentText(getString(R.string.phone_remote_notification_body))
            .setContentIntent(openApp)
            .setOngoing(true)
            .setOnlyAlertOnce(true)
            .setCategory(NotificationCompat.CATEGORY_SERVICE)
            .setPriority(NotificationCompat.PRIORITY_HIGH)
            .addAction(0, getString(R.string.phone_remote_notification_stop), stop)
            .build()
    }

    private fun createChannel() {
        if (Build.VERSION.SDK_INT < Build.VERSION_CODES.O) return
        val manager = getSystemService(NotificationManager::class.java) ?: return
        if (manager.getNotificationChannel(CHANNEL_ID) != null) return
        val channel = NotificationChannel(
            CHANNEL_ID,
            getString(R.string.phone_remote_notification_channel),
            NotificationManager.IMPORTANCE_HIGH,
        )
        channel.description = getString(R.string.phone_remote_notification_channel_desc)
        manager.createNotificationChannel(channel)
    }
}