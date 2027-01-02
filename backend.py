from fastapi import FastAPI, Request, HTTPException, WebSocket, WebSocketDisconnect
from fastapi.middleware.cors import CORSMiddleware
from fastapi.middleware.gzip import GZipMiddleware
from fastapi.responses import FileResponse, JSONResponse, StreamingResponse, Response
import yt_dlp
import uvicorn
import asyncio
import httpx
import requests
import json
import os
import sys
import time
import hashlib
import re
import threading
import subprocess
import base64
from ytmusicapi import YTMusic
try:
    from ytmusicapi.navigation import nav, TAB_CONTENT
    from ytmusicapi.parsers.watch import parse_watch_playlist
except ImportError:
    nav = None
    TAB_CONTENT = None
    parse_watch_playlist = None
from typing import Dict, List, Any, Optional
from pydantic import BaseModel
import urllib.parse
from concurrent.futures import ThreadPoolExecutor
from collections import OrderedDict
import gc
import sqlite3
import random
import socket
from datetime import date, datetime, timedelta

# --- Memory-Safe LRU Caching & Concurrency (Tuned for Render 512MB RAM) ---
class LRUCacheDict(OrderedDict):
    """Memory-safe LRU dictionary with strict item cap and self-pruning."""
    def __init__(self, maxsize=150, *args, **kwargs):
        self.maxsize = maxsize
        super().__init__(*args, **kwargs)

    def __getitem__(self, key):
        value = super().__getitem__(key)
        self.move_to_end(key)
        return value

    def __setitem__(self, key, value):
        if key in self:
            self.move_to_end(key)
        super().__setitem__(key, value)
        if len(self) > self.maxsize:
            self.popitem(last=False)

API_CACHE = LRUCacheDict(maxsize=150)
API_CACHE_TTL = 600  # 10 minutes cache for API responses

# ThreadPool worker pool for concurrent backend I/O requests
executor = ThreadPoolExecutor(max_workers=12)
async def run_sync(func, *args, **kwargs):
    loop = asyncio.get_running_loop()
    return await loop.run_in_executor(executor, lambda: func(*args, **kwargs))

app = FastAPI()
app.add_middleware(GZipMiddleware, minimum_size=500)
AUTH_FILE = "headers_auth.json"
_AUTH_EPOCH = 0
ytmusic = None

def init_db():
    conn = sqlite3.connect("music_db.sqlite")
    c = conn.cursor()
    c.execute('''CREATE TABLE IF NOT EXISTS liked_songs (video_id TEXT PRIMARY KEY, title TEXT, artist TEXT, cover TEXT, timestamp DATETIME DEFAULT CURRENT_TIMESTAMP)''')
    c.execute('''CREATE TABLE IF NOT EXISTS playlists (id INTEGER PRIMARY KEY AUTOINCREMENT, name TEXT, timestamp DATETIME DEFAULT CURRENT_TIMESTAMP)''')
    c.execute('''CREATE TABLE IF NOT EXISTS playlist_tracks (playlist_id INTEGER, video_id TEXT, title TEXT, artist TEXT, cover TEXT, position INTEGER)''')

    # ── Sage Time Tracker & Focus Tables ──
    c.execute('''CREATE TABLE IF NOT EXISTS focus_sessions (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        duration_seconds INTEGER,
        project_name TEXT,
        completed BOOLEAN DEFAULT 1,
        created_at DATETIME DEFAULT CURRENT_TIMESTAMP
    )''')
    c.execute('''CREATE TABLE IF NOT EXISTS focus_tasks (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        title TEXT,
        subject TEXT DEFAULT 'Physics',
        time_str TEXT,
        is_timeless BOOLEAN DEFAULT 0,
        duration_mins INTEGER DEFAULT 25,
        completed BOOLEAN DEFAULT 0,
        created_at DATETIME DEFAULT CURRENT_TIMESTAMP
    )''')
    c.execute('''CREATE TABLE IF NOT EXISTS focus_meetings (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        time_str TEXT,
        title TEXT,
        subtitle TEXT,
        privacy BOOLEAN DEFAULT 1,
        completed BOOLEAN DEFAULT 0,
        avatars TEXT DEFAULT '[]',
        created_at DATETIME DEFAULT CURRENT_TIMESTAMP
    )''')
    c.execute('''CREATE TABLE IF NOT EXISTS focus_milestones (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        date_month TEXT,
        date_day TEXT,
        title TEXT,
        subtitle TEXT,
        avatar TEXT
    )''')
    c.execute('''CREATE TABLE IF NOT EXISTS focus_subjects (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        name TEXT UNIQUE NOT NULL,
        color TEXT DEFAULT '#85A958',
        created_at DATETIME DEFAULT CURRENT_TIMESTAMP
    )''')
    # ── Profile & Listening Analytics Tables ──
    c.execute('''CREATE TABLE IF NOT EXISTS user_profile (
        id INTEGER PRIMARY KEY CHECK (id = 1),
        name TEXT DEFAULT 'Listener',
        handle TEXT DEFAULT 'axio.listener',
        bio TEXT DEFAULT 'Lyrics first. Genres never.',
        theme TEXT DEFAULT 'dark',
        accent_hue INTEGER DEFAULT 211,
        avatar_style TEXT DEFAULT 'mono',
        card_radius INTEGER DEFAULT 28,
        goal_hours REAL DEFAULT 17.0,
        goal_artists INTEGER DEFAULT 20,
        goal_streak INTEGER DEFAULT 50,
        genres_json TEXT DEFAULT '[]',
        updated_at DATETIME DEFAULT CURRENT_TIMESTAMP
    )''')
    c.execute('''INSERT OR IGNORE INTO user_profile (id) VALUES (1)''')
    c.execute('''CREATE TABLE IF NOT EXISTS listening_events (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        video_id TEXT NOT NULL,
        title TEXT DEFAULT '',
        artist TEXT DEFAULT '',
        cover TEXT DEFAULT '',
        genre TEXT DEFAULT '',
        duration_seconds INTEGER DEFAULT 0,
        listened_seconds INTEGER DEFAULT 0,
        play_date TEXT NOT NULL,
        created_at DATETIME DEFAULT CURRENT_TIMESTAMP
    )''')
    c.execute('''CREATE INDEX IF NOT EXISTS idx_listen_date ON listening_events (play_date)''')
    c.execute('''CREATE INDEX IF NOT EXISTS idx_listen_vid ON listening_events (video_id)''')
    # Deduplicate any existing duplicate playlist tracks and enforce uniqueness going forward
    c.execute('''DELETE FROM playlist_tracks WHERE rowid NOT IN (SELECT MIN(rowid) FROM playlist_tracks GROUP BY playlist_id, video_id)''')
    c.execute('''CREATE UNIQUE INDEX IF NOT EXISTS idx_pl_tracks_uniq ON playlist_tracks (playlist_id, video_id)''')
    conn.commit()
    try:
        conn.execute('PRAGMA journal_mode=WAL')
    except Exception:
        pass
    conn.close()

init_db()

def get_db():
    conn = sqlite3.connect("music_db.sqlite", timeout=10.0)
    conn.execute("PRAGMA busy_timeout=5000")
    conn.row_factory = sqlite3.Row
    return conn

# Caches configuration
STREAM_CACHE = LRUCacheDict(maxsize=100)
STREAM_CACHE_TTL = 600  # 10 minutes — YouTube stream URLs expire; frontend retries on error
COVER_CACHE_DIR = ".cover_cache"

if not os.path.exists(COVER_CACHE_DIR):
    os.makedirs(COVER_CACHE_DIR)

USER_PROFILE_CACHE = {"data": None, "timestamp": 0}

RADIO_SESSION = requests.Session()
RADIO_SESSION.headers.update({
    'User-Agent': 'com.google.ios.youtubemusic/6.41.0 (iPhone16,2; U; CPU iOS 17_5 like Mac OS X)',
    'Content-Type': 'application/json',
    'Accept-Encoding': 'gzip, deflate'
})
RADIO_SESSION.cookies.set('SOCS', 'CAI', domain='.youtube.com')

def configure_ytmusic_timeout(instance, timeout_secs=10.0):
    try:
        if instance:
            custom_headers = {
                'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/128.0.0.0 Safari/537.36',
                'Origin': 'https://music.youtube.com',
                'Referer': 'https://music.youtube.com/',
                'Accept-Language': 'en-IN,en;q=0.9,hi;q=0.8'
            }
            if hasattr(instance, '_session') and instance._session:
                instance._session.headers.update(custom_headers)
                try:
                    instance._session.cookies.set('SOCS', 'CAI', domain='.youtube.com')
                except Exception:
                    pass
                orig_send = instance._session.send
                def timeout_send(request, **kwargs):
                    if 'timeout' not in kwargs or kwargs['timeout'] is None:
                        kwargs['timeout'] = timeout_secs
                    return orig_send(request, **kwargs)
                instance._session.send = timeout_send
        if hasattr(instance, 'cookies'):
            instance.cookies['SOCS'] = 'CAI'
    except Exception:
        pass

def save_headers_to_json(headers_str: str, filepath: str):
    headers_dict = {}
    for line in headers_str.splitlines():
        line = line.strip()
        if not line:
            continue
        if ":" in line:
            parts = line.split(":", 1)
            key = parts[0].strip()
            value = parts[1].strip()
            normalized_key = "-".join([w.capitalize() for w in key.split("-")])
            headers_dict[normalized_key] = value
            
    cookie_key = next((k for k in headers_dict if k.lower() == 'cookie'), None)
    if not cookie_key:
        raise ValueError("No cookie provided in request headers. Make sure you are logged in on music.youtube.com.")
        
    raw_cookie = headers_dict[cookie_key]
    
    # Extract SAPISID or __Secure-3PAPISID token
    sapisid_match = re.search(r'(?:^|;\s*)(?:__Secure-3PAPISID|SAPISID)=([^;]+)', raw_cookie)
    if not sapisid_match:
        raise ValueError("Your cookie is missing SAPISID. Please ensure you are logged into YouTube Music on music.youtube.com before syncing.")
        
    sapisid_val = sapisid_match.group(1).strip().strip('"')
    
    # Clean and sanitize cookies so Python http.cookies.SimpleCookie never fails
    from http.cookies import SimpleCookie
    valid_cookies = [f"__Secure-3PAPISID={sapisid_val}", f"SAPISID={sapisid_val}"]
    seen_keys = {"__secure-3papisid", "sapisid"}
    
    for part in raw_cookie.split(';'):
        part = part.strip()
        if not part or '=' not in part:
            continue
        k, v = part.split('=', 1)
        k = k.strip()
        v = v.strip().strip('"')
        if k.lower() in seen_keys:
            continue
        if not re.match(r'^[a-zA-Z0-9_!#$%&\'*+\-.^`|~]+$', k):
            continue
        test_c = SimpleCookie()
        try:
            test_c.load(f"{k}={v}")
            if k in test_c:
                valid_cookies.append(f"{k}={v}")
                seen_keys.add(k.lower())
        except Exception:
            continue
            
    headers_dict["Cookie"] = "; ".join(valid_cookies)
    headers_dict["Authorization"] = "SAPISIDHASH dummy_value"
    headers_dict["Origin"] = "https://music.youtube.com"
    if "X-Goog-Authuser" not in headers_dict:
        headers_dict["X-Goog-Authuser"] = "0"
    if "User-Agent" not in headers_dict:
        headers_dict["User-Agent"] = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36"
        
    with open(filepath, "w", encoding="utf-8") as f:
        json.dump(headers_dict, f, indent=4)

def init_ytmusic():
    global ytmusic, USER_PROFILE_CACHE, _AUTH_EPOCH
    USER_PROFILE_CACHE = {"data": None, "timestamp": 0}
    _AUTH_EPOCH += 1
    loaded_auth = False

    # Check if YTM_COOKIE is provided via environment variable (persists across Render deploys)
    if not os.path.exists(AUTH_FILE) and os.environ.get("YTM_COOKIE"):
        try:
            env_cookie = os.environ.get("YTM_COOKIE").strip()
            headers_str = f"User-Agent: Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36\nCookie: {env_cookie}"
            save_headers_to_json(headers_str, AUTH_FILE)
            print("=== Generated headers_auth.json from YTM_COOKIE environment variable ===")
        except Exception as ee:
            print(f"[init_ytmusic] Failed to generate auth from YTM_COOKIE: {ee}")

    if os.path.exists(AUTH_FILE):
        try:
            candidate = YTMusic(AUTH_FILE, language='en', location='IN')
            # Extract profile metadata safely; failure of Google Account menu must never invalidate the session
            profile_data = {
                "name": "YouTube Music User",
                "handle": "",
                "avatar": ""
            }
            try:
                info = candidate.get_account_info()
                if info and isinstance(info, dict):
                    profile_data = {
                        "name": info.get("accountName") or "YouTube Music User",
                        "handle": info.get("channelHandle") or "",
                        "avatar": info.get("accountPhotoUrl") or ""
                    }
            except Exception as pe:
                print(f"[init_ytmusic] Note: get_account_info skipped/warning ({pe}). Continuing with authenticated session.")

            ytmusic = candidate
            configure_ytmusic_timeout(ytmusic, 20.0)
            USER_PROFILE_CACHE["data"] = profile_data
            USER_PROFILE_CACHE["timestamp"] = time.time()
            print("=== Success: Authenticated YTMusic session loaded ===")
            loaded_auth = True
        except Exception as e:
            print(f"=== Session load error: {e}. Removing invalid auth file. Falling back to guest. ===")
            try:
                os.remove(AUTH_FILE)
            except Exception:
                pass
            ytmusic = YTMusic(language='en', location='IN')
            configure_ytmusic_timeout(ytmusic, 20.0)
            loaded_auth = False
    else:
        print("=== No authenticated session found. Running as Guest. ===")
        ytmusic = YTMusic(language='en', location='IN')
        configure_ytmusic_timeout(ytmusic, 20.0)
        loaded_auth = False
    return loaded_auth

# Initialize
init_ytmusic()

def get_user_account_info(force_refresh=False):
    global USER_PROFILE_CACHE
    if not ytmusic or not os.path.exists(AUTH_FILE):
        return None
    now = time.time()
    if not force_refresh and USER_PROFILE_CACHE["data"] and (now - USER_PROFILE_CACHE["timestamp"] < 3600):
        return USER_PROFILE_CACHE["data"]
    try:
        info = ytmusic.get_account_info()
        USER_PROFILE_CACHE["data"] = {
            "name": info.get("accountName") or "YouTube Music User",
            "handle": info.get("channelHandle") or "",
            "avatar": info.get("accountPhotoUrl") or ""
        }
        USER_PROFILE_CACHE["timestamp"] = now
        return USER_PROFILE_CACHE["data"]
    except Exception as e:
        print(f"[get_user_account_info] Warning: {e}")
        if USER_PROFILE_CACHE["data"]:
            return USER_PROFILE_CACHE["data"]
        return {"name": "YouTube Music User", "handle": "", "avatar": ""}


app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Serve the frontend UI
@app.get("/")
def read_root():
    return FileResponse("index.html", headers={"Cache-Control": "no-cache, no-store, must-revalidate", "Pragma": "no-cache"})

@app.get("/robots.txt")
def robots_txt():
    return Response(
        content="User-agent: *\nAllow: /\nSitemap: https://axiotune.onrender.com/sitemap.xml\n",
        media_type="text/plain"
    )

@app.get("/sitemap.xml")
def sitemap_xml():
    xml = (
        '<?xml version="1.0" encoding="UTF-8"?>\n'
        '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n'
        '  <url><loc>https://axiotune.onrender.com/</loc><changefreq>weekly</changefreq><priority>1.0</priority></url>\n'
        '</urlset>\n'
    )
    return Response(content=xml, media_type="application/xml")

def _safe_static_path(filename: str, ext: str, subdir: str = "") -> Optional[str]:
    if not filename or "/" in filename or "\\" in filename or ".." in filename or "\x00" in filename:
        return None
    root = os.path.realpath(subdir if subdir else ".")
    candidate = os.path.realpath(os.path.join(root, f"{filename}.{ext}"))
    if not candidate.startswith(root + os.sep):
        return None
    return candidate if os.path.isfile(candidate) else None

_PUBLIC_JSON_ALLOWLIST = {"manifest"}

def _static_cache_headers(request: Request, is_html: bool = False) -> Dict[str, str]:
    if is_html:
        return {"Cache-Control": "no-cache, must-revalidate"}
    if request.query_params.get("v"):
        return {"Cache-Control": "public, max-age=31536000, immutable"}
    return {"Cache-Control": "public, max-age=3600, must-revalidate"}

@app.get("/{filename}.jpg")
def get_jpg(filename: str, request: Request):
    p = _safe_static_path(filename, "jpg")
    if p:
        return FileResponse(p, headers=_static_cache_headers(request))
    raise HTTPException(status_code=404, detail="File not found")

@app.get("/{filename}.svg")
def get_svg(filename: str, request: Request):
    p = _safe_static_path(filename, "svg")
    if p:
        return FileResponse(p, media_type="image/svg+xml", headers=_static_cache_headers(request))
    raise HTTPException(status_code=404, detail="File not found")

@app.get("/{filename}.png")
def get_png(filename: str, request: Request):
    p = _safe_static_path(filename, "png")
    if p:
        return FileResponse(p, headers=_static_cache_headers(request))
    raise HTTPException(status_code=404, detail="File not found")

@app.get("/{filename}.gif")
def get_gif(filename: str, request: Request):
    p = _safe_static_path(filename, "gif")
    if p:
        return FileResponse(p, headers=_static_cache_headers(request))
    raise HTTPException(status_code=404, detail="File not found")

@app.get("/{filename}.mp4")
def get_mp4(filename: str, request: Request):
    p = _safe_static_path(filename, "mp4")
    if p:
        return FileResponse(p, media_type="video/mp4", headers=_static_cache_headers(request))
    raise HTTPException(status_code=404, detail="File not found")

@app.get("/{filename}.css")
def get_css(filename: str, request: Request):
    p = _safe_static_path(filename, "css")
    if p:
        return FileResponse(p, headers=_static_cache_headers(request))
    raise HTTPException(status_code=404, detail="File not found")

@app.get("/{filename}.js")
def get_js(filename: str, request: Request):
    p = _safe_static_path(filename, "js")
    if p:
        # Keep service-worker.js uncached so updates propagate immediately
        hdrs = {"Cache-Control": "no-cache, must-revalidate"} if filename == "service-worker" else _static_cache_headers(request)
        return FileResponse(p, headers=hdrs)
    raise HTTPException(status_code=404, detail="File not found")

@app.get("/vendor/{filename}.js")
def get_vendor_js(filename: str, request: Request):
    p = _safe_static_path(filename, "js", "vendor")
    if p:
        return FileResponse(p, media_type="application/javascript", headers=_static_cache_headers(request))
    raise HTTPException(status_code=404, detail="File not found")

@app.get("/{filename}.json")
def get_json(filename: str, request: Request):
    # Strictly allowlist public JSON files so headers_auth.json / login_state.json are NEVER exposed
    if filename not in _PUBLIC_JSON_ALLOWLIST:
        raise HTTPException(status_code=404, detail="File not found")
    p = _safe_static_path(filename, "json")
    if p:
        return FileResponse(p, media_type="application/json", headers=_static_cache_headers(request))
    raise HTTPException(status_code=404, detail="File not found")

@app.get("/{filename}.webp")
def get_webp(filename: str, request: Request):
    p = _safe_static_path(filename, "webp")
    if p:
        return FileResponse(p, media_type="image/webp", headers=_static_cache_headers(request))
    raise HTTPException(status_code=404, detail="File not found")

@app.get("/{filename}.html")
def get_html(filename: str, request: Request):
    p = _safe_static_path(filename, "html")
    if p:
        return FileResponse(p, media_type="text/html", headers=_static_cache_headers(request, is_html=True))
    raise HTTPException(status_code=404, detail="File not found")

def clean_cover_search_term(q: str) -> str:
    if not q:
        return ""
    # Strip brackets & parentheses content e.g. (Official Music Video), [Lyrical]
    q = re.sub(r'\[.*?\]|\(.*?\)', ' ', q)
    # Strip common record label channel names that YouTube songs are uploaded under
    q = re.sub(r'(?i)\b(t-series|tseries|zee music( company)?|sony music( india)?|speed records|tips( official)?|saregama( music)?|yrf|coke studio( india)?|white hill music|geet mp3)\b', ' ', q)
    # Strip common YouTube title noise
    q = re.sub(r'(?i)\b(official|music\s+video|video|lyrical|full\s+song|audio|hd|4k|mv|remix|lofi|slowed|reverb|teaser|trailer)\b', ' ', q)
    q = re.sub(r'\s+', ' ', q).strip()
    return q[:120]


def is_valid_yt_thumb(url: str) -> bool:
    if not url or not url.startswith('http'):
        return False
    if '/api/cover' in url or 'localhost' in url or '127.0.0.1' in url:
        return False
    return True


def extract_yt_video_id(url: str) -> str:
    if not url:
        return ""
    match = re.search(r'/vi(?:_webp)?/([^/?#]+)', url)
    if match:
        return match.group(1)
    return ""


def _is_verified_cover_match(query: str, track_name: str, artist_name: str = "") -> bool:
    if not query or not track_name:
        return False
    clean_q = re.sub(r'[^\w\s]', ' ', query).lower()
    clean_track = re.sub(r'[^\w\s]', ' ', track_name).lower()
    q_words = set(clean_q.split())
    track_words = set(clean_track.split())
    if not track_words or not q_words:
        return False
    # Exact or substring match
    if clean_track in clean_q or clean_q in clean_track:
        return True
    # Word overlap match
    overlap = q_words.intersection(track_words)
    return len(overlap) >= max(1, len(track_words) // 2)


# Persistent pooled client for lightning-fast cover lookups with keepalive (tuned for low RAM)
_COVER_CLIENT = httpx.AsyncClient(
    timeout=httpx.Timeout(3.0, connect=2.0),
    headers={"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36"},
    limits=httpx.Limits(max_keepalive_connections=15, max_connections=30)
)

def _cache_cover_bytes(cache_path: str, data: bytes):
    if not cache_path or not data or len(data) < 800:
        return
    try:
        with open(cache_path, "wb") as f:
            f.write(data)
    except Exception:
        pass

@app.get("/api/cover")
async def get_cover(q: str = "", yt_thumb: str = "", vid: str = "", hd: bool = False):
    """
    High-performance, ultra-accurate album artwork proxy.
    1. Checks disk cache.
    2. If yt_thumb is an official Google/YTMusic square cover: upgrade to 1200x1200, cache and serve directly (100% accurate, no wrong iTunes match!).
    3. If raw video/hqdefault or yt_thumb missing, and q is provided: query iTunes with limit=5 and ONLY accept VERIFIED title matches.
    4. Fallback to YouTube maxresdefault / hqdefault of the actual video.
    5. Ultimate fallback to default_cover.jpg.
    """
    cache_key = ""
    if q:
        cache_key = hashlib.md5(f"q_{q}_{hd}_{vid}".encode('utf-8')).hexdigest()
    elif vid:
        cache_key = hashlib.md5(f"vid_{vid}_{hd}".encode('utf-8')).hexdigest()
    elif yt_thumb:
        cache_key = hashlib.md5(f"thumb_{yt_thumb}".encode('utf-8')).hexdigest()

    default_cover_path = os.path.join(os.path.dirname(os.path.abspath(__file__)), "default_cover.jpg")

    # 1. Disk Cache Hit
    cache_path = os.path.join(COVER_CACHE_DIR, f"{cache_key}.jpg") if cache_key else ""
    if cache_path and os.path.exists(cache_path) and os.path.getsize(cache_path) > 800:
        return FileResponse(cache_path, media_type="image/jpeg",
                            headers={"Cache-Control": "public, max-age=31536000"})

    # 2. Clean inputs
    if yt_thumb and not is_valid_yt_thumb(yt_thumb):
        yt_thumb = ""

    # 3. PRIORITY 1: Authentic Google User Content / Spotify Square Album Artwork
    # If yt_thumb comes from YouTube Music (googleusercontent.com, ggpht.com, scdn.co), it is ALREADY the official album artwork!
    if yt_thumb and ("googleusercontent.com" in yt_thumb or "ggpht.com" in yt_thumb or "scdn.co" in yt_thumb):
        hd_yt_thumb = yt_thumb
        if "=" in yt_thumb and ("googleusercontent.com" in yt_thumb or "ggpht.com" in yt_thumb):
            hd_yt_thumb = yt_thumb.split("=")[0] + "=w1200-h1200-l90-rj"
        elif "ab67616d0000b273" in yt_thumb:
            hd_yt_thumb = yt_thumb.replace("ab67616d0000b273", "ab67616d00001e02")

        try:
            img_r = await _COVER_CLIENT.get(hd_yt_thumb, timeout=3.0)
            if img_r.status_code == 200 and len(img_r.content) > 1000:
                if cache_path:
                    _cache_cover_bytes(cache_path, img_r.content)
                return Response(content=img_r.content, media_type="image/jpeg",
                                headers={"Cache-Control": "public, max-age=31536000"})
        except Exception:
            pass

    # 4. Fast path for video cards when query is not provided
    target_vid = vid or extract_yt_video_id(yt_thumb)
    if target_vid and not hd and not q:
        hq_url = f"https://i.ytimg.com/vi/{target_vid}/hqdefault.jpg"
        try:
            img_r = await _COVER_CLIENT.get(hq_url, timeout=2.5)
            if img_r.status_code == 200 and len(img_r.content) > 1000:
                if cache_path:
                    _cache_cover_bytes(cache_path, img_r.content)
                return Response(content=img_r.content, media_type="image/jpeg",
                                headers={"Cache-Control": "public, max-age=86400"})
        except Exception:
            pass

    # 5. PRIORITY 2: iTunes Apple Music 1400x1400 lookup ONLY WITH VERIFIED MATCH
    # Only attempted if we don't have an official YouTube Music square cover, and query is present
    if q:
        term = clean_cover_search_term(q)
        if term:
            try:
                r = await _COVER_CLIENT.get(
                    "https://itunes.apple.com/search",
                    params={"term": term, "media": "music", "entity": "song", "limit": 5},
                    timeout=2.5
                )
                if r.status_code == 200:
                    data = r.json()
                    results = data.get("results", [])
                    # Look for the first result that actually matches the song title!
                    matched_result = None
                    for candidate in results:
                        cand_title = candidate.get("trackName", "")
                        cand_artist = candidate.get("artistName", "")
                        if _is_verified_cover_match(term, cand_title, cand_artist):
                            matched_result = candidate
                            break

                    if matched_result and matched_result.get("artworkUrl100"):
                        art_url = matched_result["artworkUrl100"].replace("100x100bb", "1400x1400bb")
                        img_r = await _COVER_CLIENT.get(art_url, timeout=3.0)
                        if img_r.status_code == 200 and len(img_r.content) > 2000:
                            if cache_path:
                                _cache_cover_bytes(cache_path, img_r.content)
                            return Response(content=img_r.content, media_type="image/jpeg",
                                            headers={"Cache-Control": "public, max-age=31536000"})
            except Exception:
                pass

    # 6. Fallback to YouTube thumbnail by videoId or yt_thumb (Guaranteed to be the actual video!)
    if yt_thumb and is_valid_yt_thumb(yt_thumb):
        try:
            img_r = await _COVER_CLIENT.get(yt_thumb, timeout=2.5)
            if img_r.status_code == 200 and len(img_r.content) > 1000:
                if cache_path:
                    _cache_cover_bytes(cache_path, img_r.content)
                return Response(content=img_r.content, media_type="image/jpeg",
                                headers={"Cache-Control": "public, max-age=86400"})
        except Exception:
            pass

    if target_vid:
        candidate_urls = []
        if hd:
            candidate_urls.append(f"https://i.ytimg.com/vi/{target_vid}/maxresdefault.jpg")
        candidate_urls.append(f"https://i.ytimg.com/vi/{target_vid}/hqdefault.jpg")

        for url in candidate_urls:
            try:
                img_r = await _COVER_CLIENT.get(url, timeout=2.0)
                if img_r.status_code == 200:
                    if len(img_r.content) < 2000 and "maxresdefault" in url:
                        continue
                    if cache_path:
                        _cache_cover_bytes(cache_path, img_r.content)
                    return Response(content=img_r.content, media_type="image/jpeg",
                                    headers={"Cache-Control": "public, max-age=86400"})
            except Exception:
                continue

    # 7. Ultimate fallback: default_cover.jpg
    if os.path.exists(default_cover_path):
        return FileResponse(default_cover_path, media_type="image/jpeg",
                            headers={"Cache-Control": "public, max-age=86400"})
    if os.path.exists("default_cover.jpg"):
        return FileResponse("default_cover.jpg", media_type="image/jpeg")
    return Response(status_code=404)

# Live search suggestions — returns songs, artists, albums mixed
def _join_artists(item: dict, fallback: str = "Unknown") -> str:
    """Return comma-separated artist names from a ytmusicapi result dict."""
    if not isinstance(item, dict):
        return fallback
    arts = item.get("artists")
    if isinstance(arts, list) and arts:
        names = [str(a.get("name")).strip() for a in arts if isinstance(a, dict) and a.get("name")]
        if names:
            return ", ".join(names)
    return (item.get("artist") or item.get("uploader") or item.get("description") or fallback)

@app.get("/api/suggest")
async def suggest(q: str, filter: str = "all"):
    if not q or len(q.strip()) < 2:
        return {"results": []}
        
    cache_key = f"suggest_{q}_{filter}"
    now = time.time()
    if cache_key in API_CACHE and (now - API_CACHE[cache_key]['time']) < API_CACHE_TTL:
        return API_CACHE[cache_key]['data']
        
    try:
        results = []
        def do_search():
            if filter == "all":
                return ytmusic.search(q, limit=10)
            elif filter == "song":
                return ytmusic.search(q, filter="songs", limit=10)
            elif filter == "artist":
                return ytmusic.search(q, filter="artists", limit=10)
            elif filter == "album":
                return ytmusic.search(q, filter="albums", limit=10)
            elif filter == "video":
                return ytmusic.search(q, filter="videos", limit=10)
            return []

        search_res = await run_sync(do_search)
        
        for item in search_res:
            r_type = item.get("resultType", filter if filter != "all" else None)
            
            if r_type == "song":
                artist = _join_artists(item)
                thumbnails = item.get("thumbnails", [])
                thumb = thumbnails[-1]["url"] if thumbnails else ""
                album_obj = item.get("album") if isinstance(item.get("album"), dict) else {}
                results.append({
                    "type": "song", "title": item["title"], "artist": artist,
                    "cover": thumb, "thumbnails": thumbnails, "videoId": item.get("videoId", ""),
                    "albumId": album_obj.get("id", ""), "album": album_obj.get("name", ""),
                    "query": f"{item['title']} {artist}"
                })
            elif r_type == "artist":
                thumbnails = item.get("thumbnails", [])
                thumb = thumbnails[-1]["url"] if thumbnails else ""
                artist_name = item.get("artist")
                browse_id = item.get("browseId")
                
                if not artist_name and item.get("artists") and len(item["artists"]) > 0:
                    artist_name = item["artists"][0].get("name")
                    if not browse_id:
                        browse_id = item["artists"][0].get("id")
                        
                if not artist_name:
                    artist_name = item.get("title", "Unknown")
                    
                results.append({
                    "type": "artist", "title": artist_name, "artist": "",
                    "cover": thumb, "thumbnails": thumbnails, "browseId": browse_id or "",
                    "query": artist_name
                })
            elif r_type == "album":
                artist = _join_artists(item)
                thumbnails = item.get("thumbnails", [])
                thumb = thumbnails[-1]["url"] if thumbnails else ""
                results.append({
                    "type": "album", "title": item["title"], "artist": artist,
                    "cover": thumb, "thumbnails": thumbnails, "browseId": item.get("browseId", ""),
                    "query": f"{item['title']} {artist} album"
                })
            elif r_type == "video":
                artist = _join_artists(item)
                thumbnails = item.get("thumbnails", [])
                thumb = thumbnails[-1]["url"] if thumbnails else ""
                results.append({
                    "type": "video", "title": item["title"], "artist": artist,
                    "cover": thumb, "thumbnails": thumbnails, "videoId": item.get("videoId", ""),
                    "query": f"{item['title']} {artist} official music video"
                })

        res_data = {"results": results[:10]}
        API_CACHE[cache_key] = {'time': time.time(), 'data': res_data}
        return res_data
    except Exception as e:
        return {"results": [], "error": str(e)}

VERSION_MODIFIERS = [
    'slowed', 'reverb', 'speed up', 'speedup', 'sped up', 'remix', 'lofi', 'lo-fi',
    'super slowed', 'bass boosted', 'nightcore', 'edit', 'mashup', 'acoustic',
    'cover', 'live', 'instrumental', '8d', 'orchestral', 'chopped', 'clean', 'dirty'
]

def _has_version_modifier(query: str) -> bool:
    q_lower = (query or "").lower()
    return any(mod in q_lower for mod in VERSION_MODIFIERS)

@app.get("/api/multi_search")
async def multi_search(q: str):
    """Fetch songs, videos, albums, and artists simultaneously for the search results page."""
    if not q or len(q.strip()) < 2:
        return {"songs": [], "videos": [], "albums": [], "artists": []}
    
    q_clean = q.strip()
    has_mod = _has_version_modifier(q_clean)

    def _safe_thumb(item):
        if not item.get("thumbnails"):
            vid = item.get("videoId")
            if vid:
                return f"https://img.youtube.com/vi/{vid}/maxresdefault.jpg"
            return ""
        url = item["thumbnails"][-1]["url"]
        if "googleusercontent.com" in url or "ggpht.com" in url:
            if "=" in url:
                base = url.split("=")[0]
                return f"{base}=w800-h800-l90-rj"
        elif "img.youtube.com/vi/" in url or "i.ytimg.com/vi/" in url:
            url = url.replace('/hqdefault.jpg', '/maxresdefault.jpg').replace('/mqdefault.jpg', '/maxresdefault.jpg').replace('/sddefault.jpg', '/maxresdefault.jpg')
        return url

    def fetch_songs():
        try:
            if has_mod:
                # Search without filter="songs" because ytmusic's songs filter strips fan/producer edits and variants!
                res = ytmusic.search(q_clean, limit=12)
                filtered = [r for r in res if r.get("videoId") and r.get("resultType") in ["song", "video", None]]
                if not filtered:
                    filtered = [r for r in res if r.get("videoId")]
                return [{"type": "song", "title": r["title"],
                         "artist": r["artists"][0]["name"] if r.get("artists") else "Unknown",
                         "cover": _safe_thumb(r), "videoId": r.get("videoId", ""),
                         "query": f"{r['title']} {r['artists'][0]['name'] if r.get('artists') else ''}".strip()} for r in filtered[:8]]
            else:
                res = ytmusic.search(q_clean, filter="songs", limit=8)
                return [{"type": "song", "title": r["title"],
                         "artist": r["artists"][0]["name"] if r.get("artists") else "Unknown",
                         "cover": _safe_thumb(r), "videoId": r.get("videoId", ""),
                         "query": f"{r['title']} {r['artists'][0]['name'] if r.get('artists') else ''}".strip()} for r in res]
        except Exception:
            return []

    def fetch_videos():
        try:
            res = ytmusic.search(q_clean, filter="videos", limit=8)
            return [{"type": "video", "title": r["title"],
                     "artist": r["artists"][0]["name"] if r.get("artists") else "Unknown",
                     "cover": _safe_thumb(r), "videoId": r.get("videoId", ""),
                     "query": f"{r['title']} {r['artists'][0]['name'] if r.get('artists') else ''}".strip()} for r in res]
        except Exception:
            return []

    def fetch_albums():
        try:
            res = ytmusic.search(q_clean, filter="albums", limit=6)
            return [{"type": "album", "title": r["title"],
                     "artist": r["artists"][0]["name"] if r.get("artists") else "Unknown",
                     "cover": _safe_thumb(r), "browseId": r.get("browseId", ""),
                     "query": f"{r['title']}"} for r in res]
        except Exception:
            return []

    def fetch_artists():
        try:
            res = ytmusic.search(q_clean, filter="artists", limit=15)
            out = []
            for r in res:
                name = r.get("artist") or (r["artists"][0]["name"] if r.get("artists") else r.get("title", "Unknown"))
                bid = r.get("browseId") or (r["artists"][0].get("id") if r.get("artists") else "")
                out.append({"type": "artist", "title": name, "artist": "",
                            "cover": _safe_thumb(r), "browseId": bid or "",
                            "query": name})
            return out
        except Exception:
            return []

    cache_key = f"multi_{q_clean.lower()}"
    now = time.time()
    if cache_key in API_CACHE and (now - API_CACHE[cache_key]['time']) < API_CACHE_TTL:
        return API_CACHE[cache_key]['data']
        
    songs, videos, albums, artists = await asyncio.gather(
        run_sync(fetch_songs),
        run_sync(fetch_videos),
        run_sync(fetch_albums),
        run_sync(fetch_artists),
    )
    res_data = {"songs": songs, "videos": videos, "albums": albums, "artists": artists}
    API_CACHE[cache_key] = {'time': time.time(), 'data': res_data}
    return res_data

@app.get("/api/search_category")
async def search_category(q: str, type: str):
    """Fetch expanded results for a specific category."""
    if not q or len(q.strip()) < 2 or type not in ["songs", "videos", "albums", "artists"]:
        return {"results": []}
    
    q_clean = q.strip()
    has_mod = _has_version_modifier(q_clean)
    cache_key = f"search_cat_{q_clean.lower()}_{type}"
    now = time.time()
    if cache_key in API_CACHE and (now - API_CACHE[cache_key]['time']) < API_CACHE_TTL:
        return API_CACHE[cache_key]['data']
        
    def _safe_thumb(item):
        return item["thumbnails"][-1]["url"] if item.get("thumbnails") else ""

    def fetch_cat():
        try:
            if type == "songs" and has_mod:
                res = ytmusic.search(q_clean, limit=25)
                res = [r for r in res if r.get("videoId") and r.get("resultType") in ["song", "video", None]]
            else:
                res = ytmusic.search(q_clean, filter=type, limit=20)
            out = []
            for r in res:
                title = r.get("title") or r.get("artist") or "Unknown"
                artist_name = _join_artists(r)
                if type == "artists":
                    title = r.get("artist") or (r["artists"][0]["name"] if r.get("artists") else r.get("title", "Unknown"))
                    artist_name = ""
                out.append({
                    "type": type[:-1], 
                    "title": title,
                    "artist": artist_name,
                    "cover": _safe_thumb(r),
                    "videoId": r.get("videoId", ""),
                    "browseId": r.get("browseId") or (r["artists"][0].get("id") if r.get("artists") else ""),
                    "query": f"{title} {artist_name}".strip()
                })
            return out
        except Exception:
            return []
            
    results = await run_sync(fetch_cat)
    res_data = {"results": results}
    API_CACHE[cache_key] = {'time': time.time(), 'data': res_data}
    return res_data

# Endpoint to search YouTube Music and get cover art + track info
@app.get("/api/search")
async def search(q: str):
    try:
        q_clean = q.strip()
        if not q_clean:
            raise HTTPException(status_code=400, detail="Empty query")

        cache_key = f"search_{q_clean.lower()}"
        now = time.time()
        if cache_key in API_CACHE and (now - API_CACHE[cache_key]['time']) < API_CACHE_TTL:
            return API_CACHE[cache_key]['data']
            
        has_mod = _has_version_modifier(q_clean)

        def do_search():
            if has_mod:
                # Variant searches (slowed, reverb, remix, super slowed, sped up, etc.)
                # must NOT use filter="songs", which collapses results into canonical studio tracks!
                results = ytmusic.search(q_clean, limit=5)
                valid = [r for r in results if r.get("videoId")]
                if not valid:
                    valid = ytmusic.search(q_clean, filter="videos", limit=5)
                return valid
            else:
                results = ytmusic.search(q_clean, filter="songs", limit=5)
                valid = [r for r in results if r.get("videoId")]
                if not valid:
                    valid = ytmusic.search(q_clean, limit=5)
                return valid
            
        results = await run_sync(do_search)
        
        if results:
            entry = results[0]
            artist = _join_artists(entry)
            thumbnail = entry["thumbnails"][-1]["url"] if entry.get("thumbnails") else ""
            if not thumbnail and entry.get("videoId"):
                thumbnail = f"https://img.youtube.com/vi/{entry['videoId']}/hqdefault.jpg"
            album_obj = entry.get("album") if isinstance(entry.get("album"), dict) else {}
            artist_ids = [
                {"name": a.get("name"), "id": a.get("id") or ""}
                for a in (entry.get("artists") or [])
                if isinstance(a, dict) and a.get("name")
            ]

            res_data = {
                "id": entry.get("videoId"),
                "videoId": entry.get("videoId"),
                "title": entry.get("title"),
                "thumbnail": thumbnail,
                "cover": thumbnail,
                "uploader": artist,
                "artist": artist,
                "artistIds": artist_ids,
                "albumId": album_obj.get("id", ""),
                "album": album_obj.get("name", ""),
            }
            API_CACHE[cache_key] = {'time': time.time(), 'data': res_data}
            return res_data
            
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))
        
    raise HTTPException(status_code=404, detail="No results found")

# --- OFFICIAL YOUTUBE STREAM EXTRACTOR ---
_STREAM_CLIENT = httpx.AsyncClient(
    follow_redirects=True,
    timeout=httpx.Timeout(12.0, connect=5.0, read=None),
    limits=httpx.Limits(max_keepalive_connections=20, max_connections=40),
)


_STREAM_UA_BY_URL = LRUCacheDict(maxsize=250)


@app.get("/api/stream")
async def stream(id: str, refresh: bool = False, title: str = "", artist: str = ""):
    now = time.time()
    cache_key = id
    if not refresh and cache_key in STREAM_CACHE:
        cached = STREAM_CACHE[cache_key]
        if now - cached["cached_at"] < STREAM_CACHE_TTL:
            return {
                "url": cached["url"],
                "quality": cached["quality"],
                "format_note": cached["format_note"],
                "duration": cached.get("duration", 0),
                "cached": True,
                "source": "youtube",
                "requires_proxy": cached.get("requires_proxy", True),
                "title": cached.get("title", ""),
                "artist": cached.get("artist", "")
            }

    cookie_str = ""
    try:
        if os.path.exists(AUTH_FILE):
            with open(AUTH_FILE, "r", encoding="utf-8") as f:
                cookie_str = json.load(f).get("Cookie", "") or ""
    except Exception:
        pass

    client_profiles = [
        (None, False),
        (['android', 'web'], False),
        (['ios'], False),
        (['tv_embedded', 'mweb'], True),
        (['web_safari', 'web'], True),
    ]

    bot_blocked = False

    def run_ytdlp(target_id: str):
        nonlocal bot_blocked
        for clients, use_cookies in client_profiles:
            ydl_opts = {
                'format': 'bestaudio[ext=m4a]/bestaudio[ext=webm]/bestaudio/18/best',
                'quiet': True,
                'no_warnings': True,
                'nocheckcertificate': True,
                'socket_timeout': 6,
            }
            if clients:
                ydl_opts['extractor_args'] = {'youtube': {'player_client': clients}}
            if use_cookies and cookie_str:
                ydl_opts['http_headers'] = {'Cookie': cookie_str}
            try:
                with yt_dlp.YoutubeDL(ydl_opts) as ydl:
                    info = ydl.extract_info(f"https://www.youtube.com/watch?v={target_id}", download=False)
                    if not info:
                        continue
                    stream_url = info.get('url')
                    fmt_ext = info.get('ext', 'm4a')
                    abr = info.get('abr') or info.get('tbr') or 128
                    req_ua = (info.get('http_headers') or {}).get('User-Agent', '')
                    if not stream_url:
                        formats = info.get('formats') or []
                        audio_fmts = [f for f in formats if f.get('url') and f.get('acodec') not in (None, 'none')]
                        audio_only = [f for f in audio_fmts if f.get('vcodec') in (None, 'none')]
                        pick_pool = audio_only or audio_fmts
                        if pick_pool:
                            pick = max(pick_pool, key=lambda f: f.get('abr') or f.get('tbr') or 0)
                            stream_url = pick.get('url')
                            fmt_ext = pick.get('ext') or fmt_ext
                            abr = pick.get('abr') or pick.get('tbr') or abr
                            req_ua = (pick.get('http_headers') or {}).get('User-Agent', req_ua)
                    if not stream_url:
                        continue
                    return {
                        "url": stream_url,
                        "quality": f"{int(abr)}kbps" if abr else "160kbps",
                        "format_note": fmt_ext,
                        "duration": info.get('duration', 0),
                        "cached": False,
                        "source": "youtube",
                        "requires_proxy": True,
                        "title": info.get('title', ''),
                        "artist": info.get('uploader', '') or info.get('channel', ''),
                        "_ua": req_ua,
                    }
            except Exception as e:
                err_msg = str(e)
                print(f"[yt-dlp Error on {target_id} {clients}]: {type(e).__name__}: {err_msg[:160]}")
                # Bail immediately when YouTube IP-blocks or video is unavailable/private
                if "Sign in to confirm" in err_msg or "not a bot" in err_msg:
                    bot_blocked = True
                    break
                if "Video unavailable" in err_msg or "This video is unavailable" in err_msg or "Private video" in err_msg:
                    break
        return None

    yt_res = await asyncio.to_thread(run_ytdlp, id)

    # Fallback to search ONLY if not IP bot-blocked and we have title metadata
    if not yt_res and not bot_blocked and title:
        try:
            search_query = f"{title} {artist}".strip()
            def search_yt_alt():
                results = ytmusic.search(search_query, filter="songs")
                if results:
                    for r in results:
                        alt_vid = r.get('videoId')
                        if alt_vid and alt_vid != id:
                            return alt_vid
                return None
            alt_id = await run_sync(search_yt_alt)
            if alt_id:
                yt_res = await asyncio.to_thread(run_ytdlp, alt_id)
        except Exception as e:
            print(f"[YouTube Alt Search Fallback Error]: {e}")

    if yt_res and yt_res.get("url"):
        if yt_res.get("_ua"):
            _STREAM_UA_BY_URL[yt_res["url"]] = yt_res["_ua"]
        STREAM_CACHE[cache_key] = {
            **yt_res,
            "cached_at": time.time()
        }
        return {k: v for k, v in yt_res.items() if not k.startswith("_")}

    raise HTTPException(status_code=404, detail="YouTube stream extraction failed.")

@app.get("/api/proxy_stream")
async def proxy_stream(request: Request, url: str):
    matched_ua = _STREAM_UA_BY_URL.get(url) or (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36"
    )
    headers = {
        "User-Agent": matched_ua
    }
    range_header = request.headers.get("range")
    if range_header:
        headers["Range"] = range_header

    req = _STREAM_CLIENT.build_request("GET", url, headers=headers)
    try:
        r = await _STREAM_CLIENT.send(req, stream=True)
    except Exception as e:
        raise HTTPException(status_code=502, detail=str(e))

    response_headers = {}
    content_type = "audio/mp4"
    for k, v in r.headers.items():
        kl = k.lower()
        if kl in ("content-type", "content-length", "content-range", "accept-ranges"):
            response_headers[k] = v
            if kl == "content-type":
                content_type = v

    async def stream_generator():
        try:
            async for chunk in r.aiter_bytes(chunk_size=65536):
                yield chunk
        except (asyncio.CancelledError, httpx.RemoteProtocolError, httpx.LocalProtocolError, httpx.ReadTimeout, httpx.ReadError):
            pass
        finally:
            try:
                await r.aclose()
            except Exception:
                pass

    return StreamingResponse(
        stream_generator(),
        status_code=r.status_code,
        headers=response_headers,
        media_type=content_type,
    )


# Endpoint to extract the raw live streaming audio URL from YouTube
@app.get("/api/trending")
async def get_trending():
    cache_key = f"trending_v1_{_AUTH_EPOCH}"
    now = time.time()
    if cache_key in API_CACHE:
        entry = API_CACHE[cache_key]
        cached_val, cached_ts = (entry.get("data"), entry.get("time", 0)) if isinstance(entry, dict) else entry
        if now - cached_ts < API_CACHE_TTL:
            return cached_val
    try:
        def fetch_trending():
            # Curated aesthetic pop, indie, and top global charts (strictly avoids regional/Bhojpuri spam)
            top = ytmusic.search("Top Global Pop Hits 2026", filter="songs", limit=20)
            trend = ytmusic.search("Top Hindi Indie Pop Hits", filter="songs", limit=20)
            return top, trend
            
        top_res, trend_res = await asyncio.to_thread(fetch_trending)
        
        top_songs = []
        for item in top_res:
            artist_name = item['artists'][0]['name'] if item.get('artists') else "Unknown"
            title = item.get('title') or ""
            if _is_unwanted_track(title, artist_name):
                continue
            thumbnail = item['thumbnails'][-1]['url'] if item.get('thumbnails') else ""
            vid = item.get('videoId') or ""
            top_songs.append({"title": title, "artist": artist_name, "cover": thumbnail, "videoId": vid, "id": vid})
                
        trending = []
        for item in trend_res:
            artist_name = item['artists'][0]['name'] if item.get('artists') else "Unknown"
            title = item.get('title') or ""
            if _is_unwanted_track(title, artist_name):
                continue
            thumbnail = item['thumbnails'][-1]['url'] if item.get('thumbnails') else ""
            vid = item.get('videoId') or ""
            trending.append({"title": title, "artist": artist_name, "cover": thumbnail, "videoId": vid, "id": vid})

        res_payload = {"status": "success", "top_songs": top_songs, "trending": trending, "results": top_songs + trending}
        API_CACHE[cache_key] = {"time": now, "data": res_payload}
        return res_payload
    except Exception as e:
        return {"status": "error", "message": str(e)}

# =====================================================================
#  /api/recommendations  -- DROP-IN REPLACEMENT
#  backend.py me purana @app.get("/api/recommendations") wala poora function
#  (decorator se leke uske `return {"status": "error", ...}` tak) delete karke
#  ye poora block wahi paste karo. Upar ke imports/globals (ytmusic, API_CACHE,
#  RADIO_SESSION, re, time, asyncio) already file me hain.
# =====================================================================
from itertools import zip_longest

_NOISE_RE = re.compile(
    r'\b(official|music video|lyric video|lyrics|visualizer|visualiser|audio|video|hd|4k)\b')


def _squash(s: str) -> str:
    s = re.sub(r'[^\w\s]', ' ', (s or '').lower())
    return re.sub(r'\s+', ' ', s).strip()


def _norm_title(raw: str, artists=()) -> str:
    """'Shreea Kaul - Tere Bina (Official Music Video)' -> 'tere bina'"""
    t = re.sub(r'\(.*?\)|\[.*?\]', ' ', (raw or '').lower())
    t = _squash(_NOISE_RE.sub(' ', t))
    for a in artists:
        a = _squash(a)
        if a and t.startswith(a + ' '):
            t = t[len(a):].strip()
            break
    return t or _squash(raw)


def _first_artist(s: str) -> str:
    return _squash(re.split(r',|&|\bfeat\.?\b|\bft\.?\b|\bx\b|×', (s or '').lower())[0])


def _parse_wp_track(t: dict):
    vid, ttl = t.get('videoId'), (t.get('title') or '').strip()
    if not vid or not ttl:
        return None
    names = [a.get('name', '') for a in (t.get('artists') or []) if a.get('name')]
    thumbs = t.get('thumbnail') or t.get('thumbnails') or []
    return {
        'videoId': vid, 'title': ttl,
        'artist': ", ".join(names) if names else 'Unknown',
        'all_artists': names,
        'cover': thumbs[-1].get('url', '') if thumbs else '',
        'atv': t.get('videoType') == 'MUSIC_VIDEO_TYPE_ATV',
    }


# ---------- IOS_MUSIC InnerTube fallback (purana logic, module-level) ----------
def _find_playlist_panel(obj):
    if isinstance(obj, dict):
        for k in ('playlistPanelRenderer', 'playlistPanelContinuation'):
            if k in obj:
                return obj[k]
        children = obj.values()
    elif isinstance(obj, list):
        children = obj
    else:
        return None
    for v in children:
        found = _find_playlist_panel(v)
        if found:
            return found
    return None


_GUEST_YTMUSIC = None
_GUEST_YTMUSIC_LOCK = threading.Lock()
_NEXT_COOLDOWNS = {"auth": 0.0, "guest": 0.0, "ios": 0.0}
_NEXT_COOLDOWN_SECS = 300.0
_SKIP_PLAYLIST_TITLE_RE = re.compile(
    r'\b(discography|full album|full mixtape|instrumentals?|karaoke|8d|slowed|reverb|setlist|tour|leaks?|ai album|in order|every song|all songs|only)\b',
    re.I,
)


def _get_guest_ytmusic():
    """Lazily initialize an unauthenticated guest YTMusic client so stale auth cookies
    never permanently kill radio/Up Next recommendations."""
    global _GUEST_YTMUSIC
    if _GUEST_YTMUSIC is None:
        with _GUEST_YTMUSIC_LOCK:
            if _GUEST_YTMUSIC is None:
                guest = YTMusic(language='en', location='IN')
                configure_ytmusic_timeout(guest, 4.0)
                _GUEST_YTMUSIC = guest
    return _GUEST_YTMUSIC


def _extract_panel_tracks(contents):
    """Parse playlistPanelRenderer contents with a raw fallback if ytmusicapi parser fails."""
    if not contents:
        return []
    if parse_watch_playlist is not None:
        try:
            parsed = parse_watch_playlist(contents)
            out = [p for p in (_parse_wp_track(t) for t in (parsed or [])) if p]
            if out:
                return out
        except Exception as pe:
            print(f"[recs] parse_watch_playlist fallback: {type(pe).__name__}: {pe}")

    out = []
    for c in contents:
        vr = (c or {}).get('playlistPanelVideoRenderer') if isinstance(c, dict) else None
        if not vr:
            continue
        runs_t = (vr.get('title') or {}).get('runs') or [{}]
        runs_a = (vr.get('longBylineText') or vr.get('shortBylineText') or {}).get('runs') or []
        artist_items = []
        for r in runs_a:
            txt = (r.get('text') or '').strip()
            if not txt or txt in ('•', ',', '&', 'and'):
                continue
            if txt.endswith('views') or txt.endswith('plays') or re.match(r'^\d{4}$', txt):
                break
            if re.match(r'^\d+:\d+$', txt):
                break
            if r.get('navigationEndpoint'):
                artist_items.append({'name': txt})
            elif not artist_items:
                artist_items.append({'name': txt})
        thumbs = (vr.get('thumbnail') or {}).get('thumbnails') or []
        vtype = (
            vr.get('navigationEndpoint', {})
            .get('watchEndpoint', {})
            .get('watchEndpointMusicSupportedConfigs', {})
            .get('watchEndpointMusicConfig', {})
            .get('musicVideoType')
        )
        p = _parse_wp_track({
            'videoId': vr.get('videoId'),
            'title': runs_t[0].get('text', ''),
            'artists': artist_items,
            'thumbnail': thumbs,
            'videoType': vtype,
        })
        if p:
            out.append(p)
    return out


def _extract_collab_artists(title: str = "", artist: str = "") -> List[str]:
    """Extract primary + featured/collaborating artist names without duplicates."""
    names, seen = [], set()
    def _push(raw: str):
        cleaned = _squash(raw)
        if not cleaned or cleaned in ('unknown', 'unknown artist', 'various artists'):
            return
        if cleaned not in seen:
            seen.add(cleaned)
            names.append(re.sub(r'\s+', ' ', raw).strip())

    for part in re.split(r',|&|\bfeat\.?\b|\bft\.?\b|\bx\b|×', artist or ''):
        if part and part.strip():
            _push(part)
    for m in re.finditer(r'(?:feat\.?|ft\.?)\s+([^)\]]+)', title or '', re.I):
        for part in re.split(r',|&|\band\b', m.group(1)):
            if part and part.strip():
                _push(part)
    return names


def _ios_radio_sync(video_id: str):
    if time.time() < _NEXT_COOLDOWNS["ios"]:
        return []
    try:
        body = {
            'context': {'client': {'clientName': 'IOS_MUSIC', 'clientVersion': '6.41.0',
                                   'deviceMake': 'Apple', 'deviceModel': 'iPhone16,2',
                                   'gl': 'IN', 'hl': 'en'}},
            'videoId': video_id,
            'playlistId': 'RDAMVM' + video_id,
            'params': 'wAEB',
            'isAudioOnly': True, 'enablePersistentPlaylistPanel': True,
        }
        r = RADIO_SESSION.post('https://www.youtube.com/youtubei/v1/next', json=body, timeout=3.5)
        if r.status_code != 200:
            print(f"[recs] ios next HTTP {r.status_code} ({video_id})")
            _NEXT_COOLDOWNS["ios"] = time.time() + _NEXT_COOLDOWN_SECS
            return []
        panel = _find_playlist_panel(r.json())
        out = _extract_panel_tracks((panel or {}).get('contents', []))
        if len(out) > 5:
            return out
    except Exception as e:
        print(f"[recs] ios next failed ({video_id}): {type(e).__name__}: {e}")
        _NEXT_COOLDOWNS["ios"] = time.time() + _NEXT_COOLDOWN_SECS
    return []


def _direct_ytmusic_radio_sync(video_id: str, use_guest: bool = False):
    """Directly query YouTube Music Next API to get genuine Up Next / Radio queue.
    Returns (tracks, had_transport_error)."""
    label = "guest" if use_guest else "auth"
    if time.time() < _NEXT_COOLDOWNS[label]:
        return [], True

    client = _get_guest_ytmusic() if use_guest else ytmusic
    if client is None:
        return [], True

    tracks = []
    had_error = False
    for pid in (f"RDAMVM{video_id}", ""):
        body = {
            "enablePersistentPlaylistPanel": True,
            "isAudioOnly": True,
            "tunerSettingValue": "AUTOMIX_SETTING_NORMAL",
            "videoId": video_id,
        }
        if pid:
            body["playlistId"] = pid
            body["params"] = "wAEB"
        try:
            resp = client._send_request("next", body)
            if nav is not None:
                watch_next = nav(
                    resp,
                    [
                        "contents",
                        "singleColumnMusicWatchNextResultsRenderer",
                        "tabbedRenderer",
                        "watchNextTabbedResultsRenderer",
                    ],
                    True,
                )
            else:
                watch_next = (
                    (resp or {})
                    .get("contents", {})
                    .get("singleColumnMusicWatchNextResultsRenderer", {})
                    .get("tabbedRenderer", {})
                    .get("watchNextTabbedResultsRenderer")
                )
            if not watch_next:
                continue

            for tab in watch_next.get("tabs", []):
                content = tab.get("tabRenderer", {}).get("content", {})
                mq = content.get("musicQueueRenderer", {})
                panel = mq.get("content", {}).get("playlistPanelRenderer")
                if panel and "contents" in panel:
                    clean_parsed = _extract_panel_tracks(panel["contents"])
                    if len(clean_parsed) > len(tracks):
                        tracks = clean_parsed
            if len(tracks) > 5:
                return tracks, False
        except Exception as e:
            had_error = True
            print(f"[recs] direct next ({label}, pid={pid!r}) failed ({video_id}): {type(e).__name__}: {e}")
            break
    if had_error and not tracks:
        _NEXT_COOLDOWNS[label] = time.time() + _NEXT_COOLDOWN_SECS
    return tracks, had_error


def _all_next_cooled_down(is_authed: bool) -> bool:
    now = time.time()
    guest_down = now < _NEXT_COOLDOWNS["guest"]
    ios_down = now < _NEXT_COOLDOWNS["ios"]
    auth_down = (not is_authed) or (now < _NEXT_COOLDOWNS["auth"])
    return auth_down and guest_down and ios_down


async def _fetch_radio(video_id: str, title: str = "", artist: str = ""):
    """YouTube Music genuine 'Up next' / radio engine — probes auth, guest & ios in parallel
    with a hard 4s budget so blocked datacenter IPs never stall AutoPlay into a client abort."""
    is_authed = (
        os.path.exists(AUTH_FILE)
        and getattr(ytmusic, "auth_type", None) is not None
        and str(getattr(ytmusic, "auth_type", "")) != "AuthType.NONE"
    )
    if not video_id or _all_next_cooled_down(is_authed):
        return [], "none"

    now = time.time()
    probes = []

    async def _probe_direct(label: str, use_guest: bool):
        try:
            tracks, _ = await asyncio.wait_for(
                asyncio.to_thread(_direct_ytmusic_radio_sync, video_id, use_guest), timeout=4.0
            )
            return label, tracks
        except asyncio.TimeoutError:
            _NEXT_COOLDOWNS["guest" if use_guest else "auth"] = time.time() + _NEXT_COOLDOWN_SECS
            print(f"[recs] direct next ({label}) timed out ({video_id})")
            return label, []
        except Exception as e:
            print(f"[recs] direct next ({label}) error ({video_id}): {e!r}")
            return label, []

    async def _probe_ios():
        try:
            tracks = await asyncio.wait_for(asyncio.to_thread(_ios_radio_sync, video_id), timeout=4.0)
            return "ios", tracks
        except asyncio.TimeoutError:
            _NEXT_COOLDOWNS["ios"] = time.time() + _NEXT_COOLDOWN_SECS
            print(f"[recs] ios next timed out ({video_id})")
            return "ios", []
        except Exception as e:
            print(f"[recs] ios next error ({video_id}): {e!r}")
            return "ios", []

    if is_authed and now >= _NEXT_COOLDOWNS["auth"]:
        probes.append(_probe_direct("ytmusic_direct", False))
    if now >= _NEXT_COOLDOWNS["guest"]:
        probes.append(_probe_direct("ytmusic_guest", True))
    if now >= _NEXT_COOLDOWNS["ios"]:
        probes.append(_probe_ios())

    if probes:
        results = await asyncio.gather(*probes, return_exceptions=True)
        by_label = {}
        for item in results:
            if isinstance(item, tuple) and len(item) == 2:
                lbl, trks = item
                if len(trks) > 5:
                    by_label[lbl] = trks
        for preferred in ("ytmusic_direct", "ytmusic_guest", "ios"):
            if preferred in by_label:
                return by_label[preferred], preferred

    return [], "none"


async def _playlist_mix_fallback(title: str = "", artist: str = ""):
    """Find a diverse community/editorial radio playlist when /next is blocked."""
    primary_artist = (_extract_collab_artists(title, artist) or [""])[0]
    queries = []
    if title and primary_artist:
        queries.append(f"{title} {primary_artist} radio")
    if primary_artist:
        queries.append(f"{primary_artist} mix radio")
    if not queries:
        return []

    seen_bids = set()
    best_tracks, best_artists = [], 0
    for q in queries:
        try:
            pls = await asyncio.wait_for(
                asyncio.to_thread(ytmusic.search, q, filter="playlists", limit=6), timeout=4.0
            )
        except Exception as e:
            print(f"[recs] playlist mix search failed ({q!r}): {e!r}")
            continue

        for p in (pls or []):
            bid = p.get('browseId')
            ptitle = (p.get('title') or '').strip()
            if not bid or bid in seen_bids:
                continue
            seen_bids.add(bid)
            if _SKIP_PLAYLIST_TITLE_RE.search(ptitle):
                continue
            # Prefer playlists that clearly represent a radio/mix/multi-artist vibe
            low_title = ptitle.lower()
            low_artist = primary_artist.lower()
            if low_artist and low_title in (low_artist, f"best of {low_artist}", f"{low_artist} hits"):
                continue
            try:
                pl_data = await asyncio.wait_for(
                    asyncio.to_thread(ytmusic.get_playlist, bid, limit=40), timeout=4.5
                )
                parsed = [x for x in (_parse_wp_track(t) for t in (pl_data or {}).get('tracks', [])) if x]
                distinct_artists = len({_first_artist(x['artist']) for x in parsed if _first_artist(x['artist'])})
                if distinct_artists >= 5:
                    return parsed
                if distinct_artists > best_artists:
                    best_tracks, best_artists = parsed, distinct_artists
            except Exception as e:
                print(f"[recs] playlist mix fetch failed ({bid}): {e!r}")
                continue
    return best_tracks if best_artists >= 3 else []


async def _artist_graph(artist: str, seed_title: str = ""):
    """Similar-artist fallback: related artists + featured collaborators, round-robin mixed.
    Never dumps 20 tracks of the same seed artist."""
    collab_names = _extract_collab_artists(seed_title, artist)
    if not collab_names:
        return []
    primary_name = collab_names[0]
    featured_names = collab_names[1:3]

    try:
        found = await asyncio.wait_for(
            asyncio.to_thread(ytmusic.search, primary_name, filter="artists", limit=1), timeout=4.0
        )
        if not found or not found[0].get('browseId'):
            return []

        a_data = await asyncio.wait_for(
            asyncio.to_thread(ytmusic.get_artist, found[0]['browseId']), timeout=4.5
        )

        def songs_of(data, who, n):
            out = []
            for s in (data.get('songs') or {}).get('results', [])[:n]:
                real_artists = [a for a in (s.get('artists') or []) if a.get('name')]
                if not real_artists and who:
                    real_artists = [{'name': who}]
                p = _parse_wp_track({
                    'videoId': s.get('videoId'),
                    'title': s.get('title'),
                    'artists': real_artists,
                    'thumbnail': s.get('thumbnails'),
                    'videoType': s.get('videoType') or 'MUSIC_VIDEO_TYPE_ATV',
                })
                if p:
                    out.append(p)
            return out

        async def fetch_related(browse_id: str, fallback_name: str):
            try:
                info = await asyncio.wait_for(
                    asyncio.to_thread(ytmusic.get_artist, browse_id), timeout=4.0
                )
                return songs_of(info, fallback_name, 3)
            except Exception:
                return []

        async def fetch_by_name(who: str):
            try:
                hit = await asyncio.wait_for(
                    asyncio.to_thread(ytmusic.search, who, filter="artists", limit=1), timeout=3.5
                )
                if hit and hit[0].get('browseId'):
                    return await fetch_related(hit[0]['browseId'], who)
            except Exception:
                pass
            return []

        seed_low = _squash(primary_name)
        seen_bids = {found[0]['browseId']}
        related = []
        for r in (a_data.get('related') or {}).get('results', []):
            bid = r.get('browseId')
            if not bid or bid in seen_bids:
                continue
            if _squash(r.get('title', '')) == seed_low:
                continue
            seen_bids.add(bid)
            related.append(r)
            if len(related) >= 9:
                break

        tasks = [fetch_by_name(fn) for fn in featured_names]
        tasks += [fetch_related(r['browseId'], r.get('title', '')) for r in related]
        rel_lists = list(await asyncio.gather(*tasks))
        rel_lists = [lst for lst in rel_lists if lst]

        # Interleave related & featured artists FIRST, tucking only 2 seed-artist tracks in later
        seed_songs = songs_of(a_data, primary_name, 2)
        if not rel_lists:
            return []
        lists = rel_lists + ([seed_songs] if seed_songs else [])
        mixed = []
        for group in zip_longest(*lists):
            mixed += [x for x in group if x]
        return mixed
    except Exception as e:
        print(f"[recs] artist_graph FAILED: {type(e).__name__}: {e}")
        return []


def _clean_queue(tracks, seed_vid, seed_title, seed_artist, limit=50, is_fallback=False):
    """Deduplicate (audio vs video) and prevent same-artist flooding/clustering."""
    seed_artists = _extract_collab_artists(seed_title, seed_artist)
    seed_primary = _first_artist(seed_artists[0]) if seed_artists else _first_artist(seed_artist)
    seen_ids = {seed_vid} if seed_vid else set()
    seed_keys = set()
    if seed_title:
        seed_keys.add(_norm_title(seed_title, seed_artists))
    for t in tracks:
        if t['videoId'] == seed_vid:
            seed_keys.add(_norm_title(t['title'], t['all_artists']))

    deduped, index = [], {}
    for t in tracks:
        vid = t['videoId']
        if vid in seen_ids:
            continue
        tkey = _norm_title(t['title'], t['all_artists'] or [t['artist']])
        if tkey in seed_keys:
            continue
        key = (tkey, _first_artist(t['artist']))
        if key in index:
            i = index[key]
            if t['atv'] and not deduped[i]['atv']:
                deduped[i] = t
                seen_ids.add(vid)
            continue
        index[key] = len(deduped)
        seen_ids.add(vid)
        deduped.append(t)

    # Diversity pass: avoid back-to-back same primary artist & cap same-artist density
    out, deferred = [], []
    counts = {}
    last_primary = ""
    for t in deduped:
        p = _first_artist(t['artist'])
        cnt = counts.get(p, 0) if p else 0
        pos = len(out)
        if p and p == last_primary:
            deferred.append(t)
            continue
        if is_fallback:
            if p and p == seed_primary and (pos < 6 and cnt >= 1 or cnt >= 2):
                deferred.append(t)
                continue
            if p and cnt >= 2:
                deferred.append(t)
                continue
        else:
            if p and p == seed_primary and ((pos < 3 and cnt >= 1) or (pos < 12 and cnt >= 2) or cnt >= 3):
                deferred.append(t)
                continue
            if p and ((pos < 12 and cnt >= 2) or cnt >= 4):
                deferred.append(t)
                continue
        out.append(t)
        if p:
            counts[p] = cnt + 1
            last_primary = p
        if len(out) >= limit:
            break

    # Only backfill from deferred if queue is genuinely short (< 10), keeping anti-consecutive
    if len(out) < 10 and deferred:
        for t in deferred:
            p = _first_artist(t['artist'])
            if p and p == last_primary:
                continue
            cnt = counts.get(p, 0) if p else 0
            if is_fallback and p and cnt >= 3:
                continue
            out.append(t)
            if p:
                counts[p] = cnt + 1
                last_primary = p
            if len(out) >= min(limit, 10):
                break

    return [{'title': t['title'], 'artist': t['artist'],
             'cover': t['cover'] or f"https://i.ytimg.com/vi/{t['videoId']}/hqdefault.jpg",
             'videoId': t['videoId']} for t in out]


@app.get("/api/recommendations")
async def get_recommendations(videoId: str = "", title: str = "", artist: str = "", refresh: bool = False):
    try:
        if not (videoId or title or artist):
            return {"status": "success", "recommendations": []}

        cache_key = f"recs_{videoId}" if videoId else f"recs_{artist}_{title}"
        now = time.time()
        if not refresh and cache_key in API_CACHE and (now - API_CACHE[cache_key]['time']) < 120:
            return API_CACHE[cache_key]['data']

        is_authed = (
            os.path.exists(AUTH_FILE)
            and getattr(ytmusic, "auth_type", None) is not None
            and str(getattr(ytmusic, "auth_type", "")) != "AuthType.NONE"
        )
        all_cooled = _all_next_cooled_down(is_authed)

        if all_cooled:
            tracks, source = [], "none"
            recs = []
            graph = await _artist_graph(artist, seed_title=title)
        else:
            radio_task = asyncio.create_task(_fetch_radio(videoId, title, artist))
            graph_task = asyncio.create_task(_artist_graph(artist, seed_title=title)) if artist else None
            tracks, source = await radio_task
            recs = _clean_queue(tracks, videoId, title, artist, limit=50, is_fallback=False)
            graph = None
            if len(recs) >= 5:
                if graph_task is not None:
                    graph_task.add_done_callback(lambda t: t.exception() if not t.cancelled() else None)
            else:
                graph = await graph_task if graph_task is not None else []

        is_fallback = False

        if len(recs) < 5:
            is_fallback = True
            graph = graph if graph is not None else []
            combined = list(tracks) + list(graph)
            if graph:
                source = f"{source}+artist_graph" if source != "none" else "artist_graph"
            recs = _clean_queue(combined, videoId, title, artist, limit=50, is_fallback=True)

            if len(recs) < 12:
                mix_tracks = await _playlist_mix_fallback(title, artist)
                if mix_tracks:
                    combined += mix_tracks
                    source = f"{source}+playlist_mix" if source != "none" else "playlist_mix"
                    recs = _clean_queue(combined, videoId, title, artist, limit=50, is_fallback=True)

        print(f"[recs] {videoId or title}: {len(recs)} tracks via {source}")
        res = {"status": "success", "recommendations": recs, "source": source}
        if recs and not is_fallback:
            API_CACHE[cache_key] = {'time': time.time(), 'data': res}
        return res
    except Exception as e:
        print(f"[recs] unexpected error: {e!r}")
        return {"status": "error", "message": str(e), "recommendations": []}

@app.get("/api/debug_recs")
def debug_recs(videoId: str = "d349wN8Z81M"):
    report = {
        "has_auth_file": os.path.exists(AUTH_FILE),
        "auth_type": str(getattr(ytmusic, "auth_type", "None")),
        "cooldowns": {k: round(max(0.0, v - time.time()), 1) for k, v in _NEXT_COOLDOWNS.items()},
        "errors": {}
    }
    if os.path.exists(AUTH_FILE):
        try:
            with open(AUTH_FILE, "r") as f:
                d = json.load(f)
                cookie_str = d.get("Cookie", "")
                report["cookie_keys"] = [p.split("=")[0].strip() for p in cookie_str.split(";") if "=" in p]
                report["headers_keys"] = list(d.keys())
        except Exception as e:
            report["auth_file_read_error"] = str(e)

    try:
        t, err = _direct_ytmusic_radio_sync(videoId, use_guest=False)
        report["auth_direct"] = {"tracks": len(t), "had_error": err}
    except Exception as e:
        report["errors"]["auth_direct"] = f"{type(e).__name__}: {e}"

    try:
        t, err = _direct_ytmusic_radio_sync(videoId, use_guest=True)
        report["guest_direct"] = {"tracks": len(t), "had_error": err}
    except Exception as e:
        report["errors"]["guest_direct"] = f"{type(e).__name__}: {e}"

    try:
        res = ytmusic.get_watch_playlist(videoId=videoId, limit=10)
        report["wp_no_radio"] = {"tracks": len(res.get("tracks", []))}
    except Exception as e:
        report["errors"]["wp_no_radio"] = f"{type(e).__name__}: {e}"

    try:
        res = ytmusic.get_watch_playlist(videoId=videoId, radio=True, limit=10)
        report["wp_radio"] = {"tracks": len(res.get("tracks", []))}
    except Exception as e:
        report["errors"]["wp_radio"] = f"{type(e).__name__}: {e}"

    try:
        res = _ios_radio_sync(videoId)
        report["ios_radio"] = {"tracks": len(res)}
    except Exception as e:
        report["errors"]["ios_radio"] = f"{type(e).__name__}: {e}"

    return report


UNWANTED_GENRE_KEYWORDS = {
    'bhojpuri', 'haryanvi', 'bhajan', 'aarti', 'chalisa', 'bhakti', 'devotional',
    'mata rani', 'navratri', 'chhati maiya', 'jagrata', 'katha', 'devi geet',
    'shiv bhajan', 'hanuman chalisa', 'krishna bhajan', 'ram bhajan', 'shri ram',
    'shyam bhajan', 'kanwar', 'kawad', 'bol bam', 'har har shambhu', 'mai ki chunari',
    'devi bhakti', 'kirtan', 'sundarkand', 'stotra', 'amritwani', 'mantra', 'stuti',
    'geetanjali', 'chath', 'chhath', 'ragni', 'ragani', 'dj remix', 'dj song', 'dholki',
    'jhankar', 'dehati', 'khortha', 'nagpuri', 'bhojpuriya', 'arkestra', 'stage show',
    'nach program', 'sapna dance', 'dj vicky', 'dj rahul', 'dj shashi', 'remix song',
    'desi remix', 'haryanvi song', 'haryanvi ragni', 'bhojpuri video', 'bhojpuri gana'
}
UNWANTED_GENRE_ARTISTS = {
    'pawan singh', 'khesari lal yadav', 'shilpi raj', 'pramod premi', 'arvind akela',
    'gunjan singh', 'ankush raja', 'narendra chanchal', 'anuradha paudwal', 'lakhan singh lakkha',
    'lakhbir singh lakkha', 'anup jalota', 'maithili thakur', 'khesari', 'pramod premi yadav',
    't-series bhakti sagar', 'bhakti sagar', 'wave music', 'neha raj', 'shilpi dehat',
    'ritesh pandey', 'kallu ji', 'samar singh', 'chandan chanchal', 'bhojpuri hits',
    'bhojpuri wave', 't-series regional', 'sapna choudhary', 'masoom sharma', 'amit saini rohtakiya',
    'renuka panwar', 'gulzaar chhaniwala', 'diler kharkiya', 'khasa aala chahar', 'vicky kajla',
    'dhanda nyoliwala', 'billa sonipat ala', 'haryanvi hits', 'sonotek', 'mor music',
    'maina cassette', 'ndj music', 'haryanvi dildaar', 'desi records'
}

def _is_unwanted_track(title: str, artist: str) -> bool:
    t = (title or '').lower()
    a = (artist or '').lower()
    for kw in UNWANTED_GENRE_KEYWORDS:
        if kw in t or kw in a:
            return True
    for art in UNWANTED_GENRE_ARTISTS:
        if art in a or art in t:
            return True
    return False

DEFAULT_CURATED_SEEDS = [
    'J7p4bzqLvCw',  # Blinding Lights - The Weeknd
    '4NRXx6U8ABQ',  # Starboy - The Weeknd
    'PeN-V-wTxOs',  # Tere Bina - Shreea Kaul
    'f6vQ6P44L4k',  # Husn - Anuv Jain
    'mRD0-GxqHFU',  # Heat Waves - Glass Animals
    '1gcG6j_RD1k',  # Aarzu - Noor, Khan & Madhurxo
    'kquPJC4cq7o',  # KU LO SA - Oxlade & Camila Cabello
    'SBOwcGnwuKM',  # Udi Udi - Aneesh & Sarkar
    '4AK30HvoIRk',  # People - Libianca
    'TSLfG53JUpc'   # Bolo Bolo - W.i.S.H. & Panther
]

async def _build_smart_quick_picks(seed_vids: list, ytm_quick_picks: dict = None, all_home_songs: list = None, limit: int = 50, history_vids: list = None):
    """
    Smart Hybrid Quick Picks:
    1. Runs parallel radio queues for top user seeds via YouTube Music Up-Next.
    2. Interleaves seed radios so vibes alternate nicely (round-robin).
    3. Strictly filters out Bhojpuri, Devotional/Aarti, and unwanted regional spam.
    4. Limits previously heard history tracks (max 2-3) to ensure fresh discoveries.
    5. Deduplicates against duplicates and audio/video duplicates.
    6. Returns a rich collection matching the user's authentic taste.
    """
    combined_tracks = []
    seen_ids = set()
    seen_titles = set()
    history_set = set(history_vids) if history_vids else set()
    history_count = 0
    MAX_HISTORY_ITEMS = 3  # Cap already-heard history songs to keep Quick Picks fresh
    deferred_history = []

    def add_item(item, allow_history: bool = False):
        nonlocal history_count
        if not item or not isinstance(item, dict):
            return False
        vid = item.get('videoId') or item.get('id') or ''
        title = (item.get('title') or '').strip()
        artist = item.get('artist') or item.get('uploader') or 'Unknown'
        if not title:
            return False

        # Strictly block Bhojpuri, Devotional, and unwanted regional spam
        if _is_unwanted_track(title, artist):
            return False

        norm = re.sub(r'[^\w\s]', '', title.lower()).strip()
        if (vid and vid in seen_ids) or (norm and norm in seen_titles):
            return False

        # Reduce already heard songs from history
        is_history_song = (vid and vid in history_set)
        if is_history_song and not allow_history:
            if history_count >= MAX_HISTORY_ITEMS:
                deferred_history.append(item)
                return False
            history_count += 1

        if vid:
            seen_ids.add(vid)
        if norm:
            seen_titles.add(norm)
        
        cover = item.get('cover') or item.get('thumbnail') or (f"https://i.ytimg.com/vi/{vid}/hqdefault.jpg" if vid else "")
        combined_tracks.append({
            "title": title,
            "artist": artist,
            "cover": cover,
            "type": "song",
            "videoId": vid,
            "query": f"{title} {artist}"
        })
        return True

    # 1. Fetch radios for seed tracks concurrently
    radio_results = []
    clean_seeds = [v.strip() for v in seed_vids if v and len(v.strip()) > 5][:5] if seed_vids else []
    
    # Fallback to curated seeds if user has no listening history yet
    effective_seeds = clean_seeds if clean_seeds else DEFAULT_CURATED_SEEDS[:3]

    async def get_radio_safe(v):
        try:
            tracks, _ = await asyncio.wait_for(_fetch_radio(v), timeout=5.0)
            return tracks or []
        except Exception:
            return []

    gathered = await asyncio.gather(*[get_radio_safe(v) for v in effective_seeds], return_exceptions=True)
    radio_results = [r for r in gathered if isinstance(r, list) and r]

    # 2. Interleave radio tracks from each seed (round-robin mixing)
    if radio_results:
        for group in zip_longest(*radio_results):
            for t in group:
                if t and len(combined_tracks) < limit:
                    add_item(t)

    # 3. If ytm_quick_picks provided from home feed, blend in (filtered through add_item)
    if ytm_quick_picks and ytm_quick_picks.get("contents"):
        for item in ytm_quick_picks["contents"]:
            if len(combined_tracks) >= limit:
                break
            add_item(item)

    # 4. If still under limit, backfill from other clean home songs
    if all_home_songs:
        for item in all_home_songs:
            if len(combined_tracks) >= limit:
                break
            add_item(item)

    # 5. If under 16 songs, backfill with curated seed radio or deferred history
    if len(combined_tracks) < 16 and deferred_history:
        for item in deferred_history:
            if len(combined_tracks) >= limit:
                break
            add_item(item, allow_history=True)

    return {
        "title": "⚡ Quick Picks",
        "contents": combined_tracks[:limit]
    }


async def _resolve_taste_picks(taste_artists: str = "", taste_genres: str = ""):
    """Resolve user-selected onboarding artists and genres into YTM seed IDs and curated tracks."""
    artists = [re.sub(r"[^\w\s&.'-]", "", a).strip()[:80] for a in (taste_artists or "").split(",")]
    artists = [a for a in artists if a][:5]
    genres = [re.sub(r"[^\w\s&/'-]", "", g).strip()[:60] for g in (taste_genres or "").split(",")]
    genres = [g for g in genres if g][:4]
    if not artists and not genres:
        return [], []

    cache_key = f"taste_picks_{'_'.join(sorted(a.lower() for a in artists))}__{'_'.join(sorted(g.lower() for g in genres))}"
    now = time.time()
    if cache_key in API_CACHE:
        cached = API_CACHE[cache_key]
        if isinstance(cached, dict) and (now - cached.get("time", 0)) < 300:
            return cached["data"]

    queries = [f"{a} hits" for a in artists] + [f"{g} music hits" for g in genres]

    def _search_bucket(query: str):
        try:
            res = ytmusic.search(query, filter="songs", limit=6)
            return res if isinstance(res, list) else []
        except Exception:
            return []

    try:
        buckets = await asyncio.wait_for(
            asyncio.gather(*(asyncio.to_thread(_search_bucket, q) for q in queries), return_exceptions=True),
            timeout=6.5,
        )
    except Exception:
        buckets = []

    parsed_buckets = []
    seen_ids = set()
    seen_titles = set()
    for bucket in buckets:
        if isinstance(bucket, Exception) or not isinstance(bucket, list):
            parsed_buckets.append([])
            continue
        clean_bucket = []
        for item in bucket:
            if not isinstance(item, dict):
                continue
            vid = (item.get("videoId") or "").strip()
            title = (item.get("title") or "").strip()
            if not vid or not title:
                continue
            artist_name = _join_artists(item)
            if _is_unwanted_track(title, artist_name):
                continue
            norm = re.sub(r"[^\w\s]", "", title.lower()).strip()
            if vid in seen_ids or (norm and norm in seen_titles):
                continue
            seen_ids.add(vid)
            if norm:
                seen_titles.add(norm)
            cover = item["thumbnails"][-1]["url"] if item.get("thumbnails") else f"https://i.ytimg.com/vi/{vid}/hqdefault.jpg"
            clean_bucket.append({
                "title": title,
                "artist": artist_name,
                "cover": cover,
                "type": "song",
                "videoId": vid,
                "query": f"{title} {artist_name}",
            })
        parsed_buckets.append(clean_bucket)

    seed_vids = []
    for bucket in parsed_buckets:
        if bucket and bucket[0]["videoId"] not in seed_vids:
            seed_vids.append(bucket[0]["videoId"])
            if len(seed_vids) >= 5:
                break

    tracks = []
    for group in zip_longest(*parsed_buckets):
        for entry in group:
            if entry:
                tracks.append(entry)
                if len(seed_vids) < 5 and entry["videoId"] not in seed_vids:
                    seed_vids.append(entry["videoId"])
                if len(tracks) >= 24:
                    break
        if len(tracks) >= 24:
            break

    result = (seed_vids[:5], tracks[:24])
    if tracks:
        API_CACHE[cache_key] = {"time": now, "data": result}
    return result


@app.get("/api/quick_picks")
async def get_quick_picks(seeds: str = "", history: str = "", taste_artists: str = "", taste_genres: str = "", refresh: bool = False):
    try:
        seed_list = [s.strip() for s in seeds.split(",") if s.strip()] if seeds else []
        history_list = [h.strip() for h in history.split(",") if h.strip()] if history else []
        taste_key = f"{taste_artists[:80]}_{taste_genres[:60]}".strip("_")
        cache_key = f"smart_qp_{'_'.join(sorted(seed_list))}_{len(history_list)}_{taste_key}" if (seed_list or taste_key) else "smart_qp_guest"
        now = time.time()
        if not refresh and cache_key in API_CACHE and (now - API_CACHE[cache_key]['time']) < 180:
            return API_CACHE[cache_key]['data']

        async def _safe_home():
            try:
                return await asyncio.wait_for(asyncio.to_thread(lambda: ytmusic.get_home(limit=15)), timeout=6.0)
            except Exception:
                return []

        home_data, (taste_seeds, taste_tracks) = await asyncio.gather(
            _safe_home(),
            _resolve_taste_picks(taste_artists, taste_genres),
        )

        all_home_songs = list(taste_tracks)
        ytm_qp = None
        for sec in home_data:
            t_lower = sec.get("title", "").lower()
            is_qp = "quick pick" in t_lower
            for item in sec.get("contents", []):
                vid = item.get("videoId") or ""
                p_id = item.get("playlistId") or ""
                b_id = item.get("browseId") or ""
                c_type = "playlist" if p_id else ("artist" if "artist" in b_id.lower() else ("album" if b_id else "song"))
                if c_type == "song" and vid:
                    art = _join_artists(item)
                    thumb = item.get("thumbnails", [{}])[-1].get("url") if item.get("thumbnails") else ""
                    parsed = {"title": item.get("title", ""), "artist": art, "cover": thumb, "videoId": vid, "type": "song"}
                    all_home_songs.append(parsed)
                    if is_qp and not ytm_qp:
                        ytm_qp = {"title": sec.get("title", "⚡ Quick Picks"), "contents": []}
                    if is_qp:
                        ytm_qp["contents"].append(parsed)

        effective_seeds = (seed_list[:3] + taste_seeds)[:5] if seed_list else taste_seeds
        qp = await _build_smart_quick_picks(effective_seeds, ytm_quick_picks=ytm_qp, all_home_songs=all_home_songs, limit=50, history_vids=history_list)
        res = {"status": "success", "section": qp}
        API_CACHE[cache_key] = {"time": time.time(), "data": res}
        return res
    except Exception as e:
        print(f"[quick_picks] error: {e!r}")
        return {"status": "error", "message": str(e), "section": {"title": "⚡ Quick Picks", "contents": []}}


@app.get("/api/home")
async def get_home(seeds: str = "", history: str = "", taste_artists: str = "", taste_genres: str = "", refresh: bool = False):
    raw_key = f"{_AUTH_EPOCH}|{seeds}|{history}|{taste_artists}|{taste_genres}"
    cache_key = f"home_v2_{hashlib.sha256(raw_key.encode('utf-8', 'ignore')).hexdigest()[:16]}"
    now = time.time()
    if not refresh and cache_key in API_CACHE:
        entry = API_CACHE[cache_key]
        cached_val, cached_ts = (entry.get("data"), entry.get("time", 0)) if isinstance(entry, dict) else entry
        if now - cached_ts < 180:
            return cached_val
    try:
        async def _safe_home_full():
            try:
                return await asyncio.wait_for(asyncio.to_thread(lambda: ytmusic.get_home(limit=25)), timeout=10.0)
            except Exception:
                return []
        home_data, (taste_seeds, taste_tracks) = await asyncio.gather(
            _safe_home_full(),
            _resolve_taste_picks(taste_artists, taste_genres),
        )
        
        # Clean up the data and extract Quick Picks to place at top
        clean_feed = []
        all_songs_pool = []
        quick_picks_section = None

        for section in home_data:
            if not section.get("contents"):
                continue
            clean_section = {
                "title": section.get("title", "Recommended"),
                "contents": []
            }
            for item in section["contents"]:
                if not item or not isinstance(item, dict):
                    continue
                item_title = (item.get("title") or "").strip()
                if not item_title:
                    continue
                artist_name = _join_artists(item)
                
                thumbnail = ""
                if item.get("thumbnails"):
                    thumbnail = item["thumbnails"][-1]["url"]
                
                # Check what type of content this is
                c_type = "song"
                p_id = item.get("playlistId", "")
                b_id = item.get("browseId", "")
                
                if not p_id and b_id.startswith("VL"):
                    p_id = b_id[2:]
                elif not p_id and b_id.startswith("PL"):
                    p_id = b_id
                
                if p_id:
                    c_type = "playlist"
                elif b_id:
                    c_type = "artist" if "artist" in b_id.lower() else "album"
                
                # Strictly filter out Bhojpuri, Haryanvi, devotional & unwanted noise from home feed
                if _is_unwanted_track(item.get("title", ""), artist_name):
                    continue

                entry = {
                    "title": item.get("title", ""),
                    "artist": artist_name,
                    "cover": thumbnail,
                    "type": c_type,
                    "videoId": item.get("videoId", ""),
                    "playlistId": p_id,
                    "browseId": b_id,
                    "query": f"{item.get('title', '')} {artist_name}"
                }
                clean_section["contents"].append(entry)
                if c_type == "song" and (entry["videoId"] or entry["title"]):
                    all_songs_pool.append(entry)

            title_lower = clean_section["title"].lower()
            if "quick pick" in title_lower:
                quick_picks_section = clean_section
            else:
                if clean_section["contents"]:
                    clean_feed.append(clean_section)

        # Smart Hybrid Quick Picks:
        # Always run smart quick picks with aesthetic curation (uses taste_seeds or DEFAULT_CURATED_SEEDS for new/guest users)
        seed_list = [s.strip() for s in seeds.split(",") if s.strip()] if seeds else []
        history_list = [h.strip() for h in history.split(",") if h.strip()] if history else []
        effective_seeds = (seed_list[:3] + taste_seeds)[:5] if seed_list else taste_seeds
        combined_songs_pool = list(taste_tracks) + all_songs_pool
        smart_qp = await _build_smart_quick_picks(effective_seeds, ytm_quick_picks=quick_picks_section, all_home_songs=combined_songs_pool, limit=50, history_vids=history_list)
        if smart_qp and smart_qp.get("contents"):
            clean_feed.insert(0, smart_qp)
        elif quick_picks_section and quick_picks_section.get("contents"):
            clean_feed.insert(0, quick_picks_section)

        if taste_tracks:
            taste_insert_idx = 1 if (clean_feed and "quick pick" in clean_feed[0].get("title", "").lower()) else 0
            clean_feed.insert(taste_insert_idx, {
                "title": "Picked For Your Taste",
                "contents": taste_tracks[:20]
            })
            
        res_payload = {"status": "success", "feed": clean_feed}
        if clean_feed:
            API_CACHE[cache_key] = {"time": now, "data": res_payload}
        return res_payload
    except Exception as e:
        return {"status": "error", "message": str(e)}

@app.get("/api/artist")
async def get_artist(id: str):
    try:
        # If 'id' does not look like a standard YouTube channel ID, search for the artist to get the browseId
        if not (id.startswith("UC") or id.startswith("HC") or len(id) > 20):
            def find_artist_id():
                results = ytmusic.search(id, filter="artists", limit=1)
                if results:
                    return results[0]['browseId']
                return None
            
            browseId = await run_sync(find_artist_id)
            if not browseId:
                raise Exception(f"Could not find artist: {id}")
            id = browseId

        def fetch_artist():
            return ytmusic.get_artist(id)

        artist = await run_sync(fetch_artist)
        artist_name = (artist or {}).get("name") or ""

        async def fetch_artist_playlists():
            if not artist_name:
                return []
            try:
                def _search_pls():
                    res = ytmusic.search(f"{artist_name}", filter="playlists", limit=8) or []
                    cleaned = []
                    seen = set()
                    for p in res:
                        bid = p.get("browseId")
                        title = p.get("title")
                        if not bid or not title or bid in seen:
                            continue
                        seen.add(bid)
                        cleaned.append({
                            "browseId": bid,
                            "title": title,
                            "author": p.get("author") or "Playlist",
                            "itemCount": p.get("itemCount") or "",
                            "thumbnails": p.get("thumbnails") or [],
                        })
                    return cleaned
                return await asyncio.wait_for(asyncio.to_thread(_search_pls), timeout=3.0)
            except Exception:
                return []

        if isinstance(artist, dict):
            artist["playlists"] = await fetch_artist_playlists()

        return {"status": "success", "artist": artist}
    except Exception as e:
        return {"status": "error", "message": str(e)}

@app.get("/api/album")
async def get_album(id: str):
    try:
        album = await asyncio.to_thread(ytmusic.get_album, id)
        return {"status": "success", "album": album}
    except Exception as e:
        return {"status": "error", "message": str(e)}

@app.get("/api/playlist")
async def get_playlist(id: str):
    clean_id = id[2:] if id.startswith("VL") else id
    cache_key = f"remote_pl_{clean_id}"
    now = time.time()
    cached = API_CACHE.get(cache_key)
    if cached and (now - cached["time"]) < API_CACHE_TTL:
        return cached["data"]
    try:
        def fetch_pl():
            return ytmusic.get_playlist(clean_id, limit=200)
        playlist = await asyncio.to_thread(fetch_pl)
        payload = {"status": "success", "playlist": playlist}
        API_CACHE[cache_key] = {"time": time.time(), "data": payload}
        return payload
    except Exception as e:
        return {"status": "error", "message": str(e)}

LYRICS_CACHE = LRUCacheDict(maxsize=100)
LYRICS_CACHE_TTL = 86400  # 24 hours
TRANSLATION_CACHE = LRUCacheDict(maxsize=100)

def parse_time_str(t_str: str) -> float:
    """Parses timestamps like '00:01:23.456', '01:23.45', '12.34s' into float seconds."""
    if not t_str:
        return 0.0
    t_str = t_str.strip().rstrip('s')
    if ':' in t_str:
        parts = t_str.split(':')
        if len(parts) == 3:
            return round(int(parts[0]) * 3600 + int(parts[1]) * 60 + float(parts[2]), 2)
        elif len(parts) == 2:
            return round(int(parts[0]) * 60 + float(parts[1]), 2)
    try:
        return round(float(t_str), 2)
    except Exception:
        return 0.0

import xml.etree.ElementTree as ET

def _ttml_local_name(tag: str) -> str:
    return tag.split("}", 1)[-1].lower() if tag else ""

def _ttml_get_attr(el, name: str):
    for k, v in el.attrib.items():
        if _ttml_local_name(k) == name:
            return v
    return None

def extract_ttml_songwriters(ttml_text: str) -> list:
    """Extract unique songwriter names from TTML <songwriter> metadata tags if present."""
    if not ttml_text or "songwriter" not in ttml_text.lower():
        return []
    writers = []
    seen = set()

    def _add(name: str):
        cleaned = re.sub(r"<[^>]+>", "", name or "").strip()
        if cleaned and cleaned.lower() not in seen:
            seen.add(cleaned.lower())
            writers.append(cleaned)

    try:
        sanitized = re.sub(r'&(?!amp;|lt;|gt;|quot;|apos;|#\d+;|#x[0-9a-fA-F]+;)', '&amp;', ttml_text)
        root = ET.fromstring(sanitized)
        for el in root.iter():
            if _ttml_local_name(el.tag) == "songwriter":
                _add("".join(el.itertext()))
    except Exception:
        pass

    if not writers:
        for m in re.findall(r"<songwriter\b[^>]*>(.*?)</songwriter>", ttml_text, re.DOTALL | re.IGNORECASE):
            _add(m)

    return writers[:8]

def _clean_source_credit(raw_source: str) -> str:
    txt = (raw_source or "").strip()
    if not txt:
        return ""
    txt = re.sub(r"^\s*source\s*:\s*", "", txt, flags=re.IGNORECASE).strip()
    return txt[:80]

def _tag_bracket_background_words(words: list):
    """If no explicit x-bg tags exist, mark trailing (...) parenthetical words as background vocals."""
    if not words or any(w.get("isBackground") for w in words):
        return words
    # Case 1: entire line wrapped in a single (...) pair with >= 1 words
    joined = " ".join(w.get("word", "") for w in words).strip()
    if joined.startswith("(") and joined.endswith(")") and joined.count("(") == 1 and joined.count(")") == 1:
        for w in words:
            w["isBackground"] = True
            w["backgroundGroup"] = 0
        return words
    # Case 2: trailing (...) segment after main lyrics (e.g. "Main line (Oh, woah)")
    last_idx = len(words) - 1
    if words[last_idx].get("word", "").endswith(")"):
        start_idx = None
        for i in range(last_idx, 0, -1):
            w_txt = words[i].get("word", "")
            if ")" in w_txt and i < last_idx:
                break
            if w_txt.startswith("("):
                start_idx = i
                break
        if start_idx is not None and start_idx > 0:
            for i in range(start_idx, len(words)):
                words[i]["isBackground"] = True
                words[i]["backgroundGroup"] = 0
    return words

def parse_ttml_lyrics(ttml_text: str):
    """Parses Apple Music / Unison TTML into structured line and word objects with begin/end timings and x-bg background vocals."""
    if not ttml_text or '<tt' not in ttml_text.lower():
        return []
    lines = []

    p_elements = []
    try:
        sanitized_xml = re.sub(r'&(?!amp;|lt;|gt;|quot;|apos;|#\d+;|#x[0-9a-fA-F]+;)', '&amp;', ttml_text)
        root = ET.fromstring(sanitized_xml)
        p_elements = [el for el in root.iter() if _ttml_local_name(el.tag) == "p"]
    except Exception:
        p_elements = []

    if p_elements:
        for p_el in p_elements:
            b_str = _ttml_get_attr(p_el, "begin")
            if not b_str:
                continue
            e_str = _ttml_get_attr(p_el, "end")
            line_start = parse_time_str(b_str)
            line_end = parse_time_str(e_str) if e_str else None
            agent = _ttml_get_attr(p_el, "agent") or ""
            p_role = (_ttml_get_attr(p_el, "role") or "").lower()
            line_is_bg = (p_role == "x-bg")

            raw_tokens = []
            bg_counter = [0]

            def walk(node, in_bg=False, bg_grp=None):
                tag = _ttml_local_name(node.tag)
                cur_bg = in_bg
                cur_grp = bg_grp
                if tag == "span":
                    role = (_ttml_get_attr(node, "role") or "").lower()
                    if role == "x-bg" and not in_bg:
                        cur_bg = True
                        cur_grp = bg_counter[0]
                        bg_counter[0] += 1

                has_span_child = any(_ttml_local_name(ch.tag) == "span" for ch in node)
                if node.text:
                    sb = _ttml_get_attr(node, "begin") if tag == "span" else None
                    if sb and not has_span_child:
                        w_clean = node.text.strip()
                        if w_clean:
                            se = _ttml_get_attr(node, "end")
                            raw_tokens.append({
                                "kind": "word",
                                "word": w_clean,
                                "time": parse_time_str(sb),
                                "end_raw": parse_time_str(se) if se else None,
                                "trailing_ws": bool(node.text[-1].isspace()),
                                "isBackground": cur_bg,
                                "backgroundGroup": cur_grp if cur_bg else None,
                            })
                    elif node.text.strip() == "" and raw_tokens:
                        raw_tokens.append({"kind": "ws"})

                for ch in node:
                    walk(ch, cur_bg, cur_grp)
                    if ch.tail and any(c.isspace() for c in ch.tail) and raw_tokens:
                        raw_tokens.append({"kind": "ws"})

            walk(p_el, in_bg=line_is_bg, bg_grp=0 if line_is_bg else None)

            words = []
            word_token_indices = [idx for idx, tk in enumerate(raw_tokens) if tk["kind"] == "word"]
            for pos, tk_idx in enumerate(word_token_indices):
                tk = raw_tokens[tk_idx]
                next_tk_idx = word_token_indices[pos + 1] if pos + 1 < len(word_token_indices) else len(raw_tokens)
                has_ws_between = any(raw_tokens[k]["kind"] == "ws" for k in range(tk_idx + 1, next_tk_idx))
                next_is_different_stream = (
                    pos + 1 < len(word_token_indices)
                    and raw_tokens[word_token_indices[pos + 1]]["isBackground"] != tk["isBackground"]
                )
                w_obj = {
                    "word": tk["word"],
                    "time": tk["time"],
                    "spaceAfter": tk["trailing_ws"] or has_ws_between or next_is_different_stream or (pos == len(word_token_indices) - 1),
                }
                if tk["end_raw"] is not None and tk["end_raw"] > tk["time"]:
                    w_obj["end"] = tk["end_raw"]
                if tk["isBackground"]:
                    w_obj["isBackground"] = True
                    w_obj["backgroundGroup"] = tk["backgroundGroup"] if tk["backgroundGroup"] is not None else 0
                words.append(w_obj)

            for i in range(len(words) - 1):
                if not words[i]["spaceAfter"] and words[i + 1]["word"].startswith("("):
                    words[i]["spaceAfter"] = True
                if "end" not in words[i]:
                    nxt = words[i + 1]["time"]
                    words[i]["end"] = nxt if nxt > words[i]["time"] else round(words[i]["time"] + 0.4, 2)
            if words and "end" not in words[-1]:
                if line_end and line_end > words[-1]["time"]:
                    words[-1]["end"] = line_end
                else:
                    words[-1]["end"] = round(words[-1]["time"] + 0.5, 2)

            words = _tag_bracket_background_words(words)
            if words:
                parts_txt = []
                for idx, w in enumerate(words):
                    parts_txt.append(w["word"])
                    if w.get("spaceAfter", True) and idx < len(words) - 1:
                        parts_txt.append(" ")
                clean_text = "".join(parts_txt).strip()
            else:
                clean_text = re.sub(r'\s+', ' ', "".join(p_el.itertext())).strip()
            if not clean_text:
                continue

            line_obj = {
                "time": line_start,
                "text": clean_text,
                "isInstrumental": False,
                "words": words,
            }
            if agent:
                line_obj["agent"] = agent
            if line_end is not None and line_end > line_start:
                line_obj["end"] = line_end
            lines.append(line_obj)

        if lines:
            return lines

    # Fallback regex path for malformed non-XML TTML fragments
    p_matches = re.findall(r'<p\b([^>]*)>(.*?)</p>', ttml_text, re.DOTALL | re.IGNORECASE)

    for p_attrs, content in p_matches:
        b_m = re.search(r'\bbegin=["\']([^"\']+)["\']', p_attrs, re.IGNORECASE)
        if not b_m:
            continue
        e_m = re.search(r'\bend=["\']([^"\']+)["\']', p_attrs, re.IGNORECASE)
        line_start = parse_time_str(b_m.group(1))
        line_end = parse_time_str(e_m.group(1)) if e_m else None

        span_iter = list(re.finditer(r'<span\b([^>]*)>([^<]*)</span>', content, re.DOTALL | re.IGNORECASE))
        words = []
        clean_text = re.sub(r'\s+', ' ', re.sub(r'<[^>]+>', ' ', content)).strip()
        if not clean_text:
            continue

        if span_iter:
            for idx, m in enumerate(span_iter):
                s_attrs = m.group(1)
                sb_m = re.search(r'\bbegin=["\']([^"\']+)["\']', s_attrs, re.IGNORECASE)
                if not sb_m:
                    continue
                se_m = re.search(r'\bend=["\']([^"\']+)["\']', s_attrs, re.IGNORECASE)
                raw_inner = m.group(2)
                w_clean = raw_inner.strip()
                if not w_clean:
                    continue
                next_start = span_iter[idx + 1].start() if idx + 1 < len(span_iter) else len(content)
                between_gap = re.sub(r'<[^>]+>', '', content[m.end():next_start])
                has_trailing_ws = bool(raw_inner and raw_inner[-1].isspace()) or any(ch.isspace() for ch in between_gap)
                w_start = parse_time_str(sb_m.group(1))
                w_end = parse_time_str(se_m.group(1)) if se_m else None
                w_obj = {
                    "word": w_clean,
                    "time": w_start,
                    "spaceAfter": has_trailing_ws or (idx == len(span_iter) - 1)
                }
                if w_end is not None and w_end > w_start:
                    w_obj["end"] = w_end
                words.append(w_obj)

        for i in range(len(words) - 1):
            if not words[i]["spaceAfter"] and words[i + 1]["word"].startswith("("):
                words[i]["spaceAfter"] = True
            if "end" not in words[i]:
                nxt = words[i + 1]["time"]
                words[i]["end"] = nxt if nxt > words[i]["time"] else round(words[i]["time"] + 0.4, 2)
        if words and "end" not in words[-1]:
            if line_end and line_end > words[-1]["time"]:
                words[-1]["end"] = line_end
            else:
                words[-1]["end"] = round(words[-1]["time"] + 0.5, 2)

        words = _tag_bracket_background_words(words)
        line_obj = {
            "time": line_start,
            "text": clean_text,
            "isInstrumental": False,
            "words": words
        }
        if line_end is not None and line_end > line_start:
            line_obj["end"] = line_end
        lines.append(line_obj)

    return lines

def parse_synced_lrc(lrc_text: str):
    """Parses LRC timestamped lyrics string into line and word objects with smart vocal timing & 3-dot instrumental indicators."""
    if not lrc_text:
        return []

    # Check if text is actually TTML XML
    if '<tt' in lrc_text.lower() or '<p begin=' in lrc_text.lower():
        ttml_res = parse_ttml_lyrics(lrc_text)
        if ttml_res:
            return ttml_res

    parsed_raw = []
    raw_lines = lrc_text.splitlines()
    for line in raw_lines:
        line = line.strip()
        if not line:
            continue
        match = re.match(r'^\[(\d+):(\d+(?:\.\d+)?)\](.*)', line)
        if match:
            minutes = int(match.group(1))
            seconds = float(match.group(2))
            timestamp = round(minutes * 60 + seconds, 2)
            content = match.group(3).strip()
            if content:
                # Check for inline word timestamps e.g. <00:12.34>word <00:13.00>word
                word_matches = re.findall(r'<(\d+):(\d+(?:\.\d+)?)>\s*([^<]+)', content)
                inline_words = []
                if word_matches:
                    for wm in word_matches:
                        w_time = round(int(wm[0]) * 60 + float(wm[1]), 2)
                        w_text = wm[2].strip()
                        if w_text:
                            inline_words.append({"word": w_text, "time": w_time})
                    clean_text = re.sub(r'<\d+:\d+(?:\.\d+)?>', '', content).strip()
                else:
                    clean_text = content
                parsed_raw.append({"time": timestamp, "text": clean_text, "inline_words": inline_words})

    if not parsed_raw:
        return []

    lines = []
    # 1. Intro Instrumental check (if song intro > 3s before first vocal line)
    if parsed_raw[0]["time"] >= 3.0:
        lines.append({
            "time": 0.0,
            "text": "• • •",
            "isInstrumental": True,
            "words": []
        })

    for idx, item in enumerate(parsed_raw):
        timestamp = item["time"]
        text = item["text"]
        inline_words = item.get("inline_words", [])

        # Next line timestamp
        next_time = timestamp + 3.5
        if idx + 1 < len(parsed_raw):
            next_time = parsed_raw[idx + 1]["time"]

        raw_gap = max(next_time - timestamp, 0.5)
        words_list = text.split()
        num_words = len(words_list)
        vocal_dur = min(num_words * 0.48, raw_gap * 0.75)
        if vocal_dur < 0.8:
            vocal_dur = min(raw_gap, 1.2)

        if inline_words:
            words = inline_words
        else:
            words = []

        lines.append({
            "time": timestamp,
            "text": text,
            "isInstrumental": False,
            "words": words
        })

        # 2. Mid-song Instrumental break check (if gap before next line is >= 2.8s)
        vocal_end = round(timestamp + vocal_dur + 0.2, 2)
        if (next_time - vocal_end) >= 2.6 and idx + 1 < len(parsed_raw):
            lines.append({
                "time": vocal_end,
                "text": "• • •",
                "isInstrumental": True,
                "words": []
            })

    return lines

# --- 8 LYRICS PROVIDERS (lrc.red, Musixmatch, LyricsPlus, BetterLyrics, PaxSenix, SimpMusic, KuGou, LRCLIB) ---

def _norm_track_str(s: str) -> str:
    if not s:
        return ""
    s = s.lower()
    s = re.sub(r'\([^)]*\)|\[[^\]]*\]', ' ', s)
    s = re.sub(r'\b(feat|ft|featuring)\.?\b.*', '', s)
    s = re.sub(r'[^\w\s]', ' ', s, flags=re.UNICODE)
    s = s.replace('_', ' ')
    return re.sub(r'\s+', ' ', s).strip()

def _is_track_match(expected_title: str, expected_artist: str, cand_title: str, cand_artist: str = "") -> bool:
    """Rejects unrelated fuzzy search hits (e.g., matching only artist name to another song)."""
    from difflib import SequenceMatcher
    exp_t = _norm_track_str(expected_title)
    cnd_t = _norm_track_str(cand_title)
    if not exp_t or not cnd_t:
        return False

    ratio = SequenceMatcher(None, exp_t, cnd_t).ratio()
    exp_words = set(exp_t.split())
    cnd_words = set(cnd_t.split())
    overlap = len(exp_words & cnd_words) / max(len(exp_words), len(cnd_words)) if (exp_words and cnd_words) else 0.0
    contained = (exp_t in cnd_t or cnd_t in exp_t) and (len(min(exp_t, cnd_t, key=len)) >= max(3, int(len(max(exp_t, cnd_t, key=len)) * 0.55)))

    if not (exp_t == cnd_t or contained or overlap >= 0.6 or ratio >= 0.72):
        return False

    exp_a = _norm_track_str(expected_artist)
    cnd_a = _norm_track_str(cand_artist)
    if exp_a:
        if not cnd_a:
            return len(exp_t) > 4 and ratio >= 0.9
        exp_a_latin = bool(re.search(r'[a-z]', exp_a))
        cnd_a_latin = bool(re.search(r'[a-z]', cnd_a))
        if exp_a_latin and cnd_a_latin:
            exp_aw = set(exp_a.split())
            cnd_aw = set(cnd_a.split())
            a_ratio = SequenceMatcher(None, exp_a, cnd_a).ratio()
            artist_ok = (exp_a in cnd_a or cnd_a in exp_a or bool(exp_aw & cnd_aw) or a_ratio >= 0.55)
            if not artist_ok:
                return False
        elif len(exp_t) <= 4:
            # Short titles (e.g. "11K") require verifiable artist match
            if not (exp_a in cnd_a or cnd_a in exp_a or bool(set(exp_a.split()) & set(cnd_a.split()))):
                return False
    return True

async def fetch_lrcred_lyrics(title: str, artist: str, client: httpx.AsyncClient):
    """lrc.red: Over 29.8M tracks with TTML word-by-word and syllable-synced LRC."""
    queries = [f"{title} {artist}".strip(), title]
    for q in queries:
        if not q:
            continue
        try:
            url = "https://lrc.red/search.json"
            r = await client.get(url, params={"q": q}, headers={"User-Agent": "Mozilla/5.0"}, timeout=5.0)
            if r.status_code == 200:
                data = r.json()
                hits = data.get("hits", [])
                hit = next((h for h in hits[:5] if _is_track_match(title, artist, h.get("title", ""), h.get("artist", ""))), None)
                if hit:
                    isrc = hit.get("isrc")
                    artist_name = hit.get("artist") or artist
                    if isrc:
                        # 1. Try TTML for Apple Music spec word-by-word timing
                        try:
                            ttml_res = await client.get(f"https://lrc.red/s/{isrc}.ttml", headers={"User-Agent": "Mozilla/5.0"}, timeout=4.0)
                            if ttml_res.status_code == 200 and ttml_res.text:
                                parsed_ttml = parse_ttml_lyrics(ttml_res.text)
                                if parsed_ttml:
                                    has_words = any(len(l.get("words", [])) > 1 for l in parsed_ttml)
                                    writers = extract_ttml_songwriters(ttml_res.text)
                                    return {
                                        "id": "lrcred",
                                        "provider": "lrc.red",
                                        "provider_badge": "lrc.red",
                                        "name": f"lrc.red • {artist_name}",
                                        "type": "word_synced" if has_words else "line_synced",
                                        "lines": parsed_ttml,
                                        "raw_lrc": ttml_res.text,
                                        "songwriters": writers
                                    }
                        except Exception:
                            pass

                        # 2. Fallback to LRC
                        lrc_res = await client.get(f"https://lrc.red/s/{isrc}.lrc", headers={"User-Agent": "Mozilla/5.0"}, timeout=4.0)
                        if lrc_res.status_code == 200 and lrc_res.text:
                            parsed_lrc = parse_synced_lrc(lrc_res.text)
                            if parsed_lrc:
                                has_words = any(len(l.get("words", [])) > 1 for l in parsed_lrc)
                                return {
                                    "id": "lrcred",
                                    "provider": "lrc.red",
                                    "provider_badge": "lrc.red",
                                    "name": f"lrc.red • {artist_name}",
                                    "type": "word_synced" if has_words else "line_synced",
                                    "lines": parsed_lrc,
                                    "raw_lrc": lrc_res.text
                                }
        except Exception:
            continue
    return None

async def fetch_musixmatch_lyrics(title: str, artist: str, client: httpx.AsyncClient, token_or_key: str = ""):
    """Musixmatch: Official catalog, RichSync word-by-word and line-synced lyrics."""
    params = {
        "q_track": title,
        "q_artist": artist,
        "format": "json",
        "app_id": "community-app-v1.0"
    }
    tok = (token_or_key or "").strip()
    if tok:
        if len(tok) == 32 and tok.isalnum():
            params["apikey"] = tok
        else:
            params["usertoken"] = tok

    headers = {"User-Agent": "Mozilla/5.0"}
    bases = ["https://apic.musixmatch.com/ws/1.1/", "https://api.musixmatch.com/ws/1.1/"]

    # 1. Try track.search + track.richsync.get for true word-by-word lyrics
    for base in bases:
        try:
            r = await client.get(f"{base}track.search", params={**params, "page_size": 3, "page": 1}, headers=headers, timeout=4.0)
            if r.status_code == 200:
                t_list = r.json().get("message", {}).get("body", {}).get("track_list", [])
                if t_list:
                    t_item = t_list[0].get("track", {})
                    track_id = t_item.get("track_id")
                    artist_name = t_item.get("artist_name") or artist
                    if track_id:
                        rs_params = {"track_id": track_id, "app_id": params.get("app_id")}
                        if "usertoken" in params: rs_params["usertoken"] = params["usertoken"]
                        if "apikey" in params: rs_params["apikey"] = params["apikey"]
                        r_rs = await client.get(f"{base}track.richsync.get", params=rs_params, headers=headers, timeout=4.0)
                        if r_rs.status_code == 200:
                            rs_body = r_rs.json().get("message", {}).get("body", {}).get("richsync", {}).get("richsync_body")
                            if rs_body:
                                raw_lines = json.loads(rs_body)
                                lines = []
                                for item in raw_lines:
                                    ts = float(item.get("ts", 0))
                                    words = []
                                    words_text = []
                                    for w in item.get("l", []):
                                        c = w.get("c", "").strip()
                                        o = float(w.get("o", 0))
                                        if c:
                                            words.append({"word": c, "time": round(ts + o, 2)})
                                            words_text.append(c)
                                    lines.append({
                                        "time": ts,
                                        "text": " ".join(words_text),
                                        "isInstrumental": False,
                                        "words": words
                                    })
                                if lines:
                                    return {
                                        "id": "musixmatch",
                                        "provider": "Musixmatch",
                                        "provider_badge": "Musixmatch",
                                        "name": f"Musixmatch • {artist_name}",
                                        "type": "word_synced",
                                        "lines": lines
                                    }
        except Exception:
            continue

    # 2. Try matcher.subtitle.get for line-synced lyrics
    for base in bases:
        try:
            r = await client.get(f"{base}matcher.subtitle.get", params=params, headers=headers, timeout=4.0)
            if r.status_code == 200:
                body = r.json().get("message", {}).get("body", {})
                sub_body = body.get("subtitle", {}).get("subtitle_body", "")
                if sub_body:
                    parsed = parse_synced_lrc(sub_body)
                    if parsed:
                        has_words = any(len(l.get("words", [])) > 1 for l in parsed)
                        return {
                            "id": "musixmatch",
                            "provider": "Musixmatch",
                            "provider_badge": "Musixmatch",
                            "name": f"Musixmatch • {artist}",
                            "type": "word_synced" if has_words else "line_synced",
                            "lines": parsed,
                            "raw_lrc": sub_body
                        }
        except Exception:
            continue

    # 3. Try matcher.lyrics.get for plain text lyrics fallback
    for base in bases:
        try:
            r = await client.get(f"{base}matcher.lyrics.get", params=params, headers=headers, timeout=3.5)
            if r.status_code == 200:
                lyrics_body = r.json().get("message", {}).get("body", {}).get("lyrics", {}).get("lyrics_body", "")
                if lyrics_body:
                    clean_lyr = lyrics_body.split("******* This Lyrics is NOT for Commercial use")[0].strip()
                    if clean_lyr:
                        return {
                            "id": "musixmatch_plain",
                            "provider": "Musixmatch",
                            "provider_badge": "Musixmatch",
                            "name": f"Musixmatch (Plain) • {artist}",
                            "type": "plain_text",
                            "lyrics": clean_lyr
                        }
        except Exception:
            continue
    return None

async def fetch_lyricsplus_lyrics(title: str, artist: str, client: httpx.AsyncClient):
    """LyricsPlus: Syllable by syllable, community server (v2/lyrics/get)."""
    mirrors = [
        "https://lyricsplus.binimum.org",
        "https://lyricsplus.prjktla.my.id",
        "https://lyricsplus.atomix.one"
    ]
    for base in mirrors:
        try:
            url = f"{base}/v2/lyrics/get"
            r = await client.get(url, params={"title": title, "artist": artist}, timeout=2.0)
            if r.status_code == 200:
                data = r.json()
                raw_items = data.get("lyrics", [])
                if not raw_items:
                    continue
                l_type = (data.get("type") or "").lower()
                lines = []
                for item in raw_items:
                    start = round(item.get("time", 0) / 1000.0, 2)
                    dur = item.get("duration", 0) / 1000.0
                    words = []
                    if l_type == "word":
                        syls = item.get("syllabus", [])
                        item_bg = bool((item.get("element") or {}).get("isBackground")) or (str((item.get("element") or {}).get("key") or "").lower() == "bg")
                        for s_idx, syl in enumerate(syls):
                            raw_txt = syl.get("text", "")
                            w_text = raw_txt.strip()
                            if w_text:
                                has_space = bool(raw_txt and raw_txt[-1].isspace()) or (s_idx == len(syls) - 1)
                                w_start = round(syl.get("time", 0) / 1000.0, 2)
                                w_dur = (syl.get("duration") or 0) / 1000.0
                                w_entry = {
                                    "word": w_text,
                                    "time": w_start,
                                    "spaceAfter": has_space
                                }
                                if w_dur > 0:
                                    w_entry["end"] = round(w_start + w_dur, 2)
                                if syl.get("isBackground") or item_bg:
                                    w_entry["isBackground"] = True
                                    w_entry["backgroundGroup"] = 0
                                words.append(w_entry)
                        words = _tag_bracket_background_words(words)
                    lines.append({
                        "time": start,
                        "text": item.get("text", "").strip(),
                        "isInstrumental": False,
                        "words": words
                    })
                if lines:
                    has_real_words = any(len(l.get("words", [])) > 1 for l in lines)
                    return {
                        "id": "lyricsplus",
                        "provider": "LyricsPlus",
                        "provider_badge": "LyricsPlus",
                        "name": f"LyricsPlus • {artist}",
                        "type": "word_synced" if (l_type == "word" and has_real_words) else "line_synced",
                        "lines": lines
                    }
        except Exception:
            continue
    return None

async def fetch_paxsenix_lyrics(title: str, artist: str, api_key: str, client: httpx.AsyncClient):
    """PaxSenix: Apple Music timings through third-party proxy."""
    headers = {"User-Agent": "Mozilla/5.0"}
    if api_key:
        headers["Authorization"] = f"Bearer {api_key}"
        headers["X-API-Key"] = api_key
    try:
        url = "https://lyrics.paxsenix.org/lyrics/search"
        r = await client.get(url, params={"q": f"{title} {artist}"}, headers=headers, timeout=5.0)
        if r.status_code == 200:
            data = r.json()
            ttml = data.get("ttml") or data.get("lyrics")
            if ttml and isinstance(ttml, str):
                parsed = parse_synced_lrc(ttml)
                if parsed:
                    has_words = any(len(l.get("words", [])) > 1 for l in parsed)
                    return {
                        "id": "paxsenix",
                        "provider": "PaxSenix",
                        "provider_badge": "PaxSenix",
                        "name": f"PaxSenix • {artist}",
                        "type": "word_synced" if has_words else "line_synced",
                        "lines": parsed
                    }
    except Exception:
        pass
    return None

async def fetch_betterlyrics_lyrics(title: str, artist: str, client: httpx.AsyncClient, api_key: str = ""):
    """BetterLyrics: Apple Music timings, word by word (TTML)."""
    headers = {"User-Agent": "BetterLyrics/1.0"}
    if api_key:
        headers["X-API-Key"] = api_key
        headers["Authorization"] = f"Bearer {api_key}"
    try:
        url = "https://lyrics-api.boidu.dev/getLyrics"
        r = await client.get(url, params={"a": artist, "s": title}, headers=headers, timeout=6.0)
        if r.status_code == 200:
            data = r.json()
            ttml = data.get("ttml")
            if ttml:
                parsed = parse_ttml_lyrics(ttml)
                if parsed:
                    has_words = any(len(l.get("words", [])) > 1 for l in parsed)
                    return {
                        "id": "betterlyrics",
                        "provider": "BetterLyrics",
                        "provider_badge": "BetterLyrics",
                        "name": f"BetterLyrics • {artist}",
                        "type": "word_synced" if has_words else "line_synced",
                        "lines": parsed,
                        "raw_lrc": ttml,
                        "songwriters": extract_ttml_songwriters(ttml)
                    }
    except Exception:
        pass
    return None

async def fetch_unison_lyrics(videoId: str, title: str, artist: str, client: httpx.AsyncClient):
    """Unison (BetterLyrics): Community-synced TTML/LRC lyrics by videoId or search."""
    headers = {"User-Agent": "AxioTune/1.0"}
    base = "https://unison.betterlyrics.org"

    def _build_result(data: dict):
        if not isinstance(data, dict) or data.get("hidden"):
            return None
        score = data.get("score")
        if isinstance(score, (int, float)) and score < -2:
            return None
        if title and data.get("song") and not _is_track_match(title, artist, data.get("song", ""), data.get("artist", "")):
            return None
        raw = data.get("lyrics")
        if not raw or not isinstance(raw, str):
            return None
        fmt = str(data.get("format") or "").lower()
        songwriters = []
        if fmt == "ttml" or "<tt" in raw.lower():
            parsed = parse_ttml_lyrics(raw)
            songwriters = extract_ttml_songwriters(raw)
            has_words = bool(parsed and any(len(l.get("words", [])) > 1 for l in parsed))
            lyr_type = "word_synced" if has_words else "line_synced"
        else:
            parsed = parse_synced_lrc(raw)
            lyr_type = "line_synced"
        if not parsed:
            return None
        submitter = data.get("submitter") or {}
        sub_name = submitter.get("displayName") or ""
        sub_key = submitter.get("keyId") or ""
        vid = data.get("videoId") or videoId or ""
        return {
            "id": "unison",
            "provider": "Unison",
            "provider_badge": "Unison",
            "name": f"Unison • {sub_name}" if sub_name else "Unison (Community)",
            "type": lyr_type,
            "lines": parsed,
            "raw_lrc": raw,
            "songwriters": songwriters,
            "curator": sub_name,
            "attribution_url": f"{base}/song/{vid}" if vid else base,
            "submitter_url": f"{base}/curator/{sub_key}" if sub_key else "",
        }

    try:
        if videoId:
            r = await client.get(f"{base}/lyrics", params={"v": videoId}, headers=headers, timeout=5.0)
            if r.status_code == 200:
                res = _build_result((r.json() or {}).get("data"))
                if res:
                    return res

        q = f"{title} {artist}".strip()
        if q:
            sr = await client.get(f"{base}/lyrics/search", params={"q": q}, headers=headers, timeout=5.0)
            if sr.status_code == 200:
                items = (sr.json() or {}).get("data") or []
                if isinstance(items, list) and items:
                    top = next((it for it in items[:8] if _is_track_match(title, artist, it.get("song", ""), it.get("artist", ""))), None)
                    if not top:
                        return None
                    tid = top.get("id")
                    tvid = top.get("videoId")
                    if tid:
                        dr = await client.get(f"{base}/lyrics/{tid}", headers=headers, timeout=5.0)
                    elif tvid:
                        dr = await client.get(f"{base}/lyrics", params={"v": tvid}, headers=headers, timeout=5.0)
                    else:
                        dr = None
                    if dr is not None and dr.status_code == 200:
                        res = _build_result((dr.json() or {}).get("data"))
                        if res:
                            return res
    except Exception:
        pass
    return None

async def fetch_simpmusic_lyrics(videoId: str, client: httpx.AsyncClient):
    """SimpMusic: Matched on the video, so never wrong."""
    if not videoId:
        return None
    try:
        url = f"https://api-lyrics.simpmusic.org/v1/{videoId}"
        r = await client.get(url, headers={"User-Agent": "SimpMusic/1.0"}, timeout=5.0)
        if r.status_code == 200:
            data = r.json()
            lrc = data.get("lyrics") or data.get("data", {}).get("lyrics")
            if lrc and isinstance(lrc, str):
                parsed = parse_synced_lrc(lrc)
                if parsed:
                    return {
                        "id": "simpmusic",
                        "provider": "SimpMusic",
                        "provider_badge": "SimpMusic",
                        "name": "SimpMusic (Video Matched)",
                        "type": "line_synced",
                        "lines": parsed,
                        "raw_lrc": lrc
                    }
    except Exception:
        pass
    return None

async def fetch_kugou_lyrics(title: str, artist: str, client: httpx.AsyncClient):
    """KuGou: Whole lines, strong outside the US/West."""
    try:
        kw = f"{title} {artist}".strip()
        search_url = "http://mobileservice.kugou.com/api/v3/search/song"
        r1 = await client.get(search_url, params={"keyword": kw, "page": 1, "pagesize": 2}, headers={"User-Agent": "KuGou/10.0"}, timeout=1.5)
        if r1.status_code != 200:
            return None
        info = r1.json().get("data", {}).get("info", [])
        match_item = next((x for x in info[:5] if _is_track_match(title, artist, x.get("songname", ""), x.get("singername", ""))), None)
        if not match_item:
            return None
        hash_val = match_item.get("hash")
        if not hash_val:
            return None

        # Step 2: Search lyrics candidates by hash
        r2 = await client.get("http://lyrics.kugou.com/search", params={"ver": 1, "man": "yes", "client": "mobi", "hash": hash_val}, timeout=1.5)
        if r2.status_code != 200:
            return None
        cands = r2.json().get("candidates", [])
        if not cands:
            return None
        cand = cands[0]
        lrc_id = cand.get("id")
        accesskey = cand.get("accesskey")

        # Step 3: Download LRC
        r3 = await client.get("http://lyrics.kugou.com/download", params={"ver": 1, "client": "pc", "id": lrc_id, "accesskey": accesskey, "fmt": "lrc"}, timeout=1.5)
        if r3.status_code != 200:
            return None
        b64 = r3.json().get("content", "")
        if not b64:
            return None
        lrc_text = base64.b64decode(b64).decode("utf-8", errors="ignore")
        parsed = parse_synced_lrc(lrc_text)
        if parsed:
            return {
                "id": "kugou",
                "provider": "KuGou",
                "provider_badge": "KuGou",
                "name": f"KuGou • {artist}",
                "type": "line_synced",
                "lines": parsed,
                "raw_lrc": lrc_text
            }
    except Exception:
        pass
    return None

async def fetch_lrclib_lyrics(title: str, artist: str, client: httpx.AsyncClient):
    """LRCLIB: Synced and Plain lyrics provider."""
    queries = [f"{title} {artist}".strip(), title]
    found_sources = []
    for q in queries:
        if not q or found_sources:
            continue
        try:
            r = await client.get("https://lrclib.net/api/search", params={"q": q}, timeout=4.0)
            if r.status_code == 200:
                data = r.json()
                if isinstance(data, list) and data:
                    has_synced = False
                    has_plain = False
                    for item in data:
                        if not _is_track_match(title, artist, item.get("trackName", ""), item.get("artistName", "")):
                            continue
                        synced = item.get("syncedLyrics")
                        plain = item.get("plainLyrics")
                        artist_name = item.get("artistName") or artist
                        if synced and not has_synced:
                            parsed = parse_synced_lrc(synced)
                            if parsed:
                                has_words = any(len(l.get("words", [])) > 1 for l in parsed)
                                found_sources.append({
                                    "id": "lrclib",
                                    "provider": "LRCLIB",
                                    "provider_badge": "LRCLIB",
                                    "name": f"LRCLIB (Synced) • {artist_name}",
                                    "type": "word_synced" if has_words else "line_synced",
                                    "lines": parsed,
                                    "raw_lrc": synced
                                })
                                has_synced = True
                        if plain and not has_plain:
                            found_sources.append({
                                "id": "lrclib_plain",
                                "provider": "LRCLIB",
                                "provider_badge": "LRCLIB",
                                "name": f"LRCLIB (Plain) • {artist_name}",
                                "type": "plain_text",
                                "lyrics": plain
                            })
                            has_plain = True
                        if has_synced and has_plain:
                            break
        except Exception:
            continue
    return found_sources if found_sources else None

@app.get("/api/lyrics")
async def get_lyrics(
    videoId: str = "",
    title: str = "",
    artist: str = "",
    duration: float = 0.0,
    order: str = "lrcred,musixmatch,lyricsplus,betterlyrics,unison,paxsenix,simpmusic,kugou,lrclib",
    prioritize_syllable: bool = True,
    paxsenix_key: str = "",
    betterlyrics_key: str = "",
    musixmatch_key: str = ""
):
    cache_key = f"lyrics_{videoId}_{title}_{artist}_{order}_{prioritize_syllable}_{bool(paxsenix_key)}_{bool(betterlyrics_key)}_{bool(musixmatch_key)}"
    now = time.time()
    if cache_key in LYRICS_CACHE and (now - LYRICS_CACHE[cache_key]['time']) < LYRICS_CACHE_TTL:
        return LYRICS_CACHE[cache_key]['data']

    c_title = clean_cover_search_term(title or "")
    c_artist = clean_cover_search_term((artist or "").split(',')[0].split('&')[0])

    provider_keys = [k.strip().lower() for k in (order or "").split(",") if k.strip()]
    if not provider_keys:
        provider_keys = ["lrcred", "musixmatch", "lyricsplus", "betterlyrics", "unison", "paxsenix", "simpmusic", "kugou", "lrclib"]

    sources = []
    active_source = None

    async with httpx.AsyncClient(headers={"User-Agent": "Mozilla/5.0"}, timeout=4.5) as client:
        # Build tasks for enabled providers in user's priority order
        tasks = []
        for p_key in provider_keys:
            if p_key in ("lrcred", "lrc_red", "lrc.red"):
                tasks.append(("lrcred", fetch_lrcred_lyrics(c_title, c_artist, client)))
            elif p_key in ("musixmatch", "musicxmatch"):
                if musixmatch_key:
                    tasks.append(("musixmatch", fetch_musixmatch_lyrics(c_title, c_artist, client, musixmatch_key)))
            elif p_key == "lyricsplus":
                tasks.append(("lyricsplus", fetch_lyricsplus_lyrics(c_title, c_artist, client)))
            elif p_key == "betterlyrics":
                tasks.append(("betterlyrics", fetch_betterlyrics_lyrics(c_title, c_artist, client, betterlyrics_key)))
            elif p_key == "unison":
                tasks.append(("unison", fetch_unison_lyrics(videoId, c_title, c_artist, client)))
            elif p_key == "paxsenix":
                if paxsenix_key:
                    tasks.append(("paxsenix", fetch_paxsenix_lyrics(c_title, c_artist, paxsenix_key, client)))
            elif p_key == "simpmusic":
                tasks.append(("simpmusic", fetch_simpmusic_lyrics(videoId, client)))
            elif p_key == "kugou":
                tasks.append(("kugou", fetch_kugou_lyrics(c_title, c_artist, client)))
            elif p_key == "lrclib":
                tasks.append(("lrclib", fetch_lrclib_lyrics(c_title, c_artist, client)))

        # Also fetch YouTube Music official lyrics concurrently (skip if /next is already cooled down on this host)
        yt_task = None
        is_authed = (
            os.path.exists(AUTH_FILE)
            and getattr(ytmusic, "auth_type", None) is not None
            and str(getattr(ytmusic, "auth_type", "")) != "AuthType.NONE"
        )
        if ytmusic and (videoId or c_title or c_artist) and not _all_next_cooled_down(is_authed):
            def fetch_yt_lyrics():
                client = _get_guest_ytmusic() if (not is_authed or time.time() < _NEXT_COOLDOWNS["auth"]) else ytmusic
                if not client:
                    return None
                target_ids = []
                if videoId:
                    target_ids.append(videoId)
                if c_title or c_artist:
                    try:
                        q_search = f"{c_title} {c_artist}".strip()
                        if q_search:
                            songs = client.search(q_search, filter="songs", limit=2)
                            for s in songs:
                                sid = s.get("videoId")
                                if sid and sid not in target_ids:
                                    target_ids.append(sid)
                    except Exception:
                        pass
                for tid in target_ids:
                    try:
                        res = client._send_request('next', {'videoId': tid, 'isAudioOnly': True})
                        tabs = res.get('contents', {}).get('singleColumnMusicWatchNextResultsRenderer', {}).get('tabbedRenderer', {}).get('watchNextTabbedResultsRenderer', {}).get('tabs', [])
                        for t in tabs:
                            tr = t.get('tabRenderer', {})
                            if 'Lyrics' in str(tr.get('title', '')):
                                browse_id = tr.get('endpoint', {}).get('browseEndpoint', {}).get('browseId')
                                if browse_id:
                                    # 1. Attempt mobile request for synchronized timed lyrics
                                    try:
                                        with client.as_mobile():
                                            m_resp = client._send_request('browse', {'browseId': browse_id})
                                        from ytmusicapi.navigation import nav, TIMESTAMPED_LYRICS
                                        m_data = nav(m_resp, TIMESTAMPED_LYRICS, True)
                                        if m_data and 'timedLyricsData' in m_data:
                                            raw_lines = m_data.get('timedLyricsData', [])
                                            synced_lines = []
                                            for item in raw_lines:
                                                txt = item.get('lyricLine', '')
                                                cue = item.get('cueRange')
                                                if cue and 'startTimeMilliseconds' in cue:
                                                    st = round(int(cue['startTimeMilliseconds']) / 1000.0, 2)
                                                    synced_lines.append({'time': st, 'text': txt})
                                                else:
                                                    synced_lines.append({'time': -1, 'text': txt})

                                            if any(l['time'] >= 0 for l in synced_lines):
                                                final_lines = []
                                                curr_time = 0.0
                                                for l in synced_lines:
                                                    if l['time'] >= 0:
                                                        curr_time = l['time']
                                                        final_lines.append(l)
                                                    else:
                                                        final_lines.append({'time': curr_time, 'text': l['text']})
                                                yt_credit = _clean_source_credit(m_data.get('sourceMessage', ''))
                                                if final_lines:
                                                    return {
                                                        'type': 'line_synced',
                                                        'lines': final_lines,
                                                        'lyric_partner': yt_credit
                                                    }
                                            else:
                                                plain = '\n'.join([x.get('lyricLine', '') for x in raw_lines if x.get('lyricLine')])
                                                if plain:
                                                    return {
                                                        'type': 'plain_text',
                                                        'lyrics': plain,
                                                        'lyric_partner': _clean_source_credit(m_data.get('sourceMessage', ''))
                                                    }
                                    except Exception:
                                        pass

                                    # 2. Fallback to standard desktop plain lyrics
                                    try:
                                        lyr = client.get_lyrics(browse_id)
                                        if lyr and lyr.get('lyrics'):
                                            return {
                                                'type': 'plain_text',
                                                'lyrics': lyr.get('lyrics'),
                                                'lyric_partner': _clean_source_credit(lyr.get('source', ''))
                                            }
                                    except Exception:
                                        pass
                    except Exception:
                        continue
                return None
            yt_task = asyncio.wait_for(asyncio.to_thread(fetch_yt_lyrics), timeout=3.0)

        # Run all provider fetches concurrently
        coros = [t[1] for t in tasks]
        if yt_task:
            coros.append(yt_task)
        results = await asyncio.gather(*coros, return_exceptions=True)

        # Map provider results in user's priority order
        provider_results = results[:len(tasks)]
        for i, res in enumerate(provider_results):
            if isinstance(res, list):
                for item in res:
                    if isinstance(item, dict) and item:
                        sources.append(item)
            elif isinstance(res, dict) and res:
                sources.append(res)

        # Append YouTube Music official lyrics to sources if found
        if yt_task and len(results) > len(tasks):
            yt_res = results[-1]
            if isinstance(yt_res, dict):
                yt_partner = yt_res.get("lyric_partner", "")
                if yt_res.get("type") == "line_synced" and yt_res.get("lines"):
                    sources.append({
                        "id": "ytmusic",
                        "provider": "YouTube",
                        "provider_badge": "YT Music",
                        "name": "YouTube Music (Official)",
                        "type": "line_synced",
                        "lines": yt_res.get("lines", []),
                        "lyric_partner": yt_partner
                    })
                elif yt_res.get("lyrics"):
                    sources.append({
                        "id": "ytmusic",
                        "provider": "YouTube",
                        "provider_badge": "YT Music",
                        "name": "YouTube Music (Official)",
                        "type": "plain_text",
                        "lyrics": yt_res.get("lyrics", ""),
                        "lyric_partner": yt_partner
                    })

        # Collect shared track credits (songwriters from TTML + YT lyric partner) across found sources
        shared_writers = []
        seen_writers = set()
        shared_partner = ""
        for s in sources:
            for w in (s.get("songwriters") or []):
                wl = w.lower()
                if wl not in seen_writers:
                    seen_writers.add(wl)
                    shared_writers.append(w)
            if not shared_partner and s.get("lyric_partner"):
                shared_partner = s["lyric_partner"]

        for s in sources:
            if not s.get("songwriters") and shared_writers:
                s["songwriters"] = shared_writers
            if not s.get("lyric_partner") and shared_partner:
                s["lyric_partner"] = shared_partner
            if s.get("type") != "word_synced" and "lines" in s and isinstance(s["lines"], list):
                for l in s["lines"]:
                    if isinstance(l, dict):
                        l["words"] = []

    # Pick active source strictly following user rules:
    # 1. Strictly look for valid word-by-word (type == "word_synced") — reject if mismatched against LRCLIB/reference or duration
    # 2. If no valid word-by-word, prefer LRCLIB line-synced FIRST, then other line-synced sources
    # 3. If no line-synced, fallback to plain text (type == "plain_text")
    def _lyrics_token_set(src):
        lines_list = src.get("lines") or []
        parts = []
        for l in lines_list:
            if not isinstance(l, dict):
                continue
            txt = str(l.get("text") or "").strip()
            if not txt and isinstance(l.get("words"), list):
                txt = " ".join(str(w.get("text") or w.get("word") or "") for w in l["words"] if isinstance(w, dict))
            if txt:
                parts.append(txt)
        raw = " ".join(parts) if parts else str(src.get("lyrics") or "")
        return {w for w in re.findall(r"[a-z0-9']+", raw.lower()) if len(w) >= 3}

    def _is_word_source_valid(ws, ref_src, track_dur):
        w_lines = ws.get("lines") or []
        if not w_lines:
            return False
        if track_dur and track_dur > 60:
            last_end = max(
                (float(l.get("end") or l.get("time") or l.get("start") or 0) for l in w_lines if isinstance(l, dict)),
                default=0.0,
            )
            if last_end > track_dur + 45 or (last_end > 0 and last_end < track_dur * 0.25):
                return False
        if ref_src:
            ref_tokens = _lyrics_token_set(ref_src)
            ws_tokens = _lyrics_token_set(ws)
            if len(ref_tokens) >= 12 and len(ws_tokens) >= 12:
                overlap = len(ref_tokens & ws_tokens) / max(1, min(len(ref_tokens), len(ws_tokens)))
                if overlap < 0.08:
                    return False
        return True

    if sources:
        lrclib_line_src = next(
            (s for s in sources if s.get("type") == "line_synced" and (s.get("id") == "lrclib" or str(s.get("provider", "")).upper() == "LRCLIB")),
            None,
        )
        ref_line_src = lrclib_line_src or next((s for s in sources if s.get("type") == "line_synced"), None)

        if prioritize_syllable:
            for s in sources:
                if s.get("type") == "word_synced" and _is_word_source_valid(s, ref_line_src, duration):
                    active_source = s
                    break
            if not active_source and lrclib_line_src:
                active_source = lrclib_line_src
            if not active_source:
                for s in sources:
                    if s.get("type") == "line_synced":
                        active_source = s
                        break
            if not active_source:
                for s in sources:
                    if s.get("type") == "plain_text":
                        active_source = s
                        break
            if not active_source:
                active_source = sources[0]
        else:
            active_source = lrclib_line_src or sources[0]

    if active_source:
        active_credits = {
            "provider": active_source.get("provider_badge") or active_source.get("provider") or "",
            "source_name": active_source.get("name") or "",
            "type": active_source.get("type") or "",
            "songwriters": active_source.get("songwriters") or [],
            "curator": active_source.get("curator") or "",
            "lyric_partner": active_source.get("lyric_partner") or "",
            "attribution_url": active_source.get("attribution_url") or "",
            "submitter_url": active_source.get("submitter_url") or "",
        }
        res = {
            "status": "success",
            "type": active_source.get("type"),
            "lines": active_source.get("lines", []),
            "lyrics": active_source.get("lyrics", ""),
            "raw_lrc": active_source.get("raw_lrc", ""),
            "source": active_source.get("name"),
            "provider": active_source.get("provider"),
            "provider_badge": active_source.get("provider_badge", active_source.get("provider", "")),
            "credits": active_credits,
            "sources": sources
        }
        LYRICS_CACHE[cache_key] = {'time': time.time(), 'data': res}
        return res

    return {"status": "error", "message": "No lyrics found", "sources": []}

@app.post("/api/translate-lyrics")
async def translate_lyrics_endpoint(request: Request):
    """Batch-translates lyric text lines into target language with fast in-memory caching and romanization support."""
    try:
        body = await request.json()
        lines = body.get("lines", [])
        target_lang = body.get("target_lang", "en")

        if not lines:
            return {"status": "success", "translations": [], "romanizations": []}

        cache_id = f"{target_lang}_{hash(tuple(lines[:30]))}"
        if cache_id in TRANSLATION_CACHE:
            cached = TRANSLATION_CACHE[cache_id]
            if isinstance(cached, dict):
                return {"status": "success", "translations": cached.get("translations", []), "romanizations": cached.get("romanizations", [])}

        translations = [""] * len(lines)
        romanizations = [""] * len(lines)
        valid_indices = []
        valid_texts = []

        for idx, l in enumerate(lines):
            text = (l or "").strip()
            if text and text not in ("• • •", "...", "---", "♪", "� � �") and len(text) > 1:
                valid_indices.append(idx)
                valid_texts.append(text)

        if not valid_texts:
            return {"status": "success", "translations": translations, "romanizations": romanizations}

        headers = {
            "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/128.0.0.0 Safari/537.36"
        }
        sem = asyncio.Semaphore(15)

        async def fetch_line(client: httpx.AsyncClient, text: str):
            async with sem:
                try:
                    r = await client.get("https://clients5.google.com/translate_a/single", params={
                        "client": "dict-chrome-ex", "sl": "auto", "tl": target_lang, "dt": ["t", "rm"], "q": text
                    })
                    if r.status_code == 200:
                        data = r.json()
                        tr, rm = "", ""
                        if data and len(data) > 0 and isinstance(data[0], list):
                            for elem in data[0]:
                                if elem and len(elem) > 0 and elem[0] and not tr:
                                    tr = elem[0].strip()
                                if elem and len(elem) > 3 and elem[3] and not rm:
                                    rm = elem[3].strip()
                        if tr.lower() == text.lower() and target_lang == "en":
                            tr = ""
                        if rm.lower() == text.lower():
                            rm = ""
                        return tr, rm
                except Exception:
                    pass
                return "", ""

        async with httpx.AsyncClient(timeout=6.0, headers=headers) as client:
            tasks = [fetch_line(client, txt) for txt in valid_texts]
            line_results = await asyncio.gather(*tasks)

        for i, (tr, rm) in enumerate(line_results):
            real_idx = valid_indices[i]
            translations[real_idx] = tr
            romanizations[real_idx] = rm

        result_payload = {"translations": translations, "romanizations": romanizations}
        TRANSLATION_CACHE[cache_id] = result_payload
        return {"status": "success", "translations": translations, "romanizations": romanizations}
    except Exception as e:
        return {"status": "error", "message": str(e), "translations": [], "romanizations": []}

def format_headers(raw_input: str) -> str:
    raw_input = raw_input.strip()
    if not raw_input:
        return ""
    
    # Parse cURL command if pasted
    if "curl " in raw_input.lower():
        # Try matching single quotes first
        matches = re.findall(r'(?:-H|--header)\s+[\'"]([^\'"]+)[\'"]', raw_input, re.IGNORECASE)
        if not matches:
            # Fallback for double quotes
            matches = re.findall(r'(?:-H|--header)\s+"([^"]+)"', raw_input, re.IGNORECASE)
        
        headers = []
        for match in matches:
            if ":" in match:
                headers.append(match)
        if headers:
            return "\n".join(headers)
            
    if "cookie:" not in raw_input.lower() and ";" in raw_input and "=" in raw_input:
        return f"User-Agent: Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36\nCookie: {raw_input}"
    return raw_input

class SyncRequest(BaseModel):
    headers: str

ACTIVE_LOGIN_PROCESS = None
LOGIN_LOCK = threading.Lock()
LOGIN_STATE_FILE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "login_state.json")

def check_playwright_capability():
    is_headless_cloud = bool(
        os.environ.get('RENDER') or 
        (sys.platform.startswith('linux') and not os.environ.get('DISPLAY'))
    )
    if is_headless_cloud:
        return False, "cloud_mode", "Cloud Server: Direct desktop window is available when running locally on PC. On Web/Render, please connect with your YouTube Music cookie or cURL token below!"

    try:
        from playwright.sync_api import sync_playwright
        return True, "available", "Playwright is ready."
    except ImportError:
        return False, "missing_module", "Playwright is not installed. To use 1-click desktop popup, run 'pip install playwright && playwright install chromium' locally, or connect with your cookie below."

@app.get("/api/auth/status")
@app.get("/api/sync_status")
def sync_status():
    is_synced = os.path.exists(AUTH_FILE)
    user_info = None
    if is_synced:
        user_info = get_user_account_info()
    return {
        "synced": is_synced,
        "user": user_info
    }

@app.post("/api/auth/cancel_login")
def cancel_interactive_login():
    global ACTIVE_LOGIN_PROCESS
    if ACTIVE_LOGIN_PROCESS and ACTIVE_LOGIN_PROCESS.poll() is None:
        try:
            ACTIVE_LOGIN_PROCESS.terminate()
        except Exception:
            pass
    ACTIVE_LOGIN_PROCESS = None
    try:
        with open(LOGIN_STATE_FILE, "w", encoding="utf-8") as f:
            json.dump({
                "status": "cancelled",
                "message": "Login cancelled by user.",
                "updated_at": time.time()
            }, f)
    except Exception:
        pass
    return {"status": "cancelled"}

@app.post("/api/auth/start_login")
def start_interactive_login():
    global ACTIVE_LOGIN_PROCESS
    can_run, mode, reason = check_playwright_capability()
    if not can_run:
        try:
            with open(LOGIN_STATE_FILE, "w", encoding="utf-8") as f:
                json.dump({
                    "status": "manual_required",
                    "message": reason,
                    "error": reason,
                    "updated_at": time.time()
                }, f)
        except Exception:
            pass
        return {
            "status": "manual_required",
            "mode": mode,
            "message": reason
        }

    if ACTIVE_LOGIN_PROCESS and ACTIVE_LOGIN_PROCESS.poll() is None:
        return {"status": "in_progress", "message": "Login window is already active."}

    # Reset state file
    try:
        with open(LOGIN_STATE_FILE, "w", encoding="utf-8") as f:
            json.dump({
                "status": "in_progress",
                "message": "Opening secure login window...",
                "started_at": time.time()
            }, f)
    except Exception:
        pass

    worker_script = os.path.join(os.path.dirname(os.path.abspath(__file__)), "yt_login_worker.py")
    ACTIVE_LOGIN_PROCESS = subprocess.Popen([sys.executable, worker_script])
    return {"status": "started", "message": "Login window opened. Please sign in."}

@app.get("/api/auth/login_poll")
def poll_interactive_login():
    global ACTIVE_LOGIN_PROCESS
    state = {
        "status": "idle",
        "message": "",
        "error": None,
        "user": None,
        "synced": os.path.exists(AUTH_FILE)
    }
    if os.path.exists(LOGIN_STATE_FILE):
        try:
            with open(LOGIN_STATE_FILE, "r", encoding="utf-8") as f:
                data = json.load(f)
                state["status"] = data.get("status", "idle")
                state["message"] = data.get("message", "")
                state["error"] = data.get("error")
        except Exception:
            pass

    if state["status"] == "in_progress":
        if ACTIVE_LOGIN_PROCESS and ACTIVE_LOGIN_PROCESS.poll() is not None:
            # Process exited without success
            if not os.path.exists(AUTH_FILE):
                state["status"] = "cancelled"
                state["message"] = "Login window was closed."

    if state["status"] == "success":
        if init_ytmusic():
            user_info = get_user_account_info(force_refresh=True)
            state["user"] = user_info
            state["synced"] = True

    return state


@app.post("/api/sync")
async def sync_account(req: SyncRequest):
    try:
        processed_headers = format_headers(req.headers)
        if not processed_headers:
            return {"status": "error", "message": "Headers input is empty."}
            
        if os.path.exists(AUTH_FILE):
            os.remove(AUTH_FILE)
            
        def run_setup():
            save_headers_to_json(processed_headers, AUTH_FILE)
            
        await asyncio.to_thread(run_setup)
        
        success = await asyncio.to_thread(init_ytmusic)
        if success:
            user_info = get_user_account_info(force_refresh=True)
            return {"status": "success", "message": "Successfully synced with YouTube Music!", "user": user_info}
        else:
            if os.path.exists(AUTH_FILE):
                os.remove(AUTH_FILE)
            return {"status": "error", "message": "Failed to authenticate. Make sure to copy headers correctly."}
    except Exception as e:
        if os.path.exists(AUTH_FILE):
            os.remove(AUTH_FILE)
        return {"status": "error", "message": str(e)}

class CookieRequest(BaseModel):
    cookie: str

@app.post("/api/sync_bookmark")
async def sync_bookmark(req: CookieRequest):
    try:
        cookie_val = req.cookie.strip()
        if not cookie_val:
            return {"status": "error", "message": "Cookie is empty. Make sure you are logged in on music.youtube.com."}
            
        headers_str = f"User-Agent: Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36\nCookie: {cookie_val}"
        
        if os.path.exists(AUTH_FILE):
            os.remove(AUTH_FILE)
            
        def run_setup():
            save_headers_to_json(headers_str, AUTH_FILE)
            
        await asyncio.to_thread(run_setup)
        
        success = await asyncio.to_thread(init_ytmusic)
        if success:
            user_info = get_user_account_info(force_refresh=True)
            return {"status": "success", "message": "Successfully synced with YouTube Music!", "user": user_info}
        else:
            if os.path.exists(AUTH_FILE):
                os.remove(AUTH_FILE)
            return {"status": "error", "message": "Failed to authenticate with copied cookies. Please make sure you are logged in on music.youtube.com."}
    except Exception as e:
        print(f"[sync_bookmark] Exception during sync: {e}")
        if os.path.exists(AUTH_FILE):
            os.remove(AUTH_FILE)
        return {"status": "error", "message": str(e)}

class LikeRequest(BaseModel):
    id: str
    action: str

@app.post("/api/like_song")
def like_song(req: LikeRequest):
    if not ytmusic:
        return {"status": "error", "message": "Not authenticated with YouTube Music"}
    try:
        status = ytmusic.rate_song(req.id, req.action)
        return {"status": "success", "result": status}
    except Exception as e:
        return {"status": "error", "message": str(e)}

@app.post("/api/unsync")
@app.post("/api/auth/logout")
def unsync_account():
    if os.path.exists(AUTH_FILE):
        try:
            os.remove(AUTH_FILE)
        except Exception:
            pass
    global ytmusic, USER_PROFILE_CACHE
    USER_PROFILE_CACHE = {"data": None, "timestamp": 0}
    init_ytmusic()
    return {"status": "success", "message": "Disconnected successfully.", "synced": False}

@app.get("/api/history")
async def get_history_feed():
    if not ytmusic or not os.path.exists(AUTH_FILE):
        return {"status": "error", "message": "Not authenticated. Sign in with YouTube Music first.", "items": []}
    
    def fetch_history():
        try:
            raw_history = ytmusic.get_history()
            items = []
            for song in raw_history:
                vid = song.get("videoId")
                if not vid:
                    continue
                title = song.get("title", "Unknown")
                artists = song.get("artists", [])
                artist = ", ".join([a.get("name", "") for a in artists]) if artists else "Unknown Artist"
                cover = ""
                if song.get("thumbnails"):
                    cover = song["thumbnails"][-1]["url"]
                items.append({
                    "id": vid,
                    "title": title,
                    "artist": artist,
                    "cover": cover,
                    "duration": song.get("duration", ""),
                    "album": song.get("album", {}).get("name", "") if isinstance(song.get("album"), dict) else "",
                    "type": "song"
                })
            return items
        except Exception as e:
            print(f"Error fetching history: {e}")
            return []

    items = await asyncio.to_thread(fetch_history)
    return {"status": "success", "items": items}

class PlaybackReportRequest(BaseModel):
    id: str
    title: Optional[str] = ""
    artist: Optional[str] = ""
    cover: Optional[str] = ""
    genre: Optional[str] = ""
    duration_seconds: Optional[int] = 0
    play_date: Optional[str] = ""

class PlaybackHeartbeatRequest(BaseModel):
    event_id: int
    delta_seconds: int

class ProfileUpdateRequest(BaseModel):
    name: Optional[str] = None
    handle: Optional[str] = None
    bio: Optional[str] = None
    theme: Optional[str] = None
    accent_hue: Optional[int] = None
    avatar_style: Optional[str] = None
    card_radius: Optional[int] = None
    goal_hours: Optional[float] = None
    goal_artists: Optional[int] = None
    goal_streak: Optional[int] = None
    genres: Optional[List[str]] = None

class HistorySyncItem(BaseModel):
    videoId: Optional[str] = ""
    id: Optional[str] = ""
    title: Optional[str] = ""
    artist: Optional[str] = ""
    cover: Optional[str] = ""
    thumbnail: Optional[str] = ""
    duration_seconds: Optional[int] = 0
    timestamp: Optional[Any] = None

class ProfileSyncHistoryRequest(BaseModel):
    items: List[HistorySyncItem] = []
    genres: Optional[List[str]] = None

def _parse_iso_date(raw: Optional[str]) -> date:
    if raw:
        try:
            return datetime.strptime(raw.strip()[:10], "%Y-%m-%d").date()
        except Exception:
            pass
    return date.today()

def _primary_artist(raw_artist: str) -> str:
    txt = (raw_artist or "").strip()
    if not txt:
        return "Unknown Artist"
    # Split common multi-artist delimiters so Top Artists stay clean
    parts = re.split(r"\s*(?:,|&|\bfeat\.?\b|\bft\.?\b|×)\s*", txt, maxsplit=1, flags=re.IGNORECASE)
    return parts[0].strip() or txt

def _serialize_profile_row(row: sqlite3.Row) -> Dict[str, Any]:
    try:
        genres = json.loads(row["genres_json"] or "[]")
        if not isinstance(genres, list):
            genres = []
    except Exception:
        genres = []
    return {
        "name": row["name"] or "Listener",
        "handle": (row["handle"] or "axio.listener").lstrip("@"),
        "bio": row["bio"] if row["bio"] is not None else "",
        "theme": row["theme"] if row["theme"] in ("auto", "light", "dark") else "dark",
        "accent_hue": int(row["accent_hue"] if row["accent_hue"] is not None else 211),
        "avatar_style": row["avatar_style"] if row["avatar_style"] in ("mono", "rings") else "mono",
        "card_radius": int(row["card_radius"] if row["card_radius"] is not None else 28),
        "goal_hours": float(row["goal_hours"] if row["goal_hours"] is not None else 17.0),
        "goal_artists": int(row["goal_artists"] if row["goal_artists"] is not None else 20),
        "goal_streak": int(row["goal_streak"] if row["goal_streak"] is not None else 50),
        "genres": [str(g).strip() for g in genres if str(g).strip()][:12],
    }

def _compute_streaks(active_dates: List[date], today_dt: date) -> Dict[str, int]:
    if not active_dates:
        return {"current": 0, "longest": 0}
    uniq = sorted(set(active_dates))
    date_set = set(uniq)
    longest = 0
    run = 0
    prev = None
    for d in uniq:
        if prev is not None and (d - prev).days == 1:
            run += 1
        else:
            run = 1
        if run > longest:
            longest = run
        prev = d
    # Current streak stays alive if user played today OR yesterday
    anchor = today_dt if today_dt in date_set else (today_dt - timedelta(days=1) if (today_dt - timedelta(days=1)) in date_set else None)
    current = 0
    if anchor:
        cur = anchor
        while cur in date_set:
            current += 1
            cur -= timedelta(days=1)
    return {"current": current, "longest": longest}

def _compute_profile_stats(conn: sqlite3.Connection, profile: Dict[str, Any], today_dt: date) -> Dict[str, Any]:
    cur = conn.cursor()
    rows = cur.execute(
        "SELECT video_id, title, artist, cover, genre, duration_seconds, listened_seconds, play_date FROM listening_events"
    ).fetchall()

    total_plays = len(rows)
    total_seconds = 0
    week_seconds = 0
    year_seconds = 0
    week_start = today_dt - timedelta(days=today_dt.weekday())  # Monday of current week
    rolling_7_start = today_dt - timedelta(days=6)
    year_start = today_dt - timedelta(days=364)

    all_artists: Dict[str, Dict[str, Any]] = {}
    week_artists_set = set()
    track_counts: Dict[str, Dict[str, Any]] = {}
    date_seconds: Dict[str, int] = {}
    active_dates: List[date] = []
    genre_counts: Dict[str, int] = {}

    for r in rows:
        vid = (r["video_id"] or "").strip()
        title = (r["title"] or "").strip()
        raw_artist = (r["artist"] or "").strip()
        cover = (r["cover"] or "").strip()
        genre = (r["genre"] or "").strip()
        secs = int(r["listened_seconds"] or 0)
        # Fallback: if a play has no heartbeat seconds yet, don't fake hours beyond 0
        # unless duration was explicitly recorded for history imports.
        pdate = _parse_iso_date(r["play_date"])
        pdate_str = pdate.isoformat()

        total_seconds += secs
        date_seconds[pdate_str] = date_seconds.get(pdate_str, 0) + secs
        active_dates.append(pdate)

        if pdate >= rolling_7_start and pdate <= today_dt:
            week_seconds += secs
        if pdate >= year_start and pdate <= today_dt:
            year_seconds += secs

        p_artist = _primary_artist(raw_artist)
        a_key = p_artist.lower()
        if p_artist and a_key != "unknown artist":
            entry = all_artists.get(a_key)
            if not entry:
                entry = {"name": p_artist, "plays": 0, "seconds": 0}
                all_artists[a_key] = entry
            entry["plays"] += 1
            entry["seconds"] += secs
            if pdate >= rolling_7_start and pdate <= today_dt:
                week_artists_set.add(a_key)

        if vid or title:
            t_key = vid or f"{title.lower()}::{a_key}"
            t_entry = track_counts.get(t_key)
            if not t_entry:
                t_entry = {
                    "video_id": vid,
                    "title": title or "Untitled",
                    "artist": raw_artist or p_artist,
                    "cover": cover,
                    "plays": 0,
                    "seconds": 0,
                }
                track_counts[t_key] = t_entry
            t_entry["plays"] += 1
            t_entry["seconds"] += secs
            if not t_entry["cover"] and cover:
                t_entry["cover"] = cover
            if (not t_entry["title"] or t_entry["title"] == "Untitled") and title:
                t_entry["title"] = title

        if genre:
            g_label = genre.strip()
            genre_counts[g_label] = genre_counts.get(g_label, 0) + 1

    streaks = _compute_streaks(active_dates, today_dt)
    top_artists = sorted(
        all_artists.values(),
        key=lambda x: (x["plays"], x["seconds"]),
        reverse=True
    )[:6]
    most_played = max(
        track_counts.values(),
        key=lambda x: (x["plays"], x["seconds"]),
        default=None
    )

    # Daily bars for Mon..Sun of current week
    day_labels = ["M", "T", "W", "T", "F", "S", "S"]
    daily_raw = []
    for i in range(7):
        d = week_start + timedelta(days=i)
        ds = d.isoformat()
        daily_raw.append({"label": day_labels[i], "date": ds, "seconds": date_seconds.get(ds, 0)})
    max_day_secs = max((item["seconds"] for item in daily_raw), default=0)
    daily_bars = []
    for item in daily_raw:
        pct = round((item["seconds"] / max_day_secs) * 100) if max_day_secs > 0 else 0
        daily_bars.append({
            "label": item["label"],
            "date": item["date"],
            "seconds": item["seconds"],
            "minutes": round(item["seconds"] / 60, 1),
            "pct": pct,
            "is_max": max_day_secs > 0 and item["seconds"] == max_day_secs,
        })

    heatmap = {k: round(v / 3600, 2) for k, v in date_seconds.items() if v > 0}
    sound_tags = [k for k, _ in sorted(genre_counts.items(), key=lambda kv: kv[1], reverse=True)[:8]]
    if not sound_tags:
        sound_tags = list(profile.get("genres") or [])

    return {
        "total_plays": total_plays,
        "unique_artists": len(all_artists),
        "total_hours": round(total_seconds / 3600, 1),
        "week_hours": round(week_seconds / 3600, 1),
        "week_artists": len(week_artists_set),
        "year_hours": round(year_seconds / 3600, 1),
        "current_streak": streaks["current"],
        "longest_streak": streaks["longest"],
        "most_played": most_played,
        "top_artists": top_artists,
        "daily_bars": daily_bars,
        "heatmap": heatmap,
        "sound_tags": sound_tags,
    }

@app.post("/api/playback/report")
async def report_playback(req: PlaybackReportRequest):
    event_id = None
    vid = (req.id or "").strip()
    if vid:
        pdate = _parse_iso_date(req.play_date).isoformat()
        try:
            conn = get_db()
            c = conn.cursor()
            c.execute(
                '''INSERT INTO listening_events (video_id, title, artist, cover, genre, duration_seconds, listened_seconds, play_date)
                   VALUES (?, ?, ?, ?, ?, ?, 0, ?)''',
                (
                    vid,
                    (req.title or "")[:200],
                    (req.artist or "")[:200],
                    (req.cover or "")[:500],
                    (req.genre or "")[:60],
                    max(0, min(int(req.duration_seconds or 0), 7200)),
                    pdate,
                ),
            )
            event_id = c.lastrowid
            conn.commit()
            conn.close()
        except Exception:
            event_id = None

    if vid and ytmusic and os.path.exists(AUTH_FILE):
        def do_report():
            try:
                song = ytmusic.get_song(vid)
                if song and "playbackTracking" in song:
                    ytmusic.add_history_item(song)
                    return True
            except Exception:
                pass
            return False
        asyncio.create_task(asyncio.to_thread(do_report))

    return {"status": "reported", "event_id": event_id}

@app.post("/api/playback/heartbeat")
async def playback_heartbeat(req: PlaybackHeartbeatRequest):
    delta = max(0, min(int(req.delta_seconds or 0), 300))
    if not req.event_id or delta <= 0:
        return {"status": "ignored"}
    try:
        conn = get_db()
        conn.execute(
            "UPDATE listening_events SET listened_seconds = listened_seconds + ? WHERE id = ?",
            (delta, int(req.event_id)),
        )
        conn.commit()
        conn.close()
        return {"status": "ok", "added": delta}
    except Exception as e:
        return {"status": "error", "message": str(e)}

@app.get("/api/profile")
async def get_profile_data(tz_date: str = ""):
    today_dt = _parse_iso_date(tz_date)
    conn = get_db()
    try:
        row = conn.execute("SELECT * FROM user_profile WHERE id = 1").fetchone()
        if not row:
            conn.execute("INSERT OR IGNORE INTO user_profile (id) VALUES (1)")
            conn.commit()
            row = conn.execute("SELECT * FROM user_profile WHERE id = 1").fetchone()
        profile = _serialize_profile_row(row)
        stats = _compute_profile_stats(conn, profile, today_dt)
        return {"status": "success", "profile": profile, "stats": stats}
    finally:
        conn.close()

@app.put("/api/profile")
async def update_profile_data(req: ProfileUpdateRequest):
    conn = get_db()
    try:
        row = conn.execute("SELECT * FROM user_profile WHERE id = 1").fetchone()
        current = _serialize_profile_row(row) if row else {
            "name": "Listener", "handle": "axio.listener", "bio": "Lyrics first. Genres never.",
            "theme": "dark", "accent_hue": 211, "avatar_style": "mono", "card_radius": 28,
            "goal_hours": 17.0, "goal_artists": 20, "goal_streak": 50, "genres": [],
        }
        name = (req.name if req.name is not None else current["name"]).strip()[:60] or "Listener"
        handle = (req.handle if req.handle is not None else current["handle"]).strip().lstrip("@")[:40] or "axio.listener"
        bio = (req.bio if req.bio is not None else current["bio"]).strip()[:180]
        theme = req.theme if req.theme in ("auto", "light", "dark") else current["theme"]
        accent_hue = max(0, min(360, int(req.accent_hue if req.accent_hue is not None else current["accent_hue"])))
        avatar_style = req.avatar_style if req.avatar_style in ("mono", "rings") else current["avatar_style"]
        card_radius = max(8, min(44, int(req.card_radius if req.card_radius is not None else current["card_radius"])))
        goal_hours = max(1.0, min(168.0, float(req.goal_hours if req.goal_hours is not None else current["goal_hours"])))
        goal_artists = max(1, min(500, int(req.goal_artists if req.goal_artists is not None else current["goal_artists"])))
        goal_streak = max(1, min(365, int(req.goal_streak if req.goal_streak is not None else current["goal_streak"])))
        genres_list = (
            [str(g).strip()[:32] for g in req.genres if str(g).strip()][:12]
            if req.genres is not None
            else current["genres"]
        )
        conn.execute(
            '''UPDATE user_profile
               SET name=?, handle=?, bio=?, theme=?, accent_hue=?, avatar_style=?, card_radius=?,
                   goal_hours=?, goal_artists=?, goal_streak=?, genres_json=?, updated_at=CURRENT_TIMESTAMP
               WHERE id = 1''',
            (
                name, handle, bio, theme, accent_hue, avatar_style, card_radius,
                goal_hours, goal_artists, goal_streak, json.dumps(genres_list),
            ),
        )
        conn.commit()
        updated_row = conn.execute("SELECT * FROM user_profile WHERE id = 1").fetchone()
        profile = _serialize_profile_row(updated_row)
        stats = _compute_profile_stats(conn, profile, date.today())
        return {"status": "success", "profile": profile, "stats": stats}
    finally:
        conn.close()

@app.post("/api/profile/sync-history")
async def sync_profile_history(req: ProfileSyncHistoryRequest):
    conn = get_db()
    inserted = 0
    try:
        cur = conn.cursor()
        existing_pairs = set(
            (r[0], r[1]) for r in cur.execute("SELECT video_id, play_date FROM listening_events").fetchall()
        )
        for item in (req.items or [])[:250]:
            vid = (item.videoId or item.id or "").strip()
            title = (item.title or "").strip()
            if not vid and not title:
                continue
            vid_key = vid or hashlib.md5(title.encode("utf-8", "ignore")).hexdigest()[:11]
            # Parse optional timestamp (ms or s epoch or ISO date)
            pdate_obj = date.today()
            ts = item.timestamp
            if ts:
                try:
                    if isinstance(ts, (int, float)):
                        sec_ts = ts / 1000.0 if ts > 1e12 else float(ts)
                        pdate_obj = datetime.fromtimestamp(sec_ts).date()
                    elif isinstance(ts, str):
                        pdate_obj = _parse_iso_date(ts)
                except Exception:
                    pdate_obj = date.today()
            pdate_str = pdate_obj.isoformat()
            if (vid_key, pdate_str) in existing_pairs:
                continue
            existing_pairs.add((vid_key, pdate_str))
            est_dur = max(0, min(int(item.duration_seconds or 0), 3600))
            cur.execute(
                '''INSERT INTO listening_events (video_id, title, artist, cover, genre, duration_seconds, listened_seconds, play_date)
                   VALUES (?, ?, ?, ?, '', ?, ?, ?)''',
                (
                    vid_key,
                    title[:200],
                    (item.artist or "")[:200],
                    (item.cover or item.thumbnail or "")[:500],
                    est_dur,
                    est_dur,
                    pdate_str,
                ),
            )
            inserted += 1

        if req.genres:
            row = cur.execute("SELECT genres_json FROM user_profile WHERE id = 1").fetchone()
            existing_genres = json.loads((row[0] if row else "[]") or "[]")
            if not existing_genres:
                cleaned = [str(g).strip()[:32] for g in req.genres if str(g).strip()][:12]
                cur.execute("UPDATE user_profile SET genres_json = ? WHERE id = 1", (json.dumps(cleaned),))

        conn.commit()
        return {"status": "success", "inserted": inserted}
    finally:
        conn.close()

@app.get("/api/library/yt_playlists")
async def get_yt_playlists():
    if not ytmusic or not os.path.exists(AUTH_FILE):
        return {"status": "error", "message": "Not authenticated", "playlists": []}
    
    def fetch():
        try:
            raw = ytmusic.get_library_playlists(limit=50)
            playlists = []
            for p in raw:
                p_id = p.get("playlistId")
                if not p_id:
                    continue
                title = p.get("title", "Untitled Playlist")
                cover = p["thumbnails"][-1]["url"] if p.get("thumbnails") else ""
                count = p.get("count", 0)
                playlists.append({
                    "id": p_id,
                    "title": title,
                    "cover": cover,
                    "trackCount": count
                })
            return playlists
        except Exception as e:
            print(f"Error fetching user playlists: {e}")
            return []

    playlists = await asyncio.to_thread(fetch)
    return {"status": "success", "playlists": playlists}

@app.get("/api/library/yt_playlist/{playlist_id}")
async def get_yt_playlist_tracks(playlist_id: str):
    if not ytmusic or not os.path.exists(AUTH_FILE):
        return {"status": "error", "message": "Not authenticated", "tracks": []}
    clean_pl_id = playlist_id[2:] if playlist_id.startswith("VL") else playlist_id

    def fetch():
        try:
            pl_data = ytmusic.get_playlist(clean_pl_id, limit=300)
            tracks = []
            for t in pl_data.get("tracks", []):
                vid = t.get("videoId")
                if not vid:
                    continue
                title = t.get("title", "Unknown")
                artist = ", ".join([a.get("name", "") for a in t.get("artists", [])]) if t.get("artists") else "Unknown"
                cover = t["thumbnails"][-1]["url"] if t.get("thumbnails") else ""
                duration = t.get("duration", "")
                tracks.append({
                    "id": vid,
                    "title": title,
                    "artist": artist,
                    "cover": cover,
                    "duration": duration,
                    "album": t.get("album", {}).get("name", "") if isinstance(t.get("album"), dict) else ""
                })
            return {
                "title": pl_data.get("title", "Playlist"),
                "description": pl_data.get("description", ""),
                "cover": pl_data.get("thumbnails", [{}])[-1].get("url", ""),
                "trackCount": pl_data.get("trackCount", len(tracks)),
                "tracks": tracks
            }
        except Exception as e:
            print(f"Error fetching playlist {playlist_id}: {e}")
            return None

    result = await asyncio.to_thread(fetch)
    if result:
        return {"status": "success", **result}
    return {"status": "error", "message": "Could not load playlist."}

def _build_download_ydl_opts() -> Dict[str, Any]:
    opts: Dict[str, Any] = {
        'format': 'bestaudio[ext=m4a]/bestaudio[ext=webm]/bestaudio/best',
        'quiet': True,
        'no_warnings': True,
        'nocheckcertificate': True,
        'socket_timeout': 8,
        'extractor_args': {'youtube': {'player_client': ['android', 'web']}},
    }
    try:
        if os.path.exists(AUTH_FILE):
            with open(AUTH_FILE, "r", encoding="utf-8") as f:
                cookie_str = json.load(f).get("Cookie", "")
                if cookie_str:
                    opts['http_headers'] = {'Cookie': cookie_str}
    except Exception:
        pass
    return opts


async def _resolve_download_target(id: str):
    now = time.time()
    cached = STREAM_CACHE.get(id)
    if cached and (now - cached.get("cached_at", 0)) < STREAM_CACHE_TTL and cached.get("url"):
        return cached["url"], cached.get("format_note") or "m4a"
    ydl_opts = _build_download_ydl_opts()
    def get_info():
        with yt_dlp.YoutubeDL(ydl_opts) as ydl:
            return ydl.extract_info(f"https://www.youtube.com/watch?v={id}", download=False)
    info = await asyncio.to_thread(get_info)
    if not info or not info.get("url"):
        raise HTTPException(status_code=404, detail="URL not found")
    ext = info.get("ext") or "m4a"
    return info["url"], ext


async def _open_download_stream(stream_url: str, safe_title: str, ext: str):
    headers = {
        "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36"
    }
    req = _STREAM_CLIENT.build_request("GET", stream_url, headers=headers)
    r = await _STREAM_CLIENT.send(req, stream=True)
    if r.status_code >= 400:
        await r.aclose()
        raise HTTPException(status_code=502, detail=f"Upstream media returned {r.status_code}")

    content_type = f"audio/{'mp4' if ext == 'm4a' else ext}"
    resp_headers: Dict[str, str] = {
        "Content-Disposition": f"attachment; filename*=UTF-8''{urllib.parse.quote(f'{safe_title}.{ext}')}",
    }
    for k, v in r.headers.items():
        if k.lower() == "content-length":
            resp_headers["Content-Length"] = v
        elif k.lower() == "content-type" and v:
            content_type = v

    async def fetch_and_stream():
        try:
            async for chunk in r.aiter_bytes(chunk_size=65536):
                yield chunk
        except (asyncio.CancelledError, httpx.RemoteProtocolError, httpx.LocalProtocolError, httpx.ReadTimeout, httpx.ReadError):
            pass
        finally:
            try:
                await r.aclose()
            except Exception:
                pass

    return StreamingResponse(fetch_and_stream(), media_type=content_type, headers=resp_headers)


@app.get("/api/download")
async def download_song(id: str, title: str = "AxioTune_Track"):
    try:
        stream_url, ext = await _resolve_download_target(id)
    except HTTPException:
        raise
    except Exception:
        raise HTTPException(status_code=500, detail="Failed to extract stream")
    safe_title = "".join(c for c in title if c.isalnum() or c in " _-").strip() or "AxioTune_Track"
    return await _open_download_stream(stream_url, safe_title, ext)

class DBSong(BaseModel):
    video_id: Optional[str] = ""
    title: Optional[str] = ""
    artist: Optional[str] = ""
    cover: Optional[str] = ""

class DBPlaylist(BaseModel):
    name: str

@app.get("/api/library/likes")
def get_likes():
    conn = get_db()
    likes = conn.execute("SELECT * FROM liked_songs ORDER BY timestamp DESC").fetchall()
    conn.close()
    return {"status": "success", "results": [dict(l) for l in likes]}

@app.post("/api/library/likes/toggle")
def toggle_like(song: DBSong):
    conn = get_db()
    vid = (song.video_id or "").strip()
    title = (song.title or "").strip()
    artist = (song.artist or "").strip()
    exists = None
    if vid:
        exists = conn.execute("SELECT video_id FROM liked_songs WHERE video_id = ?", (vid,)).fetchone()
    if not exists and title:
        exists = conn.execute(
            "SELECT video_id FROM liked_songs WHERE LOWER(title) = LOWER(?) AND (? = '' OR LOWER(artist) = LOWER(?))",
            (title, artist, artist),
        ).fetchone()
    if exists:
        if vid:
            conn.execute("DELETE FROM liked_songs WHERE video_id = ?", (vid,))
        if title:
            conn.execute(
                "DELETE FROM liked_songs WHERE LOWER(title) = LOWER(?) AND (? = '' OR LOWER(artist) = LOWER(?))",
                (title, artist, artist),
            )
        action = "removed"
    else:
        conn.execute(
            "INSERT OR REPLACE INTO liked_songs (video_id, title, artist, cover) VALUES (?, ?, ?, ?)",
            (vid or f"title:{title.lower()}", title, artist, song.cover or ""),
        )
        action = "added"
    conn.commit()
    conn.close()
    return {"status": "success", "action": action}

@app.get("/api/library/playlists")
def get_playlists():
    conn = get_db()
    pl_rows = conn.execute("SELECT * FROM playlists ORDER BY timestamp DESC").fetchall()
    track_rows = conn.execute("SELECT * FROM playlist_tracks ORDER BY playlist_id ASC, position ASC").fetchall()
    conn.close()

    tracks_by_pl: Dict[Any, List[Dict[str, Any]]] = {}
    for t in track_rows:
        tracks_by_pl.setdefault(t['playlist_id'], []).append({
            "id": t['video_id'],
            "videoId": t['video_id'],
            "title": t['title'],
            "artist": t['artist'],
            "cover": t['cover'],
            "query": f"{t['title']} {t['artist']}",
        })

    playlists = []
    for row in pl_rows:
        pl = dict(row)
        pl['songs'] = tracks_by_pl.get(pl['id'], [])
        playlists.append(pl)
    return {"status": "success", "playlists": playlists}

@app.post("/api/library/playlists")
def create_playlist(pl: DBPlaylist):
    name = (pl.name or "").strip()
    if not name:
        return {"status": "error", "message": "Playlist name is required"}
    conn = get_db()
    existing = conn.execute("SELECT id, name FROM playlists WHERE LOWER(name) = LOWER(?)", (name,)).fetchone()
    if existing:
        conn.close()
        return {"status": "success", "id": existing['id'], "name": existing['name']}
    cursor = conn.cursor()
    cursor.execute("INSERT INTO playlists (name) VALUES (?)", (name,))
    conn.commit()
    pl_id = cursor.lastrowid
    conn.close()
    return {"status": "success", "id": pl_id, "name": name}

@app.put("/api/library/playlists/{pl_id}")
def update_playlist(pl_id: int, pl: DBPlaylist):
    conn = get_db()
    conn.execute("UPDATE playlists SET name = ? WHERE id = ?", (pl.name, pl_id))
    conn.commit()
    conn.close()
    return {"status": "success", "id": pl_id, "name": pl.name}

@app.delete("/api/library/playlists/{pl_id}")
def delete_playlist(pl_id: int):
    conn = get_db()
    conn.execute("DELETE FROM playlists WHERE id = ?", (pl_id,))
    conn.execute("DELETE FROM playlist_tracks WHERE playlist_id = ?", (pl_id,))
    conn.commit()
    conn.close()
    return {"status": "success"}

@app.post("/api/library/playlists/{pl_id}/tracks")
def add_playlist_track(pl_id: int, song: DBSong):
    conn = get_db()
    pl = conn.execute("SELECT id FROM playlists WHERE id = ?", (pl_id,)).fetchone()
    if not pl:
        conn.close()
        raise HTTPException(status_code=404, detail="Playlist not found")

    vid = song.video_id or ""
    title = song.title or "Unknown Title"
    artist = song.artist or "Unknown Artist"
    cover = song.cover or ""

    exists = conn.execute("SELECT video_id FROM playlist_tracks WHERE playlist_id = ? AND video_id = ?", (pl_id, vid)).fetchone()
    if exists:
        conn.close()
        return {"status": "exists", "playlist_id": pl_id}
        
    pos_row = conn.execute("SELECT MAX(position) as m FROM playlist_tracks WHERE playlist_id = ?", (pl_id,)).fetchone()
    pos = 0 if (pos_row is None or pos_row['m'] is None) else pos_row['m'] + 1
    conn.execute("INSERT INTO playlist_tracks (playlist_id, video_id, title, artist, cover, position) VALUES (?, ?, ?, ?, ?, ?)",
                 (pl_id, vid, title, artist, cover, pos))
    conn.commit()
    conn.close()
    return {"status": "success", "playlist_id": pl_id}

@app.delete("/api/library/playlists/{pl_id}/tracks/{video_id}")
def remove_playlist_track(pl_id: int, video_id: str):
    conn = get_db()
    conn.execute("DELETE FROM playlist_tracks WHERE playlist_id = ? AND video_id = ?", (pl_id, video_id))
    conn.commit()
    conn.close()
    return {"status": "success"}


class PlaylistImportRequest(BaseModel):
    url: str
    name: Optional[str] = None


_IMPORT_HTTP_HEADERS = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36",
    "Accept-Language": "en-US,en;q=0.9",
}


def _detect_playlist_platform(raw_url: str) -> str:
    low = (raw_url or "").strip().lower()
    if any(h in low for h in ("youtube.com", "youtu.be", "music.youtube.com")):
        return "youtube"
    if any(h in low for h in ("spotify.com", "spotify.link", "spotify:")):
        return "spotify"
    if "music.apple.com" in low:
        return "apple"
    if "soundcloud.com" in low:
        return "soundcloud"
    if any(h in low for h in ("jiosaavn.com", "saavn.com")):
        return "jiosaavn"
    return "generic"


async def _expand_short_url(url: str) -> str:
    try:
        resp = await _COVER_CLIENT.get(url, headers=_IMPORT_HTTP_HEADERS, timeout=8.0, follow_redirects=True)
        return str(resp.url)
    except Exception:
        return url


def _extract_yt_playlist_tracks(pl_id: str) -> tuple[str, List[Dict[str, Any]]]:
    if not ytmusic:
        raise HTTPException(status_code=503, detail="YouTube Music engine is not initialized.")
    pl = ytmusic.get_playlist(pl_id, limit=150)
    pl_title = (pl.get("title") or "Imported YouTube Playlist").strip()
    tracks: List[Dict[str, Any]] = []
    for t in (pl.get("tracks") or [])[:120]:
        vid = t.get("videoId")
        if not vid:
            continue
        artists = ", ".join(a.get("name", "") for a in (t.get("artists") or []) if a.get("name")) or "Unknown Artist"
        thumbs = t.get("thumbnails") or []
        cover = thumbs[-1].get("url", "") if thumbs else ""
        tracks.append({
            "id": vid,
            "videoId": vid,
            "title": (t.get("title") or "Unknown Title").strip(),
            "artist": artists,
            "cover": cover,
            "query": f"{t.get('title', '')} {artists}".strip(),
        })
    return pl_title, tracks


async def _extract_spotify_tracks(url: str) -> tuple[str, List[Dict[str, str]]]:
    if "spotify.link" in url.lower() or "spoti.fi" in url.lower():
        url = await _expand_short_url(url)
    m = re.search(r"spotify\.com/(?:intl-[a-z]{2}/)?(playlist|album)/([A-Za-z0-9]+)", url)
    if not m:
        raise HTTPException(status_code=400, detail="Unsupported Spotify link. Paste a public playlist or album URL.")
    kind, item_id = m.group(1), m.group(2)
    embed_url = f"https://open.spotify.com/embed/{kind}/{item_id}"
    resp = await _COVER_CLIENT.get(embed_url, headers=_IMPORT_HTTP_HEADERS, timeout=10.0, follow_redirects=True)
    if resp.status_code != 200:
        raise HTTPException(status_code=502, detail="Could not reach Spotify playlist page.")
    next_m = re.search(r'<script[^>]*id="__NEXT_DATA__"[^>]*>(.*?)</script>', resp.text, re.S)
    if not next_m:
        raise HTTPException(status_code=422, detail="Spotify playlist is private or unavailable.")
    payload = json.loads(next_m.group(1))
    entity = (
        payload.get("props", {})
        .get("pageProps", {})
        .get("state", {})
        .get("data", {})
        .get("entity", {})
    )
    pl_title = (entity.get("name") or entity.get("title") or "Imported Spotify Playlist").strip()
    raw_list = entity.get("trackList") or []
    tracks: List[Dict[str, str]] = []
    for item in raw_list[:100]:
        title = (item.get("title") or "").strip()
        artist = (item.get("subtitle") or "").strip()
        if title:
            tracks.append({"title": title, "artist": artist or "Unknown Artist"})
    return pl_title, tracks


async def _extract_apple_music_tracks(url: str) -> tuple[str, List[Dict[str, str]]]:
    m = re.search(r"music\.apple\.com/([a-z]{2})/(playlist|album)/[^/]+/([a-zA-Z0-9.\-]+)", url)
    if not m:
        raise HTTPException(status_code=400, detail="Unsupported Apple Music link. Paste a playlist or album URL.")
    storefront, kind, item_id = m.group(1), m.group(2), m.group(3)
    token = await _get_apple_music_web_token()
    if token:
        data = await _am_catalog_get(f"/v1/catalog/{storefront}/{kind}s/{item_id}", {"include": "tracks"}, token)
        if data and data.get("data"):
            node = data["data"][0]
            attrs = node.get("attributes") or {}
            pl_title = (attrs.get("name") or "Imported Apple Music Playlist").strip()
            rel_tracks = (node.get("relationships") or {}).get("tracks", {}).get("data") or []
            tracks: List[Dict[str, str]] = []
            for tr in rel_tracks[:100]:
                ta = tr.get("attributes") or {}
                title = (ta.get("name") or "").strip()
                artist = (ta.get("artistName") or "").strip()
                if title:
                    tracks.append({"title": title, "artist": artist or "Unknown Artist"})
            if tracks:
                return pl_title, tracks

    resp = await _COVER_CLIENT.get(url, headers=_IMPORT_HTTP_HEADERS, timeout=10.0, follow_redirects=True)
    if resp.status_code != 200:
        raise HTTPException(status_code=422, detail="Could not fetch Apple Music playlist.")
    return _extract_jsonld_tracks(resp.text, "Imported Apple Music Playlist")


async def _extract_soundcloud_tracks(url: str) -> tuple[str, List[Dict[str, str]]]:
    if "on.soundcloud.com" in url.lower():
        url = await _expand_short_url(url)
    resp = await _COVER_CLIENT.get(url, headers=_IMPORT_HTTP_HEADERS, timeout=10.0, follow_redirects=True)
    if resp.status_code != 200:
        raise HTTPException(status_code=502, detail="Could not fetch SoundCloud playlist.")
    hyd_m = re.search(r"window\.__sc_hydration\s*=\s*(\[.*?\]);\s*</script>", resp.text, re.S)
    if hyd_m:
        try:
            blocks = json.loads(hyd_m.group(1))
            for blk in blocks:
                if blk.get("hydratable") == "playlist":
                    pdata = blk.get("data") or {}
                    pl_title = (pdata.get("title") or "Imported SoundCloud Set").strip()
                    tracks: List[Dict[str, str]] = []
                    for tr in (pdata.get("tracks") or [])[:100]:
                        title = (tr.get("title") or "").strip()
                        artist = ((tr.get("user") or {}).get("username") or "").strip()
                        if title:
                            tracks.append({"title": title, "artist": artist or "SoundCloud Artist"})
                    if tracks:
                        return pl_title, tracks
        except Exception:
            pass
    return _extract_jsonld_tracks(resp.text, "Imported SoundCloud Set")


async def _extract_jiosaavn_tracks(url: str) -> tuple[str, List[Dict[str, str]]]:
    parsed = urllib.parse.urlparse(url)
    parts = [p for p in parsed.path.split("/") if p]
    if len(parts) >= 2:
        token = parts[-1]
        kind = "album" if "album" in parts else "playlist"
        api_url = f"https://www.jiosaavn.com/api.php?__call=webapi.get&token={urllib.parse.quote(token)}&type={kind}&_format=json&_marker=0"
        resp = await _COVER_CLIENT.get(api_url, headers=_IMPORT_HTTP_HEADERS, timeout=10.0)
        if resp.status_code == 200:
            try:
                data = resp.json()
                pl_title = (data.get("listname") or data.get("title") or "Imported JioSaavn Playlist").strip()
                raw_songs = data.get("songs") or data.get("list") or []
                tracks: List[Dict[str, str]] = []
                for s in raw_songs[:100]:
                    title = (s.get("song") or s.get("title") or "").strip()
                    artist = (s.get("primary_artists") or s.get("singers") or "").strip()
                    if title:
                        tracks.append({"title": title, "artist": artist or "Unknown Artist"})
                if tracks:
                    return pl_title, tracks
            except Exception:
                pass
    resp = await _COVER_CLIENT.get(url, headers=_IMPORT_HTTP_HEADERS, timeout=10.0, follow_redirects=True)
    return _extract_jsonld_tracks(resp.text if resp.status_code == 200 else "", "Imported JioSaavn Playlist")


def _extract_jsonld_tracks(html_text: str, fallback_title: str) -> tuple[str, List[Dict[str, str]]]:
    import html as html_lib
    pl_title = fallback_title
    tracks: List[Dict[str, str]] = []
    for raw_json in re.findall(r'<script[^>]*type=["\']application/ld\+json["\'][^>]*>(.*?)</script>', html_text, re.S | re.I):
        try:
            obj = json.loads(raw_json.strip())
        except Exception:
            continue
        nodes = obj if isinstance(obj, list) else [obj]
        for node in nodes:
            if not isinstance(node, dict):
                continue
            if node.get("name") and pl_title == fallback_title:
                pl_title = html_lib.unescape(str(node["name"])).strip()
            raw_items = node.get("track") or node.get("tracks") or node.get("itemListElement") or []
            if isinstance(raw_items, dict):
                raw_items = raw_items.get("itemListElement") or []
            for entry in raw_items[:100]:
                item = entry.get("item", entry) if isinstance(entry, dict) else None
                if not isinstance(item, dict):
                    continue
                title = html_lib.unescape(str(item.get("name") or "")).strip()
                by_artist = item.get("byArtist") or item.get("author") or {}
                if isinstance(by_artist, list) and by_artist:
                    by_artist = by_artist[0]
                artist = html_lib.unescape(str(by_artist.get("name") if isinstance(by_artist, dict) else by_artist or "")).strip()
                if title:
                    tracks.append({"title": title, "artist": artist or "Unknown Artist"})
            if tracks:
                return pl_title, tracks
    return pl_title, tracks


async def _extract_generic_tracks(url: str) -> tuple[str, List[Dict[str, str]]]:
    resp = await _COVER_CLIENT.get(url, headers=_IMPORT_HTTP_HEADERS, timeout=10.0, follow_redirects=True)
    if resp.status_code != 200:
        raise HTTPException(status_code=422, detail="Unable to reach the provided playlist URL.")
    text = resp.text or ""
    if "#EXTM3U" in text or "#EXTINF:" in text:
        tracks: List[Dict[str, str]] = []
        for m in re.finditer(r"#EXTINF:[^,]*,(.+)", text):
            raw = m.group(1).strip()
            if " - " in raw:
                artist, title = raw.split(" - ", 1)
            else:
                artist, title = "Unknown Artist", raw
            if title.strip():
                tracks.append({"title": title.strip(), "artist": artist.strip()})
        return "Imported M3U Playlist", tracks[:100]
    return _extract_jsonld_tracks(text, "Imported Playlist")


async def _resolve_imported_tracks_fast(raw_tracks: List[Dict[str, str]]) -> List[Dict[str, Any]]:
    if not ytmusic:
        raise HTTPException(status_code=503, detail="YouTube Music engine is not initialized.")
    sem = asyncio.Semaphore(10)

    async def _match_one(item: Dict[str, str]) -> Optional[Dict[str, Any]]:
        title = (item.get("title") or "").strip()
        artist = (item.get("artist") or "").strip()
        if not title:
            return None
        query = f"{title} {artist}".strip() if artist and artist != "Unknown Artist" else title
        async with sem:
            try:
                hits = await asyncio.to_thread(ytmusic.search, query, "songs", None, 1)
                if not hits:
                    hits = await asyncio.to_thread(ytmusic.search, query, None, None, 1)
            except Exception:
                hits = []
        if not hits:
            return None
        hit = hits[0]
        vid = hit.get("videoId")
        if not vid:
            return None
        thumbs = hit.get("thumbnails") or []
        cover = thumbs[-1].get("url", "") if thumbs else ""
        hit_artists = ", ".join(a.get("name", "") for a in (hit.get("artists") or []) if a.get("name"))
        return {
            "id": vid,
            "videoId": vid,
            "title": hit.get("title") or title,
            "artist": hit_artists or artist or "Unknown Artist",
            "cover": cover,
            "query": f"{hit.get('title') or title} {hit_artists or artist}".strip(),
        }

    results = await asyncio.gather(*(_match_one(t) for t in raw_tracks[:100]), return_exceptions=True)
    resolved: List[Dict[str, Any]] = []
    seen_ids = set()
    for res in results:
        if isinstance(res, dict) and res.get("videoId") and res["videoId"] not in seen_ids:
            seen_ids.add(res["videoId"])
            resolved.append(res)
    return resolved


class ArtistAvatarsRequest(BaseModel):
    names: List[str]


_ARTIST_AVATAR_CACHE: Dict[str, str] = {}


@app.post("/api/artist/avatars")
async def get_artist_avatars(req: ArtistAvatarsRequest):
    if not ytmusic:
        return {"status": "success", "avatars": {}}
    unique_names = []
    seen = set()
    for raw in (req.names or [])[:24]:
        clean = (raw or "").strip()
        if clean and clean.lower() not in seen:
            seen.add(clean.lower())
            unique_names.append(clean)

    avatars: Dict[str, str] = {}
    to_fetch: List[str] = []
    for name in unique_names:
        cached = _ARTIST_AVATAR_CACHE.get(name.lower())
        if cached:
            avatars[name] = cached
        else:
            to_fetch.append(name)

    if to_fetch:
        sem = asyncio.Semaphore(8)

        async def _fetch_one(artist_name: str):
            async with sem:
                try:
                    hits = await asyncio.to_thread(ytmusic.search, artist_name, "artists", None, 1)
                except Exception:
                    hits = []
            if hits:
                thumbs = hits[0].get("thumbnails") or []
                if thumbs:
                    url = thumbs[-1].get("url", "")
                    if url:
                        url = re.sub(r"=w\d+-h\d+[^=]*$", "=w544-h544-p-l90-rj", url)
                        _ARTIST_AVATAR_CACHE[artist_name.lower()] = url
                        avatars[artist_name] = url

        await asyncio.gather(*(_fetch_one(n) for n in to_fetch), return_exceptions=True)

    return {"status": "success", "avatars": avatars}


@app.post("/api/library/playlists/import")
async def import_playlist_from_url(req: PlaylistImportRequest):
    url = (req.url or "").strip()
    if not url or not re.match(r"^https?://", url, re.I):
        raise HTTPException(status_code=400, detail="Please paste a valid http(s) playlist link.")

    platform = _detect_playlist_platform(url)
    direct_tracks: List[Dict[str, Any]] = []
    raw_tracks: List[Dict[str, str]] = []
    extracted_title = "Imported Playlist"

    if platform == "youtube":
        parsed = urllib.parse.urlparse(url)
        qs = urllib.parse.parse_qs(parsed.query)
        pl_id = (qs.get("list") or [""])[0]
        if not pl_id:
            raise HTTPException(status_code=400, detail="YouTube link must include a playlist ID (list=...).")
        extracted_title, direct_tracks = await asyncio.to_thread(_extract_yt_playlist_tracks, pl_id)
    elif platform == "spotify":
        extracted_title, raw_tracks = await _extract_spotify_tracks(url)
    elif platform == "apple":
        extracted_title, raw_tracks = await _extract_apple_music_tracks(url)
    elif platform == "soundcloud":
        extracted_title, raw_tracks = await _extract_soundcloud_tracks(url)
    elif platform == "jiosaavn":
        extracted_title, raw_tracks = await _extract_jiosaavn_tracks(url)
    else:
        extracted_title, raw_tracks = await _extract_generic_tracks(url)

    resolved_tracks = direct_tracks if direct_tracks else await _resolve_imported_tracks_fast(raw_tracks)
    if not resolved_tracks:
        raise HTTPException(status_code=422, detail="No playable tracks could be extracted from that link. Make sure the playlist is public.")

    base_name = (req.name or "").strip() or extracted_title or "Imported Playlist"
    conn = get_db()
    final_name = base_name
    suffix = 2
    while conn.execute("SELECT id FROM playlists WHERE LOWER(name) = LOWER(?)", (final_name,)).fetchone():
        final_name = f"{base_name} ({suffix})"
        suffix += 1

    cursor = conn.cursor()
    cursor.execute("INSERT INTO playlists (name) VALUES (?)", (final_name,))
    pl_id = cursor.lastrowid
    cursor.executemany(
        "INSERT INTO playlist_tracks (playlist_id, video_id, title, artist, cover, position) VALUES (?, ?, ?, ?, ?, ?)",
        [(pl_id, t["videoId"], t["title"], t["artist"], t["cover"], idx) for idx, t in enumerate(resolved_tracks)],
    )
    conn.commit()
    conn.close()

    return {
        "status": "success",
        "platform": platform,
        "imported_count": len(resolved_tracks),
        "total_found": len(direct_tracks) if direct_tracks else len(raw_tracks),
        "playlist": {
            "id": pl_id,
            "name": final_name,
            "cover": resolved_tracks[0]["cover"] if resolved_tracks else "",
            "songs": resolved_tracks,
        },
    }

@app.post("/api/sync_library")
async def sync_library():
    if not ytmusic:
        return {"status": "error", "message": "Not authenticated. Sync YouTube Music first."}
    
    def do_sync():
        conn = get_db()
        cursor = conn.cursor()
        try:
            liked = ytmusic.get_liked_songs(limit=500)
            if 'tracks' in liked:
                for song in liked['tracks']:
                    vid = song.get('videoId')
                    if not vid: continue
                    title = song.get('title', 'Unknown')
                    artist = ", ".join([a['name'] for a in song.get('artists', [])]) if song.get('artists') else 'Unknown'
                    cover = song['thumbnails'][-1]['url'] if song.get('thumbnails') else ''
                    cursor.execute("INSERT OR IGNORE INTO liked_songs (video_id, title, artist, cover) VALUES (?, ?, ?, ?)", (vid, title, artist, cover))
        except Exception as e:
            print("Error syncing likes", e)
            
        try:
            library_playlists = ytmusic.get_library_playlists(limit=50)
            for pl in library_playlists:
                pl_id = pl.get('playlistId')
                title = pl.get('title', 'Unknown')
                if not pl_id: continue
                
                cursor.execute("SELECT id FROM playlists WHERE name = ?", (title,))
                existing_pl = cursor.fetchone()
                if not existing_pl:
                    cursor.execute("INSERT INTO playlists (name) VALUES (?)", (title,))
                    local_pl_id = cursor.lastrowid
                else:
                    local_pl_id = existing_pl['id']
                    
                pl_tracks = ytmusic.get_playlist(pl_id, limit=200).get('tracks', [])
                for i, track in enumerate(pl_tracks):
                    vid = track.get('videoId')
                    if not vid: continue
                    ttitle = track.get('title', 'Unknown')
                    tartist = ", ".join([a['name'] for a in track.get('artists', [])])
                    tcover = track['thumbnails'][-1]['url'] if track.get('thumbnails') else ''
                    cursor.execute("INSERT OR IGNORE INTO playlist_tracks (playlist_id, video_id, title, artist, cover, position) VALUES (?, ?, ?, ?, ?, ?)",
                                   (local_pl_id, vid, ttitle, tartist, tcover, i))
        except Exception as e:
            print("Error syncing playlists", e)
            
        conn.commit()
        conn.close()
        
    await asyncio.to_thread(do_sync)
    return {"status": "success"}

@app.get("/api/artist_from_song")
async def get_artist_from_song(id: str):
    if not ytmusic:
        return {"status": "error"}
    try:
        def fetch():
            wp = ytmusic.get_watch_playlist(videoId=id, limit=1)
            if 'tracks' in wp and len(wp['tracks']) > 0:
                for a in wp['tracks'][0].get('artists', []):
                    if 'id' in a and a['id']:
                        return a['id']
            return None
        browse_id = await asyncio.to_thread(fetch)
        if browse_id:
            return {"status": "success", "browseId": browse_id}
        return {"status": "error", "message": "Artist not found"}
    except Exception as e:
        return {"status": "error", "message": str(e)}

@app.get("/api/radio")
async def get_radio(mood: str):
    try:
        search_res = await asyncio.to_thread(lambda: ytmusic.search(f"{mood} hits songs", filter="playlists", limit=1))
        if not search_res:
            return {"status": "error", "message": "Radio not found"}
        
        pl_id = search_res[0]['browseId']
        pl = await asyncio.to_thread(lambda: ytmusic.get_playlist(pl_id, limit=50))
        
        results = []
        for t in pl.get('tracks', []):
            if not t.get('videoId'): continue
            results.append({
                "id": t['videoId'],
                "title": t['title'],
                "artist": ", ".join([a['name'] for a in t.get('artists', [])]) if t.get('artists') else 'Unknown',
                "cover": t['thumbnails'][-1]['url'] if t.get('thumbnails') else '',
                "query": f"{t['title']} {', '.join([a['name'] for a in t.get('artists', [])]) if t.get('artists') else ''}"
            })
            
        random.shuffle(results)
        return {"status": "success", "tracks": results}
    except Exception as e:
        return {"status": "error", "message": str(e)}

@app.get("/api/download_mp3")
async def download_mp3(id: str, title: str = "Song"):
    try:
        stream_url, ext = await _resolve_download_target(id)
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))
    safe_title = "".join(c for c in title if c.isalnum() or c in " _-").strip() or "AxioTune_Song"
    return await _open_download_stream(stream_url, safe_title, ext)



# ══════════════════════════════════════════════════════════════════════════
# 🌿 SAGE TIME TRACKER & FOCUS REST API ENDPOINTS
# ══════════════════════════════════════════════════════════════════════════

class FocusSessionLog(BaseModel):
    duration_seconds: int
    project_name: Optional[str] = "General Focus"

class MeetingCreate(BaseModel):
    time_str: str
    title: str
class TaskCreate(BaseModel):
    title: str
    subject: Optional[str] = "Physics"
    time_str: Optional[str] = "09:20 - 10:30"
    is_timeless: Optional[bool] = False
    duration_mins: Optional[int] = 25

class TaskUpdate(BaseModel):
    completed: Optional[bool] = None
    title: Optional[str] = None
    subject: Optional[str] = None
    time_str: Optional[str] = None

class ActiveTaskUpdate(BaseModel):
    subject: str
    title: str
    time_desc: Optional[str] = "Active Focus Session"

class SubjectCreate(BaseModel):
    name: str
    color: Optional[str] = "#85A958"

@app.get("/api/focus/subjects")
def get_focus_subjects():
    """List all user-defined subjects with cumulative study hours."""
    conn = get_db()
    c = conn.cursor()
    c.execute("SELECT id, name, color FROM focus_subjects ORDER BY id ASC")
    rows = c.fetchall()
    
    c.execute("SELECT COALESCE(SUM(duration_seconds), 0) FROM focus_sessions")
    total_study_secs = c.fetchone()[0]

    subjects = []
    for r in rows:
        s_name = r["name"]
        c.execute("SELECT COALESCE(SUM(duration_seconds), 0), COUNT(*) FROM focus_sessions WHERE project_name = ?", (s_name,))
        stat = c.fetchone()
        s_secs = stat[0]
        s_count = stat[1]
        s_pct = round((s_secs / total_study_secs) * 100) if total_study_secs > 0 else 0
        hrs = s_secs // 3600
        mins = (s_secs % 3600) // 60
        subjects.append({
            "id": r["id"],
            "name": s_name,
            "color": r["color"] or "#85A958",
            "seconds": s_secs,
            "formatted": f"{hrs}h {mins:02d}m",
            "percentage": s_pct,
            "sessions": s_count
        })
    conn.close()
    return subjects

@app.post("/api/focus/subjects")
def add_focus_subject(payload: SubjectCreate):
    """Add a new subject to track study hours."""
    name = payload.name.strip()
    if not name:
        raise HTTPException(status_code=400, detail="Subject name cannot be empty")
    conn = get_db()
    c = conn.cursor()
    try:
        c.execute("INSERT INTO focus_subjects (name, color) VALUES (?, ?)", (name, payload.color or "#85A958"))
        new_id = c.lastrowid
        conn.commit()
    except sqlite3.IntegrityError:
        conn.close()
        raise HTTPException(status_code=400, detail="Subject already exists")
    conn.close()
    return {"id": new_id, "name": name, "color": payload.color or "#85A958"}

@app.delete("/api/focus/subjects/{subject_id}")
def delete_focus_subject(subject_id: int):
    """Delete a subject."""
    conn = get_db()
    c = conn.cursor()
    c.execute("DELETE FROM focus_subjects WHERE id = ?", (subject_id,))
    conn.commit()
    conn.close()
    return {"status": "deleted", "id": subject_id}

@app.get("/api/focus/dashboard")
def get_focus_dashboard():
    """Retrieve full dashboard data for Sage Time Tracker (100% clean and real)."""
    conn = get_db()
    c = conn.cursor()
    
    # 1. Fetch tasks
    c.execute("SELECT id, title, subject, time_str, is_timeless, duration_mins, completed FROM focus_tasks ORDER BY completed ASC, id ASC")
    tasks = []
    for r in c.fetchall():
        tasks.append({
            "id": r["id"],
            "title": r["title"],
            "subject": r["subject"],
            "time_str": r["time_str"],
            "is_timeless": bool(r["is_timeless"]),
            "duration_mins": r["duration_mins"],
            "completed": bool(r["completed"])
        })
        
    # 2. Fetch current study task / milestone (Red Box)
    c.execute("SELECT date_month, date_day, title, subtitle, avatar FROM focus_milestones ORDER BY id DESC LIMIT 1")
    m_row = c.fetchone()
    if m_row and m_row["title"] and m_row["title"] != "No Active Task":
        current_task = {
            "badge": m_row["date_month"] or "ACTIVE",
            "day": m_row["date_day"] or "",
            "title": m_row["title"],
            "subtitle": m_row["subtitle"] or "Focus Session • In Progress",
            "avatar": m_row["avatar"] or ""
        }
    else:
        current_task = {
            "badge": "READY",
            "day": "--",
            "title": "No Active Task",
            "subtitle": "Select a task from below or start the timer",
            "avatar": ""
        }
    
    # 3. Calculate accumulated study time per subject (Total Study Report - Yellow Box)
    c.execute("SELECT id, name, color FROM focus_subjects ORDER BY id ASC")
    subj_rows = c.fetchall()
    
    c.execute("SELECT COALESCE(SUM(duration_seconds), 0) FROM focus_sessions")
    total_study_secs = c.fetchone()[0]
        
    subjects_report = []
    for sr in subj_rows:
        s_name = sr["name"]
        c.execute("SELECT COALESCE(SUM(duration_seconds), 0), COUNT(*) FROM focus_sessions WHERE project_name = ?", (s_name,))
        stat = c.fetchone()
        s_secs = stat[0]
        s_count = stat[1]
        s_pct = round((s_secs / total_study_secs) * 100) if total_study_secs > 0 else 0
        hrs = s_secs // 3600
        mins = (s_secs % 3600) // 60
        subjects_report.append({
            "id": sr["id"],
            "name": s_name,
            "seconds": s_secs,
            "formatted": f"{hrs}h {mins:02d}m",
            "percentage": s_pct,
            "color": sr["color"] or "#85A958",
            "sessions": s_count
        })

    # 4. Calculate today and week logged seconds
    c.execute("SELECT COALESCE(SUM(duration_seconds), 0) FROM focus_sessions WHERE date(created_at) = date('now')")
    today_logged_secs = c.fetchone()[0]
    
    c.execute("SELECT COALESCE(SUM(duration_seconds), 0) FROM focus_sessions WHERE created_at >= date('now', '-7 days')")
    week_logged_secs = c.fetchone()[0]
    conn.close()
    
    total_study_hrs = total_study_secs // 3600
    today_hrs = today_logged_secs // 3600
    today_mins = (today_logged_secs % 3600) // 60
    today_hours_str = f"{today_hrs:02d}:{today_mins:02d}"
    week_total_hours = week_logged_secs // 3600

    return {
        "week_total_hours": week_total_hours,
        "today_hours_str": today_hours_str,
        "today_seconds": today_logged_secs,
        "total_study_hours": total_study_hrs,
        "current_task": current_task,
        "subjects_report": subjects_report,
        "tasks": tasks
    }

@app.post("/api/focus/log")
def log_focus_session(payload: FocusSessionLog):
    """Log a completed focus session and accumulate time to subject."""
    conn = get_db()
    c = conn.cursor()
    c.execute(
        "INSERT INTO focus_sessions (duration_seconds, project_name, completed) VALUES (?, ?, 1)",
        (payload.duration_seconds, payload.project_name or "Physics")
    )
    conn.commit()
    conn.close()
    return {"status": "ok", "logged_seconds": payload.duration_seconds, "subject": payload.project_name}

@app.get("/api/focus/tasks")
def list_focus_tasks():
    """List all to-do tasks."""
    conn = get_db()
    c = conn.cursor()
    c.execute("SELECT id, title, subject, time_str, is_timeless, duration_mins, completed FROM focus_tasks ORDER BY completed ASC, id ASC")
    tasks = []
    for r in c.fetchall():
        tasks.append({
            "id": r["id"],
            "title": r["title"],
            "subject": r["subject"],
            "time_str": r["time_str"],
            "is_timeless": bool(r["is_timeless"]),
            "duration_mins": r["duration_mins"],
            "completed": bool(r["completed"])
        })
    conn.close()
    return tasks

@app.post("/api/focus/tasks")
def create_focus_task(payload: TaskCreate):
    """Create a new task with schedule or Timeless mode."""
    conn = get_db()
    c = conn.cursor()
    c.execute(
        "INSERT INTO focus_tasks (title, subject, time_str, is_timeless, duration_mins, completed) VALUES (?, ?, ?, ?, ?, 0)",
        (payload.title, payload.subject or "Physics", payload.time_str or "Timeless ∞", int(payload.is_timeless), payload.duration_mins or 25)
    )
    new_id = c.lastrowid
    conn.commit()
    conn.close()
    return {
        "id": new_id,
        "title": payload.title,
        "subject": payload.subject or "Physics",
        "time_str": payload.time_str or "Timeless ∞",
        "is_timeless": payload.is_timeless,
        "duration_mins": payload.duration_mins or 25,
        "completed": False
    }

@app.patch("/api/focus/tasks/{task_id}")
def update_focus_task(task_id: int, payload: TaskUpdate):
    """Update task completion or title."""
    conn = get_db()
    c = conn.cursor()
    updates = []
    params = []
    if payload.completed is not None:
        updates.append("completed = ?")
        params.append(int(payload.completed))
    if payload.title is not None:
        updates.append("title = ?")
        params.append(payload.title)
    if payload.subject is not None:
        updates.append("subject = ?")
        params.append(payload.subject)
    if payload.time_str is not None:
        updates.append("time_str = ?")
        params.append(payload.time_str)
        
    if not updates:
        conn.close()
        return {"status": "no-op"}
        
    params.append(task_id)
    c.execute(f"UPDATE focus_tasks SET {', '.join(updates)} WHERE id = ?", params)
    conn.commit()
    conn.close()
    return {"status": "ok", "updated_id": task_id}

@app.delete("/api/focus/tasks/{task_id}")
def delete_focus_task(task_id: int):
    """Delete a task."""
    conn = get_db()
    c = conn.cursor()
    c.execute("DELETE FROM focus_tasks WHERE id = ?", (task_id,))
    conn.commit()
    conn.close()
    return {"status": "deleted", "id": task_id}

class MilestoneUpdate(BaseModel):
    date_month: Optional[str] = "MAY"
    date_day: Optional[str] = "24"
    title: str
    subtitle: Optional[str] = ""
    avatar: Optional[str] = ""


@app.post("/api/focus/active-task")
def set_active_study_task(payload: ActiveTaskUpdate):
    """Update current active study task in Red Box."""
    conn = get_db()
    c = conn.cursor()
    c.execute("SELECT id FROM focus_milestones LIMIT 1")
    row = c.fetchone()
    if row:
        c.execute(
            "UPDATE focus_milestones SET title = ?, subtitle = ? WHERE id = ?",
            (payload.title, f"{payload.subject} • {payload.time_desc}", row["id"])
        )
    else:
        c.execute(
            "INSERT INTO focus_milestones (date_month, date_day, title, subtitle, avatar) VALUES (?, ?, ?, ?, ?)",
            ("NOW", "--", payload.title, f"{payload.subject} • {payload.time_desc}", "")
        )
    conn.commit()
    conn.close()
    return {"status": "ok", "active_task": payload.dict()}

@app.put("/api/focus/milestone")
def update_focus_milestone(payload: MilestoneUpdate):
    """Update target goal / milestone."""
    conn = get_db()
    c = conn.cursor()
    c.execute("SELECT id FROM focus_milestones LIMIT 1")
    row = c.fetchone()
    if row:
        c.execute(
            "UPDATE focus_milestones SET date_month = ?, date_day = ?, title = ?, subtitle = ?, avatar = ? WHERE id = ?",
            (payload.date_month, payload.date_day, payload.title, payload.subtitle, payload.avatar, row["id"])
        )
    else:
        c.execute(
            "INSERT INTO focus_milestones (date_month, date_day, title, subtitle, avatar) VALUES (?, ?, ?, ?, ?)",
            (payload.date_month, payload.date_day, payload.title, payload.subtitle, payload.avatar)
        )
    conn.commit()
    conn.close()
    return {"status": "ok", "milestone": payload.dict()}


_AM_TOKEN_LOCK = asyncio.Lock()
_AM_TOKEN_STATE: Dict[str, Any] = {"token": None, "fetched_at": 0.0}
_AM_TOKEN_TTL = 21600
_LIVE_POSTER_CACHE: "OrderedDict[str, Dict[str, Any]]" = OrderedDict()
_LIVE_POSTER_MAX_CACHE = 400
_LIVE_POSTER_HIT_TTL = 21600
_LIVE_POSTER_MISS_TTL = 1800
_AM_HEADERS_BASE = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36",
    "Origin": "https://music.apple.com",
    "Referer": "https://music.apple.com/",
}


def _clean_live_poster_text(text: str) -> str:
    if not text:
        return ""
    cleaned = re.sub(r"[\(\[][^)\]]*(official|video|audio|lyrics|lyric|Visualizer|HD|4K|feat\.?|ft\.?|explicit|remaster)[^)\]]*[\)\]]", " ", text, flags=re.IGNORECASE)
    cleaned = re.sub(r"\s*[-–|]\s*Topic\b", " ", cleaned, flags=re.IGNORECASE)
    cleaned = re.sub(r"\b(?:feat\.?|ft\.?)\s+.*$", " ", cleaned, flags=re.IGNORECASE)
    cleaned = re.sub(r"\s+", " ", cleaned).strip()
    return cleaned


def _norm_tokens(text: str) -> set:
    return set(re.findall(r"[a-z0-9]+", (text or "").lower()))


def _match_am_candidate(attr: Dict[str, Any], clean_title: str, clean_artist: str) -> float:
    am_name = (attr.get("name") or "").lower()
    am_artist = (attr.get("artistName") or "").lower()
    t_tokens = _norm_tokens(clean_title)
    n_tokens = _norm_tokens(am_name)
    if not t_tokens or not n_tokens:
        return 0.0
    title_overlap = len(t_tokens & n_tokens) / max(len(t_tokens), 1)
    if title_overlap < 0.4:
        return 0.0
    a_tokens = _norm_tokens(clean_artist)
    aa_tokens = _norm_tokens(am_artist)
    if a_tokens and aa_tokens:
        artist_overlap = len(a_tokens & aa_tokens) / max(min(len(a_tokens), len(aa_tokens)), 1)
        if artist_overlap == 0 and not (t_tokens & aa_tokens):
            return 0.0
        return title_overlap * 0.65 + artist_overlap * 0.35
    return title_overlap * 0.65


async def _get_apple_music_web_token(force_refresh: bool = False) -> Optional[str]:
    now = time.time()
    cached = _AM_TOKEN_STATE.get("token")
    if not force_refresh and cached and (now - _AM_TOKEN_STATE.get("fetched_at", 0.0)) < _AM_TOKEN_TTL:
        return cached
    async with _AM_TOKEN_LOCK:
        now = time.time()
        cached = _AM_TOKEN_STATE.get("token")
        if not force_refresh and cached and (now - _AM_TOKEN_STATE.get("fetched_at", 0.0)) < _AM_TOKEN_TTL:
            return cached
        try:
            page_resp = await _COVER_CLIENT.get("https://music.apple.com/us/new", headers=_AM_HEADERS_BASE, timeout=8.0, follow_redirects=True)
            if page_resp.status_code != 200:
                return None
            js_match = re.search(r'/assets/index[^"\']+\.js', page_resp.text)
            if not js_match:
                return None
            js_resp = await _COVER_CLIENT.get(f"https://music.apple.com{js_match.group(0)}", headers=_AM_HEADERS_BASE, timeout=12.0, follow_redirects=True)
            if js_resp.status_code != 200:
                return None
            jwt_match = re.search(r'eyJ[A-Za-z0-9\-_]+\.[A-Za-z0-9\-_]+\.[A-Za-z0-9\-_]+', js_resp.text)
            if not jwt_match:
                return None
            token = jwt_match.group(0)
            _AM_TOKEN_STATE["token"] = token
            _AM_TOKEN_STATE["fetched_at"] = time.time()
            return token
        except Exception:
            return None


def _extract_editorial_square(ev: Optional[Dict[str, Any]]) -> Optional[Dict[str, str]]:
    if not isinstance(ev, dict):
        return None
    for key in ("motionDetailSquare", "motionSquareVideo1x1", "motionDetailTall", "motionTallVideo3x4"):
        entry = ev.get(key)
        if isinstance(entry, dict) and entry.get("video"):
            preview_url = ""
            pf = entry.get("previewFrame")
            if isinstance(pf, dict) and pf.get("url"):
                preview_url = pf["url"].replace("{w}", "768").replace("{h}", "768")
            return {"m3u8_url": entry["video"], "preview_url": preview_url, "variant": key}
    return None


async def _resolve_mp4_from_m3u8(m3u8_url: str) -> Optional[str]:
    try:
        master_resp = await _COVER_CLIENT.get(m3u8_url, headers={"User-Agent": _AM_HEADERS_BASE["User-Agent"]}, timeout=6.0, follow_redirects=True)
        if master_resp.status_code != 200:
            return None
        lines = [line.strip() for line in master_resp.text.splitlines() if line.strip()]
        avc_variants: List[tuple] = []
        for idx, line in enumerate(lines):
            if line.startswith("#EXT-X-STREAM-INF:") and "avc1" in line.lower() and idx + 1 < len(lines):
                next_line = lines[idx + 1]
                if next_line.startswith("#"):
                    continue
                res_m = re.search(r"RESOLUTION=(\d+)x(\d+)", line)
                res_px = int(res_m.group(1)) if res_m else 486
                bw_m = re.search(r"BANDWIDTH=(\d+)", line)
                bw = int(bw_m.group(1)) if bw_m else 0
                sub_url = urllib.parse.urljoin(m3u8_url, next_line)
                # Prefer crisp 486-768px H.264 stream (fast startup on mobile/desktop without 4MB stall)
                res_penalty = abs(res_px - 512) * 10 if res_px >= 480 else (10000 + (480 - res_px) * 10)
                score = res_penalty - (min(bw, 2_500_000) / 1_000_000.0)
                avc_variants.append((score, sub_url))
        if not avc_variants:
            return None
        avc_variants.sort(key=lambda x: x[0])
        chosen_sub = avc_variants[0][1]
        sub_resp = await _COVER_CLIENT.get(chosen_sub, headers={"User-Agent": _AM_HEADERS_BASE["User-Agent"]}, timeout=6.0, follow_redirects=True)
        if sub_resp.status_code != 200:
            return None
        sub_lines = [line.strip() for line in sub_resp.text.splitlines() if line.strip()]
        map_uri = None
        first_media_uri = None
        for line in sub_lines:
            if line.startswith("#EXT-X-MAP:"):
                uri_m = re.search(r'URI="([^"]+)"', line)
                if uri_m:
                    map_uri = uri_m.group(1)
            elif not line.startswith("#") and first_media_uri is None:
                first_media_uri = line
        if map_uri and map_uri.lower().endswith(".mp4"):
            if not first_media_uri or first_media_uri == map_uri:
                return urllib.parse.urljoin(chosen_sub, map_uri)
        return None
    except Exception:
        return None


async def _am_catalog_get(path: str, params: Dict[str, str], token: str) -> Optional[Dict[str, Any]]:
    headers = {**_AM_HEADERS_BASE, "Authorization": f"Bearer {token}"}
    resp = await _COVER_CLIENT.get(f"https://amp-api.music.apple.com{path}", params=params, headers=headers, timeout=6.0, follow_redirects=True)
    if resp.status_code in (401, 403):
        fresh = await _get_apple_music_web_token(force_refresh=True)
        if fresh:
            headers["Authorization"] = f"Bearer {fresh}"
            resp = await _COVER_CLIENT.get(f"https://amp-api.music.apple.com{path}", params=params, headers=headers, timeout=6.0, follow_redirects=True)
    if resp.status_code != 200:
        return None
    return resp.json()


async def _find_live_poster_payload(clean_title: str, clean_artist: str, clean_album: str) -> Dict[str, Any]:
    token = await _get_apple_music_web_token()
    if not token:
        return {"found": False}
    query_parts = [p for p in (clean_title, clean_artist) if p]
    if not query_parts:
        return {"found": False}
    term = " ".join(query_parts)

    for storefront in ("in", "us"):
        data = await _am_catalog_get(
            f"/v1/catalog/{storefront}/search",
            {"term": term, "types": "songs", "limit": "5", "include": "albums", "extend": "editorialVideo"},
            token,
        )
        songs = (((data or {}).get("results") or {}).get("songs") or {}).get("data") or []
        scored: List[tuple] = []
        for song in songs:
            attr = song.get("attributes") or {}
            sc = _match_am_candidate(attr, clean_title, clean_artist)
            if sc > 0:
                if clean_album and _norm_tokens(clean_album) & _norm_tokens(attr.get("albumName") or ""):
                    sc += 0.15
                scored.append((sc, song))
        scored.sort(key=lambda x: x[0], reverse=True)

        checked_albums = set()
        for _, song in scored[:2]:
            attr = song.get("attributes") or {}
            ev = attr.get("editorialVideo")
            alb_id = None
            albs = ((song.get("relationships") or {}).get("albums") or {}).get("data") or []
            if albs:
                alb_id = albs[0].get("id")
                ev = ev or (albs[0].get("attributes") or {}).get("editorialVideo")
            if not alb_id and attr.get("url"):
                um = re.search(r"/album/[^/]+/(\d+)", attr["url"])
                if um:
                    alb_id = um.group(1)

            motion = _extract_editorial_square(ev)
            if not motion and alb_id and alb_id not in checked_albums:
                checked_albums.add(alb_id)
                alb_data = await _am_catalog_get(
                    f"/v1/catalog/{storefront}/albums/{alb_id}",
                    {"extend": "editorialVideo"},
                    token,
                )
                alb_attr = ((alb_data or {}).get("data") or [{}])[0].get("attributes") or {}
                motion = _extract_editorial_square(alb_attr.get("editorialVideo"))

            if motion:
                mp4_url = await _resolve_mp4_from_m3u8(motion["m3u8_url"])
                if mp4_url or motion.get("m3u8_url"):
                    return {
                        "found": True,
                        "mp4_url": mp4_url,
                        "m3u8_url": motion["m3u8_url"],
                        "preview_url": motion.get("preview_url", ""),
                        "variant": motion.get("variant", "motionDetailSquare"),
                        "album_name": attr.get("albumName", ""),
                        "artist_name": attr.get("artistName", ""),
                    }
    return {"found": False}


def _store_live_poster_cache(cache_key: str, payload: Dict[str, Any]) -> None:
    _LIVE_POSTER_CACHE[cache_key] = {"time": time.time(), "data": payload}
    _LIVE_POSTER_CACHE.move_to_end(cache_key)
    while len(_LIVE_POSTER_CACHE) > _LIVE_POSTER_MAX_CACHE:
        _LIVE_POSTER_CACHE.popitem(last=False)


@app.get("/api/live-poster")
async def get_live_poster(title: str = "", artist: str = "", album: str = ""):
    """Resolve Apple Music animated album poster (editorialVideo) MP4/HLS stream for the active track."""
    clean_title = _clean_live_poster_text(title)[:140]
    clean_artist = _clean_live_poster_text(artist)[:120]
    clean_album = _clean_live_poster_text(album)[:140]
    if not clean_title:
        return {"found": False}

    cache_key = f"{clean_title.lower()}||{clean_artist.lower()}||{clean_album.lower()}"
    now = time.time()
    cached = _LIVE_POSTER_CACHE.get(cache_key)
    if cached:
        ttl = _LIVE_POSTER_HIT_TTL if cached["data"].get("found") else _LIVE_POSTER_MISS_TTL
        if (now - cached["time"]) < ttl:
            _LIVE_POSTER_CACHE.move_to_end(cache_key)
            return cached["data"]

    payload = await _find_live_poster_payload(clean_title, clean_artist, clean_album)
    _store_live_poster_cache(cache_key, payload)
    return payload


@app.get("/api/ip")
def get_ip():
    s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    try:
        s.connect(('10.255.255.255', 1))
        IP = s.getsockname()[0]
    except Exception:
        IP = '127.0.0.1'
    finally:
        s.close()
    return {"ip": IP}

@app.on_event("startup")
async def start_memory_manager():
    async def periodic_cleanup():
        while True:
            await asyncio.sleep(180)  # Every 3 minutes
            try:
                now = time.time()
                # Prune expired API cache entries (safely handles dict or legacy tuple entries)
                for k in list(API_CACHE.keys()):
                    val = API_CACHE.get(k)
                    ts = val.get('time', 0) if isinstance(val, dict) else (val[1] if isinstance(val, tuple) and len(val) > 1 else 0)
                    if now - ts > API_CACHE_TTL:
                        API_CACHE.pop(k, None)
                # Prune expired Stream cache entries
                for k in list(STREAM_CACHE.keys()):
                    if now - STREAM_CACHE[k].get('cached_at', 0) > STREAM_CACHE_TTL:
                        STREAM_CACHE.pop(k, None)
                # Prune expired Lyrics cache entries
                for k in list(LYRICS_CACHE.keys()):
                    if now - LYRICS_CACHE[k].get('time', 0) > LYRICS_CACHE_TTL:
                        LYRICS_CACHE.pop(k, None)
                # Cleanup disk cover cache if exceeding 600 files
                if os.path.exists(COVER_CACHE_DIR):
                    files = [os.path.join(COVER_CACHE_DIR, f) for f in os.listdir(COVER_CACHE_DIR) if f.endswith('.jpg')]
                    if len(files) > 600:
                        files.sort(key=lambda p: os.path.getmtime(p))
                        for old_file in files[:100]:
                            try:
                                os.remove(old_file)
                            except Exception:
                                pass
                # Trigger explicit Python Garbage Collection
                gc.collect()
            except Exception:
                pass
    asyncio.create_task(periodic_cleanup())
    asyncio.create_task(_get_apple_music_web_token())

if __name__ == "__main__":
    port = int(os.environ.get("PORT", 10000))
    print(f"Starting Streamify Backend Server at http://localhost:{port}")
    uvicorn.run(app, host="0.0.0.0", port=port)