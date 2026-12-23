/* AxioTune — Dots Extra Player (Phone Only, shares existing window.audioPlayer & app state) */
(function () {
    'use strict';

    let rootEl = null;
    let canvasEl = null;
    let ctx = null;
    let stageEl = null;
    let fallbackImg = null;
    let titleEl = null;
    let artistEl = null;
    let lyBtn = null;
    let lyTextEl = null;
    let seekEl = null;
    let t1El = null;
    let t2El = null;
    let playBtn = null;
    let shufBtn = null;
    let repBtn = null;
    let likeBtn = null;

    let isOpen = false;
    let rafId = 0;
    let isSeeking = false;
    let lastCoverKey = '';
    let lastTrackKey = '';
    let lastLineIdx = -2;

    // Exact reference canvas parameters (with smooth 110 -> 80 auto-step if a phone lags)
    const calm = window.matchMedia && window.matchMedia('(prefers-reduced-motion: reduce)').matches;
    let gridN = 110;
    const off = document.createElement('canvas');
    off.width = gridN;
    off.height = gridN;
    const og = off.getContext('2d', { willReadFrequently: true });
    const img = new Image();
    img.crossOrigin = 'anonymous';

    let mix = calm ? 1 : 0;
    let tx = 0;
    let ty = 0;
    let px = null;
    let tap = [0, 0, -9];
    let last = 0;
    let time = 0;
    let amp = 0.04;
    let down = null;
    let moved = 0;
    let slowFrames = 0;
    let avgCostMs = 0;
    let loadSeq = 0;

    function isMobileViewport() {
        return window.innerWidth <= 768;
    }

    function fmt(sec) {
        const s = Math.max(0, Number.isFinite(sec) ? (sec | 0) : 0);
        return `${(s / 60) | 0}:${('0' + (s % 60)).slice(-2)}`;
    }

    function getAudio() {
        return window.audioPlayer || document.getElementById('audio-player') || null;
    }

    function getCurrentTrack() {
        if (window.__axioMobileBridge && typeof window.__axioMobileBridge.getTrack === 'function') {
            const t = window.__axioMobileBridge.getTrack();
            if (t && t.title) return t;
        }
        if (window.__axioActiveTrack && window.__axioActiveTrack.title) return window.__axioActiveTrack;
        return {
            title: document.getElementById('track-title')?.textContent?.trim() || 'AxioTune',
            artist: document.getElementById('track-artist')?.textContent?.trim() || '',
            cover: document.getElementById('cover-art')?.getAttribute('src') || 'default_cover.jpg',
            videoId: window._forceQueueSong?.videoId || ''
        };
    }

    function getCoverProxyUrl(rawUrl, track) {
        if (!rawUrl || !/^https?:\/\//i.test(rawUrl)) return rawUrl || 'default_cover.jpg';
        if (rawUrl.startsWith(window.location.origin)) return rawUrl;
        const q = `${track?.title || ''} ${track?.artist || ''}`.trim();
        return `/api/cover?yt_thumb=${encodeURIComponent(rawUrl)}&q=${encodeURIComponent(q)}&hd=true`;
    }

    function sampleImagePixels(imageEl) {
        if (!og) return false;
        try {
            off.width = gridN;
            off.height = gridN;
            const w = imageEl.naturalWidth || imageEl.width || gridN;
            const h = imageEl.naturalHeight || imageEl.height || gridN;
            const m = Math.min(w, h);
            og.clearRect(0, 0, gridN, gridN);
            og.drawImage(imageEl, (w - m) / 2, (h - m) / 2, m, m, 0, 0, gridN, gridN);
            px = og.getImageData(0, 0, gridN, gridN).data;
            if (stageEl) stageEl.classList.remove('is-fallback');
            return true;
        } catch (_) {
            px = null;
            if (stageEl) stageEl.classList.add('is-fallback');
            return false;
        }
    }

    function loadPosterForTrack(track) {
        const raw = (track?.cover && String(track.cover).trim()) || 'default_cover.jpg';
        const tkKey = `${track?.videoId || ''}|${track?.title || ''}`;
        if (tkKey !== lastTrackKey) {
            lastTrackKey = tkKey;
            mix = calm ? 1 : 0;
            lastLineIdx = -2;
        }
        if (raw === lastCoverKey && (px || stageEl?.classList.contains('is-fallback'))) return;
        lastCoverKey = raw;

        const seq = ++loadSeq;
        if (fallbackImg) fallbackImg.src = raw;

        const primaryUrl = getCoverProxyUrl(raw, track);
        img.onload = () => {
            if (seq !== loadSeq) return;
            if (!sampleImagePixels(img) && fallbackImg) {
                fallbackImg.src = raw;
            }
        };
        img.onerror = () => {
            if (seq !== loadSeq) return;
            if (primaryUrl !== raw) {
                // Retry direct raw URL (fallback to image tag if pixel reading hits CORS)
                img.onload = () => {
                    if (seq !== loadSeq) return;
                    if (!sampleImagePixels(img) && fallbackImg) fallbackImg.src = raw;
                };
                img.onerror = () => {
                    if (seq !== loadSeq) return;
                    px = null;
                    if (fallbackImg) fallbackImg.src = raw;
                    if (stageEl) stageEl.classList.add('is-fallback');
                };
                img.src = raw;
            } else {
                px = null;
                if (stageEl) stageEl.classList.add('is-fallback');
            }
        };
        img.src = primaryUrl;
    }

    function syncHeaderAndMeta() {
        if (!rootEl) return;
        const tr = getCurrentTrack();
        if (titleEl) titleEl.textContent = tr.title || 'AxioTune';
        if (artistEl) artistEl.textContent = tr.artist || '';
        loadPosterForTrack(tr);
        syncStates();
    }

    function syncStates() {
        if (!rootEl) return;
        const audio = getAudio();
        const playing = audio ? !audio.paused : false;
        if (playBtn) {
            playBtn.setAttribute('aria-label', playing ? 'Pause' : 'Play');
            playBtn.innerHTML = playing
                ? '<svg width="22" height="22" viewBox="0 0 24 24" fill="currentColor" aria-hidden="true"><rect x="6" y="5" width="4" height="14" rx="1.2"/><rect x="14" y="5" width="4" height="14" rx="1.2"/></svg>'
                : '<svg width="22" height="22" viewBox="0 0 24 24" fill="currentColor" aria-hidden="true"><path d="M8 5.2v13.6L19 12 8 5.2z"/></svg>';
        }

        const isShuf = document.getElementById('player-shuffle-btn')?.classList.contains('active')
            || document.getElementById('shuffle-btn')?.classList.contains('active')
            || (window.__axioMobileBridge?.getShuffle?.() === true);
        if (shufBtn) {
            shufBtn.classList.toggle('is-active', !!isShuf);
            shufBtn.setAttribute('aria-pressed', String(!!isShuf));
        }

        const pcRep = document.getElementById('player-repeat-btn') || document.getElementById('repeat-btn');
        const repMode = pcRep
            ? (pcRep.classList.contains('repeat-one') ? 2 : pcRep.classList.contains('active') ? 1 : 0)
            : (window.__axioMobileBridge?.getRepeatMode?.() || 0);
        if (repBtn) {
            repBtn.classList.toggle('is-active', repMode > 0);
            repBtn.classList.toggle('repeat-one', repMode === 2);
            repBtn.setAttribute('aria-pressed', String(repMode > 0));
        }

        const liked = window.__axioMobileBridge?.isLiked?.()
            || document.getElementById('player-star-btn')?.classList.contains('active')
            || false;
        if (likeBtn) {
            likeBtn.classList.toggle('is-liked', !!liked);
            likeBtn.setAttribute('aria-pressed', String(!!liked));
            likeBtn.innerHTML = liked
                ? '<svg width="20" height="20" viewBox="0 0 24 24" fill="currentColor" stroke="currentColor" stroke-width="1.6" stroke-linejoin="round" aria-hidden="true"><path d="M12 20.6s-7.4-4.7-9.2-9.2C1.5 8.1 3.7 4.8 7 4.8c2 0 3.7 1.1 5 2.7 1.3-1.6 3-2.7 5-2.7 3.3 0 5.5 3.3 4.2 6.6-1.8 4.5-9.2 9.2-9.2 9.2z"/></svg>'
                : '<svg width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linejoin="round" aria-hidden="true"><path d="M12 20.6s-7.4-4.7-9.2-9.2C1.5 8.1 3.7 4.8 7 4.8c2 0 3.7 1.1 5 2.7 1.3-1.6 3-2.7 5-2.7 3.3 0 5.5 3.3 4.2 6.6-1.8 4.5-9.2 9.2-9.2 9.2z"/></svg>';
        }
    }

    function syncProgressAndLyric() {
        const audio = getAudio();
        const dur = audio && Number.isFinite(audio.duration) && audio.duration > 0 ? audio.duration : 0;
        const pos = audio ? Math.max(0, audio.currentTime || 0) : 0;
        const ratio = dur > 0 ? Math.min(1, pos / dur) : 0;

        if (!isSeeking && seekEl) {
            seekEl.value = String(ratio);
            seekEl.style.setProperty('--v', (ratio * 100).toFixed(2) + '%');
        }
        if (t1El) t1El.textContent = fmt(pos);
        if (t2El) t2El.textContent = fmt(dur);

        // Sync single lyric line with real audio time + offset
        const rawLyr = typeof window.__axioGetLyricsData === 'function' ? window.__axioGetLyricsData() : [];
        const lines = Array.isArray(rawLyr)
            ? rawLyr.filter((l) => l && !l.isInstrumental && String(l.text || '').trim().length > 0)
            : [];

        if (!lines.length) {
            if (lyBtn && !lyBtn.classList.contains('is-hidden')) {
                lyBtn.classList.add('is-hidden');
                if (lyTextEl) lyTextEl.textContent = '';
                lastLineIdx = -2;
            }
            return;
        }

        if (lyBtn && lyBtn.classList.contains('is-hidden')) {
            lyBtn.classList.remove('is-hidden');
        }

        const t = pos + Number(window._lyricsTimeOffset || 0);
        let activeIdx = -1;
        for (let i = 0; i < lines.length; i++) {
            const st = Number(lines[i].start ?? lines[i].time ?? 0);
            if (t >= st) activeIdx = i;
            else break;
        }
        if (activeIdx < 0) activeIdx = 0;

        if (activeIdx !== lastLineIdx && lyTextEl) {
            lastLineIdx = activeIdx;
            lyTextEl.textContent = String(lines[activeIdx]?.text || '').trim();
            if (!calm && typeof lyTextEl.animate === 'function') {
                lyTextEl.animate(
                    [
                        { opacity: 0, filter: 'blur(6px)', transform: 'translateY(8px)' },
                        { opacity: 1, filter: 'blur(0px)', transform: 'none' }
                    ],
                    { duration: 480, easing: 'ease-out' }
                );
            }
        }
    }

    function stopLoop() {
        if (rafId) {
            cancelAnimationFrame(rafId);
            rafId = 0;
        }
    }

    function startLoop() {
        if (rafId || !isOpen || document.hidden || !isMobileViewport()) return;
        last = performance.now();
        rafId = requestAnimationFrame(loop);
    }

    function loop(ms) {
        rafId = 0;
        if (!isOpen || document.hidden || !isMobileViewport()) return;

        const frameStart = performance.now();
        const dt = Math.min((ms - last) / 1000 || 0, 0.05);
        last = ms;

        const audio = getAudio();
        const playing = audio ? !audio.paused : false;
        if (!calm) time += dt * (playing ? 1 : 0.25);
        amp += ((playing ? 0.16 : 0.04) - amp) * dt * 2;

        syncProgressAndLyric();

        if (canvasEl && ctx && px) {
            const d = Math.min(window.devicePixelRatio || 1, 2);
            const W = canvasEl.clientWidth;
            const H = canvasEl.clientHeight;
            if (W > 0 && H > 0) {
                if (canvasEl.width !== Math.round(W * d) || canvasEl.height !== Math.round(H * d)) {
                    canvasEl.width = Math.round(W * d);
                    canvasEl.height = Math.round(H * d);
                }
                ctx.setTransform(d, 0, 0, d, 0, 0);
                ctx.clearRect(0, 0, W, H);

                const S0 = Math.min(W, H) * 0.96;
                const N = gridN;
                const T = N * N;
                const age = time - tap[2];
                mix = calm ? 1 : Math.min(1, mix + dt * 0.4);
                if (!down) {
                    tx *= 0.94;
                    ty *= 0.94;
                }

                const cTx = Math.cos(tx), sTx = Math.sin(tx);
                const cTy = Math.cos(ty), sTy = Math.sin(ty);

                for (let n2 = 0; n2 < T; n2++) {
                    const i = n2 % N;
                    const j = (n2 / N) | 0;
                    const u = (i + 0.5) / N;
                    const v = (j + 0.5) / N;
                    const q = n2 * 4;
                    const r = px[q], gr = px[q + 1], bl = px[q + 2];
                    const lum = (r + gr + bl) / 765;
                    const rd = Math.hypot(u - tap[0], v - tap[1]);
                    const wave = (!calm && age < 1.6) ? Math.max(0, 1 - Math.abs(rd - age * 0.7) * 12) * (1 - age / 1.6) : 0;
                    const drift = (!calm && v > 0.55) ? Math.sin(time * 0.8 + v * 16 + u * 4) * 0.006 : 0;
                    const fire = (!calm && r > 170 && bl < 130 && v < 0.45);
                    let x = u - 0.5 + drift;
                    let y = v - 0.5 + (fire ? Math.sin(time * 9 + i) * 0.005 : 0);
                    let z = (lum - 0.5) * 0.12 + wave * 0.09;
                    const h = (n2 * 0.618) % 1;
                    const e = Math.max(0, Math.min(1, mix * 1.6 - h * 0.6));
                    const m = e * e * (3 - 2 * e);
                    const edge = Math.max(0, (Math.max(Math.abs(u - 0.5), Math.abs(v - 0.5)) - 0.38) / 0.12);
                    if (!calm) {
                        z += Math.sin(u * 7 + v * 5 + time * 1.6) * amp * 0.1;
                        x += (u - 0.5) * edge * edge * h * 0.22 + Math.sin(time * 0.6 + n2) * edge * 0.01 + Math.cos(n2) * h * (1 - m) * 0.4;
                        y += (v - 0.5) * edge * edge * h * 0.22 + Math.cos(time * 0.5 + n2) * edge * 0.01 + Math.sin(n2) * h * (1 - m) * 0.4;
                    } else {
                        x += (u - 0.5) * edge * edge * h * 0.22;
                        y += (v - 0.5) * edge * edge * h * 0.22;
                    }
                    const X = x * cTx + z * sTx;
                    const Z = z * cTx - x * sTx;
                    const Y = y * cTy - Z * sTy;
                    const D = y * sTy + Z * cTy;
                    const p = 2 / (2 - D);
                    const sz = (S0 / N) * (0.55 + lum * 0.35 + wave * 0.4) * p;
                    ctx.fillStyle = `rgb(${r},${gr},${bl})`;
                    ctx.globalAlpha = (0.15 + 0.85 * m) * (1 - edge * h * 0.9);
                    ctx.fillRect(W / 2 + X * S0 * p - sz / 2, H / 2 + Y * S0 * p - sz / 2, sz, sz);
                }
            }
        }

        // Auto-step down from 110x110 -> 80x80 only if frame execution slows down on a low-end phone
        const cost = performance.now() - frameStart;
        avgCostMs = avgCostMs ? avgCostMs * 0.9 + cost * 0.1 : cost;
        if (gridN === 110 && avgCostMs > 22) {
            if (++slowFrames > 20 && img.complete && img.naturalWidth > 0) {
                gridN = 80;
                slowFrames = 0;
                avgCostMs = 0;
                sampleImagePixels(img);
            }
        } else {
            slowFrames = 0;
        }

        rafId = requestAnimationFrame(loop);
    }

    function togglePlayPause() {
        const btn = document.getElementById('play-pause-btn');
        if (btn && !btn.disabled) btn.click();
        else {
            const audio = getAudio();
            if (audio) (audio.paused ? audio.play() : audio.pause());
        }
        setTimeout(syncStates, 50);
    }

    function openLyricsFromDots() {
        closeDotsPlayer();
        if (window.__axioMobileBridge?.openLyrics) {
            window.__axioMobileBridge.openLyrics();
        } else {
            document.querySelector('#m-pl [data-a="ly"]')?.click();
        }
    }

    function buildDom() {
        if (rootEl) return rootEl;
        const host = document.getElementById('m-app') || document.body;
        const el = document.createElement('section');
        el.id = 'm-dots';
        el.setAttribute('aria-label', 'Dots player');
        el.setAttribute('aria-hidden', 'true');
        el.innerHTML = `
            <header class="axd-hdr">
                <button type="button" class="axd-btn" id="axd-min" aria-label="Return to player">
                    <svg width="22" height="22" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.1" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M6 9l6 6 6-6"/></svg>
                </button>
                <div class="axd-meta">
                    <div class="axd-title" id="axd-title">AxioTune</div>
                    <div class="axd-artist" id="axd-artist"></div>
                </div>
                <button type="button" class="axd-btn" id="axd-more" aria-label="More options">
                    <svg width="20" height="20" viewBox="0 0 24 24" fill="currentColor" aria-hidden="true"><circle cx="5" cy="12" r="2"/><circle cx="12" cy="12" r="2"/><circle cx="19" cy="12" r="2"/></svg>
                </button>
            </header>
            <div class="axd-stage" id="axd-stage">
                <canvas id="axd-canvas" tabindex="0" role="button" aria-label="Play or pause the song"></canvas>
                <img id="axd-fallback-img" alt="">
            </div>
            <button type="button" class="axd-ly is-hidden" id="axd-ly" aria-label="Open full lyrics">
                <span class="axd-ly-txt" id="axd-ly-txt"></span>
            </button>
            <div class="axd-seek-wrap">
                <input type="range" id="axd-seek" min="0" max="1" step="0.001" value="0" aria-label="Song position">
                <div class="axd-times">
                    <span id="axd-t1">0:00</span>
                    <span id="axd-t2">0:00</span>
                </div>
            </div>
            <div class="axd-main-row">
                <button type="button" class="axd-btn" id="axd-shuf" aria-label="Shuffle">
                    <svg width="19" height="19" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.9" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M16 3h5v5"/><path d="M4 20L21 3"/><path d="M21 16v5h-5"/><path d="M15 15l6 6"/><path d="M4 4l5 5"/></svg>
                </button>
                <button type="button" class="axd-btn" id="axd-prev" aria-label="Previous">
                    <svg width="22" height="22" viewBox="0 0 24 24" fill="currentColor" aria-hidden="true"><path d="M5 5h2v14H5zM19 5v14L8 12z"/></svg>
                </button>
                <button type="button" class="axd-btn is-primary" id="axd-play" aria-label="Play"></button>
                <button type="button" class="axd-btn" id="axd-next" aria-label="Next">
                    <svg width="22" height="22" viewBox="0 0 24 24" fill="currentColor" aria-hidden="true"><path d="M17 5h2v14h-2zM5 5l11 7-11 7z"/></svg>
                </button>
                <button type="button" class="axd-btn" id="axd-rep" aria-label="Repeat">
                    <svg width="19" height="19" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.9" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M17 2l4 4-4 4"/><path d="M3 11V9a4 4 0 0 1 4-4h14"/><path d="M7 22l-4-4 4-4"/><path d="M21 13v2a4 4 0 0 1-4 4H3"/></svg>
                    <span class="axd-rep-one" aria-hidden="true">1</span>
                </button>
            </div>
            <div class="axd-bottom-row">
                <button type="button" class="axd-btn" id="axd-like" aria-label="Like"></button>
                <button type="button" class="axd-btn" id="axd-lyrics-btn" aria-label="Lyrics">
                    <svg width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M21 15a2 2 0 0 1-2 2H7l-4 4V5a2 2 0 0 1 2-2h14a2 2 0 0 1 2 2z"/><path d="M8 9h8"/><path d="M8 13h5"/></svg>
                </button>
                <button type="button" class="axd-btn" id="axd-queue" aria-label="Queue">
                    <svg width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M8 6h13"/><path d="M8 12h13"/><path d="M8 18h13"/><circle cx="4" cy="6" r="1" fill="currentColor" stroke="none"/><circle cx="4" cy="12" r="1" fill="currentColor" stroke="none"/><circle cx="4" cy="18" r="1" fill="currentColor" stroke="none"/></svg>
                </button>
            </div>
        `;
        host.appendChild(el);

        rootEl = el;
        stageEl = el.querySelector('#axd-stage');
        canvasEl = el.querySelector('#axd-canvas');
        ctx = canvasEl.getContext('2d');
        fallbackImg = el.querySelector('#axd-fallback-img');
        titleEl = el.querySelector('#axd-title');
        artistEl = el.querySelector('#axd-artist');
        lyBtn = el.querySelector('#axd-ly');
        lyTextEl = el.querySelector('#axd-ly-txt');
        seekEl = el.querySelector('#axd-seek');
        t1El = el.querySelector('#axd-t1');
        t2El = el.querySelector('#axd-t2');
        playBtn = el.querySelector('#axd-play');
        shufBtn = el.querySelector('#axd-shuf');
        repBtn = el.querySelector('#axd-rep');
        likeBtn = el.querySelector('#axd-like');

        el.querySelector('#axd-min').addEventListener('click', closeDotsPlayer);
        el.querySelector('#axd-more').addEventListener('click', () => {
            if (window.__axioMobileBridge?.openMore) window.__axioMobileBridge.openMore();
            else if (typeof window.openSongContextMenuFromPlayer === 'function') window.openSongContextMenuFromPlayer();
        });
        lyBtn.addEventListener('click', openLyricsFromDots);
        el.querySelector('#axd-lyrics-btn').addEventListener('click', openLyricsFromDots);
        el.querySelector('#axd-queue').addEventListener('click', () => {
            if (window.__axioMobileBridge?.openQueue) window.__axioMobileBridge.openQueue();
        });

        playBtn.addEventListener('click', togglePlayPause);
        el.querySelector('#axd-prev').addEventListener('click', () => {
            const p = document.getElementById('prev-btn');
            if (p && !p.disabled) p.click();
            else document.querySelector('#m-pl [data-a="pv"]')?.click();
        });
        el.querySelector('#axd-next').addEventListener('click', () => {
            const n = document.getElementById('next-btn');
            if (n && !n.disabled) n.click();
            else document.querySelector('#m-pl [data-a="nx"]')?.click();
        });
        shufBtn.addEventListener('click', () => {
            if (typeof window.toggleShuffle === 'function') window.toggleShuffle();
            else document.getElementById('player-shuffle-btn')?.click();
            setTimeout(syncStates, 30);
        });
        repBtn.addEventListener('click', () => {
            if (typeof window.cycleRepeatMode === 'function') window.cycleRepeatMode();
            else document.getElementById('player-repeat-btn')?.click();
            setTimeout(syncStates, 30);
        });
        likeBtn.addEventListener('click', () => {
            const tr = getCurrentTrack();
            if (typeof window.toggleLike === 'function') window.toggleLike(tr);
            else if (typeof window.toggleLikeFromLib === 'function') {
                window.toggleLikeFromLib(tr.videoId || '', encodeURIComponent(tr.title || ''), tr.artist || '');
            }
            setTimeout(syncStates, 120);
        });

        // Seek scrubber bound strictly to real audioPlayer
        seekEl.addEventListener('pointerdown', () => { isSeeking = true; });
        seekEl.addEventListener('input', () => {
            const ratio = Math.max(0, Math.min(1, Number(seekEl.value) || 0));
            seekEl.style.setProperty('--v', (ratio * 100).toFixed(2) + '%');
            const audio = getAudio();
            const dur = audio && Number.isFinite(audio.duration) ? audio.duration : 0;
            if (t1El && dur > 0) t1El.textContent = fmt(ratio * dur);
        });
        const finishSeek = () => {
            const ratio = Math.max(0, Math.min(1, Number(seekEl.value) || 0));
            const audio = getAudio();
            if (audio && Number.isFinite(audio.duration) && audio.duration > 0) {
                audio.currentTime = ratio * audio.duration;
            }
            isSeeking = false;
            syncProgressAndLyric();
        };
        seekEl.addEventListener('change', finishSeek);
        seekEl.addEventListener('pointerup', finishSeek);
        seekEl.addEventListener('pointercancel', () => { isSeeking = false; });

        // Reference canvas pointer + keyboard interactions (3D drag tilt + tap ripple & play/pause)
        canvasEl.onpointerdown = (e) => {
            down = [e.clientX, e.clientY];
            moved = 0;
            try { canvasEl.setPointerCapture(e.pointerId); } catch (_) {}
        };
        canvasEl.onpointermove = (e) => {
            if (!down || calm) return;
            const x = e.clientX - down[0];
            const y = e.clientY - down[1];
            moved += Math.abs(x) + Math.abs(y);
            tx = Math.max(-0.7, Math.min(0.7, tx + x * 0.006));
            ty = Math.max(-0.6, Math.min(0.6, ty - y * 0.006));
            down = [e.clientX, e.clientY];
        };
        canvasEl.onpointerup = (e) => {
            if (down && moved < 8) {
                const r = canvasEl.getBoundingClientRect();
                const m = Math.min(r.width, r.height) || 1;
                tap = [(e.clientX - r.left - (r.width - m) / 2) / m, (e.clientY - r.top - (r.height - m) / 2) / m, time];
                togglePlayPause();
            }
            down = null;
        };
        canvasEl.onpointercancel = () => { down = null; };
        canvasEl.onkeydown = (e) => {
            if (e.key === ' ' || e.key === 'Enter') {
                e.preventDefault();
                togglePlayPause();
            }
        };

        // Shared event listeners (never second audio element)
        const audio = getAudio();
        if (audio) {
            ['play', 'playing', 'pause', 'ended', 'loadedmetadata'].forEach((ev) => {
                audio.addEventListener(ev, () => {
                    if (!isOpen) return;
                    syncStates();
                    syncProgressAndLyric();
                });
            });
            audio.addEventListener('timeupdate', () => {
                if (isOpen) syncProgressAndLyric();
            });
        }

        window.addEventListener('axio:songchange', () => {
            if (isOpen) syncHeaderAndMeta();
            else {
                // Reset key so next open refreshes cover smoothly
                const tr = getCurrentTrack();
                const nextKey = `${tr?.videoId || ''}|${tr?.title || ''}`;
                if (nextKey !== lastTrackKey) {
                    lastTrackKey = '';
                    lastCoverKey = '';
                }
            }
        });
        window.addEventListener('axio:lyricsupdated', () => {
            lastLineIdx = -2;
            if (isOpen) syncProgressAndLyric();
        });
        document.addEventListener('visibilitychange', () => {
            if (document.hidden) stopLoop();
            else if (isOpen) startLoop();
        });
        window.addEventListener('resize', () => {
            if (isOpen && !isMobileViewport()) closeDotsPlayer();
        });
        window.addEventListener('keydown', (e) => {
            if (e.key === 'Escape' && isOpen) closeDotsPlayer();
        });

        return el;
    }

    function openDotsPlayer() {
        if (!isMobileViewport()) return;
        const el = buildDom();
        isOpen = true;
        syncHeaderAndMeta();
        syncProgressAndLyric();
        el.classList.add('on');
        el.setAttribute('aria-hidden', 'false');
        try {
            history.pushState({ axioMobileLayer: 'dots', ts: Date.now() }, '');
        } catch (_) {}
        startLoop();
    }

    function closeDotsPlayer() {
        if (!isOpen || !rootEl) return;
        isOpen = false;
        stopLoop();
        rootEl.classList.remove('on');
        rootEl.setAttribute('aria-hidden', 'true');
        window.__axioMobileBridge?.syncFromExternal?.();
    }

    window.__axioDotsPlayer = {
        open: openDotsPlayer,
        close: closeDotsPlayer,
        isOpen: () => isOpen
    };
})();
