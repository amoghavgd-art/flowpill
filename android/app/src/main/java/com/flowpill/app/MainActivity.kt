package com.flowpill.app

import android.Manifest
import android.content.Intent
import android.content.pm.PackageManager
import android.net.Uri
import android.os.Build
import android.os.Bundle
import android.provider.Settings
import android.widget.ArrayAdapter
import android.widget.Button
import android.widget.EditText
import android.widget.LinearLayout
import android.widget.ScrollView
import android.widget.Spinner
import android.widget.TextView
import android.widget.Toast
import androidx.activity.result.contract.ActivityResultContracts
import androidx.appcompat.app.AppCompatActivity
import androidx.core.content.ContextCompat

class MainActivity : AppCompatActivity() {

    private val micPermissionLauncher =
        registerForActivityResult(ActivityResultContracts.RequestMultiplePermissions()) {
            refreshStatus()
        }

    private lateinit var statusLabel: TextView
    private lateinit var historyLabel: TextView

    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)

        val pad = (20 * resources.displayMetrics.density).toInt()
        val container = LinearLayout(this).apply {
            orientation = LinearLayout.VERTICAL
            setPadding(pad, pad, pad, pad)
        }

        val title = TextView(this).apply {
            text = "FlowPill Settings"
            textSize = 24f
        }
        container.addView(title)

        statusLabel = TextView(this).apply {
            textSize = 13f
            setPadding(0, 12, 0, 24)
        }
        container.addView(statusLabel)

        fun addLabel(txt: String) {
            container.addView(TextView(this).apply {
                text = txt
                textSize = 13f
                setPadding(0, 16, 0, 4)
            })
        }

        addLabel("Gemini API Key (stored locally only)")
        val apiKeyInput = EditText(this).apply {
            hint = "Paste your Gemini API key"
            setText(FlowPillConfig.getApiKey(this@MainActivity))
        }
        container.addView(apiKeyInput)

        addLabel("Tone Mode")
        val toneSpinner = Spinner(this).apply {
            adapter = ArrayAdapter(
                this@MainActivity,
                android.R.layout.simple_spinner_dropdown_item,
                FlowPillConfig.TONE_MODES
            )
            setSelection(FlowPillConfig.TONE_MODES.indexOf(FlowPillConfig.getToneMode(this@MainActivity)).coerceAtLeast(0))
        }
        container.addView(toneSpinner)

        addLabel("Gemini Model")
        val modelInput = EditText(this).apply {
            setText(FlowPillConfig.getModel(this@MainActivity))
        }
        container.addView(modelInput)

        addLabel("Custom Context Prompt")
        val contextInput = EditText(this).apply {
            hint = "Keep it natural, concise, and clear."
            minLines = 3
            setText(FlowPillConfig.getCustomContext(this@MainActivity))
        }
        container.addView(contextInput)

        addLabel("Personal Dictionary (one per line, or trigger => replacement)")
        val dictInput = EditText(this).apply {
            hint = "Amogh\nmy email => me@example.com"
            minLines = 3
            setText(FlowPillConfig.getDictionary(this@MainActivity))
        }
        container.addView(dictInput)

        container.addView(Button(this).apply {
            text = "Save Settings"
            setOnClickListener {
                FlowPillConfig.setApiKey(this@MainActivity, apiKeyInput.text.toString())
                FlowPillConfig.setToneMode(this@MainActivity, toneSpinner.selectedItem.toString())
                FlowPillConfig.setModel(this@MainActivity, modelInput.text.toString())
                FlowPillConfig.setCustomContext(this@MainActivity, contextInput.text.toString())
                FlowPillConfig.setDictionary(this@MainActivity, dictInput.text.toString())
                Toast.makeText(this@MainActivity, "Settings saved locally!", Toast.LENGTH_SHORT).show()
                refreshStatus()
            }
        })

        container.addView(Button(this).apply {
            text = "1. Grant Mic & Notification Permission"
            setOnClickListener {
                val perms = mutableListOf(Manifest.permission.RECORD_AUDIO)
                if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.TIRAMISU) {
                    perms.add(Manifest.permission.POST_NOTIFICATIONS)
                }
                micPermissionLauncher.launch(perms.toTypedArray())
            }
        })

        container.addView(Button(this).apply {
            text = "2. Allow Floating Overlay"
            setOnClickListener {
                startActivity(
                    Intent(
                        Settings.ACTION_MANAGE_OVERLAY_PERMISSION,
                        Uri.parse("package:$packageName")
                    )
                )
            }
        })

        container.addView(Button(this).apply {
            text = "3. Enable Auto-Paste (Accessibility)"
            setOnClickListener {
                startActivity(Intent(Settings.ACTION_ACCESSIBILITY_SETTINGS))
            }
        })

        container.addView(Button(this).apply {
            text = "Start Floating Bubble"
            setOnClickListener {
                if (!Settings.canDrawOverlays(this@MainActivity)) {
                    Toast.makeText(this@MainActivity, "Enable Floating Overlay first.", Toast.LENGTH_SHORT).show()
                    return@setOnClickListener
                }
                val svc = Intent(this@MainActivity, FloatingBubbleService::class.java)
                ContextCompat.startForegroundService(this@MainActivity, svc)
                Toast.makeText(this@MainActivity, "Bubble launched!", Toast.LENGTH_SHORT).show()
            }
        })

        container.addView(Button(this).apply {
            text = "Stop Floating Bubble"
            setOnClickListener {
                stopService(Intent(this@MainActivity, FloatingBubbleService::class.java))
            }
        })

        addLabel("Recent History (Last 20)")
        historyLabel = TextView(this).apply {
            textSize = 12f
        }
        container.addView(historyLabel)

        container.addView(Button(this).apply {
            text = "Clear History"
            setOnClickListener {
                FlowPillConfig.clearHistory(this@MainActivity)
                refreshStatus()
            }
        })

        setContentView(ScrollView(this).apply { addView(container) })
        refreshStatus()
    }

    override fun onResume() {
        super.onResume()
        refreshStatus()
    }

    private fun refreshStatus() {
        val hasMic = ContextCompat.checkSelfPermission(
            this, Manifest.permission.RECORD_AUDIO
        ) == PackageManager.PERMISSION_GRANTED
        val hasOverlay = Settings.canDrawOverlays(this)
        val hasA11y = FlowPillAccessibilityService.isEnabled()

        statusLabel.text = buildString {
            append("Mic: ").append(if (hasMic) "OK" else "Missing")
            append("  •  Overlay: ").append(if (hasOverlay) "OK" else "Missing")
            append("  •  Auto-Paste: ").append(if (hasA11y) "OK" else "Clipboard fallback")
        }

        val hist = FlowPillConfig.getHistory(this)
        historyLabel.text = if (hist.isEmpty()) {
            "No dictations yet."
        } else {
            hist.mapIndexed { idx, h -> "${idx + 1}. [${h.toneMode}] ${h.text}" }
                .joinToString("\n\n")
        }
    }
}
