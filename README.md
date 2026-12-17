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
    <a href="https://github.com/Axion-Builds/AxioTune"><img src="https://img.shields.io/github/stars/Axion-Builds/AxioTune?style=flat-square&logo=github&color=333" alt="GitHub Stars" /></a>
    <a href="https://www.python.org/"><img src="https://img.shields.io/badge/Python-3.10%2B-3776AB?style=flat-square&logo=python&logoColor=white" alt="Python" /></a>
    <a href="https://fastapi.tiangolo.com/"><img src="https://img.shields.io/badge/Backend-FastAPI-009688?style=flat-square&logo=fastapi&logoColor=white" alt="FastAPI" /></a>
  </p>

  <p align="center">
    <a href="#setup--first-visit">Setup</a> &bull;
    <a href="#screen-recordings--media">Screen Recordings</a> &bull;
    <a href="#core-features">Features</a> &bull;
    <a href="#tech-stack">Tech Stack</a> &bull;
    <a href="#quickstart">Quickstart</a> &bull;
    <a href="#running-with-docker">Docker</a> &bull;
    <a href="#keyboard-shortcuts">Shortcuts</a> &bull;
    <a href="#deployment-notes">Deployment</a>
  </p>

  <br />
  <img src="assets/recordings/axiotune_ad_desktop.png" alt="AxioTune Desktop Showcase" width="100%" style="border-radius: 16px; border: 1px solid rgba(255, 255, 255, 0.14); box-shadow: 0 20px 50px rgba(0, 0, 0, 0.55);" />

</div>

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

## Core Features

### 1. Liquid Glass Interface & Adaptive Backdrop
- **Translucent Surface Architecture**: Layered backdrop blurs, subtle glass borders, and frosted top/mobile navigation bars.
- **Kawarp WebGL Shader Canvas**: Extracts colors from active album artwork to render an animated fluid mesh gradient backdrop (`#webgl-shader-canvas`), plus animated Live Posters where available.
- **3D Cover Flow & Dense Discovery Grids**: Hardware-accelerated horizontal Cover Flow for **Quick Picks** alongside 4-row dense song grids and hover vinyl-card carousels.
- **Responsive Layout**: Dedicated desktop split-view (player, lyrics, queue) and mobile bottom navigation / player sheet layouts.

### 2. Multi-Source Lyrics Engine
- **Word-by-Word & Line-Synced Parsing**: Supports word-level TTML timestamps (`lrc.red`, `BetterLyrics`, `Unison`) as well as line-synced/plain LRC (`LyricsPlus`, `YouTube Music`, `LRCLIB`).
- **Hover Control Dock & Source Switcher**: Floating bottom pill expands on hover with source selection popup, draggable provider priority modal, and active-line transitions (`Cinema`, `Cascade`, `Spring`, `Slide`) with configurable glow intensity.
- **Live Sync Offset**: Fine-tune timing on the fly with `+0.1s` / `-0.1s` controls.
- **Romanization & Translation**: One-click toggles via `/api/translate-lyrics` for non-Latin pronunciation and line-by-line translation.

### 3. Personalization, Offline Library & Focus Mode
- **First-Visit Taste Onboarding**: Pick favorite artists (with live YTM artist search) and genres/vibes on first visit—or re-tune anytime from Settings—to populate Quick Picks and Home recommendations.
- **Offline Audio Downloads**: Save tracks in-browser via **IndexedDB** for playback in the Library Downloads tab.
- **Queue, History & Study Focus Screen**: Full queue management (Play Next, Add to Queue, Shuffle, Repeat off/all/one), listening history, SQLite-backed playlists, and a built-in Pomodoro / Focus timer dashboard.

---

## Tech Stack

| Layer | Technologies | Purpose |
| :--- | :--- | :--- |
| **Backend** | Python 3.10+, FastAPI, Uvicorn, SQLite | Async REST API, SQLite library/focus storage (`music_db.sqlite`), cover cache, stream proxying |
| **Audio Resolvers** | ytmusicapi, yt-dlp | Search, Home feeds, artist/album browsing, audio stream & download resolution |
| **Lyrics Pipeline** | lrc.red, BetterLyrics, Unison, LyricsPlus, LRCLIB, YouTube Music | Word-level TTML parser, LRC sync, translation & romanization |
| **Frontend Core** | Vanilla HTML5, CSS3, ES2022 JavaScript | Zero-framework responsive client UI |
| **Graphics & Tactile Audio** | Kawarp WebGL Canvas, Web Audio API | Fluid album-art background mesh shaders and rotary dial tactile click synthesis |
| **Client Storage** | IndexedDB, localStorage | Offline downloaded tracks, custom playlists, history, and UI/taste preferences |

---

## Quickstart

### Prerequisites
- Python 3.10 or higher
- FFmpeg (recommended for audio stream/download processing)
- Git

### 1. Clone the Repository
```bash
git clone https://github.com/Axion-Builds/AxioTune.git
cd AxioTune
```

### 2. Install Python Dependencies
```bash
pip install -r requirements.txt
```

### 3. Launch the Server

**Windows:**
```powershell
python backend.py
```

**macOS / Linux:**
```bash
python3 backend.py
```

### 4. Access the Application
Open your web browser and navigate to:
```
http://localhost:10000
```

---

## Running with Docker

```bash
# Build the container image
docker build -t axiotune .

# Run container on port 10000
docker run -d -p 10000:10000 --name axiotune-app axiotune
```

Access the application at `http://localhost:10000`.

---

## Keyboard Shortcuts

| Shortcut | Action |
| :--- | :--- |
| <kbd>Space</kbd> | Play / Pause |
| <kbd>&larr;</kbd> / <kbd>&rarr;</kbd> | Previous / Next Track |
| <kbd>&uarr;</kbd> / <kbd>&darr;</kbd> | Volume Up / Down |
| <kbd>L</kbd> | Toggle Synced Lyrics View |
| <kbd>Q</kbd> | Toggle Queue Panel |
| <kbd>Ctrl</kbd> + <kbd>K</kbd> / <kbd>Cmd</kbd> + <kbd>K</kbd> | Focus Header Search Bar |
| <kbd>Esc</kbd> | Close Track Context Menu / Add-to-Playlist Modal |

---

## Deployment Notes

AxioTune is ready for containerized or platform deployments (Render, Railway, Fly.io, VPS):

- **Build Command**: `pip install -r requirements.txt`
- **Start Command**: `python backend.py`
- **Environment**: Set `PORT=10000` (or allow the platform to assign `$PORT`). Optionally set `YTM_COOKIE` for server-side catalog/radio playback while preserving per-browser login prompts.

---

## Author

Developed by **Adarsh Shukla** ([Axion Builds](https://github.com/Axion-Builds)).
