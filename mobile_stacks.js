/**
 * AxioTune Mobile V2 Controller (<= 768px)
 * Connects the Apple Music–style Clean Home, Explore, Library, Search,
 * Swipeable Picked for Now, Push-in See All, Full Player + Like,
 * PC Cinema Focus Pill Lyrics, Queue, Track Menu, and Settings to AxioTune's real backend.
 */
(function () {
    'use strict';

    const $ = (id) => document.getElementById(id);
    const P = {
        home: 'M3 11l9-8 9 8v9a1 1 0 0 1-1 1h-5v-6H9v6H4a1 1 0 0 1-1-1z',
        grid: 'M4 4h7v7H4zM13 4h7v7h-7zM4 13h7v7H4zM13 13h7v7h-7z',
        lib: 'M9 18V6l10-2v12M9 18a3 3 0 1 1-3-3 3 3 0 0 1 3 3zM19 16a3 3 0 1 1-3-3 3 3 0 0 1 3 3z',
        search: 'M11 18a7 7 0 1 1 0-14 7 7 0 0 1 0 14zM21 21l-5-5',
        shuf: 'M3 6h3c5 0 5 12 10 12h5M3 18h3c1.5 0 2.7-1 3.7-2.3M14 8c.8-1.2 1.2-2 3-2h4M18 3l3 3-3 3M18 15l3 3-3 3',
        rep: 'M4 11V9a3 3 0 0 1 3-3h13l-3-3M20 13v2a3 3 0 0 1-3 3H4l3 3',
        quote: 'M4 5h16v11H9l-5 4z',
        list: 'M4 6h16M4 12h16M4 18h10',
        more: 'M6 12h.01M12 12h.01M18 12h.01',
        down: 'M5 9l7 7 7-7',
        heart: 'M12 20s-8-5-8-11a4.5 4.5 0 0 1 8-2.5A4.5 4.5 0 0 1 20 9c0 6-8 11-8 11z',
        plus: 'M12 5v14M5 12h14',
        dl: 'M12 4v12M7 11l5 5 5-5M5 20h14',
        share: 'M12 15V3M8 7l4-4 4 4M6 11H5v10h14V11h-1',
        user: 'M12 12a4 4 0 1 0 0-8 4 4 0 0 0 0 8zM4 21c0-4 4-6 8-6s8 2 8 6',
        next: 'M5 5l10 7-10 7zM19 5v14',
        prev: 'M19 5L9 12l10 7zM5 5v14',
        play: 'M7 4l13 8-13 8z',
        pause: 'M7 4v16M17 4v16',
        chev: 'M9 5l7 7-7 7',
        drag: 'M5 9h14M5 15h14',
        imp: 'M12 3v12M7 10l5 5 5-5M5 21h14',
        minus: 'M5 12h14'
    };
    const FL = { next: 1, prev: 1, play: 1 };

    function ic(n, s, w, filled) {
        s = s || 24;
        const isFill = filled || FL[n];
        if (n === 'pause') {
            return `<svg width="${s}" height="${s}" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="4.4" stroke-linecap="round" aria-hidden="true"><path d="${P[n]}"/></svg>`;
        }
        return `<svg width="${s}" height="${s}" viewBox="0 0 24 24" fill="${isFill ? 'currentColor' : 'none'}" stroke="currentColor" stroke-width="${isFill ? 0 : (w || 1.8)}" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="${P[n]}"/></svg>`;
    }

    function ib(n, l, s, attrs) {
        const hasClass = attrs && attrs.includes('class=');
        const cls = hasClass ? '' : 'class="m-ib" ';
        return `<button ${cls}aria-label="${esc(l)}" ${attrs || ''}>${ic(n, s)}</button>`;
    }

    function esc(str) {
        return String(str || '').replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;').replace(/"/g, '&quot;');
    }

    function upgradeCoverUrl(cover) {
        const s = cover && String(cover).trim() ? String(cover).trim() : '';
        if (!s) return 'default_cover.jpg';
        const ytMatch = s.match(/^https?:\/\/(?:i\.ytimg\.com|img\.youtube\.com)\/vi\/([a-zA-Z0-9_-]{11})\/(hqdefault|mqdefault|default|sddefault)\.jpg/i);
        if (ytMatch) {
            return `https://i.ytimg.com/vi/${ytMatch[1]}/maxresdefault.jpg`;
        }
        if (/googleusercontent\.com|ggpht\.com/.test(s)) {
            return s.replace(/=w\d+-h\d+[^&\s]*/i, '=w544-h544-p-l90-rj').replace(/=s\d+[^&\s]*/i, '=s544-c-k-c0x00ffffff-no-rj');
        }
        return s;
    }

    function artHtml(cover, size, radius) {
        const raw = cover && String(cover).trim() ? String(cover).trim() : 'default_cover.jpg';
        const src = upgradeCoverUrl(raw);
        const r = radius == null ? 8 : radius;
        const fb = raw !== src ? raw : 'default_cover.jpg';
        return `<div class="m-art" style="width:${size}px;height:${size}px;border-radius:${r}px;"><img src="${esc(src)}" data-fb="${esc(fb)}" alt="" decoding="async" onerror="if(!this.dataset.fbUsed&&this.dataset.fb){this.dataset.fbUsed='1';this.src=this.dataset.fb;}else{this.onerror=null;this.src='default_cover.jpg';}"></div>`;
    }

    function fmt(sec) {
        const s = Math.max(0, sec | 0);
        return `${(s / 60) | 0}:${('0' + (s % 60)).slice(-2)}`;
    }

    const FALLBACK_TRACKS = [
        { videoId: '7Tst_QhP4lI', title: 'Dracula', artist: 'Tame Impala ft. JENNIE', cover: 'cover_dracula.jpg' },
        { videoId: 'k0BWlvnBmIE', title: 'Wide Awake', artist: 'Katy Perry', cover: 'cover_wide_awake.jpg' },
        { videoId: 'sQEgke1107Y', title: 'Harleys In Hawaii', artist: 'Katy Perry', cover: 'cover_harleys.jpg' },
        { videoId: 'B6_iQ9MaNBo', title: '34+35', artist: 'Ariana Grande', cover: 'cover_34_35.jpg' },
        { videoId: 'tcYodQoapMg', title: 'positions', artist: 'Ariana Grande', cover: 'cover_positions.jpg' },
        { videoId: 'nfs8NYg7yQM', title: 'Attention', artist: 'Charlie Puth', cover: 'cover_attention.jpg' },
        { videoId: '34Na4j8AVgA', title: 'Starboy', artist: 'The Weeknd ft. Daft Punk', cover: 'cover_starboy.jpg' },
        { videoId: 'P1Z9s8yJ7g0', title: 'Something About You', artist: 'Eyedress, Dent May', cover: 'cover_something_about_you.jpg' },
        { videoId: '4NRXx6U8ABQ', title: 'Blinding Lights', artist: 'The Weeknd', cover: 'https://i.ytimg.com/vi/4NRXx6U8ABQ/hqdefault.jpg' },
        { videoId: 'JGwWNGJdvx8', title: 'Shape of You', artist: 'Ed Sheeran', cover: 'https://i.ytimg.com/vi/JGwWNGJdvx8/hqdefault.jpg' },
        { videoId: 'XXYlFuWEuKI', title: 'Save Your Tears', artist: 'The Weeknd', cover: 'https://i.ytimg.com/vi/XXYlFuWEuKI/hqdefault.jpg' },
        { videoId: 'UceaB4D0jpo', title: 'rockstar', artist: 'Post Malone ft. 21 Savage', cover: 'https://i.ytimg.com/vi/UceaB4D0jpo/hqdefault.jpg' },
        { videoId: '6ONRf7h3Mdk', title: 'SICKO MODE', artist: 'Travis Scott', cover: 'https://i.ytimg.com/vi/6ONRf7h3Mdk/hqdefault.jpg' },
        { videoId: 'tfSS1e3kYeo', title: 'HIGHEST IN THE ROOM', artist: 'Travis Scott', cover: 'https://i.ytimg.com/vi/tfSS1e3kYeo/hqdefault.jpg' },
        { videoId: 'ApXoWvfEYVU', title: 'Sunflower', artist: 'Post Malone, Swae Lee', cover: 'https://i.ytimg.com/vi/ApXoWvfEYVU/hqdefault.jpg' },
        { videoId: 'TUVcZfQe-Kw', title: 'Levitating', artist: 'Dua Lipa', cover: 'https://i.ytimg.com/vi/TUVcZfQe-Kw/hqdefault.jpg' }
    ];

    const state = {
        active: false,
        homeData: null,
        sections: {
            quickPicks: [],
            pickedForNow: [],
            artists: [],
            biggestHits: [],
            newReleases: [],
            moods: [
                { name: 'Chill', color: '#b5452f', query: 'chill lo-fi acoustic hits' },
                { name: 'Focus', color: '#2e4a6b', query: 'deep focus ambient instrumental' },
                { name: 'Workout', color: '#5b6b4e', query: 'high energy workout gym hits' },
                { name: 'Sleep', color: '#6a3d6b', query: 'peaceful sleep ambient piano' },
                { name: 'Late Night', color: '#1f4a4a', query: 'late night r&b drive' },
                { name: 'Party', color: '#9c2f43', query: 'dance party pop hits' },
                { name: 'Romantic', color: '#8f3b58', query: 'romantic love songs' },
                { name: 'Desi Hits', color: '#7a5228', query: 'trending hindi bollywood hits' }
            ]
        },
        trackRegistry: new Map(),
        libTab: 'All',
        menuTrack: null,
        searchTimer: null,
        lyricsOpen: false,
        currentTrack: null,
        shuffle: false,
        repeatMode: 0,
        animNames: ['Cinema', 'Cascade', 'Spring', 'Slide'],
        animIdx: 0,
        offset: 0
    };

    function regTrack(t) {
        if (!t) return null;
        const vid = String(t.videoId || t.id || '').trim();
        const title = String(t.title || t.name || 'Unknown Title').trim();
        const artist = String(t.artist || t.author || t.uploader || (Array.isArray(t.artists) ? t.artists.map((a) => a && a.name).filter(Boolean).join(', ') : '') || 'Unknown Artist').trim();
        const thumbArrUrl = Array.isArray(t.thumbnails) && t.thumbnails.length ? (t.thumbnails[t.thumbnails.length - 1] && t.thumbnails[t.thumbnails.length - 1].url) : '';
        const fallbackYt = /^[A-Za-z0-9_-]{11}$/.test(vid) ? `https://i.ytimg.com/vi/${vid}/hqdefault.jpg` : 'default_cover.jpg';
        let cover = String(t.cover || t.thumbnail || t.img || thumbArrUrl || fallbackYt).trim();
        if (typeof window.resolveYtThumb === 'function' && cover.includes('/api/cover')) {
            cover = window.resolveYtThumb(cover, 'card') || fallbackYt;
        }
        const key = vid || `${title}__${artist}`;
        const norm = { videoId: vid, id: vid, title, artist, cover, duration: t.duration || '' };
        state.trackRegistry.set(key, norm);
        return key;
    }

    function normalizeList(items) {
        if (!Array.isArray(items)) return [];
        const out = [];
        const seen = new Set();
        items.forEach((it) => {
            if (!it || (!it.title && !it.name)) return;
            const k = regTrack(it);
            if (k && !seen.has(k)) {
                seen.add(k);
                out.push(state.trackRegistry.get(k));
            }
        });
        return out;
    }

    function rowHtml(track, rightHtml, preHtml) {
        const key = regTrack(track);
        const t = state.trackRegistry.get(key);
        const more = rightHtml != null ? rightHtml : ib('more', `More options for ${t.title}`, 22, `data-mk="${esc(key)}"`);
        return `<div class="m-row" data-tk="${esc(key)}">${preHtml || ''}${artHtml(t.cover, 48, 6)}<div class="m-tx"><b>${esc(t.title)}</b><span>${esc(t.artist)}</span></div>${more}</div>`;
    }

    function capHtml(track) {
        const key = regTrack(track);
        const t = state.trackRegistry.get(key);
        return `<div class="m-cap" data-tk="${esc(key)}">${artHtml(t.cover, 164, 10)}<b>${esc(t.title)}</b><span>${esc(t.artist)}</span></div>`;
    }

    function secHeader(title, noSeeAll) {
        if (noSeeAll) return `<h2 class="m-s">${esc(title)}</h2>`;
        return `<div class="m-hr" style="margin:30px 0 12px;"><h2 class="m-s" style="flex:1;margin:0;">${esc(title)}</h2><button data-sa="${esc(title)}" style="color:#fa243c;font-size:15px;font-weight:500;">See all</button></div>`;
    }

    function toast(msg) {
        const el = $('m-toast');
        if (!el) return;
        el.textContent = msg;
        el.classList.add('on');
        clearTimeout(toast._t);
        toast._t = setTimeout(() => el.classList.remove('on'), 1900);
    }

    function getAudioEl() {
        return window.audioPlayer || document.getElementById('audio-player') || document.querySelector('audio');
    }

    function getCurrentTrack() {
        if (state.currentTrack && state.currentTrack.title) return state.currentTrack;
        if (window.__axioActiveTrack && window.__axioActiveTrack.title) return window.__axioActiveTrack;
        const domTitle = document.getElementById('track-title')?.textContent?.trim();
        const domArtist = document.getElementById('track-artist')?.textContent?.trim();
        const domCover = document.getElementById('cover-art')?.getAttribute('src');
        if (domTitle && domTitle !== 'Song Title' && domTitle !== 'Select a song') {
            return { title: domTitle, artist: domArtist || 'Unknown Artist', cover: domCover || 'default_cover.jpg', videoId: window._forceQueueSong?.videoId || '' };
        }
        return state.sections.quickPicks[0] || FALLBACK_TRACKS[0];
    }

    function pushNavState(layer) {
        try {
            history.pushState({ axioMobileLayer: layer, ts: Date.now() }, '');
        } catch (e) {}
    }

    function closeTopLayerFromPop() {
        if ($('m-mn')?.classList.contains('on')) { closeModals(); return true; }
        if ($('m-qs')?.classList.contains('on')) { $('m-qs').classList.remove('on'); $('m-sc').classList.remove('on'); return true; }
        if (window.__axioDotsPlayer && typeof window.__axioDotsPlayer.isOpen === 'function' && window.__axioDotsPlayer.isOpen()) {
            window.__axioDotsPlayer.close();
            return true;
        }
        if (state.lyricsOpen && $('m-ly')?.classList.contains('on')) {
            state.lyricsOpen = false;
            $('m-pl')?.classList.remove('lyrics-active');
            $('m-ly').classList.remove('on');
            $('m-ly-opts-sheet')?.classList.remove('on');
            return true;
        }
        if ($('m-pl')?.classList.contains('on')) {
            $('m-pl').classList.remove('on');
            $('m-pl').classList.remove('lyrics-active');
            $('m-mp').classList.remove('hide');
            return true;
        }
        if ($('m-set')?.classList.contains('on')) { $('m-set').classList.remove('on'); return true; }
        if ($('m-sp')?.classList.contains('on')) { closeSeeAll(); return true; }
        return false;
    }

    function isTrackLiked(track) {
        if (!track) return false;
        const liked = typeof window.getLikedSongs === 'function' ? window.getLikedSongs() : [];
        return liked.some((s) => (track.videoId && s.video_id === track.videoId) || (s.title || '').toLowerCase() === (track.title || '').toLowerCase());
    }

    function playTrackObj(track) {
        if (!track) return;
        const vid = track.videoId || track.id || '';
        const payload = {
            videoId: vid,
            id: vid,
            title: track.title,
            artist: track.artist,
            cover: track.cover,
            query: `${track.title} ${track.artist}`.trim()
        };
        state.currentTrack = payload;
        window.__axioActiveTrack = payload;
        if (typeof window.playSong === 'function') {
            window.playSong(vid || payload.query, payload);
        }
        renderMiniPlayer();
        renderFullPlayer(false);
    }

    function safeJson(key, fb) {
        try { const raw = localStorage.getItem(key); return raw ? JSON.parse(raw) : fb; } catch (e) { return fb; }
    }

    function shuffleArr(arr) {
        const out = arr.slice();
        for (let i = out.length - 1; i > 0; i--) {
            const j = Math.floor(Math.random() * (i + 1));
            [out[i], out[j]] = [out[j], out[i]];
        }
        return out;
    }

    async function loadHomeData() {
        let feed = [];
        let cacheFresh = false;
        try {
            const parsed = safeJson('axio_cached_home_v1', null);
            if (Array.isArray(parsed) && parsed.length) {
                feed = parsed;
            } else if (parsed && Array.isArray(parsed.feed) && parsed.feed.length) {
                feed = parsed.feed;
                cacheFresh = (Date.now() - (parsed.ts || 0)) < 1000 * 60 * 2;
            }
        } catch (e) {}

        if (!cacheFresh || !feed.length) {
            try {
                const tasteA = safeJson('axio_taste_prefs', {});
                const tasteB = safeJson('axio_taste_profile_v1', {});
                const hist = safeJson('music_history_full', []);
                const histVids = Array.isArray(hist) ? hist.map(h => h && (h.videoId || h.id)).filter(Boolean).slice(0, 20) : [];
                const artists = Array.isArray(tasteA.artists) && tasteA.artists.length ? tasteA.artists : (Array.isArray(tasteB.artists) ? tasteB.artists : []);
                const genres = Array.isArray(tasteA.genres) && tasteA.genres.length ? tasteA.genres : (Array.isArray(tasteB.genres) ? tasteB.genres : []);
                const params = new URLSearchParams();
                if (histVids.length) params.set('history', histVids.join(','));
                if (artists.length) params.set('taste_artists', artists.slice(0, 5).join(','));
                if (genres.length) params.set('taste_genres', genres.slice(0, 4).join(','));
                params.set('refresh', 'true');
                const res = await fetch(`/api/home?${params.toString()}`);
                if (res.ok) {
                    const data = await res.json();
                    if (Array.isArray(data.feed) && data.feed.length) {
                        feed = data.feed;
                        try { localStorage.setItem('axio_cached_home_v1', JSON.stringify({ ts: Date.now(), feed })); } catch (e) {}
                    }
                }
            } catch (e) {}
        }

        const allFeedSongs = [];
        let quick = [];
        let picked = [];
        let hits = [];
        let releases = [];

        feed.forEach((sec) => {
            const title = (sec.title || '').toLowerCase();
            const items = normalizeList(sec.contents || sec.items || []);
            allFeedSongs.push(...items);
            if (!quick.length && (title.includes('quick') || title.includes('listen again'))) quick = items;
            else if (!picked.length && (title.includes('picked') || title.includes('taste') || title.includes('mix'))) picked = items;
            else if (!hits.length && (title.includes('chart') || title.includes('hit') || title.includes('trending'))) hits = items;
            else if (!releases.length && (title.includes('new') || title.includes('release') || title.includes('fresh'))) releases = items;
        });

        const pool = normalizeList([...allFeedSongs, ...FALLBACK_TRACKS]);
        state.sections.quickPicks = shuffleArr(quick.length >= 6 ? quick : pool).slice(0, 14);
        state.sections.pickedForNow = shuffleArr(picked.length >= 8 ? picked : pool).slice(0, 16);
        state.sections.biggestHits = (hits.length >= 6 ? hits : pool.slice(2).concat(pool.slice(0, 2))).slice(0, 10);
        state.sections.newReleases = (releases.length >= 6 ? releases : pool.slice(6).concat(pool.slice(0, 6))).slice(0, 12);

        // Build Artists with real portrait cache + /api/artist/avatars
        const followed = safeJson('followedArtists', []);
        const history = safeJson('music_history_full', []);
        let avatarCache = {};
        try { avatarCache = JSON.parse(localStorage.getItem('axio_artist_avatars_v1') || '{}'); } catch (e) {}

        const artistMap = new Map();
        followed.forEach((fa) => {
            if (fa && fa.name) artistMap.set(fa.name, { name: fa.name, cover: avatarCache[fa.name] || fa.thumb || fa.cover || '', browseId: fa.browseId || null });
        });
        [...history, ...pool].forEach((s) => {
            const name = String(s.artist || '').split(',')[0].trim();
            if (name && name !== 'Unknown Artist' && !artistMap.has(name)) {
                artistMap.set(name, { name, cover: avatarCache[name] || '', browseId: s.browseId || null });
            }
        });
        state.sections.artists = Array.from(artistMap.values()).slice(0, 14);

        const missingAvatars = state.sections.artists.filter((a) => !a.cover).map((a) => a.name);
        if (missingAvatars.length) {
            fetch('/api/artist/avatars', {
                method: 'POST',
                headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify({ names: missingAvatars })
            }).then((r) => (r.ok ? r.json() : null)).then((d) => {
                const avs = (d && d.avatars) || {};
                let changed = false;
                state.sections.artists.forEach((a) => {
                    if (avs[a.name]) {
                        a.cover = avs[a.name];
                        avatarCache[a.name] = avs[a.name];
                        changed = true;
                    }
                });
                if (changed) {
                    try { localStorage.setItem('axio_artist_avatars_v1', JSON.stringify(avatarCache)); } catch (e) {}
                    if (state.active) renderHome();
                }
            }).catch(() => {});
        }
    }

    function renderHome() {
        const el = $('m-v-home');
        if (!el) return;
        const qp = state.sections.quickPicks;
        const pfn = state.sections.pickedForNow;
        const arts = state.sections.artists;
        const hits = state.sections.biggestHits;
        const rel = state.sections.newReleases;

        // Picked for Now: right-side swipeable columns of 4 tracks each
        let pfnCols = '';
        for (let c = 0; c < pfn.length; c += 4) {
            const slice = pfn.slice(c, c + 4);
            pfnCols += `<div class="m-rcol">${slice.map((t) => rowHtml(t)).join('')}</div>`;
        }

        const artistsHtml = arts.map((a) => {
            const img = a.cover || 'default_cover.jpg';
            return `<div class="m-artist-tile" data-ar="${esc(a.browseId || a.name)}" style="width:136px;text-align:center;cursor:pointer;">${artHtml(img, 136, 68)}<div style="font-size:14px;font-weight:500;margin-top:8px;white-space:nowrap;overflow:hidden;text-overflow:ellipsis;">${esc(a.name)}</div></div>`;
        }).join('');

        const moodTiles = state.sections.moods.slice(0, 4).map((m) =>
            `<div class="m-tl" data-mq="${esc(m.query)}" data-mt="${esc(m.name)}" style="background:radial-gradient(circle at 88% 20%,rgba(255,255,255,.14) 0 22%,transparent 23%),${m.color}">${esc(m.name)}</div>`
        ).join('');

        const h = `
            <div class="m-hr">
                <h1 class="m-h1" style="flex:1;">Home</h1>
                <button class="m-ib" id="m-pf" aria-label="Account and settings" style="width:36px;height:36px;border-radius:50%;background:#2c2c2e;">${ic('user', 20)}</button>
            </div>
            <div class="m-fld" data-go-search="1">${ic('search', 18)}<span>Songs, artists, albums</span></div>

            ${secHeader('Quick Picks')}
            <div class="m-sc">${qp.slice(0, 10).map(capHtml).join('')}</div>

            ${secHeader('Picked for Now')}
            <div class="m-rswipe">${pfnCols}</div>

            ${secHeader('Followed & Favorite Artists')}
            <div class="m-sc">${artistsHtml}</div>

            ${secHeader('Mood Radio')}
            <div class="m-g2">${moodTiles}</div>

            ${secHeader('This year in music')}
            <div class="m-bn" data-replay="1" style="width:100%;background:radial-gradient(circle at 82% 28%,rgba(255,255,255,.13) 0 26%,transparent 27%),#2e4a6b;"><i>YOUR YEAR</i><b>Replay 2026</b></div>

            ${secHeader("Today’s biggest hits")}
            ${hits.slice(0, 5).map((t, idx) => rowHtml(t, null, `<span style="width:22px;text-align:center;font-size:20px;font-weight:600;color:#98989d;">${idx + 1}</span>`)).join('')}

            ${secHeader('New releases')}
            <div class="m-sc">${rel.slice(0, 10).map(capHtml).join('')}</div>
        `;
        el.innerHTML = h;
    }

    function renderExplore() {
        const el = $('m-v-explore');
        if (!el) return;
        const genres = [
            { name: 'Pop', color: '#b5452f', q: 'top pop hits' },
            { name: 'Hip-Hop', color: '#2e4a6b', q: 'hip hop rap hits' },
            { name: 'Electronic', color: '#5b6b4e', q: 'electronic dance music' },
            { name: 'Rock', color: '#6a3d6b', q: 'modern classic rock' },
            { name: 'Jazz', color: '#1f4a4a', q: 'smooth jazz essentials' },
            { name: 'Indie', color: '#9c2f43', q: 'indie alternative mix' },
            { name: 'Classical', color: '#4a436b', q: 'classical piano orchestra' },
            { name: 'Ambient', color: '#2b545c', q: 'ambient chill soundscapes' }
        ];
        el.innerHTML = `<h1 class="m-h1">Explore</h1><h2 class="m-s" style="margin-top:20px;">Browse by genre</h2><div class="m-g2">${genres.map((g) => `<div class="m-tl" data-mq="${esc(g.q)}" data-mt="${esc(g.name)}" style="height:84px;background:${g.color};">${esc(g.name)}</div>`).join('')}</div>`;
    }

    function renderLibrary() {
        const el = $('m-v-library');
        if (!el) return;
        const tabs = ['All', 'Playlists', 'Liked Songs', 'Downloads', 'Artists'];
        const playlists = typeof window.getPlaylists === 'function' ? window.getPlaylists() : JSON.parse(localStorage.getItem('playlists') || '[]');
        const liked = typeof window.getLikedSongs === 'function' ? window.getLikedSongs() : [];

        let bodyHtml = '';
        if (state.libTab === 'All' || state.libTab === 'Playlists') {
            bodyHtml += `<h2 class="m-s">Playlists</h2>`;
            if (!playlists.length) {
                bodyHtml += `<p class="m-m" style="padding:14px 0;">No playlists yet — create or import one above.</p>`;
            } else {
                bodyHtml += playlists.map((p) => {
                    const cover = p.cover || (p.songs && p.songs[0] && p.songs[0].cover) || 'default_cover.jpg';
                    const count = Array.isArray(p.songs) ? p.songs.length : 0;
                    return `<div class="m-row" data-plid="${esc(p.id)}">${artHtml(cover, 56, 8)}<div class="m-tx"><b>${esc(p.name)}</b><span>${count} songs</span></div>${ic('chev', 18)}</div>`;
                }).join('');
            }
        }
        if (state.libTab === 'All' || state.libTab === 'Liked Songs') {
            bodyHtml += `<h2 class="m-s">Liked Songs</h2>`;
            if (!liked.length) {
                bodyHtml += `<p class="m-m" style="padding:14px 0;">Tap the heart on any song to save it here.</p>`;
            } else {
                bodyHtml += liked.slice(0, state.libTab === 'Liked Songs' ? 50 : 6).map((s) => rowHtml({ videoId: s.video_id || s.videoId, title: s.title, artist: s.artist, cover: s.cover })).join('');
            }
        }
        if (state.libTab === 'Artists') {
            bodyHtml += `<h2 class="m-s">Artists</h2><div style="display:grid;grid-template-columns:repeat(3,1fr);gap:18px 12px;">${state.sections.artists.map((a) => `<div data-ar="${esc(a.browseId || a.name)}" style="text-align:center;cursor:pointer;">${artHtml(a.cover || 'default_cover.jpg', 96, 48)}<div style="font-size:13px;font-weight:500;margin-top:6px;white-space:nowrap;overflow:hidden;text-overflow:ellipsis;">${esc(a.name)}</div></div>`).join('')}</div>`;
        }
        if (state.libTab === 'Downloads') {
            bodyHtml += `<h2 class="m-s">Downloads</h2><p class="m-m" style="padding:14px 0;">Offline tracks are managed in your Downloads vault.</p>`;
        }

        el.innerHTML = `
            <h1 class="m-h1">Library</h1>
            <div class="m-sc" style="margin-top:16px;">${tabs.map((n) => `<button class="m-pill${state.libTab === n ? ' on' : ''}" data-ltab="${esc(n)}">${esc(n)}</button>`).join('')}</div>
            <div style="display:flex;gap:10px;margin-top:16px;">
                <button class="m-qc" data-qc="liked">${ic('heart', 24)}<span>Liked Songs</span></button>
                <button class="m-qc" data-qc="new">${ic('plus', 24)}<span>New Playlist</span></button>
                <button class="m-qc" data-qc="import">${ic('imp', 24)}<span>Import Playlist</span></button>
            </div>
            ${bodyHtml}
        `;
    }

    function renderSearchShell() {
        const el = $('m-v-search');
        if (!el) return;
        el.innerHTML = `<h1 class="m-h1">Search</h1><div class="m-fld">${ic('search', 18)}<input id="m-si" placeholder="Songs, artists, albums" aria-label="Search" autocomplete="off"></div><div id="m-sr"></div>`;
        const input = $('m-si');
        renderSearchResults('');
        if (input) {
            input.oninput = () => {
                clearTimeout(state.searchTimer);
                const q = input.value.trim();
                state.searchTimer = setTimeout(() => runLiveSearch(q), 260);
            };
        }
    }

    function renderSearchResults(q, results) {
        const sr = $('m-sr');
        if (!sr) return;
        if (!q) {
            const history = normalizeList(JSON.parse(localStorage.getItem('music_history_full') || '[]')).slice(0, 6);
            const rec = history.length ? history : state.sections.quickPicks.slice(0, 5);
            sr.innerHTML = `<h2 class="m-s">Recent</h2>${rec.map((t) => rowHtml(t)).join('')}`;
            return;
        }
        if (!results) {
            sr.innerHTML = `<p class="m-m" style="margin-top:36px;text-align:center;">Searching…</p>`;
            return;
        }
        const songs = normalizeList(results);
        sr.innerHTML = songs.length
            ? `<h2 class="m-s">Songs</h2>${songs.map((t) => rowHtml(t)).join('')}`
            : `<p class="m-m" style="margin-top:40px;text-align:center;">No results for "${esc(q)}"</p>`;
    }

    async function runLiveSearch(q) {
        if (!q) return renderSearchResults('');
        renderSearchResults(q, null);
        try {
            const res = await fetch(`/api/search_category?q=${encodeURIComponent(q)}&type=songs`);
            if (res.ok) {
                const data = await res.json();
                const list = data.results || data.songs || (data.videoId ? [data] : []);
                return renderSearchResults(q, list);
            }
        } catch (e) {}
        renderSearchResults(q, []);
    }

    function renderTabBar() {
        const tb = $('m-tb');
        if (!tb) return;
        const items = [['home', 'Home'], ['grid', 'Explore'], ['lib', 'Library'], ['search', 'Search']];
        tb.innerHTML = items.map((a, idx) => `<button data-v="${a[1].toLowerCase()}" class="${idx === 0 ? 'on' : ''}">${ic(a[0], 25)}${a[1]}</button>`).join('');
    }

    function nav(view) {
        document.querySelectorAll('#m-app .m-v').forEach((e) => e.classList.toggle('on', e.id === `m-v-${view}`));
        document.querySelectorAll('#m-tb button').forEach((b) => b.classList.toggle('on', b.dataset.v === view));
    }

    function renderMiniPlayer() {
        const mp = $('m-mp');
        if (!mp) return;
        const track = getCurrentTrack();
        const audio = getAudioEl();
        const playing = audio ? !audio.paused : false;
        mp.innerHTML = `${artHtml(track.cover, 44, 6)}<b>${esc(track.title)}</b>${ib(playing ? 'pause' : 'play', playing ? 'Pause' : 'Play', playing ? 20 : 22, 'data-a="pp"')}${ib('next', 'Next', 22, 'data-a="nx"')}`;
    }

    function toLowResThumb(cover) {
        const s = cover && String(cover).trim() ? String(cover).trim() : '';
        if (!s) return 'default_cover.jpg';
        const ytMatch = s.match(/^https?:\/\/(?:i\.ytimg\.com|img\.youtube\.com)\/vi\/([a-zA-Z0-9_-]{11})\//i);
        if (ytMatch) return `https://i.ytimg.com/vi/${ytMatch[1]}/mqdefault.jpg`;
        if (/googleusercontent\.com|ggpht\.com/.test(s)) {
            return s.replace(/=w\d+-h\d+[^&\s]*/i, '=w120-h120-l80-rj').replace(/=s\d+[^&\s]*/i, '=s120-c-k-c0x00ffffff-no-rj');
        }
        return s;
    }

    // Zero-cost pre-blurred canvas backdrop (drawn once per song change, 0ms per scroll/lyrics frame)
    function updatePlayerBackdrop(bgEl, coverUrl) {
        if (!bgEl || !coverUrl) return;
        const lowUrl = toLowResThumb(coverUrl);
        if (bgEl.dataset.bgSrc === lowUrl) return;
        bgEl.dataset.bgSrc = lowUrl;
        bgEl.style.backgroundImage = `url('${lowUrl.replace(/'/g, "%27")}')`;
        bgEl.classList.remove('canvas-mode');

        const img = new Image();
        img.crossOrigin = 'anonymous';
        img.onload = () => {
            if (bgEl.dataset.bgSrc !== lowUrl) return;
            try {
                let cv = bgEl.querySelector('canvas');
                if (!cv) {
                    cv = document.createElement('canvas');
                    cv.width = 48;
                    cv.height = 64;
                    bgEl.appendChild(cv);
                }
                const ctx = cv.getContext('2d', { alpha: false });
                if (!ctx) return;
                ctx.imageSmoothingEnabled = true;
                ctx.imageSmoothingQuality = 'high';
                const iw = img.naturalWidth || 1, ih = img.naturalHeight || 1;
                const scale = Math.max(cv.width / iw, cv.height / ih) * 1.25;
                const dw = iw * scale, dh = ih * scale;
                // Double-pass tiny downscale + slight dim = smooth Apple Music ambient wash with zero CSS blur cost
                const tmp = document.createElement('canvas');
                tmp.width = 14;
                tmp.height = 18;
                const tctx = tmp.getContext('2d', { alpha: false });
                if (tctx) {
                    tctx.drawImage(img, (tmp.width - iw * (Math.max(tmp.width / iw, tmp.height / ih))) / 2, (tmp.height - ih * (Math.max(tmp.width / iw, tmp.height / ih))) / 2, iw * Math.max(tmp.width / iw, tmp.height / ih), ih * Math.max(tmp.width / iw, tmp.height / ih));
                    ctx.drawImage(tmp, 0, 0, cv.width, cv.height);
                } else {
                    ctx.drawImage(img, (cv.width - dw) / 2, (cv.height - dh) / 2, dw, dh);
                }
                ctx.fillStyle = 'rgba(0,0,0,0.28)';
                ctx.fillRect(0, 0, cv.width, cv.height);
                bgEl.classList.add('canvas-mode');
            } catch (_) {
                // CORS tainted image gracefully stays on lightweight low-res CSS blur
            }
        };
        img.src = lowUrl;
    }

    function renderFullPlayer(forceScrollReset) {
        const pl = $('m-pl');
        if (!pl) return;
        const track = getCurrentTrack();
        const audio = getAudioEl();
        const playing = audio ? !audio.paused : false;
        const liked = isTrackLiked(track);
        const key = regTrack(track);

        if (pl.dataset.rendered === '1') {
            const pa = $('m-pa');
            if (pa) {
                pa.classList.toggle('pz', !playing);
                const img = pa.querySelector('img');
                const hdCover = upgradeCoverUrl(track.cover);
                if (img && hdCover && img.getAttribute('src') !== hdCover) {
                    delete img.dataset.fbUsed;
                    img.dataset.fb = track.cover || 'default_cover.jpg';
                    img.src = hdCover;
                }
                const bgEl = pl.querySelector('.m-pl-bg');
                if (bgEl && hdCover) updatePlayerBackdrop(bgEl, hdCover);
            }
            const tEl = $('m-pl-ti');
            const aEl = $('m-pl-ar');
            if (tEl) tEl.textContent = track.title || '';
            if (aEl) aEl.textContent = track.artist || '';
            const lkBtn = $('m-pl-like');
            if (lkBtn) {
                lkBtn.classList.toggle('liked', liked);
                lkBtn.setAttribute('aria-label', liked ? 'Unlike' : 'Like');
                lkBtn.innerHTML = ic('heart', 18, 2, liked);
            }
            const mkBtn = pl.querySelector('[data-mk]');
            if (mkBtn) mkBtn.dataset.mk = key;
            const ppBtn = pl.querySelector('.m-controls [data-a="pp"]');
            if (ppBtn) {
                ppBtn.setAttribute('aria-label', playing ? 'Pause' : 'Play');
                ppBtn.innerHTML = ic(playing ? 'pause' : 'play', 44);
            }
            const lyHdrImg = $('m-ly-hdr-art') || pl.querySelector('.m-ly-hdr img');
            const lyHdrCover = upgradeCoverUrl(track.cover);
            if (lyHdrImg && lyHdrCover && lyHdrImg.getAttribute('src') !== lyHdrCover) lyHdrImg.src = lyHdrCover;
            if (state.lyricsOpen) {
                pl.classList.add('lyrics-active');
                const lyVp = $('m-ly-viewport');
                if (lyVp && !lyVp.querySelector('#braccato-desktop-lyrics, #lyrics-container')) attachPcLyricsToMobile();
            } else {
                pl.classList.remove('lyrics-active');
            }
            const lyHdrT = pl.querySelector('.m-ly-hdr b');
            const lyHdrA = pl.querySelector('.m-ly-hdr div > div');
            if (lyHdrT) lyHdrT.textContent = track.title || '';
            if (lyHdrA) lyHdrA.textContent = track.artist || '';
            syncProgressUI(forceScrollReset);
            return;
        }

        restorePcLyricsToDesktop();
        pl.dataset.rendered = '1';
        const hdCover = upgradeCoverUrl(track.cover);
        const rawCover = track.cover || 'default_cover.jpg';
        const safeBg = hdCover.replace(/'/g, '%27');
        pl.innerHTML = `
            <div class="m-pl-bg"></div>
            <div class="m-pl-scrim"></div>
            <div id="m-pa" class="${playing ? '' : 'pz'}"><img src="${esc(hdCover)}" data-fb="${esc(rawCover)}" alt="" onerror="if(!this.dataset.fbUsed&&this.dataset.fb){this.dataset.fbUsed='1';this.src=this.dataset.fb;}else{this.onerror=null;this.src='default_cover.jpg';}"></div>
            <div class="m-pl-meta">
                <div style="flex:1;min-width:0;">
                    <div id="m-pl-ti" class="m-pl-title-fade" style="font-size:22px;font-weight:700;letter-spacing:-0.02em;line-height:28px;">${esc(track.title)}</div>
                    <div id="m-pl-ar" class="m-pl-title-fade" style="font-size:17px;line-height:23px;color:rgba(255,255,255,0.68);">${esc(track.artist)}</div>
                </div>
                <button class="m-pl-like${liked ? ' liked' : ''}" id="m-pl-like" data-a="lk" aria-label="${liked ? 'Unlike' : 'Like'}">${ic('heart', 18, 2, liked)}</button>
                <button class="m-pl-dots-open" id="m-pl-dots-btn" data-a="dots" aria-label="Open Dots player" title="Dots View"><span class="m-pl-dots-open-pill"><svg width="16" height="16" viewBox="0 0 24 24" fill="currentColor" aria-hidden="true"><circle cx="5" cy="5" r="2"/><circle cx="12" cy="5" r="2"/><circle cx="19" cy="5" r="2"/><circle cx="5" cy="12" r="2"/><circle cx="12" cy="12" r="2"/><circle cx="19" cy="12" r="2"/><circle cx="5" cy="19" r="2"/><circle cx="12" cy="19" r="2"/><circle cx="19" cy="19" r="2"/></svg></span></button>
                <button class="m-ib" aria-label="More" data-mk="${esc(key)}" style="width:34px;height:34px;border-radius:50%;background:rgba(255,255,255,0.14);backdrop-filter:blur(12px);">${ic('more', 19)}</button>
            </div>
            <div class="m-bar-wrap" id="m-bar-wrap">
                <div class="m-bar-hit" id="m-bar-hit"><div class="m-bar" id="m-br" role="slider" aria-label="Seek"><i id="m-bf"></i></div></div>
                <div class="m-time-row">
                    <span id="m-t1">0:00</span><span id="m-t2">-0:00</span>
                </div>
            </div>
            <div class="m-controls">
                ${ib('prev', 'Previous', 40, 'data-a="pv"')}
                <button class="m-ib" aria-label="${playing ? 'Pause' : 'Play'}" data-a="pp" style="width:76px;height:76px;">${ic(playing ? 'pause' : 'play', 44)}</button>
                ${ib('next', 'Next', 40, 'data-a="nx"')}
            </div>
            <div class="m-pl-bottom">
                ${ib('quote', 'Lyrics', 24, `data-a="ly" class="m-ib${state.lyricsOpen ? ' is-active' : ''}"`)}
                <div class="m-pl-mode-pill">
                    ${ib('shuf', 'Shuffle', 19, `data-a="sh" class="m-ib${state.shuffle ? ' is-active' : ''}"`)}
                    ${ib('rep', 'Repeat', 19, `data-a="rp" class="m-ib${state.repeatMode > 0 ? ' is-active' : ''}"`)}
                </div>
                ${ib('list', 'Queue', 24, 'data-a="qu"')}
            </div>
            <div id="m-ly" class="${state.lyricsOpen ? 'on' : ''}">
                <div class="m-ly-hdr">
                    <img id="m-ly-hdr-art" src="${esc(hdCover)}" data-fb="${esc(rawCover)}" alt="" width="48" height="48" onerror="if(!this.dataset.fbUsed&&this.dataset.fb){this.dataset.fbUsed='1';this.src=this.dataset.fb;}else{this.onerror=null;this.src='default_cover.jpg';}">
                    <div style="flex:1;min-width:0;">
                        <b class="m-pl-title-fade" style="font-size:15.5px;font-weight:700;display:block;line-height:20px;">${esc(track.title)}</b>
                        <div class="m-pl-title-fade" style="font-size:13px;color:rgba(255,255,255,0.62);line-height:17px;">${esc(track.artist)}</div>
                    </div>
                    ${ib('next', 'Next song', 20, 'data-a="nx" class="m-ib m-ly-nx-btn"')}
                </div>
                <div id="m-ly-viewport"></div>
                <div id="m-ly-opts-sheet" class="m-ly-popover">
                    <div class="m-lsrc-hdr">LYRICS TIMING</div>
                    <div class="m-sync-controls">
                        <button type="button" class="m-sync-btn" data-a="of-5">-0.5</button>
                        <button type="button" class="m-sync-btn" data-a="of-">-0.1</button>
                        <button type="button" class="m-sync-val" id="m-of" data-a="of0">${(Number(window._lyricsTimeOffset || 0) > 0 ? '+' : '') + Number(window._lyricsTimeOffset || 0).toFixed(1)}s</button>
                        <button type="button" class="m-sync-btn" data-a="of+">+0.1</button>
                        <button type="button" class="m-sync-btn" data-a="of+5">+0.5</button>
                    </div>
                    <div class="m-lopt-div"></div>
                    <div id="m-ly-sources-list"></div>
                </div>
                <div class="m-ly-bottom-dock">
                    <div class="m-ly-bar-wrap" id="m-ly-bar-wrap">
                        <div class="m-ly-bar-hit" id="m-ly-bar-hit">
                            <div class="m-ly-bar" id="m-ly-br" role="slider" aria-label="Seek">
                                <i id="m-ly-bf"></i>
                            </div>
                        </div>
                        <div class="m-ly-time-row">
                            <span id="m-ly-t1">0:00</span>
                            <span id="m-ly-t2">-0:00</span>
                        </div>
                    </div>
                    <div class="m-ly-fab-row">
                        <button type="button" class="m-ly-fab" id="m-ly-qu" data-a="qu" aria-label="Queue" title="Queue">
                            ${ic('list', 17, 2)}
                        </button>
                        <button type="button" class="m-ly-fab" id="m-ly-opts" data-a="lopt" aria-label="Lyrics options" title="Lyrics options">
                            <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><line x1="4" y1="21" x2="4" y2="14"/><line x1="4" y1="10" x2="4" y2="3"/><line x1="12" y1="21" x2="12" y2="12"/><line x1="12" y1="8" x2="12" y2="3"/><line x1="20" y1="21" x2="20" y2="16"/><line x1="20" y1="12" x2="20" y2="3"/><line x1="1" y1="14" x2="7" y2="14"/><line x1="9" y1="8" x2="15" y2="8"/><line x1="17" y1="16" x2="23" y2="16"/></svg>
                        </button>
                        <button type="button" class="m-ly-fab" id="m-ly-back" data-a="ly" aria-label="Close lyrics" title="Back">
                            <svg width="17" height="17" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round"><path d="M5 9l7 7 7-7"/></svg>
                        </button>
                    </div>
                </div>
            </div>
        `;

        updatePlayerBackdrop(pl.querySelector('.m-pl-bg'), hdCover);
        if (state.lyricsOpen) attachPcLyricsToMobile();
        syncProgressUI(forceScrollReset);
    }

    function renderMobileLyricsSources() {
        const listEl = $('m-ly-sources-list');
        const btn = $('m-ly-opts');
        const sources = Array.isArray(window._availableLyricsSources) ? window._availableLyricsSources : [];
        const idx = Number(window._currentLyricsSourceIndex || 0);
        if (btn) {
            btn.classList.toggle('has-multi', sources.length > 1);
            btn.setAttribute('title', sources.length > 1 ? `Lyrics options (${idx + 1}/${sources.length})` : 'Lyrics options');
        }
        if (!listEl) return;
        if (!sources.length) {
            listEl.innerHTML = `<div class="m-lsrc-hdr">LYRICS PROVIDER</div><div class="m-lsrc-empty">No alternate sources for this track</div>`;
            return;
        }
        listEl.innerHTML = `<div class="m-lsrc-hdr">LYRICS PROVIDER (${idx + 1}/${sources.length})</div>` + sources.map((src, sIdx) => {
            const name = src.name || src.provider || src.provider_badge || 'Lyrics';
            const tag = src.type === 'word_synced' ? 'Word' : (src.type === 'plain_text' ? 'Plain' : 'Line');
            return `<button type="button" class="m-lsrc-row${sIdx === idx ? ' active' : ''}" data-lsrc="${sIdx}">
                <span class="m-lsrc-name">${esc(name)}</span>
                <span class="m-lsrc-tag">${esc(tag)}</span>
            </button>`;
        }).join('');
    }

    let _flipToken = 0;

    function toggleLyricsWithFlip(opening) {
        const plEl = $('m-pl');
        const lyEl = $('m-ly');
        const pa = $('m-pa');
        const hdrArt = $('m-ly-hdr-art');
        if (!plEl || !lyEl) return;

        const token = ++_flipToken;

        // 1. Measure source slot BEFORE toggling any classes (zero DOM rebuilds!)
        const srcEl = opening ? pa : hdrArt;
        const fromRect = srcEl ? srcEl.getBoundingClientRect() : null;
        const imgUrl = (pa && pa.querySelector('img')?.src) || (hdrArt && hdrArt.src) || '';

        // 2. Move existing lyrics host into viewport cheaply (NO renderLyrics yet!)
        if (opening) {
            mountExistingLyricsHost();
            plEl.classList.add('lyrics-active');
            lyEl.classList.add('on');
            document.querySelectorAll('#m-pl [data-a="ly"]').forEach(b => b.classList.add('is-active'));
            syncProgressUI(true);
        } else {
            $('m-ly-opts-sheet')?.classList.remove('on');
            plEl.classList.remove('lyrics-active');
            lyEl.classList.remove('on');
            document.querySelectorAll('#m-pl [data-a="ly"]').forEach(b => b.classList.remove('is-active'));
            syncProgressUI(true);
        }

        // 3. Measure destination slot AFTER layout flush and fly single GPU clone
        const dstEl = opening ? hdrArt : pa;
        if (!pa || !hdrArt || !fromRect || !dstEl || !imgUrl || fromRect.width < 10) {
            if (opening) setTimeout(() => { if (token === _flipToken && state.lyricsOpen) attachPcLyricsToMobile(false); }, 60);
            return;
        }

        const prevPaTrans = pa.style.transition;
        pa.style.transition = 'none';
        void dstEl.offsetWidth;
        const toRect = dstEl.getBoundingClientRect();
        pa.style.transition = prevPaTrans;

        if (toRect.width < 10) {
            if (opening) setTimeout(() => { if (token === _flipToken && state.lyricsOpen) attachPcLyricsToMobile(false); }, 60);
            return;
        }
        const flyer = document.createElement('img');
        flyer.src = imgUrl;
        flyer.alt = '';
        // Match exact scaled corner radius of #m-pa (14px @ 342px -> ~2px @ 48px) with zero pop
        const flyerRadius = opening ? '14px' : '2px';
        flyer.style.cssText = `position:fixed;left:${fromRect.left.toFixed(1)}px;top:${fromRect.top.toFixed(1)}px;width:${fromRect.width.toFixed(1)}px;height:${fromRect.height.toFixed(1)}px;border-radius:${flyerRadius};object-fit:cover;z-index:100020;pointer-events:none;transform-origin:top left;will-change:transform;`;
        document.body.appendChild(flyer);

        const dx = toRect.left - fromRect.left;
        const dy = toRect.top - fromRect.top;
        const sx = toRect.width / fromRect.width;
        const sy = toRect.height / fromRect.height;

        pa.style.visibility = 'hidden';
        hdrArt.style.visibility = 'hidden';

        const anim = flyer.animate([
            { transform: 'translate3d(0,0,0) scale(1,1)' },
            { transform: `translate3d(${dx.toFixed(1)}px,${dy.toFixed(1)}px,0) scale(${sx.toFixed(4)},${sy.toFixed(4)})` }
        ], {
            duration: 320,
            easing: 'cubic-bezier(0.22, 1, 0.36, 1)',
            fill: 'forwards'
        });

        let done = false;
        const finish = () => {
            if (done) return;
            done = true;
            pa.style.visibility = '';
            hdrArt.style.visibility = '';
            flyer.remove();
            // Render lyrics only if not already rendered for this song (zero pop/jump!)
            if (opening && token === _flipToken && state.lyricsOpen) {
                const vp = $('m-ly-viewport');
                const brNow = document.getElementById('braccato-desktop-lyrics');
                if (!brNow || !brNow.querySelector('.blyrics--line') || vp?.dataset.axioSig !== getLyricsSignature()) {
                    requestAnimationFrame(() => attachPcLyricsToMobile(false));
                }
            }
        };
        anim.onfinish = finish;
        anim.oncancel = finish;
        setTimeout(finish, 380);
    }

    function mountExistingLyricsHost() {
        const vp = $('m-ly-viewport');
        if (!vp) return;
        const br = document.getElementById('braccato-desktop-lyrics');
        const lc = document.getElementById('lyrics-container');
        if (br && br.parentElement !== vp) vp.appendChild(br);
        if (lc && lc.parentElement !== vp) vp.appendChild(lc);
        if (br) br.style.display = '';
    }

    function getLyricsSignature() {
        const cur = getCurrentTrack();
        const vid = cur?.videoId || cur?.title || '';
        const srcIdx = Number(window._currentLyricsSourceIndex || 0);
        const lyrList = typeof window.__axioGetLyricsData === 'function' ? window.__axioGetLyricsData() : [];
        const lyrType = window._currentLyricsType || '';
        return `${vid}|${srcIdx}|${lyrType}|${lyrList.length}`;
    }

    function attachPcLyricsToMobile(forceRender) {
        const vp = $('m-ly-viewport');
        if (!vp) return;
        mountExistingLyricsHost();
        if (!document.documentElement.dataset.lyricsTransition) {
            document.documentElement.dataset.lyricsTransition = 'cinematic';
        }
        const sig = getLyricsSignature();
        const brBefore = document.getElementById('braccato-desktop-lyrics');
        const hasRenderedLines = !!(brBefore && brBefore.querySelector('.blyrics--line'));
        if (typeof window.renderLyrics === 'function' && (forceRender || !hasRenderedLines || vp.dataset.axioSig !== sig)) {
            vp.dataset.axioSig = sig;
            try { window.renderLyrics(); } catch (e) {}
        }
        mountExistingLyricsHost();
        // Relayout & nudge Braccato clock so active line & scroll snap cleanly once visible
        const brAfter = document.getElementById('braccato-desktop-lyrics');
        if (brAfter && brAfter.renderer) {
            try {
                brAfter.renderer.relayout?.(true);
                brAfter.renderer.resumeAutoscroll?.();
            } catch (e) {}
        }
        renderMobileLyricsSources();
        const ofEl = $('m-of');
        if (ofEl) {
            const cur = Number(window._lyricsTimeOffset || 0);
            ofEl.textContent = `${cur > 0 ? '+' : ''}${cur.toFixed(1)}s`;
        }
    }

    function restorePcLyricsToDesktop() {
        const rp = document.getElementById('right-panel');
        if (!rp) return;
        const lc = document.getElementById('lyrics-container');
        const br = document.getElementById('braccato-desktop-lyrics');
        if (lc && lc.parentElement !== rp) rp.insertBefore(lc, rp.firstChild);
        if (br && br.parentElement !== rp) rp.insertBefore(br, rp.firstChild);
    }

    let _lastProgSec = -1;
    let _lastProgDur = -1;

    function syncProgressUI(force) {
        const audio = getAudioEl();
        if (!audio) return;
        const d = Number.isFinite(audio.duration) && audio.duration > 0 ? audio.duration : 0;
        const c = audio.currentTime || 0;
        const ratio = d > 0 ? Math.max(0, Math.min(1, c / d)) : 0;
        const cSec = c | 0;
        const dSec = d | 0;
        const secChanged = force || cSec !== _lastProgSec || dSec !== _lastProgDur;
        if (secChanged) {
            _lastProgSec = cSec;
            _lastProgDur = dSec;
        }

        if (state.lyricsOpen) {
            // GPU-only scaleX on visible lyrics bar; skip hidden main player bar
            const lbf = $('m-ly-bf');
            if (lbf) lbf.style.transform = `scaleX(${ratio.toFixed(4)})`;
            if (secChanged) {
                if ($('m-ly-t1')) $('m-ly-t1').textContent = fmt(c);
                if ($('m-ly-t2')) $('m-ly-t2').textContent = d > 0 ? `-${fmt(d - c)}` : '-0:00';
            }
            if (!force) return;
        }

        if ($('m-bf')) $('m-bf').style.width = `${(ratio * 100).toFixed(2)}%`;
        if (secChanged) {
            if ($('m-t1')) $('m-t1').textContent = fmt(c);
            if ($('m-t2')) $('m-t2').textContent = d > 0 ? `-${fmt(d - c)}` : '-0:00';
        }
        const playing = !audio.paused;
        const mpPp = document.querySelector('#m-mp [data-a="pp"]');
        const plPp = document.querySelector('#m-pl [data-a="pp"]');
        if (mpPp && (mpPp.getAttribute('aria-label') === 'Pause') !== playing) {
            mpPp.innerHTML = ic(playing ? 'pause' : 'play', 20);
            mpPp.setAttribute('aria-label', playing ? 'Pause' : 'Play');
        }
        if (plPp && (plPp.getAttribute('aria-label') === 'Pause') !== playing) {
            plPp.innerHTML = ic(playing ? 'pause' : 'play', 38);
            plPp.setAttribute('aria-label', playing ? 'Pause' : 'Play');
        }
    }

    function renderQueueSheet() {
        const qs = $('m-qs');
        if (!qs) return;
        const cur = getCurrentTrack();
        const audio = getAudioEl();
        const playing = audio ? !audio.paused : false;
        const qInfo = typeof window.__axioGetQueue === 'function' ? window.__axioGetQueue() : null;
        const rawList = qInfo && Array.isArray(qInfo.list) ? qInfo.list : (Array.isArray(window.songQueue) ? window.songQueue : []);
        const curIdx = qInfo && typeof qInfo.index === 'number' ? qInfo.index : -1;
        const upNext = rawList
            .map((item, idx) => ({ item, idx }))
            .filter(({ idx, item }) => item && (curIdx >= 0 ? idx > curIdx : true));
        if (!upNext.length && !window._isQueueLoading && (cur?.videoId || cur?.title) && typeof window.__axioEnsureQueue === 'function') {
            if (!renderQueueSheet._ensuringFor || renderQueueSheet._ensuringFor !== (cur.videoId || cur.title)) {
                renderQueueSheet._ensuringFor = cur.videoId || cur.title;
                window.__axioEnsureQueue();
            }
        }
        let html = `
            <div class="m-hr" style="height:44px;position:sticky;top:-12px;background:rgba(28,28,30,0.96);z-index:2;padding:4px 0;">
                <b style="flex:1;font-size:22px;">Queue</b>
                <button data-a="qc" style="color:#fa243c;font-size:17px;margin-right:6px;">Clear</button>
                ${ib('down', 'Close queue', 22, 'data-a="qx"')}
            </div>
            <div class="m-m" style="font-size:13px;font-weight:600;margin:14px 0 4px;">NOW PLAYING</div>
            <div class="m-row" style="cursor:default;">${artHtml(cur.cover, 48, 6)}<div class="m-tx"><b>${esc(cur.title)}</b><span>${esc(cur.artist)}</span></div><span class="m-eq${playing ? '' : ' paused'}"><i></i><i></i><i></i></span></div>
            <div class="m-m" style="font-size:13px;font-weight:600;margin:16px 0 4px;">UP NEXT${upNext.length ? ` (${upNext.length})` : ''}</div>
        `;
        if (!upNext.length) {
            html += `<p class="m-m" style="padding:24px 0;text-align:center;">${window._isQueueLoading ? 'Loading recommendations...' : 'Nothing up next'}</p>`;
        } else {
            html += upNext.map(({ item, idx }) => `<div class="m-row" data-qi="${idx}">${artHtml(item.cover || item.thumbnail || 'default_cover.jpg', 48, 6)}<div class="m-tx"><b>${esc(item.title)}</b><span>${esc(item.artist || item.uploader || 'Unknown Artist')}</span></div>${ic('drag', 20)}</div>`).join('');
        }
        qs.innerHTML = html;
    }

    function openContextMenu(track) {
        if (!track) return;
        state.menuTrack = track;
        const liked = isTrackLiked(track);
        const actions = [
            ['plus', 'Play Next'],
            ['list', 'Add to Queue'],
            ['plus', 'Add to Playlist'],
            ['heart', liked ? 'Unlike' : 'Like'],
            ['dl', 'Download'],
            ['user', 'Go to Artist'],
            ['share', 'Share']
        ];
        $('m-mn').innerHTML = `
            <div style="width:36px;height:5px;border-radius:3px;background:#48484a;margin:0 auto 12px;"></div>
            <div style="display:flex;align-items:center;gap:12px;padding-bottom:14px;border-bottom:.5px solid #38383a;">
                ${artHtml(track.cover, 56, 8)}
                <div style="min-width:0;"><b style="font-size:17px;display:block;white-space:nowrap;overflow:hidden;text-overflow:ellipsis;">${esc(track.title)}</b><div class="m-m" style="font-size:14px;">${esc(track.artist)}</div></div>
            </div>
            ${actions.map((a) => `<button class="m-ma" data-act="${esc(a[1])}"><span>${esc(a[1])}</span>${ic(a[0], 22)}</button>`).join('')}
        `;
        $('m-mn').classList.add('on');
        $('m-sc').classList.add('on');
    }

    function closeModals() {
        $('m-mn').classList.remove('on');
        $('m-sc').classList.remove('on');
    }

    function renderSettings() {
        const setEl = $('m-set');
        if (!setEl) return;
        const tg = (id, on) => `<button class="m-tg${on ? ' on' : ''}" data-set-tg="${id}" role="switch" aria-checked="${!!on}"></button>`;
        const sl = (id, val) => `<input type="range" data-set-sl="${id}" min="10" max="100" value="${val}">`;
        const ch = (t, act) => `<span class="m-m" ${act ? `data-set-ch="${act}" style="cursor:pointer;"` : ''}>${esc(t)} ${ic('chev', 12)}</span>`;
        setEl.innerHTML = `
            <div class="m-hr"><h1 class="m-h1" style="flex:1;">Settings</h1><button data-a="sx" style="color:#fa243c;font-size:17px;font-weight:600;">Done</button></div>
            <div class="m-gh">Appearance &amp; Background</div>
            <div class="m-gp">
                <div><span>Liquid shader speed</span>${sl('speed', 60)}</div>
                <div><span>Background brightness</span>${sl('bright', 50)}</div>
            </div>
            <div class="m-gh">Lyrics</div>
            <div class="m-gp">
                <div><span>Romanization</span>${tg('romanize', !!window._lyricsRomanizationEnabled)}</div>
                <div><span>Animation style</span>${ch(state.animNames[state.animIdx], 'anim')}</div>
            </div>
            <div class="m-gh">Audio &amp; Playback</div>
            <div class="m-gp">
                <div><span>Crossfade</span>${tg('crossfade', true)}</div>
                <div><span>Offline cache</span>${tg('cache', true)}</div>
                <div><span>Taste preferences</span>${ch('Edit', 'taste')}</div>
            </div>
            <div class="m-gh">Account</div>
            <div class="m-gp">
                <div><span>YouTube Music Sync</span>${ch('Manage', 'yt')}</div>
            </div>
        `;
    }

    function openSeeAll(title, customTracks, customKind) {
        const sp = $('m-sp');
        const sa = $('m-sa');
        if (!sp || !sa) return;
        const wr = (idx, html) => `<div class="m-si" style="--d:${idx}">${html}</div>`;
        let h = wr(0, `<h1 class="m-h1">${esc(title)}</h1>`);
        const kind = customKind || (title === 'Quick Picks' || title === 'New releases' ? 'c' : title === 'Followed & Favorite Artists' ? 'a' : title === 'Mood Radio' ? 't' : title === 'This year in music' ? 'b' : title.includes('biggest hits') ? 'k' : 'r');
        const tracks = customTracks || (title === 'Quick Picks' ? state.sections.quickPicks : title === 'New releases' ? state.sections.newReleases : title.includes('biggest hits') ? state.sections.biggestHits : state.sections.pickedForNow);

        if ('crk'.includes(kind) && tracks.length) {
            const firstKey = regTrack(tracks[0]);
            const randKey = regTrack(tracks[(Math.random() * tracks.length) | 0]);
            h += wr(1, `<div style="display:flex;gap:12px;margin:14px 0 8px;">
                <button class="m-qc" data-tk="${esc(firstKey)}" style="height:48px;flex-direction:row;align-items:center;justify-content:center;gap:8px;">${ic('play', 18)}<span style="color:#fa243c;font-weight:600;">Play</span></button>
                <button class="m-qc" data-tk="${esc(randKey)}" style="height:48px;flex-direction:row;align-items:center;justify-content:center;gap:8px;">${ic('shuf', 18)}<span style="color:#fa243c;font-weight:600;">Shuffle</span></button>
            </div>`);
        }

        if (kind === 'c') {
            h += `<div style="display:grid;grid-template-columns:1fr 1fr;gap:18px 14px;margin-top:12px;">${tracks.map((t, i) => wr(i + 2, capHtml(t))).join('')}</div>`;
        } else if (kind === 'r' || kind === 'k') {
            h += tracks.map((t, i) => wr(i + 2, rowHtml(t, null, kind === 'k' ? `<span style="width:22px;text-align:center;font-size:20px;font-weight:600;color:#98989d;">${i + 1}</span>` : ''))).join('');
        } else if (kind === 'a') {
            h += `<div style="display:grid;grid-template-columns:repeat(3,1fr);gap:20px 12px;margin-top:16px;">${state.sections.artists.map((a, i) => wr(i + 1, `<div data-ar="${esc(a.browseId || a.name)}" style="text-align:center;cursor:pointer;">${artHtml(a.cover || 'default_cover.jpg', 100, 50)}<div style="font-size:14px;font-weight:500;margin-top:8px;white-space:nowrap;overflow:hidden;text-overflow:ellipsis;">${esc(a.name)}</div></div>`)).join('')}</div>`;
        } else if (kind === 't') {
            h += `<div class="m-g2" style="margin-top:16px;">${state.sections.moods.map((m, i) => wr(i + 1, `<div class="m-tl" data-mq="${esc(m.query)}" data-mt="${esc(m.name)}" style="height:92px;background:radial-gradient(circle at 88% 20%,rgba(255,255,255,.14) 0 22%,transparent 23%),${m.color}">${esc(m.name)}</div>`)).join('')}</div>`;
        } else {
            const banners = [['YOUR YEAR', 'Replay 2026'], ['YOUR YEAR', 'Top Songs'], ['YOUR YEAR', 'Most Played Artists']];
            h += `<div style="margin-top:16px;">${banners.map((b, i) => wr(i + 1, `<div class="m-bn" data-replay="1" style="width:100%;margin-bottom:12px;background:radial-gradient(circle at 82% 28%,rgba(255,255,255,.13) 0 26%,transparent 27%),${['#2e4a6b', '#9c2f43', '#1f4a4a'][i]}"><i>${b[0]}</i><b>${b[1]}</b></div>`)).join('')}</div>`;
        }

        sa.innerHTML = h;
        $('m-st').textContent = title;
        sa.scrollTop = 0;
        $('m-sb').style.opacity = 0;
        $('m-st').style.opacity = 0;
        sp.classList.remove('go', 'rdy');
        void sp.offsetWidth;
        sp.classList.add('on');
        $('m-app').classList.add('pu');
        clearTimeout(openSeeAll._a);
        clearTimeout(openSeeAll._b);
        openSeeAll._a = setTimeout(() => sp.classList.add('go'), 80);
        openSeeAll._b = setTimeout(() => sp.classList.add('rdy'), 1400);
        pushNavState('sp');
    }

    function closeSeeAll() {
        const sp = $('m-sp');
        if (sp) sp.classList.remove('on', 'go', 'rdy');
        if ($('m-app')) $('m-app').classList.remove('pu');
    }

    function bindEvents() {
        const app = $('m-app');
        if (!app || app.dataset.bound) return;
        app.dataset.bound = '1';

        app.addEventListener('click', (e) => {
            const T = e.target;
            let x;

            if ((x = T.closest('[data-act]'))) {
                const act = x.dataset.act;
                const tr = state.menuTrack;
                if (tr) {
                    if (act === 'Play Next' && typeof window.__axioAddToQueue === 'function') { window.__axioAddToQueue(tr, true); toast('Playing next'); }
                    else if (act === 'Add to Queue' && typeof window.__axioAddToQueue === 'function') { window.__axioAddToQueue(tr, false); toast('Added to queue'); }
                    else if (act === 'Like' || act === 'Unlike') {
                        const wasLiked = isTrackLiked(tr);
                        if (typeof window.toggleLike === 'function') window.toggleLike(tr);
                        else if (typeof window.toggleLikeFromLib === 'function') window.toggleLikeFromLib(tr.videoId || '', encodeURIComponent(tr.title), tr.artist);
                        toast(wasLiked ? 'Removed from Liked Songs' : 'Added to Liked Songs');
                        setTimeout(() => { renderFullPlayer(false); renderLibrary(); }, 180);
                    } else if (act === 'Add to Playlist' && typeof window.openAddToPlaylistPopup === 'function') {
                        window.openAddToPlaylistPopup(tr);
                    } else if (act === 'Download' && tr.videoId) {
                        window.open(`/api/download?id=${encodeURIComponent(tr.videoId)}&title=${encodeURIComponent(tr.title)}`, '_blank');
                        toast('Starting download');
                    } else if (act === 'Go to Artist' && typeof window.showArtistPage === 'function') {
                        window.showArtistPage(tr.artist.split(',')[0].trim());
                    } else if (act === 'Share') {
                        if (navigator.share) navigator.share({ title: tr.title, text: `${tr.title} — ${tr.artist}`, url: location.href }).catch(() => {});
                        else toast('Link copied');
                    }
                }
                return closeModals();
            }

            if (T.closest('#m-sc')) {
                $('m-qs').classList.remove('on');
                return closeModals();
            }

            if (T.closest('#m-ly-viewport') || (T.closest('#m-ly') && !T.closest('.m-ly-popover') && !T.closest('.m-ly-fab-row'))) {
                $('m-ly-opts-sheet')?.classList.remove('on');
            }

            if ((x = T.closest('[data-mk]'))) {
                e.stopPropagation();
                return openContextMenu(state.trackRegistry.get(x.dataset.mk));
            }

            if ((x = T.closest('[data-a]'))) {
                const a = x.dataset.a;
                e.stopPropagation();
                const audio = getAudioEl();
                if (a === 'pp') {
                    x.classList.remove('anim-pop'); void x.offsetWidth; x.classList.add('anim-pop');
                    const btn = document.getElementById('play-pause-btn');
                    if (btn && !btn.disabled) btn.click();
                    else if (audio && audio.src) audio.paused ? audio.play() : audio.pause();
                    else playTrackObj(getCurrentTrack());
                    setTimeout(() => { renderMiniPlayer(); renderFullPlayer(false); }, 60);
                } else if (a === 'nx') {
                    x.classList.remove('anim-nudge-r'); void x.offsetWidth; x.classList.add('anim-nudge-r');
                    const nBtn = document.getElementById('next-btn');
                    if (nBtn && !nBtn.disabled) nBtn.click();
                    else playTrackObj(getCurrentTrack());
                } else if (a === 'pv') {
                    x.classList.remove('anim-nudge-l'); void x.offsetWidth; x.classList.add('anim-nudge-l');
                    const pBtn = document.getElementById('prev-btn');
                    if (pBtn && !pBtn.disabled) pBtn.click();
                } else if (a === 'sh') {
                    state.shuffle = !state.shuffle;
                    x.classList.toggle('is-active', state.shuffle);
                    x.classList.remove('anim-pop'); void x.offsetWidth; x.classList.add('anim-pop');
                    if (typeof window.toggleShuffle === 'function') window.toggleShuffle();
                    toast(state.shuffle ? 'Shuffle On' : 'Shuffle Off');
                } else if (a === 'rp') {
                    state.repeatMode = (state.repeatMode + 1) % 3;
                    x.classList.toggle('is-active', state.repeatMode > 0);
                    x.classList.remove('anim-pop'); void x.offsetWidth; x.classList.add('anim-pop');
                    if (typeof window.cycleRepeatMode === 'function') window.cycleRepeatMode();
                    else document.getElementById('player-repeat-btn')?.click();
                    toast(state.repeatMode === 0 ? 'Repeat Off' : state.repeatMode === 1 ? 'Repeat All' : 'Repeat One');
                } else if (a === 'lk') {
                    const cur = getCurrentTrack();
                    if (typeof window.toggleLike === 'function') window.toggleLike(cur);
                    else if (typeof window.toggleLikeFromLib === 'function') window.toggleLikeFromLib(cur.videoId || '', encodeURIComponent(cur.title), cur.artist);
                    setTimeout(() => { renderFullPlayer(false); renderLibrary(); }, 180);
                } else if (a === 'dots') {
                    if (window.__axioDotsPlayer && typeof window.__axioDotsPlayer.open === 'function') {
                        window.__axioDotsPlayer.open();
                    }
                } else if (a === 'cl') {
                    $('m-pl').classList.remove('on');
                    $('m-pl').classList.remove('lyrics-active');
                    $('m-ly').classList.remove('on');
                    $('m-ly-opts-sheet')?.classList.remove('on');
                    state.lyricsOpen = false;
                    $('m-mp').classList.remove('hide');
                } else if (a === 'ly') {
                    const opening = !state.lyricsOpen;
                    state.lyricsOpen = opening;
                    toggleLyricsWithFlip(opening);
                    if (opening) pushNavState('ly');
                } else if (a === 'qu') {
                    renderQueueSheet();
                    $('m-qs').classList.add('on');
                    $('m-sc').classList.add('on');
                    pushNavState('qs');
                } else if (a === 'qx' || a === 'qc') {
                    if (a === 'qc') {
                        if (typeof window.__axioClearQueue === 'function') window.__axioClearQueue();
                        else if (Array.isArray(window.songQueue)) window.songQueue.length = 0;
                        renderQueueSheet();
                    } else {
                        $('m-qs').classList.remove('on');
                        $('m-sc').classList.remove('on');
                    }
                } else if (a === 'sb') {
                    closeSeeAll();
                } else if (a === 'sx') {
                    $('m-set').classList.remove('on');
                } else if (a === 'lopt') {
                    renderMobileLyricsSources();
                    const ofEl = $('m-of');
                    if (ofEl) {
                        const cur = Number(window._lyricsTimeOffset || 0);
                        ofEl.textContent = `${cur > 0 ? '+' : ''}${cur.toFixed(1)}s`;
                    }
                    $('m-ly-opts-sheet')?.classList.toggle('on');
                } else if (a === 'of-' || a === 'of+' || a === 'of-5' || a === 'of+5' || a === 'of0') {
                    const deltaMap = { 'of-': -0.1, 'of+': 0.1, 'of-5': -0.5, 'of+5': 0.5 };
                    if (a === 'of0') {
                        const cur = Number(window._lyricsTimeOffset || 0);
                        if (typeof window.adjustLyricsOffset === 'function') window.adjustLyricsOffset(-cur);
                        else window._lyricsTimeOffset = 0;
                    } else {
                        const delta = deltaMap[a];
                        if (typeof window.adjustLyricsOffset === 'function') window.adjustLyricsOffset(delta);
                        else window._lyricsTimeOffset = Number(((window._lyricsTimeOffset || 0) + delta).toFixed(1));
                    }
                    const nextOff = Number(window._lyricsTimeOffset || 0);
                    state.offset = nextOff;
                    if ($('m-of')) $('m-of').textContent = `${nextOff > 0 ? '+' : ''}${nextOff.toFixed(1)}s`;
                } else if (a === 'an') {
                    state.animIdx = (state.animIdx + 1) % state.animNames.length;
                    const modes = ['cinematic', 'spring', 'slide'];
                    document.documentElement.dataset.lyricsTransition = modes[state.animIdx % modes.length];
                    if ($('m-an')) $('m-an').textContent = state.animNames[state.animIdx];
                }
                return;
            }

            if ((x = T.closest('[data-lsrc]'))) {
                const sIdx = Number(x.dataset.lsrc);
                if (typeof window.switchLyricsSource === 'function') {
                    Promise.resolve(window.switchLyricsSource(sIdx, e)).then(() => {
                        renderMobileLyricsSources();
                    });
                }
                $('m-ly-opts-sheet')?.classList.remove('on');
                return;
            }

            if ((x = T.closest('[data-qi]'))) {
                const idx = Number(x.dataset.qi);
                if (typeof window.__axioPlayQueueIndex === 'function') {
                    window.__axioPlayQueueIndex(idx);
                    $('m-qs').classList.remove('on');
                    $('m-sc').classList.remove('on');
                } else if (Array.isArray(window.songQueue) && window.songQueue[idx]) {
                    playTrackObj(window.songQueue[idx]);
                    $('m-qs').classList.remove('on');
                    $('m-sc').classList.remove('on');
                }
                return;
            }

            if ((x = T.closest('[data-tk]'))) return playTrackObj(state.trackRegistry.get(x.dataset.tk));
            if ((x = T.closest('[data-ar]'))) {
                if (typeof window.showArtistPage === 'function') window.showArtistPage(x.dataset.ar);
                return;
            }
            if ((x = T.closest('[data-plid]'))) {
                if (typeof window.openPlaylistPage === 'function') window.openPlaylistPage(x.dataset.plid);
                return;
            }
            if ((x = T.closest('[data-mq]'))) {
                const q = x.dataset.mq;
                const mt = x.dataset.mt || 'Mix';
                openSeeAll(mt, [], 'r');
                fetch(`/api/search_category?q=${encodeURIComponent(q)}&type=songs`).then((r) => (r.ok ? r.json() : null)).then((d) => {
                    const list = normalizeList((d && (d.results || d.songs)) || []);
                    if (list.length) openSeeAll(mt, list, 'r');
                }).catch(() => {});
                return;
            }
            if (T.closest('[data-replay]')) {
                const liked = normalizeList(typeof window.getLikedSongs === 'function' ? window.getLikedSongs() : []);
                const hist = normalizeList(JSON.parse(localStorage.getItem('music_history_full') || '[]'));
                const combined = liked.length || hist.length ? normalizeList([...liked, ...hist]) : state.sections.quickPicks;
                return openSeeAll('Replay 2026', combined.slice(0, 16), 'k');
            }
            if ((x = T.closest('#m-tb button'))) {
                closeSeeAll();
                if (x.dataset.v === 'library') renderLibrary();
                return nav(x.dataset.v);
            }
            if (T.closest('#m-pf')) {
                renderSettings();
                $('m-set').classList.add('on');
                pushNavState('set');
                return;
            }
            if ((x = T.closest('[data-sa]'))) return openSeeAll(x.dataset.sa);
            if ((x = T.closest('[data-ltab]'))) {
                state.libTab = x.dataset.ltab;
                return renderLibrary();
            }
            if ((x = T.closest('[data-qc]'))) {
                const kind = x.dataset.qc;
                if (kind === 'new' && typeof window.openCreatePlaylistModal === 'function') return window.openCreatePlaylistModal();
                if (kind === 'import' && typeof window.openImportPlaylistModal === 'function') return window.openImportPlaylistModal();
                if (kind === 'liked') { state.libTab = 'Liked Songs'; return renderLibrary(); }
            }
            if ((x = T.closest('[data-set-tg]'))) {
                const key = x.dataset.setTg;
                if (key === 'romanize') {
                    const btn = document.getElementById('lyrics-romanize-btn');
                    if (btn) btn.click();
                    else {
                        window._lyricsRomanizationEnabled = !window._lyricsRomanizationEnabled;
                        localStorage.setItem('axio_lyrics_romanize', window._lyricsRomanizationEnabled ? 'true' : 'false');
                        if (typeof window.renderLyrics === 'function') window.renderLyrics();
                    }
                    x.classList.toggle('on', !!window._lyricsRomanizationEnabled);
                    x.setAttribute('aria-checked', String(!!window._lyricsRomanizationEnabled));
                    toast(window._lyricsRomanizationEnabled ? 'Romanization On' : 'Romanization Off');
                    return;
                }
                x.classList.toggle('on');
                x.setAttribute('aria-checked', x.classList.contains('on'));
                return;
            }
            if ((x = T.closest('[data-set-ch]'))) {
                if (x.dataset.setCh === 'taste' && typeof window.openTasteOnboarding === 'function') window.openTasteOnboarding(true);
                else if (x.dataset.setCh === 'yt' && typeof window.openLoginPortal === 'function') window.openLoginPortal();
                else if (x.dataset.setCh === 'yt') document.getElementById('axio-login-screen')?.classList.remove('login-dismissed');
                else toast('Updated');
                return;
            }
            if (T.closest('[data-go-search]')) {
                nav('search');
                setTimeout(() => $('m-si')?.focus(), 260);
                return;
            }
            if (T.closest('#m-mp')) {
                $('m-pl').classList.add('on');
                $('m-mp').classList.add('hide');
                pushNavState('pl');
                return;
            }
            if (T.closest('#m-bar-hit') || T.closest('#m-br')) {
                const audio = getAudioEl();
                const barEl = $('m-br');
                if (audio && barEl && Number.isFinite(audio.duration) && audio.duration > 0) {
                    const r = barEl.getBoundingClientRect();
                    audio.currentTime = Math.max(0, Math.min(1, (e.clientX - r.left) / r.width)) * audio.duration;
                    syncProgressUI();
                }
            }
        });

        // Sticky header fade + swipe-back on #m-sp
        const sa = $('m-sa');
        const sp = $('m-sp');
        const pl = $('m-pl');

        // Live pointer/touch scrubbing on both Main Player (#m-bar-hit) & Lyrics Dock (#m-ly-bar-hit)
        if (pl && !pl.dataset.scrubBound) {
            pl.dataset.scrubBound = '1';
            let activeScrub = null; // 'main' | 'lyrics' | null
            const applyScrub = (clientX, mode) => {
                const isLy = mode === 'lyrics';
                const barEl = $(isLy ? 'm-ly-br' : 'm-br');
                const audio = getAudioEl();
                if (!barEl || !audio || !Number.isFinite(audio.duration) || audio.duration <= 0) return;
                const r = barEl.getBoundingClientRect();
                const pct = Math.max(0, Math.min(1, (clientX - r.left) / Math.max(1, r.width)));
                if (isLy) {
                    const fill = $('m-ly-bf');
                    if (fill) fill.style.transform = `scaleX(${pct.toFixed(4)})`;
                    if ($('m-ly-t1')) $('m-ly-t1').textContent = fmt(pct * audio.duration);
                    if ($('m-ly-t2')) $('m-ly-t2').textContent = '-' + fmt(Math.max(0, audio.duration - pct * audio.duration));
                } else {
                    const fill = $('m-bf');
                    if (fill) fill.style.width = `${(pct * 100).toFixed(2)}%`;
                    if ($('m-t1')) $('m-t1').textContent = fmt(pct * audio.duration);
                    if ($('m-t2')) $('m-t2').textContent = '-' + fmt(Math.max(0, audio.duration - pct * audio.duration));
                }
                return pct;
            };
            pl.addEventListener('pointerdown', (e) => {
                const lyHit = e.target.closest('#m-ly-bar-hit');
                const mainHit = !lyHit ? e.target.closest('#m-bar-hit') : null;
                const hit = lyHit || mainHit;
                if (!hit) return;
                e.stopPropagation();
                activeScrub = lyHit ? 'lyrics' : 'main';
                $(lyHit ? 'm-ly-bar-wrap' : 'm-bar-wrap')?.classList.add('scrubbing');
                try { hit.setPointerCapture(e.pointerId); } catch (_) {}
                applyScrub(e.clientX, activeScrub);
            });
            pl.addEventListener('pointermove', (e) => {
                if (!activeScrub) return;
                e.stopPropagation();
                applyScrub(e.clientX, activeScrub);
            });
            const endScrub = (e) => {
                if (!activeScrub) return;
                const mode = activeScrub;
                activeScrub = null;
                $(mode === 'lyrics' ? 'm-ly-bar-wrap' : 'm-bar-wrap')?.classList.remove('scrubbing');
                const pct = applyScrub(e.clientX, mode);
                const audio = getAudioEl();
                if (pct !== undefined && audio && Number.isFinite(audio.duration) && audio.duration > 0) {
                    audio.currentTime = pct * audio.duration;
                    _lastProgSec = -1;
                }
            };
            pl.addEventListener('pointerup', endScrub);
            pl.addEventListener('pointercancel', endScrub);
        }

        // Drag-down vertical minimize gesture on Full Player (#m-pl) — supports both touch & pointer
        if (pl) {
            let y0 = null;
            let dy = 0;
            let startT = 0;
            const startDrag = (clientY, target, e) => {
                if (!pl.classList.contains('on') || state.lyricsOpen) return false;
                if (target && target.closest && target.closest('button, input, #m-br, #m-bar-hit, [role="slider"], #m-qs, #m-ly-opts-sheet')) return false;
                if (target && target.tagName === 'IMG' && e && e.cancelable) e.preventDefault();
                y0 = clientY;
                dy = 0;
                startT = Date.now();
                pl.classList.add('drag');
                return true;
            };
            const moveDrag = (clientY, e) => {
                if (y0 == null) return;
                dy = Math.max(0, clientY - y0);
                if (dy > 4 && e && e.cancelable) e.preventDefault();
                pl.style.transform = `translateY(${dy}px)`;
            };
            const endPlDrag = () => {
                if (y0 == null) return;
                const elapsed = Math.max(1, Date.now() - startT);
                const velocity = dy / elapsed;
                y0 = null;
                pl.classList.remove('drag');
                pl.style.transform = '';
                if (dy > 90 || (dy > 35 && velocity > 0.35)) {
                    pl.classList.remove('on');
                    $('m-mp').classList.remove('hide');
                }
            };
            pl.addEventListener('touchstart', (e) => {
                if (e.touches && e.touches.length === 1) startDrag(e.touches[0].clientY, e.target, null);
            }, { passive: true });
            pl.addEventListener('touchmove', (e) => {
                if (e.touches && e.touches.length === 1) moveDrag(e.touches[0].clientY, e);
            }, { passive: false });
            pl.addEventListener('touchend', endPlDrag, { passive: true });
            pl.addEventListener('touchcancel', endPlDrag, { passive: true });
            pl.addEventListener('pointerdown', (e) => {
                if (e.pointerType === 'touch') return;
                if (startDrag(e.clientY, e.target, e)) {
                    try { pl.setPointerCapture(e.pointerId); } catch (err) {}
                }
            });
            pl.addEventListener('pointermove', (e) => {
                if (e.pointerType === 'touch') return;
                moveDrag(e.clientY, e);
            });
            pl.addEventListener('pointerup', (e) => { if (e.pointerType !== 'touch') endPlDrag(); });
            pl.addEventListener('pointercancel', (e) => { if (e.pointerType !== 'touch') endPlDrag(); });
        }

        // Hardware / Browser Back button support for Mobile V2 layers
        window.addEventListener('popstate', () => {
            if (!state.active) return;
            closeTopLayerFromPop();
        });

        // Observe desktop DOM #track-title AND #cover-art src so mobile ALWAYS updates name & cover immediately
        const syncFromDesktopDom = () => {
            if (!state.active) return;
            const t = document.getElementById('track-title')?.textContent?.trim();
            const a = document.getElementById('track-artist')?.textContent?.trim();
            const c = document.getElementById('cover-art')?.getAttribute('src');
            if (t && t !== 'Song Title' && t !== 'Select a song') {
                state.currentTrack = {
                    videoId: window.__axioActiveTrack?.videoId || window._forceQueueSong?.videoId || '',
                    title: t,
                    artist: a || 'Unknown Artist',
                    cover: (c && c !== 'default_cover.jpg') ? c : (window.__axioActiveTrack?.cover || state.currentTrack?.cover || 'default_cover.jpg')
                };
                renderMiniPlayer();
                renderFullPlayer(false);
            }
        };
        const domTitleEl = document.getElementById('track-title');
        if (domTitleEl && !domTitleEl.dataset.mObs) {
            domTitleEl.dataset.mObs = '1';
            new MutationObserver(syncFromDesktopDom).observe(domTitleEl, { childList: true, characterData: true, subtree: true });
        }
        const domArtistEl = document.getElementById('track-artist');
        if (domArtistEl && !domArtistEl.dataset.mObs) {
            domArtistEl.dataset.mObs = '1';
            new MutationObserver(syncFromDesktopDom).observe(domArtistEl, { childList: true, characterData: true, subtree: true });
        }
        const domCoverEl = document.getElementById('cover-art');
        if (domCoverEl && !domCoverEl.dataset.mObs) {
            domCoverEl.dataset.mObs = '1';
            new MutationObserver(syncFromDesktopDom).observe(domCoverEl, { attributes: true, attributeFilter: ['src'] });
        }
        if (sa) {
            sa.addEventListener('scroll', () => {
                const p = Math.min(1, sa.scrollTop / 44);
                $('m-sb').style.opacity = p;
                $('m-st').style.opacity = p;
                $('m-st').style.transform = `translateY(${(1 - p) * 8}px)`;
            }, { passive: true });
        }
        if (sp) {
            let x0 = null;
            let dx = 0;
            sp.addEventListener('pointerdown', (e) => {
                if (sp.classList.contains('on') && e.clientX < 32) {
                    x0 = e.clientX;
                    dx = 0;
                    sp.classList.add('drag');
                    app.classList.add('dg');
                    try { sp.setPointerCapture(e.pointerId); } catch (_) {}
                }
            });
            sp.addEventListener('pointermove', (e) => {
                if (x0 == null) return;
                dx = Math.max(0, e.clientX - x0);
                sp.style.transform = `translateX(${dx}px)`;
                app.style.setProperty('--p', Math.min(1, dx / window.innerWidth));
            });
            const endSwipe = () => {
                if (x0 == null) return;
                x0 = null;
                sp.classList.remove('drag');
                app.classList.remove('dg');
                sp.style.transform = '';
                app.style.setProperty('--p', 0);
                if (dx > 100) closeSeeAll();
            };
            sp.addEventListener('pointerup', endSwipe);
            sp.addEventListener('pointercancel', endSwipe);
        }

        // Sync with real window.audioPlayer events + lightweight YT/local progress heartbeat
        const audio = getAudioEl();
        if (audio && !window.__axioMobileAudioBound) {
            window.__axioMobileAudioBound = true;
            audio.addEventListener('timeupdate', syncProgressUI);
            audio.addEventListener('play', () => { syncProgressUI(); renderMiniPlayer(); renderFullPlayer(false); });
            audio.addEventListener('playing', () => { syncProgressUI(); });
            audio.addEventListener('pause', () => { syncProgressUI(); renderMiniPlayer(); renderFullPlayer(false); });
            audio.addEventListener('ended', () => { syncProgressUI(); });
            audio.addEventListener('loadedmetadata', () => { syncProgressUI(); renderMiniPlayer(); renderFullPlayer(false); });
            setInterval(() => {
                if (state.active && audio && !audio.paused) syncProgressUI();
            }, 350);
        }
        window.addEventListener('axio:queuechange', () => {
            if (state.active && $('m-qs')?.classList.contains('on')) renderQueueSheet();
        });

        window.__axioMobileBridge = {
            getTrack: () => getCurrentTrack(),
            isLiked: () => isTrackLiked(getCurrentTrack()),
            getShuffle: () => state.shuffle,
            getRepeatMode: () => state.repeatMode,
            openMore: () => openContextMenu(getCurrentTrack()),
            openQueue: () => {
                renderQueueSheet();
                $('m-qs')?.classList.add('on');
                $('m-sc')?.classList.add('on');
                pushNavState('qs');
            },
            openLyrics: () => {
                if (!state.lyricsOpen) {
                    state.lyricsOpen = true;
                    toggleLyricsWithFlip(true);
                    pushNavState('ly');
                }
            },
            syncFromExternal: () => {
                const isShuf = document.getElementById('player-shuffle-btn')?.classList.contains('active');
                if (typeof isShuf === 'boolean') state.shuffle = isShuf;
                const pcRep = document.getElementById('player-repeat-btn');
                if (pcRep) state.repeatMode = pcRep.classList.contains('repeat-one') ? 2 : pcRep.classList.contains('active') ? 1 : 0;
                const shEl = $('m-pl')?.querySelector('[data-a="sh"]');
                const rpEl = $('m-pl')?.querySelector('[data-a="rp"]');
                if (shEl) shEl.classList.toggle('is-active', !!state.shuffle);
                if (rpEl) rpEl.classList.toggle('is-active', state.repeatMode > 0);
                renderFullPlayer(false);
                renderMiniPlayer();
            }
        };
    }

    async function activateMobileV2() {
        const isMobile = window.innerWidth <= 768;
        if (!isMobile) {
            if (state.active) {
                state.active = false;
                document.body.classList.remove('axio-mobile-v2');
                restorePcLyricsToDesktop();
            }
            return;
        }
        if (state.active) return;
        state.active = true;
        document.body.classList.add('axio-mobile-v2');
        renderTabBar();
        bindEvents();
        if (!state.sections.quickPicks.length) {
            state.sections.quickPicks = normalizeList(FALLBACK_TRACKS);
            state.sections.pickedForNow = normalizeList([...FALLBACK_TRACKS, ...FALLBACK_TRACKS]);
            state.sections.biggestHits = normalizeList(FALLBACK_TRACKS);
            state.sections.newReleases = normalizeList(FALLBACK_TRACKS);
        }
        renderHome();
        renderExplore();
        renderLibrary();
        renderSearchShell();
        renderMiniPlayer();
        renderFullPlayer(true);
        await loadHomeData();
        if (state.active) {
            renderHome();
            renderMiniPlayer();
        }
    }

    window.addEventListener('resize', activateMobileV2);
    if (document.readyState === 'loading') {
        document.addEventListener('DOMContentLoaded', activateMobileV2);
    } else {
        activateMobileV2();
    }

    // Refresh mobile player/library whenever app_v3 updates song, lyrics, or taste profile
    window.addEventListener('axio:songchange', () => {
        renderQueueSheet._ensuringFor = '';
        if (window.__axioActiveTrack && window.__axioActiveTrack.title) {
            state.currentTrack = window.__axioActiveTrack;
        }
        if (state.active) {
            renderMiniPlayer();
            renderFullPlayer(true);
            if ($('m-qs')?.classList.contains('on')) renderQueueSheet();
        }
    });
    window.addEventListener('axio:lyricsupdated', () => {
        if (state.active && state.lyricsOpen) {
            renderMobileLyricsSources();
            const vp = $('m-ly-viewport');
            if (vp && vp.dataset.axioSig !== getLyricsSignature()) {
                attachPcLyricsToMobile(false);
            }
        }
    });
    window.addEventListener('axio:tasteupdated', async () => {
        try { localStorage.removeItem('axio_cached_home_v1'); } catch (e) {}
        if (state.active) {
            await loadHomeData();
            renderHome();
        }
    });
})();
