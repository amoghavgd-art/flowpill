# FlowPill — Free BYOK Wispr Flow Alternative (Windows + Android)

Talk into a floating pill/bubble, send the audio **directly to Gemini in one call** (with your active Tone Mode, Custom Context, and Personal Dictionary), and auto-paste the polished text into **any text box**.

- **Zero hardcoded keys:** BYOK stored locally (`%APPDATA%\FlowPill\config.json` on Windows, private `SharedPreferences` on Android).
- **5 Tone Modes:** `Clean`, `Casual`, `Pro Email`, `Prompt Mode`, `Bullets`.
- **Single-call audio pipeline:** No separate Whisper/STT step — sends audio straight to Gemini (`gemini-3.5-flash-lite` default, with automatic fallback to `gemini-helium` / `gemini-2.0-flash`).
- **History safety net:** Saves the last 20 entries locally.

---

## Project Layout
```text
flowpill/
├── shared/prompts.json                  # Shared tone modes & prompt config
├── windows/                             # Phase 1: Python desktop app + PyInstaller .exe
│   ├── flowpill/                        # Floating pill, hotkey, mic, Gemini, paster, settings
│   ├── tests/test_core.py               # Unit tests
│   ├── run.bat                          # Run locally in one double-click
│   └── build_exe.bat                    # Build FlowPill.exe in one double-click
├── android/                             # Phase 2: Kotlin + Gradle Android APK
│   └── app/src/main/java/com/flowpill/app/
└── .github/workflows/                   # Cloud builders for BOTH .exe and .apk!
```

---

## Phase 1 — Windows Desktop App

### Option A: Double-click locally
1. Make sure Python 3.10+ is installed on Windows.
2. Run **`windows\run.bat`** (or **`windows\build_exe.bat`** to compile `windows\dist\FlowPill.exe`).
3. On first launch, paste your **Gemini API key** into Settings, pick your Tone Mode, hotkey (default `ctrl+alt+space`, `toggle` or `hold`), custom context, and personal dictionary.
4. Click the pill (or press your hotkey) to speak → release/tap again → polished text pastes right into the focused text box (and restores your previous clipboard!).

### Option B: Build `FlowPill.exe` in the cloud (no Python needed!)
1. Push this repo to GitHub.
2. Go to **Actions → Build Windows EXE → Run workflow**.
3. Download **`FlowPill-Windows-EXE`** artifact → unzip → run `FlowPill.exe`!

---

## Phase 2 — Android App (Kotlin APK)

### Option A: Build APK via GitHub Actions (easiest — no Android Studio needed!)
1. Push this repo to GitHub.
2. Go to **Actions → Build Android APK → Run workflow**.
3. Download **`FlowPill-Android-APK`** artifact → unzip → transfer `app-debug.apk` to your phone and install it (allow *Install unknown apps* when prompted).

### Option B: Build in Android Studio
1. Open the **`android/`** folder in Android Studio.
2. Sync Gradle → **Build → Build Bundle(s) / APK(s) → Build APK(s)**.
3. Install `app/build/outputs/apk/debug/app-debug.apk` on your phone.

### First-time Android setup
1. Open **FlowPill** and paste your **Gemini API key** → tap **Save Settings**.
2. Tap **1. Grant Mic & Notification Permission**.
3. Tap **2. Allow Floating Overlay** (enable FlowPill).
4. Tap **3. Enable Auto-Paste (Accessibility)** (turn on *FlowPill Auto-Paste* — optional; falls back to copying to clipboard + toast if disabled).
5. Tap **Start Floating Bubble**, switch to WhatsApp/Gmail/anywhere, tap the bubble to talk, tap again to stop!
