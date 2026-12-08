# Little Office — AI Team Simulator

A mobile-first, pixel-art office simulator built with Canvas 2D and vanilla JavaScript. The office runs offline with procedural art, synthesized sound, simulated work, and seeded team banter. Add an optional Gemini API key in Settings for generated task plans, progress thoughts, final handoffs, and office conversation.

## Run locally

Requirements: Node.js 22+ and npm.

```sh
npm install
npm run dev
```

Open the local URL printed by Vite. For a production web build:

```sh
npm run build
```

The app shell and art are self-contained. Gemini requests need an internet connection; all non-AI gameplay and the PWA shell work offline after the first visit.

## Build an Android APK with Capacitor

Requirements: Node.js 22+, npm, Android Studio, Android SDK Platform Tools, and a JDK supported by your installed Android Gradle Plugin (JDK 17 is the common setup). Set `ANDROID_HOME`/`ANDROID_SDK_ROOT` if Android Studio did not configure it.

From this repository root:

```sh
npm install
npm run prepare:web
npx cap add android
npx cap sync android
npx cap open android
```

In Android Studio, wait for Gradle sync, install/select an Android SDK, then choose **Build → Build Bundle(s) / APK(s) → Build APK(s)**. The debug APK is normally at:

```text
android/app/build/outputs/apk/debug/app-debug.apk
```

To build a debug APK from a terminal after `npx cap add android`:

```sh
npm run prepare:web
npx cap sync android
cd android
./gradlew assembleDebug
```

On Windows use `gradlew.bat assembleDebug`. For a signed release APK, configure a signing key in Android Studio or Gradle (never commit signing credentials), then use **Build → Generate Signed Bundle / APK**. After changing web code, run `npm run prepare:web && npx cap sync android` before rebuilding.

## Gemini API key safety

The optional key is saved in this device/browser's `localStorage` and sent directly from the app to Google's Gemini API. This is a client-side convenience, not a secure secret store. Use a restricted key, avoid shared devices, and clear it from Settings when finished. Do not ship a personal key embedded in a public APK. For a public production service, proxy model calls through a backend with authentication, quotas, and secret management.

## Files

- `index.html`, `styles.css`, `game.js`: app UI, responsive HUD, procedural Canvas office, A* movement, agent state machine, Gemini integration, offline simulation.
- `manifest.json`, `sw.js`, `icon.svg`: installable PWA shell and offline asset cache.
- `capacitor.config.json`, `package.json`: Android wrapper setup and scripts.
- `scripts/prepare-web.js`: copies the root web app into Capacitor's `www/` directory.
- `vite.config.js`: ensures the offline service worker is present in the web production build.
