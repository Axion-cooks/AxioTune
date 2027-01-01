<div align="center">

  <img src="logo.png?v=4" alt="AxioTune Logo" width="104" height="104" style="border-radius: 24px; box-shadow: 0 12px 35px rgba(0, 0, 0, 0.45);" />

  # AxioTune
  ### Open-Source Web Music Streaming Client Built for Speed & Visual Polish

  <p align="center">
    <b>AxioTune</b> is a free, open-source web music streaming client with a Liquid Glass UI, word-by-word karaoke lyrics, animated WebGL background shaders, and offline track caching.<br/>
    <b>Liquid Glass Interface &middot; Word-by-Word Synced Lyrics &middot; Kawarp WebGL Shaders &middot; Taste Personalization</b>
  </p>

  <p align="center">
    <a href="https://axiotune.onrender.com"><img src="https://img.shields.io/badge/Live_Demo-axiotune.onrender.com-2ea44f?style=flat-square&logo=render&logoColor=white" alt="Live Demo" /></a>
    <a href="https://github.com/Axion-cooks/AxioTune/releases/latest"><img src="https://img.shields.io/badge/Android-v2.2.3_(~3.6_MB)-0A84FF?style=flat-square&logo=android&logoColor=white" alt="Download Android APK" /></a>
    <a href="https://github.com/Axion-cooks/AxioTune"><img src="https://img.shields.io/github/stars/Axion-cooks/AxioTune?style=flat-square&logo=github&color=333" alt="GitHub Stars" /></a>
    <a href="https://www.python.org/"><img src="https://img.shields.io/badge/Python-3.10%2B-3776AB?style=flat-square&logo=python&logoColor=white" alt="Python" /></a>
    <a href="https://fastapi.tiangolo.com/"><img src="https://img.shields.io/badge/Backend-FastAPI-009688?style=flat-square&logo=fastapi&logoColor=white" alt="FastAPI" /></a>
  </p>

  <p align="center">
    <b>Android App (v2.2.3):</b> <a href="apk/AxioTune-universal.apk"><code>apk/AxioTune-universal.apk</code></a> &bull;
    <a href="https://github.com/Axion-cooks/AxioTune/releases/latest"><b>All APKs (arm64 / arm32 / universal)</b></a> &bull;
    <a href="android/README.md"><b>Android Docs</b></a>
  </p>

  <p align="center">
    <a href="#axiotune-for-android">Android</a> &bull;
    <a href="#setup--first-visit">Setup</a> &bull;
    <a href="#screen-recordings--media">Screen Recordings</a> &bull;
    <a href="#features">Features</a> &bull;
    <a href="#quickstart">Quickstart</a> &bull;
    <a href="#shortcuts">Shortcuts</a>
  </p>

  <br />
  <img src="assets/recordings/axiotune_hero_banner.jpg" alt="AxioTune Desktop & Android Showcase" width="100%" style="border-radius: 16px; border: 1px solid rgba(255, 255, 255, 0.14); box-shadow: 0 20px 50px rgba(0, 0, 0, 0.55);" />

</div>

---

## AxioTune for Android

Native Android music player (**~3.6 MB** APK, Android 7.0+ / `minSdk 24`) built with **Kotlin**, **Jetpack Compose**, **Media3 ExoPlayer**, and direct YouTube Music **InnerTube** extraction.

> **Latest Release:** [`v2.2.3`](https://github.com/Axion-cooks/AxioTune/releases/latest) (`versionCode 80`) · ABI-split APKs: `arm64-v8a`, `armeabi-v7a`, `universal` · Full notes in [`android/README.md`](android/README.md)

- **Fast Direct Streaming & Caching** — Opus-preferred InnerTube audio straight from device IP, background `MediaSessionService` with lock-screen / notification controls (Prev, Play/Pause, Next, Like, Repeat), next-track preloading, and `200 MB` `SimpleCache`.
- **Calibrated Liquid & Frosted Glass UI** — Real AGSL refraction/dispersion **Liquid** glass and diffuse **Frosted** etched glass (`com.kyant.backdrop`), shared-poster drag-down docking into the frosted Mini Player, and 3 player themes (**AxioTune**, **Ambient Player**, **Dots**).
- **Synced Word-by-Word Lyrics** — Multi-provider lyrics with smooth horizontal wipe, held-word soft glow, timing offset, native Devanagari shaping, optional **Bold font**, offline **Hindi romanization**, and 1080×1350 shareable **Lyric Cards** (Atelier, Warm Paper, Obsidian).
- **Personalized Home & Editorial Browsing** — `FEmusic_home` (preserving YouTube Music's `Quick picks`, `Mixed for you`, `Forgotten favorites`, and `Similar to` ranking), `Listen again`, affinity-ranked `Picked for you`, rebuilt **Explore** tab, 2×2 mosaic **Library** covers, and collapsing **Artist / Album / Playlist** heroes.
- **Offline, Audio & Power Features** — Batch **Download All**, separate Wi-Fi & mobile quality settings, **Offline mode**, playback speed (`0.75×–1.5×`), **Skip silence**, **Loudness normalization**, toggleable `OPUS / AAC` format pill, deep links (`music.youtube.com` / `youtu.be`), **Home screen widget**, **Listening Stats**, **JSON Backup & Restore** (never exports auth cookies), and in-app **Auto-updater**.

### Recent Android Updates
- **`v2.2.3`** — Fixed wrong-song playback/pre-enqueue races, `InnerTube` wrong-ID & `"null"` bugs, cache quality/prefix collisions, stopped 16.7 Hz full-app recompositions (1 Hz while browsing, 80 ms in player/lyrics), cached `InnerShadow` GPU layers, fixed `Kawarp` reopen bug, scrollable playlist picker, and upgraded Home feed ranking.
- **`v2.2.2`** — Calibrated optical **Frosted** and **Liquid** glass presets, refined AGSL `Lens` shader (`38%` height clamp, subtle `0.35` CA, `0.28` depth), diffuse vs specular rim highlights, and readable glass menus.
- **`v2.2.1`** — Added toggle for the `OPUS / AAC / speed` audio format tag and promoted **Mixed for you / Mixes** near the top of Home.

---

## Setup & First Visit

> [!IMPORTANT]

## ⚠️IMPORTANT - SETUP PROCESS⚠️- No Force Login 
1. Open the wesbite -> You will see a green pill.
2. Press CTRL + SHIFT + B , it will open bookmark -> Drag that Green pill to Bookmark.
3. Open youtube music to new tab ->then click on that Green pill.

---

## Screen Recordings & Media

### 1. Desktop Playback Interface & 3D Cover Flow

<p align="center">
  <img src="assets/recordings/axiotune-home-coverflow.png" alt="AxioTune Desktop Interface & Cover Flow" width="100%" style="border-radius: 12px; border: 1px solid rgba(255, 255, 255, 0.12); box-shadow: 0 16px 40px rgba(0, 0, 0, 0.5);" />
  <br />
  <sub><em>Desktop Home experience featuring the frosted sticky header, Quick Picks 3D Cover Flow carousel, and adaptive Kawarp WebGL backdrop.</em></sub>
</p>

<br />

### 2. AI Taste Mix & Smart Recommendations

<p align="center">
  <img src="assets/recordings/axiotune-ai-taste-mix.png" alt="AxioTune AI Taste Mix & Recommendations" width="100%" style="border-radius: 12px; border: 1px solid rgba(255, 255, 255, 0.12); box-shadow: 0 16px 40px rgba(0, 0, 0, 0.5);" />
  <br />
  <sub><em>Personalized Taste Mix and discovery feeds balanced across your onboarding picks, liked tracks, and listening history.</em></sub>
</p>

<br />

### 3. Picked for Now, Artists & Mood Radio

<p align="center">
  <img src="assets/recordings/axiotune-curated-discovery.png" alt="AxioTune Picked for Now, Artists & Mood Radio" width="100%" style="border-radius: 12px; border: 1px solid rgba(255, 255, 255, 0.12); box-shadow: 0 16px 40px rgba(0, 0, 0, 0.5);" />
  <br />
  <sub><em>Multi-column Picked for Now track shelf, Followed & Favorite Artists, and Mood Radio pills.</em></sub>
</p>

<br />

### 4. Word-by-Word Lyrics, AutoPlay Queue & Full-Screen Player

<table>
  <tr>
    <td width="50%" align="center">
      <img src="assets/recordings/axiotune-lyrics-sync.png" alt="Word-by-Word Synced Lyrics" width="100%" style="border-radius: 10px;" />
      <br />
      <sub><em>BetterLyrics-style word-by-word wipe with adaptive cover backdrop.</em></sub>
    </td>
    <td width="50%" align="center">
      <img src="assets/recordings/axiotune-player-queue.png" alt="AutoPlay Queue View" width="100%" style="border-radius: 10px;" />
      <br />
      <sub><em>Live AutoPlay queue with instant track reordering and skipping.</em></sub>
    </td>
  </tr>
  <tr>
    <td width="50%" align="center">
      <img src="assets/recordings/axiotune-fullscreen-player.png" alt="Minimal Full-Screen Player" width="100%" style="border-radius: 10px;" />
      <br />
      <sub><em>Distraction-free full-screen player with hover-reveal controls.</em></sub>
    </td>
    <td width="50%" align="center">
      <img src="assets/recordings/axiotune-miniplayer-queue.png" alt="Liquid Glass Mini Player & Floating Queue" width="100%" style="border-radius: 10px;" />
      <br />
      <sub><em>Liquid Glass mini player with floating Up Next queue popover.</em></sub>
    </td>
  </tr>
</table>

<br />

### 5. Personal Music Library & Playlists

<p align="center">
  <img src="assets/recordings/axiotune-library-playlists.png" alt="AxioTune Personal Library & Playlists" width="100%" style="border-radius: 12px; border: 1px solid rgba(255, 255, 255, 0.12); box-shadow: 0 16px 40px rgba(0, 0, 0, 0.5);" />
  <br />
  <sub><em>Personal library with custom playlists, Spotify/Apple/YT playlist import, liked songs, and artists.</em></sub>
</p>

<br />

### Live Demonstrations

<p align="center">
  <a href="https://raw.githubusercontent.com/Axion-Builds/AxioTune/main/assets/recordings/axiotune-full-demo.mp4">
    <img src="assets/recordings/axiotune-full-demo.gif" alt="AxioTune Full Walkthrough Demo" width="100%" style="border-radius: 12px; border: 1px solid rgba(255, 255, 255, 0.12);" />
  </a>
  <br />
  <sub><em>Full AxioTune walkthrough: Home, Quick Picks, Lyrics, Queue, Full-Screen Player & Library. (<a href="https://raw.githubusercontent.com/Axion-Builds/AxioTune/main/assets/recordings/axiotune-full-demo.mp4">Watch Full HD MP4 with Audio</a>)</em></sub>
</p>

---

## Features

- **Liquid Glass UI & Adaptive Backdrop** — Frosted glass surfaces, Kawarp WebGL album-art shaders, 3D Cover Flow Quick Picks, and Apple Music–inspired mobile & desktop layouts.
- **Word-by-Word Synced Lyrics** — Multi-provider pipeline (`lrc.red`, `BetterLyrics`, `Unison`, `LyricsPlus`, `LRCLIB`, `YouTube Music`) with live offset, translation/romanization, and a BetterLyrics-style Document PiP with in-PiP queue.
- **Personal Library & Onboarding** — First-visit artist/genre taste picker, custom playlists, Spotify/Apple/YT playlist import, IndexedDB offline downloads, and optional YouTube Music sync.

---

## Quickstart

```bash
git clone https://github.com/Axion-Builds/AxioTune.git
cd AxioTune
pip install -r requirements.txt
python backend.py
```

Open `http://localhost:10000` (or deploy via the included `Dockerfile` on port `10000`).

---

## Shortcuts

<kbd>Space</kbd> Play/Pause &bull; <kbd>&larr;</kbd> / <kbd>&rarr;</kbd> Prev/Next &bull; <kbd>&uarr;</kbd> / <kbd>&darr;</kbd> Volume &bull; <kbd>L</kbd> Lyrics &bull; <kbd>Q</kbd> Queue &bull; <kbd>Ctrl</kbd>+<kbd>K</kbd> Search &bull; <kbd>Esc</kbd> Back / Close

---

Built by **Adarsh Shukla** ([Axion Builds](https://github.com/Axion-Builds)).
