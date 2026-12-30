package com.flowpill.app

import android.accessibilityservice.AccessibilityService
import android.content.ClipData
import android.content.ClipboardManager
import android.content.Context
import android.os.Bundle
import android.view.accessibility.AccessibilityEvent
import android.view.accessibility.AccessibilityNodeInfo

class FlowPillAccessibilityService : AccessibilityService() {

    override fun onServiceConnected() {
        super.onServiceConnected()
        instance = this
    }

    override fun onAccessibilityEvent(event: AccessibilityEvent?) {
        // No polling required; we look up the focused editable node on demand.
    }

    override fun onInterrupt() {
        // Nothing to release.
    }

    override fun onDestroy() {
        if (instance === this) instance = null
        super.onDestroy()
    }

    private fun insertIntoFocusedField(text: String): Boolean {
        val root = rootInActiveWindow ?: return false
        val focused = root.findFocus(AccessibilityNodeInfo.FOCUS_INPUT)
            ?: findEditableNode(root)
            ?: return false

        // Append cleanly to existing text if any, otherwise set directly.
        val existing = focused.text?.toString().orEmpty()
        val combined = if (existing.isEmpty() || existing.endsWith(" ")) {
            existing + text
        } else {
            "$existing $text"
        }

        val args = Bundle().apply {
            putCharSequence(AccessibilityNodeInfo.ACTION_ARGUMENT_SET_TEXT_CHARSEQUENCE, combined)
        }
        val setOk = focused.performAction(AccessibilityNodeInfo.ACTION_SET_TEXT, args)
        if (setOk) return true

        // Fallback: copy to clipboard and ask the node to paste.
        copyToClipboard(this, text)
        return focused.performAction(AccessibilityNodeInfo.ACTION_PASTE)
    }

    private fun findEditableNode(node: AccessibilityNodeInfo?): AccessibilityNodeInfo? {
        if (node == null) return null
        if (node.isEditable && node.isFocused) return node
        for (i in 0 until node.childCount) {
            val found = findEditableNode(node.getChild(i))
            if (found != null) return found
        }
        return null
    }

    companion object {
        @Volatile
        private var instance: FlowPillAccessibilityService? = null

        fun isEnabled(): Boolean = instance != null

        fun copyToClipboard(context: Context, text: String) {
            val cm = context.getSystemService(Context.CLIPBOARD_SERVICE) as ClipboardManager
            cm.setPrimaryClip(ClipData.newPlainText("FlowPill", text))
        }

        /**
         * Returns true if inserted directly into the focused field,
         * false if it fell back to copying onto the clipboard.
         */
        fun insertOrCopy(context: Context, text: String): Boolean {
            val svc = instance
            if (svc != null && svc.insertIntoFocusedField(text)) {
                return true
            }
            copyToClipboard(context, text)
            return false
        }
    }
}
