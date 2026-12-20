/* AxioTune Scroll Reveal — smooth scroll-linked blur + lift + scale (event-driven rAF, 0% idle CPU) */
(function () {
    'use strict';
    if (window.matchMedia && window.matchMedia('(prefers-reduced-motion: reduce)').matches) return;

    const SCREEN_IDS = [
        'home-screen',
        'search-screen',
        'library-screen',
        'history-screen',
        'artist-screen',
        'album-screen',
        'playlist-full-screen',
        'settings-screen'
    ];

    const TARGET_SELECTOR = [
        '.home-section',
        '.page-section',
        '.am-album-body',
        '.am-artist-body',
        '.lib-section',
        '.settings-group',
        '.settings-section',
        '.settings-card',
        '.search-section',
        '.am-search-section',
        '.pl-tracklist-section',
        '.axio-rv'
    ].join(',');

    let rafId = 0;
    let activeScreen = null;
    const boundScreens = new WeakSet();

    function getActiveScreen() {
        for (let i = 0; i < SCREEN_IDS.length; i++) {
            const el = document.getElementById(SCREEN_IDS[i]);
            if (el && el.classList.contains('active-screen')) return el;
        }
        return null;
    }

    function clearElement(el) {
        if (!el || !el.dataset.axRv) return;
        el.style.opacity = '';
        el.style.transform = '';
        el.style.filter = '';
        el.style.willChange = '';
        delete el.dataset.axRv;
    }

    function clearScreen(screen) {
        if (!screen) return;
        const nodes = screen.querySelectorAll('[data-ax-rv]');
        for (let i = 0; i < nodes.length; i++) clearElement(nodes[i]);
    }

    function getTargets(screen) {
        const list = screen.querySelectorAll(TARGET_SELECTOR);
        const out = [];
        for (let i = 0; i < list.length; i++) {
            const el = list[i];
            if (el.offsetParent === null) continue;
            out.push(el);
        }
        return out;
    }

    function update() {
        rafId = 0;
        if (document.body.classList.contains('performance-mode')) {
            if (activeScreen) clearScreen(activeScreen);
            return;
        }

        const screen = getActiveScreen();
        if (screen !== activeScreen) {
            if (activeScreen) clearScreen(activeScreen);
            activeScreen = screen;
        }
        if (!activeScreen) return;

        const targets = getTargets(activeScreen);
        if (!targets.length) return;

        const vh = window.innerHeight || document.documentElement.clientHeight || 800;
        const band = Math.max(180, vh * 0.36);

        for (let i = 0; i < targets.length; i++) {
            const el = targets[i];
            const rect = el.getBoundingClientRect();

            // Above or well inside the viewport: fully settled & crisp
            if (rect.top <= vh - band - 40 || rect.bottom < 0) {
                clearElement(el);
                continue;
            }

            // Below the viewport edge: keep ready to glide in
            const stagger = (i % 2) * 24;
            const raw = (vh - rect.top - stagger) / band;
            const p = Math.min(1, Math.max(0, raw));

            if (p >= 0.992) {
                clearElement(el);
                continue;
            }

            const q = 1 - Math.pow(1 - p, 3);
            const y = (1 - q) * 56;
            const scale = 0.955 + 0.045 * q;
            const blur = (1 - q) * 10;

            el.dataset.axRv = '1';
            el.style.willChange = 'transform, opacity, filter';
            el.style.opacity = Math.max(0.06, q).toFixed(3);
            el.style.transform = 'translate3d(0,' + y.toFixed(1) + 'px,0) scale(' + scale.toFixed(3) + ')';
            el.style.filter = blur > 0.25 ? 'blur(' + blur.toFixed(1) + 'px)' : 'none';
        }
    }

    function schedule() {
        if (!rafId) rafId = window.requestAnimationFrame(update);
    }

    function bindScreenListeners() {
        SCREEN_IDS.forEach((id) => {
            const el = document.getElementById(id);
            if (!el || boundScreens.has(el)) return;
            boundScreens.add(el);
            el.addEventListener('scroll', schedule, { passive: true });
        });
    }

    function init() {
        bindScreenListeners();
        window.addEventListener('scroll', schedule, { passive: true });
        window.addEventListener('resize', schedule, { passive: true });

        // React to screen switches & dynamically injected sections (albums, artists, search results)
        const mo = new MutationObserver(() => {
            bindScreenListeners();
            schedule();
        });
        SCREEN_IDS.forEach((id) => {
            const el = document.getElementById(id);
            if (el) {
                mo.observe(el, { attributes: true, attributeFilter: ['class'], childList: true });
            }
        });

        schedule();
    }

    if (document.readyState === 'loading') {
        document.addEventListener('DOMContentLoaded', init, { once: true });
    } else {
        init();
    }
})();
