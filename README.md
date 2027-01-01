<div align="center">

  <img src="logo.png?v=4" alt="AxioTune" width="88" height="88" />

  # AxioTune

  A simple, fast music app for Android and the web.

  <p>
    <a href="https://github.com/Axion-cooks/AxioTune/releases/latest"><img src="https://img.shields.io/badge/Download_APK-v2.3.0-0A84FF?style=flat-square&logo=android&logoColor=white" alt="Download Android APK" /></a>
    <a href="https://axiotune.onrender.com"><img src="https://img.shields.io/badge/Web_App-Live-2ea44f?style=flat-square&logo=render&logoColor=white" alt="Open Web App" /></a>
    <a href="android/README.md"><img src="https://img.shields.io/badge/Docs-Android-333333?style=flat-square" alt="Android Docs" /></a>
  </p>

  <br />

  <img src="assets/recordings/axiotune_hero_banner.jpg" alt="AxioTune" width="100%" />

</div>

---

## Android

About **3.6 MB**. Works on Android 7.0 and up. Streams directly from YouTube Music with synced word-by-word lyrics, offline downloads, glass effects, and smooth animations.

**[Download latest APK (v2.3.0)](https://github.com/Axion-cooks/AxioTune/releases/latest)** · [Universal APK](apk/AxioTune-universal.apk) · [Android Docs](android/README.md)

<table>
  <tr>
    <td width="20%"><img src="assets/android/home.jpg" width="100%" /></td>
    <td width="20%"><img src="assets/android/library.jpg" width="100%" /></td>
    <td width="20%"><img src="assets/android/player-main.jpg" width="100%" /></td>
    <td width="20%"><img src="assets/android/player-coverflow.jpg" width="100%" /></td>
    <td width="20%"><img src="assets/android/lyrics.jpg" width="100%" /></td>
  </tr>
</table>

**Latest changes (`v2.3.0`)**
- Import playlists from Spotify, Apple Music, SoundCloud, and YouTube Music links, plus CSV / song list files.
- Fixed a bug where tapping a song could sometimes play another track (`v2.2.3`).
- Made scrolling and browsing much smoother (`v2.2.3`).
- Improved Home recommendations so YouTube Music's own picks stay on top (`v2.2.3`).
- Refined **Frosted** and **Liquid** glass styles (`v2.2.2`).

---

## Web

Runs in the browser with synced lyrics, adaptive backgrounds, queue controls, and playlists.

<table>
  <tr>
    <td width="50%"><img src="assets/recordings/axiotune-home-coverflow.png" width="100%" /></td>
    <td width="50%"><img src="assets/recordings/axiotune-ai-taste-mix.png" width="100%" /></td>
  </tr>
  <tr>
    <td width="50%"><img src="assets/recordings/axiotune-curated-discovery.png" width="100%" /></td>
    <td width="50%"><img src="assets/recordings/axiotune-library-playlists.png" width="100%" /></td>
  </tr>
  <tr>
    <td width="50%"><img src="assets/recordings/axiotune-lyrics-sync.png" width="100%" /></td>
    <td width="50%"><img src="assets/recordings/axiotune-player-queue.png" width="100%" /></td>
  </tr>
  <tr>
    <td width="50%"><img src="assets/recordings/axiotune-fullscreen-player.png" width="100%" /></td>
    <td width="50%"><img src="assets/recordings/axiotune-miniplayer-queue.png" width="100%" /></td>
  </tr>
</table>

<p align="center">
  <a href="https://raw.githubusercontent.com/Axion-cooks/AxioTune/main/assets/recordings/axiotune-full-demo.mp4">
    <img src="assets/recordings/axiotune-full-demo.gif" alt="AxioTune Demo" width="100%" />
  </a>
</p>

### First-Time Web Setup
1. Open the web app and find the green pill.
2. Press `Ctrl + Shift + B` to show your bookmarks bar, then drag the green pill there.
3. Open YouTube Music in a new tab and click that bookmark.

---

## Run Locally

```bash
git clone https://github.com/Axion-cooks/AxioTune.git
cd AxioTune
pip install -r requirements.txt
python backend.py
```

Open `http://localhost:10000`. A `Dockerfile` is also included.

**Shortcuts:** `Space` Play/Pause · `←` / `→` Prev/Next · `↑` / `↓` Volume · `L` Lyrics · `Q` Queue · `Ctrl + K` Search · `Esc` Close

---

<p align="center">Made by <a href="https://github.com/Axion-cooks">Adarsh Shukla</a></p>
