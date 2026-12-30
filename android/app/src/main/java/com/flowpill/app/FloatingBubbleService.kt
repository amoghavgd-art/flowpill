package com.flowpill.app

import android.app.Notification
import android.app.NotificationChannel
import android.app.NotificationManager
import android.app.Service
import android.content.Intent
import android.graphics.Color
import android.graphics.PixelFormat
import android.graphics.drawable.GradientDrawable
import android.media.MediaRecorder
import android.os.Build
import android.os.IBinder
import android.view.Gravity
import android.view.MotionEvent
import android.view.WindowManager
import android.widget.TextView
import android.widget.Toast
import kotlinx.coroutines.CoroutineScope
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.SupervisorJob
import kotlinx.coroutines.cancel
import kotlinx.coroutines.launch
import kotlinx.coroutines.withContext
import java.io.File
import kotlin.math.abs

class FloatingBubbleService : Service() {

    private lateinit var windowManager: WindowManager
    private lateinit var bubbleView: TextView
    private lateinit var params: WindowManager.LayoutParams
    private val serviceScope = CoroutineScope(SupervisorJob() + Dispatchers.Main)

    private var recorder: MediaRecorder? = null
    private var outputFile: File? = null
    private var isRecording = false
    private var isBusy = false

    override fun onBind(intent: Intent?): IBinder? = null

    override fun onCreate() {
        super.onCreate()
        startForeground(101, buildNotification())
        windowManager = getSystemService(WINDOW_SERVICE) as WindowManager
        createBubble()
    }

    private fun buildNotification(): Notification {
        val channelId = "flowpill_bubble"
        if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.O) {
            val nm = getSystemService(NotificationManager::class.java)
            nm.createNotificationChannel(
                NotificationChannel(
                    channelId,
                    "FlowPill Floating Bubble",
                    NotificationManager.IMPORTANCE_LOW
                )
            )
            return Notification.Builder(this, channelId)
                .setContentTitle("FlowPill active")
                .setContentText("Tap the floating bubble to dictate.")
                .setSmallIcon(android.R.drawable.ic_btn_speak_now)
                .build()
        }
        @Suppress("DEPRECATION")
        return Notification.Builder(this)
            .setContentTitle("FlowPill active")
            .setSmallIcon(android.R.drawable.ic_btn_speak_now)
            .build()
    }

    private fun bubbleBg(colorHex: String): GradientDrawable = GradientDrawable().apply {
        shape = GradientDrawable.OVAL
        setColor(Color.parseColor(colorHex))
        setStroke(4, Color.parseColor("#33FFFFFF"))
    }

    private fun createBubble() {
        val sizePx = (56 * resources.displayMetrics.density).toInt()
        bubbleView = TextView(this).apply {
            text = "●"
            textSize = 20f
            gravity = Gravity.CENTER
            setTextColor(Color.WHITE)
            background = bubbleBg("#141418")
            elevation = 12f
        }

        params = WindowManager.LayoutParams(
            sizePx,
            sizePx,
            if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.O)
                WindowManager.LayoutParams.TYPE_APPLICATION_OVERLAY
            else
                @Suppress("DEPRECATION") WindowManager.LayoutParams.TYPE_PHONE,
            WindowManager.LayoutParams.FLAG_NOT_FOCUSABLE,
            PixelFormat.TRANSLUCENT
        ).apply {
            gravity = Gravity.TOP or Gravity.START
            x = 40
            y = 320
        }

        var initialX = 0
        var initialY = 0
        var touchX = 0f
        var touchY = 0f
        var moved = false

        bubbleView.setOnTouchListener { _, event ->
            when (event.action) {
                MotionEvent.ACTION_DOWN -> {
                    initialX = params.x
                    initialY = params.y
                    touchX = event.rawX
                    touchY = event.rawY
                    moved = false
                    true
                }
                MotionEvent.ACTION_MOVE -> {
                    val dx = (event.rawX - touchX).toInt()
                    val dy = (event.rawY - touchY).toInt()
                    if (abs(dx) > 10 || abs(dy) > 10) moved = true
                    params.x = initialX + dx
                    params.y = initialY + dy
                    windowManager.updateViewLayout(bubbleView, params)
                    true
                }
                MotionEvent.ACTION_UP -> {
                    if (!moved) toggleRecording()
                    true
                }
                else -> false
            }
        }

        windowManager.addView(bubbleView, params)
    }

    private fun setBubbleState(symbol: String, colorHex: String) {
        bubbleView.text = symbol
        bubbleView.background = bubbleBg(colorHex)
    }

    private fun toggleRecording() {
        if (isBusy) return
        if (isRecording) {
            stopAndProcess()
        } else {
            startRecording()
        }
    }

    private fun startRecording() {
        if (FlowPillConfig.getApiKey(this).isEmpty()) {
            Toast.makeText(this, "Add your Gemini API key in FlowPill first.", Toast.LENGTH_SHORT).show()
            return
        }
        try {
            val file = File(cacheDir, "flowpill_clip.m4a")
            outputFile = file
            val mr = if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.S) {
                MediaRecorder(this)
            } else {
                @Suppress("DEPRECATION") MediaRecorder()
            }
            mr.apply {
                setAudioSource(MediaRecorder.AudioSource.MIC)
                setOutputFormat(MediaRecorder.OutputFormat.MPEG_4)
                setAudioEncoder(MediaRecorder.AudioEncoder.AAC)
                setAudioSamplingRate(16000)
                setAudioEncodingBitRate(64000)
                setOutputFile(file.absolutePath)
                prepare()
                start()
            }
            recorder = mr
            isRecording = true
            setBubbleState("■", "#EF4444")
        } catch (e: Exception) {
            Toast.makeText(this, "Mic error: ${e.message}", Toast.LENGTH_SHORT).show()
            setBubbleState("●", "#141418")
        }
    }

    private fun stopAndProcess() {
        isRecording = false
        isBusy = true
        try {
            recorder?.apply {
                stop()
                release()
            }
        } catch (_: Exception) {
            // Ignore short-press MediaRecorder stop errors
        } finally {
            recorder = null
        }

        val clip = outputFile ?: run {
            isBusy = false
            setBubbleState("●", "#141418")
            return
        }

        setBubbleState("…", "#F59E0B")
        val activeTone = FlowPillConfig.getToneMode(this)

        serviceScope.launch {
            try {
                val result = withContext(Dispatchers.IO) {
                    GeminiAudioClient.transcribeAndPolish(this@FloatingBubbleService, clip)
                }
                if (result.text.isEmpty()) {
                    Toast.makeText(this@FloatingBubbleService, "No speech detected.", Toast.LENGTH_SHORT).show()
                    setBubbleState("●", "#141418")
                    return@launch
                }

                FlowPillConfig.addHistory(
                    this@FloatingBubbleService,
                    result.text,
                    activeTone,
                    result.modelUsed
                )

                val inserted = FlowPillAccessibilityService.insertOrCopy(
                    this@FloatingBubbleService,
                    result.text
                )
                setBubbleState("✓", "#22C55E")
                Toast.makeText(
                    this@FloatingBubbleService,
                    if (inserted) "Inserted!" else "Copied to clipboard!",
                    Toast.LENGTH_SHORT
                ).show()
            } catch (e: Exception) {
                setBubbleState("!", "#F43F5E")
                Toast.makeText(
                    this@FloatingBubbleService,
                    e.message ?: "Error polishing audio.",
                    Toast.LENGTH_LONG
                ).show()
            } finally {
                clip.delete()
                isBusy = false
                bubbleView.postDelayed({ setBubbleState("●", "#141418") }, 1500)
            }
        }
    }

    override fun onDestroy() {
        serviceScope.cancel()
        try {
            recorder?.release()
        } catch (_: Exception) {
        }
        if (::bubbleView.isInitialized) {
            windowManager.removeView(bubbleView)
        }
        super.onDestroy()
    }
}
