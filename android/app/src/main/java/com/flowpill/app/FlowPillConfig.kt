package com.flowpill.app

import android.content.Context
import org.json.JSONArray
import org.json.JSONObject
import java.time.Instant

data class HistoryEntry(
    val timestamp: String,
    val toneMode: String,
    val text: String,
    val model: String = ""
)

object FlowPillConfig {
    private const val PREFS_NAME = "flowpill_prefs"
    private const val KEY_API_KEY = "gemini_api_key"
    private const val KEY_MODEL = "gemini_model"
    private const val KEY_TONE = "tone_mode"
    private const val KEY_CONTEXT = "custom_context"
    private const val KEY_DICT = "personal_dictionary"
    private const val KEY_HISTORY = "history_json"
    private const val MAX_HISTORY = 20

    val TONE_MODES = listOf("Clean", "Casual", "Pro Email", "Prompt Mode", "Bullets")

    private val TONE_INSTRUCTIONS = mapOf(
        "Clean" to "Clean, clear, natural prose with crisp punctuation and zero filler words. Preserve the speaker's exact tone without sounding robotic.",
        "Casual" to "Relaxed, friendly, conversational style suited for WhatsApp, Discord, or quick chats. Keep contractions natural and sentences breezy.",
        "Pro Email" to "Concise, polite, professionally structured email text with clean paragraph breaks. No fluff or overly stiff corporate jargon.",
        "Prompt Mode" to "Turn the speaker's rambling idea into a sharp, well-structured AI prompt with clear goal, constraints, and expected output format.",
        "Bullets" to "Distill the speech into crisp, scannable bullet points starting with '- '. Keep each bullet short and action-oriented."
    )

    const val DEFAULT_MODEL = "gemini-3.5-flash-lite"
    val FALLBACK_MODELS = listOf("gemini-helium", "gemini-2.0-flash")

    private const val BASE_INSTRUCTION =
        "You are a fast, invisible voice-to-text editor. Listen to the user's audio recording and transcribe + polish it according to the active Tone Mode, Custom Context, and Personal Dictionary. Remove filler words (um, uh, like, you know), fix grammar and punctuation naturally, and preserve the speaker's intended meaning and language. Apply any Personal Dictionary spellings and snippet expansions accurately. CRITICAL: Output ONLY the final ready-to-paste text. Do NOT add quotes, markdown fences, labels, preamble, or explanations. If the audio is silent or unintelligible, return an empty string."

    private fun prefs(context: Context) =
        context.getSharedPreferences(PREFS_NAME, Context.MODE_PRIVATE)

    fun getApiKey(context: Context): String =
        prefs(context).getString(KEY_API_KEY, "")?.trim().orEmpty()

    fun setApiKey(context: Context, value: String) {
        prefs(context).edit().putString(KEY_API_KEY, value.trim()).apply()
    }

    fun getModel(context: Context): String =
        prefs(context).getString(KEY_MODEL, DEFAULT_MODEL)?.trim().takeUnless { it.isNullOrEmpty() }
            ?: DEFAULT_MODEL

    fun setModel(context: Context, value: String) {
        val cleaned = value.trim().ifEmpty { DEFAULT_MODEL }
        prefs(context).edit().putString(KEY_MODEL, cleaned).apply()
    }

    fun getToneMode(context: Context): String {
        val stored = prefs(context).getString(KEY_TONE, "Clean").orEmpty()
        return if (stored in TONE_MODES) stored else "Clean"
    }

    fun setToneMode(context: Context, value: String) {
        val safe = if (value in TONE_MODES) value else "Clean"
        prefs(context).edit().putString(KEY_TONE, safe).apply()
    }

    fun getCustomContext(context: Context): String =
        prefs(context).getString(KEY_CONTEXT, "Keep it natural, concise, and clear.").orEmpty()

    fun setCustomContext(context: Context, value: String) {
        prefs(context).edit().putString(KEY_CONTEXT, value.trim()).apply()
    }

    fun getDictionary(context: Context): String =
        prefs(context).getString(KEY_DICT, "").orEmpty()

    fun setDictionary(context: Context, value: String) {
        prefs(context).edit().putString(KEY_DICT, value.trim()).apply()
    }

    fun getHistory(context: Context): List<HistoryEntry> {
        val raw = prefs(context).getString(KEY_HISTORY, "[]") ?: "[]"
        return try {
            val arr = JSONArray(raw)
            buildList {
                for (i in 0 until arr.length()) {
                    val obj = arr.optJSONObject(i) ?: continue
                    add(
                        HistoryEntry(
                            timestamp = obj.optString("timestamp"),
                            toneMode = obj.optString("toneMode"),
                            text = obj.optString("text"),
                            model = obj.optString("model")
                        )
                    )
                }
            }
        } catch (_: Exception) {
            emptyList()
        }
    }

    fun addHistory(context: Context, text: String, toneMode: String, model: String) {
        val cleaned = text.trim()
        if (cleaned.isEmpty()) return
        val next = mutableListOf(
            HistoryEntry(
                timestamp = Instant.now().toString().take(19).replace("T", " "),
                toneMode = toneMode,
                text = cleaned,
                model = model
            )
        )
        next.addAll(getHistory(context))
        val arr = JSONArray()
        next.take(MAX_HISTORY).forEach { entry ->
            arr.put(
                JSONObject()
                    .put("timestamp", entry.timestamp)
                    .put("toneMode", entry.toneMode)
                    .put("text", entry.text)
                    .put("model", entry.model)
            )
        }
        prefs(context).edit().putString(KEY_HISTORY, arr.toString()).apply()
    }

    fun clearHistory(context: Context) {
        prefs(context).edit().putString(KEY_HISTORY, "[]").apply()
    }

    fun buildPrompt(context: Context): String {
        val tone = getToneMode(context)
        val guide = TONE_INSTRUCTIONS[tone] ?: TONE_INSTRUCTIONS.getValue("Clean")
        val sb = StringBuilder()
        sb.append(BASE_INSTRUCTION)
        sb.append("\n\nACTIVE TONE MODE: ").append(tone)
        sb.append("\nSTYLE GUIDE: ").append(guide)

        val custom = getCustomContext(context).trim()
        if (custom.isNotEmpty()) {
            sb.append("\n\nUSER CUSTOM CONTEXT:\n").append(custom)
        }

        val dictLines = getDictionary(context).lines().map { it.trim() }.filter { it.isNotEmpty() }
        if (dictLines.isNotEmpty()) {
            sb.append("\n\nPERSONAL DICTIONARY & SNIPPETS (use exact spelling; expand 'trigger => replacement'):\n")
            dictLines.forEach { sb.append("- ").append(it).append('\n') }
        }

        sb.append("\nNow listen to the attached audio and return ONLY the final text.")
        return sb.toString()
    }
}
