/**
 * AxioTune Desktop 3-Column Compact Song Shelf (> 768px only)
 * - Apple Music-inspired 3-column × 4-row song grid with horizontal paging
 * - Hydrated from personalized Quick Picks & Trending pools
 * - Preserves local play/skip telemetry
 */
(function () {
    'use strict';

    const STATS_KEY = 'ax_track_stats_v1';
    const PAGE_SIZE = 12;

    function readJson(key, fallback) {
        try {
            const raw = localStorage.getItem(key);
            return raw ? JSON.parse(raw) : fallback;
        } catch (_) {
            return fallback;
        }
    }

    function writeJson(key, val) {
        try { localStorage.setItem(key, JSON.stringify(val)); } catch (_) {}
    }

    function upgradeThumb(url, vid) {
        if (!url && vid) return `https://i.ytimg.com/vi/${vid}/hqdefault.jpg`;
        if (!url) return 'default_cover.jpg';
        if (url.includes('googleusercontent.com') || url.includes('ggpht.com')) {
            return url.includes('=') ? url.split('=')[0] + '=w320-h320-l90-rj' : url;
        }
        return url;
    }

    function bindImgFallback(imgEl, s) {
        if (!imgEl) return;
        imgEl.addEventListener('error', () => {
            if (!imgEl.dataset.hqTried && s && s.videoId) {
                imgEl.dataset.hqTried = '1';
                imgEl.src = `https://i.ytimg.com/vi/${s.videoId}/hqdefault.jpg`;
            } else if (!imgEl.dataset.defTried) {
                imgEl.dataset.defTried = '1';
                imgEl.src = 'default_cover.jpg';
            }
        });
    }

    function normTitle(v) {
        return String(v || '').toLowerCase().replace(/\([^)]*\)|\[[^\]]*\]/g, '').replace(/\b(ft|feat)\b.*$/g, '').replace(/[^a-z0-9]+/g, ' ').trim();
    }

    function formatTrack(item) {
        if (!item) return null;
        const vid = item.videoId || item.id || '';
        if (String(vid).startsWith('test_')) return null;
        const title = item.title || item.t || '';
        const artist = item.artist || item.a || item.uploader || '';
        if (!title) return null;
        return {
            id: vid || title,
            videoId: vid,
            t: title,
            a: artist || 'Unknown Artist',
            img: upgradeThumb(item.cover || item.thumbnail || item.img || '', vid)
        };
    }

    function onPlay(s) {
        if (!s) return;
        if (typeof window.playSong === 'function') {
            window.playSong(s.videoId || s.id, {
                title: s.t,
                artist: s.a,
                cover: s.img || 'default_cover.jpg',
                videoId: s.videoId || s.id
            });
        } else if (typeof window.searchAndPlay === 'function') {
            window.searchAndPlay(`${s.t} ${s.a}`);
        }
    }

    function initPlaySkipTelemetry() {
        if (window._axDesktopTelemetryBound || typeof audioPlayer === 'undefined') return;
        window._axDesktopTelemetryBound = true;
        let activeVid = null, maxPct = 0, maxSec = 0, durSec = 0;

        function recordOutcome(vid, completed) {
            if (!vid) return;
            const stats = readJson(STATS_KEY, {});
            const entry = stats[vid] || { plays: 0, skips: 0, completions: 0, hours: {}, lastPlayed: 0 };
            entry.plays += 1;
            entry.lastPlayed = Date.now();
            const hr = String(new Date().getHours());
            if (completed || maxPct >= 0.72) {
                entry.completions += 1;
                entry.hours[hr] = (entry.hours[hr] || 0) + 1;
            } else if (durSec > 50 && maxSec > 1 && maxSec < 22 && maxPct < 0.25) {
                entry.skips += 1;
            }
            stats[vid] = entry;
            writeJson(STATS_KEY, stats);
        }

        audioPlayer.addEventListener('play', () => {
            const vid = typeof currentVideoId !== 'undefined' ? currentVideoId : null;
            if (vid && vid !== activeVid) {
                if (activeVid) recordOutcome(activeVid, false);
                activeVid = vid;
                maxPct = 0; maxSec = 0; durSec = 0;
            }
        });
        audioPlayer.addEventListener('timeupdate', () => {
            const cur = Number(audioPlayer.currentTime) || 0;
            const dur = Number(audioPlayer.duration) || 0;
            if (cur > maxSec) maxSec = cur;
            if (dur > 0) {
                durSec = dur;
                const p = cur / dur;
                if (p > maxPct) maxPct = p;
            }
        });
        audioPlayer.addEventListener('ended', () => {
            if (activeVid) { recordOutcome(activeVid, true); activeVid = null; }
        });
    }

    function scoreTrackForHour(s, hour) {
        const stats = readJson(STATS_KEY, {});
        const st = stats[s.videoId || s.id];
        if (!st) return 0;
        const hrCount = (st.hours && st.hours[String(hour)]) || 0;
        return st.completions * 3 + hrCount * 2 - st.skips * 2.5;
    }

    async function fetchJson(url) {
        try {
            const r = await fetch(url);
            return r.ok ? await r.json() : null;
        } catch (_) {
            return null;
        }
    }

    async function initDesktopSongShelf() {
        if (window.innerWidth <= 768) return;
        const container = document.getElementById('ax-desktop-stacks');
        if (!container || container.dataset.initialized === '1') return;
        container.dataset.initialized = '1';

        initPlaySkipTelemetry();
        const hr = new Date().getHours();

        const [quickData, trendData] = await Promise.all([
            fetchJson('/api/quick_picks'),
            fetchJson('/api/trending')
        ]);

        const seen = new Set();
        const seenTitles = new Set();
        const tracks = [];
        const addList = (arr) => {
            (arr || []).forEach((item) => {
                const t = formatTrack(item);
                const nt = t ? normTitle(t.t) : '';
                if (t && t.videoId && !seen.has(t.videoId) && (!nt || !seenTitles.has(nt))) {
                    seen.add(t.videoId);
                    if (nt) seenTitles.add(nt);
                    tracks.push(t);
                }
            });
        };

        if (quickData && quickData.section && Array.isArray(quickData.section.contents)) {
            addList(quickData.section.contents);
        }
        if (trendData && Array.isArray(trendData.top_songs)) {
            addList(trendData.top_songs);
        }

        if (tracks.length === 0) {
            container.style.display = 'none';
            return;
        }

        tracks.sort((a, b) => scoreTrackForHour(b, hr) - scoreTrackForHour(a, hr));

        let pageIdx = 0;
        const totalPages = Math.max(1, Math.ceil(tracks.length / PAGE_SIZE));

        container.style.display = '';
        container.innerHTML = `
            <div class="home-section" id="dk-sec-rightnow">
                <div class="ax-shelf-head">
                    <h2 class="section-title">Picked for Now</h2>
                    <div class="ax-shelf-controls" style="${totalPages <= 1 ? 'display:none;' : ''}">
                        <button type="button" class="ax-shelf-nav" id="ax-shelf-prev" aria-label="Previous songs">
                            <svg viewBox="0 0 24 24" width="16" height="16" fill="currentColor"><path d="M15.41 7.41L14 6l-6 6 6 6 1.41-1.41L10.83 12z"/></svg>
                        </button>
                        <button type="button" class="ax-shelf-nav" id="ax-shelf-next" aria-label="Next songs">
                            <svg viewBox="0 0 24 24" width="16" height="16" fill="currentColor"><path d="M10 6L8.59 7.41 13.17 12l-4.58 4.59L10 18l6-6z"/></svg>
                        </button>
                    </div>
                </div>
                <div class="ax-shelf-grid" id="ax-shelf-grid"></div>
            </div>
        `;

        const gridEl = document.getElementById('ax-shelf-grid');
        const prevBtn = document.getElementById('ax-shelf-prev');
        const nextBtn = document.getElementById('ax-shelf-next');

        function renderPage() {
            const slice = tracks.slice(pageIdx * PAGE_SIZE, (pageIdx + 1) * PAGE_SIZE);
            gridEl.innerHTML = '';
            const frag = document.createDocumentFragment();
            slice.forEach((s) => {
                const row = document.createElement('div');
                row.className = 'ax-shelf-row';
                row.tabIndex = 0;
                row.innerHTML = `
                    <div class="ax-shelf-thumb">
                        <img src="${s.img}" alt="" loading="lazy">
                        <div class="ax-shelf-play-overlay" aria-hidden="true">
                            <svg viewBox="0 0 24 24" width="18" height="18" fill="currentColor"><path d="M8 5v14l11-7z"/></svg>
                        </div>
                    </div>
                    <div class="ax-shelf-meta">
                        <div class="ax-shelf-title"></div>
                        <div class="ax-shelf-artist"></div>
                    </div>
                    <button type="button" class="ax-shelf-more" aria-label="More options">
                        <svg viewBox="0 0 24 24" width="16" height="16" fill="currentColor"><circle cx="5" cy="12" r="2"/><circle cx="12" cy="12" r="2"/><circle cx="19" cy="12" r="2"/></svg>
                    </button>
                `;
                row.querySelector('.ax-shelf-title').textContent = s.t;
                row.querySelector('.ax-shelf-artist').textContent = s.a;
                bindImgFallback(row.querySelector('img'), s);
                row.addEventListener('click', () => onPlay(s));
                row.addEventListener('keydown', (e) => {
                    if (e.key === 'Enter' || e.key === ' ') {
                        e.preventDefault();
                        onPlay(s);
                    }
                });
                const moreBtn = row.querySelector('.ax-shelf-more');
                moreBtn.addEventListener('click', (e) => {
                    e.stopPropagation();
                    if (typeof window.openSongContextMenu === 'function') {
                        window.openSongContextMenu(e, `${s.t} ${s.a}`, {
                            id: s.videoId,
                            videoId: s.videoId,
                            title: s.t,
                            artist: s.a,
                            cover: s.img
                        });
                    } else {
                        onPlay(s);
                    }
                });
                frag.appendChild(row);
            });
            gridEl.appendChild(frag);
            if (prevBtn) prevBtn.disabled = pageIdx <= 0;
            if (nextBtn) nextBtn.disabled = pageIdx >= totalPages - 1;
        }

        if (prevBtn) {
            prevBtn.addEventListener('click', () => {
                if (pageIdx > 0) { pageIdx--; renderPage(); }
            });
        }
        if (nextBtn) {
            nextBtn.addEventListener('click', () => {
                if (pageIdx < totalPages - 1) { pageIdx++; renderPage(); }
            });
        }

        renderPage();
    }

    function initDesktopTwoFingerMinimize() {
        if (window._axDesktopSwipeMinBound) return;
        const player = document.getElementById('player-screen');
        if (!player) return;
        window._axDesktopSwipeMinBound = true;

        const BLOCKED_SEL = [
            '#right-panel',
            '#lyrics-container',
            '#lyrics-floating-dock',
            '#queue-drawer',
            '#queue-panel',
            '.queue-panel',
            '.queue-list',
            '#player-queue-overlay',
            '.player-settings-panel',
            '.settings-panel',
            '.modal',
            '[role="dialog"]',
            '#song-context-menu',
            'button',
            'input',
            'select',
            'textarea',
            'a',
            '.playback-buttons-row',
            '#progress-bar',
            '#volume-slider'
        ].join(',');

        function isEmptyPlayerTarget(target) {
            if (!target || typeof target.closest !== 'function') return false;
            if (target.closest(BLOCKED_SEL)) return false;
            // Ignore any scrollable ancestor inside #player-screen that can actually scroll
            let node = target;
            while (node && node !== player && node !== document.body) {
                const cs = window.getComputedStyle(node);
                const ovY = cs.overflowY;
                if ((ovY === 'auto' || ovY === 'scroll') && node.scrollHeight > node.clientHeight + 4) {
                    return false;
                }
                node = node.parentElement;
            }
            return player.contains(target);
        }

        function canMinimize() {
            if (window.innerWidth <= 768) return false;
            if (!player.classList.contains('active-screen')) return false;
            if (document.body.classList.contains('full-screen-mode')) return false;
            const ctx = document.getElementById('song-context-menu');
            if (ctx && !ctx.classList.contains('hidden-context-menu')) return false;
            return typeof window.goBack === 'function';
        }

        function triggerMinimize() {
            player.style.transition = 'transform 220ms cubic-bezier(0.32, 0.72, 0, 1), opacity 180ms ease';
            player.style.transform = 'translateY(48px) scale(0.985)';
            player.style.opacity = '0.35';
            setTimeout(() => {
                if (typeof window.goBack === 'function') window.goBack();
                requestAnimationFrame(() => {
                    player.style.transition = '';
                    player.style.transform = '';
                    player.style.opacity = '';
                });
            }, 130);
        }

        // 1. Trackpad two-finger swipe down (natural scroll emits deltaY < 0)
        let wheelAcc = 0;
        let wheelResetTimer = null;
        let cooldownUntil = 0;

        player.addEventListener('wheel', (e) => {
            if (!canMinimize() || Date.now() < cooldownUntil) return;
            if (e.ctrlKey || Math.abs(e.deltaX) > Math.abs(e.deltaY)) return;
            if (!isEmptyPlayerTarget(e.target)) return;

            if (e.deltaY < 0) {
                wheelAcc += e.deltaY;
                clearTimeout(wheelResetTimer);
                if (wheelAcc <= -115) {
                    wheelAcc = 0;
                    cooldownUntil = Date.now() + 700;
                    triggerMinimize();
                } else {
                    const pull = Math.min(26, Math.abs(wheelAcc) * 0.22);
                    player.style.transition = 'none';
                    player.style.transform = `translateY(${pull.toFixed(1)}px)`;
                    wheelResetTimer = setTimeout(() => {
                        wheelAcc = 0;
                        player.style.transition = 'transform 180ms ease-out';
                        player.style.transform = '';
                    }, 180);
                }
            } else {
                wheelAcc = 0;
                if (player.style.transform) {
                    player.style.transition = 'transform 160ms ease-out';
                    player.style.transform = '';
                }
            }
        }, { passive: true });

        // 2. Touchscreen laptop two-finger swipe down
        let touchStartY = null;
        player.addEventListener('touchstart', (e) => {
            if (!canMinimize() || e.touches.length !== 2) { touchStartY = null; return; }
            if (!isEmptyPlayerTarget(e.target)) { touchStartY = null; return; }
            touchStartY = (e.touches[0].clientY + e.touches[1].clientY) / 2;
        }, { passive: true });

        player.addEventListener('touchmove', (e) => {
            if (touchStartY === null || e.touches.length !== 2) return;
            const curY = (e.touches[0].clientY + e.touches[1].clientY) / 2;
            const dy = curY - touchStartY;
            if (dy > 85 && Date.now() >= cooldownUntil) {
                touchStartY = null;
                cooldownUntil = Date.now() + 700;
                triggerMinimize();
            }
        }, { passive: true });

        player.addEventListener('touchend', () => { touchStartY = null; }, { passive: true });
        player.addEventListener('touchcancel', () => { touchStartY = null; }, { passive: true });
    }

    if (document.readyState === 'loading') {
        document.addEventListener('DOMContentLoaded', () => {
            initDesktopSongShelf();
            initDesktopTwoFingerMinimize();
        });
    } else {
        initDesktopSongShelf();
        initDesktopTwoFingerMinimize();
    }

    let resizeTimer = null;
    window.addEventListener('resize', () => {
        clearTimeout(resizeTimer);
        resizeTimer = setTimeout(() => {
            if (window.innerWidth > 768) {
                initDesktopSongShelf();
                initDesktopTwoFingerMinimize();
            }
        }, 250);
    }, { passive: true });
})();
