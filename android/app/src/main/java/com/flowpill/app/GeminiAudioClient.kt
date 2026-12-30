package com.flowpill.app

import android.content.Context
import android.util.Base64
import okhttp3.MediaType.Companion.toMediaType
import okhttp3.OkHttpClient
import okhttp3.Request
import okhttp3.RequestBody.Companion.toRequestBody
import org.json.JSONArray
import org.json.JSONObject
import java.io.File
import java.util.concurrent.TimeUnit

data class GeminiResult(
    val text: String,
    val modelUsed: String
)

object GeminiAudioClient {
    private val jsonMediaType = "application/json; charset=utf-8".toMediaType()
    private val httpClient = OkHttpClient.Builder()
        .connectTimeout(15, TimeUnit.SECONDS)
        .readTimeout(45, TimeUnit.SECONDS)
        .writeTimeout(30, TimeUnit.SECONDS)
        .build()

    fun transcribeAndPolish(
        context: Context,
        audioFile: File,
        mimeType: String = "audio/mp4"
    ): GeminiResult {
        val apiKey = FlowPillConfig.getApiKey(context)
        require(apiKey.isNotEmpty()) {
            "Gemini API key missing. Open FlowPill and paste your key."
        }
        val audioBytes = audioFile.readBytes()
        require(audioBytes.isNotEmpty()) { "Audio recording was empty." }

        val encoded = Base64.encodeToString(audioBytes, Base64.NO_WRAP)
        val prompt = FlowPillConfig.buildPrompt(context)

        val payload = JSONObject().put(
            "contents",
            JSONArray().put(
                JSONObject()
                    .put("role", "user")
                    .put(
                        "parts",
                        JSONArray()
                            .put(JSONObject().put("text", prompt))
                            .put(
                                JSONObject().put(
                                    "inline_data",
                                    JSONObject()
                                        .put("mime_type", mimeType)
                                        .put("data", encoded)
                                )
                            )
                    )
            )
        ).put(
            "generationConfig",
            JSONObject().put("temperature", 0.2)
        ).toString()

        val primary = FlowPillConfig.getModel(context)
        val models = (listOf(primary) + FlowPillConfig.FALLBACK_MODELS).distinct()

        var lastError = "Failed to reach Gemini API."
        for (model in models) {
            val url =
                "https://generativelanguage.googleapis.com/v1beta/models/$model:generateContent?key=$apiKey"
            val request = Request.Builder()
                .url(url)
                .post(payload.toRequestBody(jsonMediaType))
                .build()

            try {
                httpClient.newCall(request).execute().use { response ->
                    val bodyStr = response.body?.string().orEmpty()
                    if (!response.isSuccessful) {
                        lastError = "HTTP ${response.code} on $model"
                        if ((response.code == 401 || response.code == 403) && bodyStr.contains("API_KEY_INVALID")) {
                            throw IllegalStateException("Invalid Gemini API key.")
                        }
                        return@use
                    }
                    val root = JSONObject(bodyStr)
                    val candidates = root.optJSONArray("candidates")
                    val text = candidates
                        ?.optJSONObject(0)
                        ?.optJSONObject("content")
                        ?.optJSONArray("parts")
                        ?.optJSONObject(0)
                        ?.optString("text")
                        ?.trim()
                        .orEmpty()
                        .removeSurrounding("\"")
                        .trim()
                    return GeminiResult(text = text, modelUsed = model)
                }
            } catch (e: IllegalStateException) {
                throw e
            } catch (e: Exception) {
                lastError = "$model error: ${e.message ?: "network error"}"
            }
        }
        throw IllegalStateException(lastError)
    }
}
