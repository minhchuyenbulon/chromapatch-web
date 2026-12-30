CP_CSS = """
body, .gradio-container, gradio-app {
    background: linear-gradient(160deg, #dde7f3 0%, #eef4fa 48%, #e2ebf5 100%) !important;
    color: #0f172a !important;
}
.gradio-container {
    max-width: 1420px !important;
    margin: auto !important;
    padding: 14px 18px 40px 18px !important;
}
.cp-hero-banner {
    background: linear-gradient(135deg, #0f172a 0%, #0f766e 55%, #0284c7 100%) !important;
    color: #ffffff !important;
    padding: 18px 24px !important;
    border-radius: 18px !important;
    box-shadow: 0 12px 30px -6px rgba(15, 23, 42, 0.32) !important;
    border: 1px solid rgba(255, 255, 255, 0.2) !important;
    margin-bottom: 8px !important;
}
.cp-hero-banner h2 {
    margin: 0 0 5px 0 !important;
    color: #ffffff !important;
    font-size: 21px !important;
    font-weight: 800 !important;
    letter-spacing: -0.01em !important;
}
.cp-hero-sub {
    font-size: 13px !important;
    color: #ccfbf1 !important;
}
.cp-kpi-card {
    padding: 9px 15px !important;
    border-radius: 12px !important;
    background: #ffffff !important;
    border: 1px solid #cbd5e1 !important;
    border-left: 4.5px solid #0d9488 !important;
    box-shadow: 0 4px 12px rgba(15, 23, 42, 0.06) !important;
    font-size: 13px !important;
    color: #0f172a !important;
    transition: transform 0.2s cubic-bezier(0.22, 1, 0.36, 1), box-shadow 0.2s ease !important;
}
.cp-kpi-card:hover {
    transform: translateY(-2px) !important;
    box-shadow: 0 8px 20px rgba(15, 23, 42, 0.11) !important;
}
button.primary, .gr-button-primary {
    background: linear-gradient(135deg, #0d9488 0%, #0284c7 100%) !important;
    border: none !important;
    color: #ffffff !important;
    font-weight: 700 !important;
    border-radius: 11px !important;
    box-shadow: 0 5px 15px rgba(13, 148, 136, 0.3) !important;
    transition: transform 0.2s cubic-bezier(0.22, 1, 0.36, 1), box-shadow 0.2s ease, filter 0.2s ease !important;
}
button.primary:hover, .gr-button-primary:hover {
    transform: translateY(-1.5px) !important;
    box-shadow: 0 8px 22px rgba(2, 132, 199, 0.38) !important;
    filter: brightness(1.05) !important;
}
button.primary:active, .gr-button-primary:active {
    transform: scale(0.985) !important;
}
button.secondary, .gr-button-secondary {
    background: #ffffff !important;
    border: 1px solid #cbd5e1 !important;
    color: #0f172a !important;
    font-weight: 600 !important;
    border-radius: 10px !important;
    box-shadow: 0 2px 6px rgba(15, 23, 42, 0.05) !important;
    transition: transform 0.18s ease, border-color 0.18s ease, background 0.18s ease !important;
}
button.secondary:hover, .gr-button-secondary:hover {
    border-color: #0d9488 !important;
    background: #f0fdfa !important;
    transform: translateY(-1px) !important;
}
.tab-nav, [role="tablist"] {
    border-bottom: none !important;
    gap: 6px !important;
    padding: 4px 2px !important;
    flex-wrap: wrap !important;
}
.tab-nav button, [role="tablist"] button[role="tab"] {
    font-weight: 700 !important;
    color: #475569 !important;
    background: #f8fafc !important;
    border: 1px solid #cbd5e1 !important;
    border-radius: 10px !important;
    padding: 9px 15px !important;
    box-shadow: 0 1px 3px rgba(15, 23, 42, 0.05) !important;
    transition: all 0.16s ease !important;
}
.tab-nav button:hover, [role="tablist"] button[role="tab"]:hover {
    border-color: #0d9488 !important;
    color: #0f766e !important;
    background: #f0fdfa !important;
}
.tab-nav button.selected, [role="tablist"] button[role="tab"][aria-selected="true"] {
    color: #0f766e !important;
    background: #ffffff !important;
    border: 1.5px solid #0d9488 !important;
    border-radius: 10px !important;
    box-shadow: 0 3px 10px rgba(13, 148, 136, 0.18) !important;
}
#cp-live-roi-img, #cp-live-roi-img *, #cp-cropped-swatch-img, #cp-cropped-swatch-img * {
    -webkit-user-drag: none !important;
    user-select: none !important;
}
#cp-chat-fab {
    position: fixed !important;
    bottom: -200px !important;
    right: -200px !important;
    width: 10px !important;
    height: 10px !important;
    opacity: 0 !important;
    pointer-events: none !important;
}
@keyframes cp-bot-float {
    0%, 100% { transform: translateY(0px); }
    50% { transform: translateY(-5px); }
}
@keyframes cp-antenna-glow {
    0%, 100% { opacity: 1; transform: scale(1); }
    50% { opacity: 0.5; transform: scale(1.25); }
}
@keyframes cp-eye-blink {
    0%, 92%, 100% { transform: scaleY(1); }
    95% { transform: scaleY(0.12); }
}
@keyframes cp-bot-wave {
    0%, 100% { transform: rotate(0deg); }
    25% { transform: rotate(-18deg); }
    75% { transform: rotate(15deg); }
}
@keyframes cp-nudge-pop {
    0% { opacity: 0; transform: translateY(10px) scale(0.92); }
    100% { opacity: 1; transform: translateY(0) scale(1); }
}
.cp-chibi-svg {
    animation: cp-bot-float 2.7s ease-in-out infinite;
    display: block;
}
.cp-chibi-antenna {
    transform-origin: 32px 6px;
    animation: cp-antenna-glow 1.7s ease-in-out infinite;
}
.cp-chibi-eye {
    transform-origin: center;
    animation: cp-eye-blink 4s infinite;
}
#cp-chibi-launcher:hover .cp-chibi-arm {
    transform-origin: 48px 44px;
    animation: cp-bot-wave 0.65s ease-in-out infinite;
}
#cp-chibi-launcher {
    position: fixed;
    bottom: 24px;
    right: 24px;
    width: 78px;
    height: 78px;
    border-radius: 999px;
    background: radial-gradient(circle at 30% 25%, #2dd4bf, #0284c7 85%);
    box-shadow: 0 14px 30px rgba(2, 132, 199, 0.45), 0 0 0 3.5px #ffffff;
    z-index: 10005;
    cursor: grab;
    touch-action: none;
    user-select: none;
    display: flex;
    align-items: center;
    justify-content: center;
    transition: box-shadow 0.2s ease, transform 0.2s ease;
}
#cp-chibi-launcher:hover {
    transform: scale(1.05);
    box-shadow: 0 18px 36px rgba(13, 148, 136, 0.58), 0 0 0 4px #99f6e4;
}
#cp-chibi-launcher:active {
    cursor: grabbing;
}
#cp-chibi-badge {
    position: absolute;
    bottom: -6px;
    background: #0f172a;
    color: #5eead4;
    font-size: 10px;
    font-weight: 800;
    padding: 2px 8px;
    border-radius: 999px;
    border: 1.5px solid #ffffff;
    letter-spacing: 0.02em;
    pointer-events: none;
}
#cp-bot-nudge {
    position: fixed;
    bottom: 112px;
    right: 24px;
    max-width: 260px;
    background: #ffffff;
    color: #0f172a;
    border: 1.5px solid #5eead4;
    border-left: 4.5px solid #0d9488;
    border-radius: 14px;
    padding: 10px 26px 10px 12px;
    font-size: 12.5px;
    font-weight: 500;
    line-height: 1.4;
    box-shadow: 0 14px 28px rgba(15, 23, 42, 0.2);
    z-index: 10006;
    cursor: pointer;
    animation: cp-nudge-pop 0.32s cubic-bezier(0.22, 1, 0.36, 1);
}
#cp-bot-nudge-close {
    position: absolute;
    top: 4px;
    right: 7px;
    font-size: 14px;
    color: #64748b;
    font-weight: 800;
}
#cp-chat-drawer {
    position: fixed !important;
    bottom: 112px !important;
    right: 24px !important;
    width: 460px;
    height: 570px;
    min-width: 330px !important;
    min-height: 380px !important;
    max-width: 95vw !important;
    max-height: 90vh !important;
    display: flex !important;
    flex-direction: column !important;
    overflow: hidden !important;
    background: #ffffff !important;
    border: 2px solid #0d9488 !important;
    border-radius: 18px !important;
    padding: 10px 14px 12px 14px !important;
    box-shadow: 0 24px 54px rgba(15, 23, 42, 0.32) !important;
    z-index: 10004 !important;
    box-sizing: border-box !important;
}
#cp-chat-drawer[style*="display: none"] {
    display: none !important;
}
#cp-chat-body-scroll {
    flex: 1 1 auto !important;
    display: flex !important;
    flex-direction: column !important;
    min-height: 0 !important;
    overflow-y: auto !important;
    overflow-x: hidden !important;
    gap: 6px !important;
}
#cp-chat-drawer .chatbot, #cp-chat-drawer [data-testid="chatbot"] {
    flex: 1 1 auto !important;
    min-height: 150px !important;
    height: 100% !important;
    max-height: none !important;
}
#cp-chat-header-bar {
    display: flex;
    align-items: center;
    justify-content: space-between;
    gap: 8px;
    padding: 2px 4px 6px 32px;
    border-bottom: 1.5px solid #e2e8f0;
    margin-bottom: 4px;
    cursor: move;
    user-select: none;
}
.cp-size-pill {
    padding: 2px 7px;
    border-radius: 6px;
    border: 1px solid #cbd5e1;
    background: #f8fafc;
    color: #0f172a;
    font-size: 11px;
    font-weight: 700;
    cursor: pointer;
}
.cp-size-pill:hover {
    background: #0d9488;
    color: #ffffff;
    border-color: #0d9488;
}
#cp-resize-grip-tl {
    position: absolute !important;
    top: 7px !important;
    left: 7px !important;
    width: 26px !important;
    height: 26px !important;
    border-radius: 8px !important;
    background: #ccfbf1 !important;
    color: #0f766e !important;
    border: 1.5px solid #0d9488 !important;
    font-size: 14px !important;
    font-weight: 900 !important;
    display: flex !important;
    align-items: center !important;
    justify-content: center !important;
    cursor: nwse-resize !important;
    user-select: none !important;
    touch-action: none !important;
    z-index: 10010 !important;
}
#cp-resize-edge-left {
    position: absolute !important;
    top: 34px !important;
    left: 0 !important;
    width: 8px !important;
    bottom: 12px !important;
    cursor: ew-resize !important;
    touch-action: none !important;
    z-index: 10009 !important;
}
#cp-resize-edge-top {
    position: absolute !important;
    top: 0 !important;
    left: 34px !important;
    right: 12px !important;
    height: 8px !important;
    cursor: ns-resize !important;
    touch-action: none !important;
    z-index: 10009 !important;
}
.cp-reply-bar {
    background: #f0fdfa !important;
    border: 1px solid #5eead4 !important;
    border-left: 3.5px solid #0d9488 !important;
    border-radius: 6px !important;
    padding: 3px 8px !important;
    font-size: 11.5px !important;
    line-height: 20px !important;
    height: 28px !important;
    max-height: 28px !important;
    color: #0f766e !important;
    white-space: nowrap !important;
    overflow: hidden !important;
    text-overflow: ellipsis !important;
    margin: 0 !important;
    cursor: pointer !important;
}
#cp-reply-row {
    align-items: center !important;
    gap: 4px !important;
    margin: 2px 0 !important;
    flex-wrap: nowrap !important;
    flex: 0 0 auto !important;
}
#cp-reply-html {
    flex: 1 1 auto !important;
    min-width: 0 !important;
    overflow: hidden !important;
}
#cp-reply-cancel, #cp-reply-cancel button {
    width: 28px !important;
    min-width: 28px !important;
    max-width: 28px !important;
    height: 28px !important;
    padding: 0 !important;
    font-size: 12px !important;
    flex: 0 0 28px !important;
}
.cp-flash-msg {
    outline: 2.5px solid #0d9488 !important;
    border-radius: 10px !important;
}


/* === CHROMAPATCH Task 4 Unified Overrides === */
.tab-nav, [role="tablist"] {
    border-bottom: none !important;
    gap: 6px !important;
    flex-wrap: wrap !important;
}
.tab-nav button, [role="tablist"] button[role="tab"] {
    border-radius: 10px !important;
    border: 1px solid #cbd5e1 !important;
}
.tab-nav button.selected, [role="tablist"] button[role="tab"][aria-selected="true"] {
    border-radius: 10px !important;
    border: 1.5px solid #0d9488 !important;
    color: #0f766e !important;
    background: #ffffff !important;
}
#cp-hidden-roi-inputs {
    position: fixed !important;
    left: -9999px !important;
    top: 0 !important;
    width: 320px !important;
    height: 12px !important;
    overflow: hidden !important;
    opacity: 0 !important;
    pointer-events: none !important;
    z-index: -1 !important;
}
#cp-open-anc-bridge-btn {
    position: fixed !important;
    left: -9999px !important;
    top: 0 !important;
    width: 10px !important;
    height: 10px !important;
    opacity: 0 !important;
    pointer-events: none !important;
}
#cp-anchors-modal-backdrop {
    position: fixed !important;
    inset: 0 !important;
    z-index: 99999 !important;
    background: rgba(15, 23, 42, 0.58) !important;
    backdrop-filter: blur(4px) !important;
    padding: 20px !important;
    overflow-y: auto !important;
}
#cp-anchors-modal-card {
    max-width: 1120px !important;
    margin: 24px auto !important;
    background: #ffffff !important;
    border-radius: 14px !important;
    border: 1px solid #cbd5e1 !important;
    box-shadow: 0 24px 60px rgba(15, 23, 42, 0.28) !important;
    padding: 18px 20px !important;
}
.cp-hybrid-badge {
    display: inline-flex;
    align-items: center;
    gap: 5px;
    padding: 2px 8px;
    border-radius: 999px;
    font-size: 11px;
    font-weight: 700;
}
.cp-hybrid-warn {
    margin-top: 8px;
    padding: 8px 10px;
    border-radius: 10px;
    border: 1px solid #f59e0b;
    background: #fffbeb;
    color: #92400e;
    font-size: 12px;
    line-height: 1.45;
}
"""

CP_JS = """
<script>
(() => {
    const STYLE_TEXT = `""" + CP_CSS.replace("`", "\\`") + """`;

    const ensureStyleInjected = () => {
        let st = document.getElementById('cp-v33-dynamic-css');
        if (!st) {
            st = document.createElement('style');
            st.id = 'cp-v33-dynamic-css';
            st.textContent = STYLE_TEXT;
            document.head.appendChild(st);
        }
    };

    const CHIBI_SVG = `
    <svg class="cp-chibi-svg" width="56" height="56" viewBox="0 0 64 64" fill="none" xmlns="http://www.w3.org/2000/svg">
      <line x1="32" y1="8" x2="32" y2="16" stroke="#ffffff" stroke-width="3" stroke-linecap="round"/>
      <circle class="cp-chibi-antenna" cx="32" cy="6" r="4.5" fill="#fde047" stroke="#ffffff" stroke-width="1.5"/>
      <rect x="14" y="16" width="36" height="26" rx="12" fill="#ffffff" stroke="#0f172a" stroke-width="2.2"/>
      <rect x="19" y="21" width="26" height="15" rx="7" fill="#0f172a"/>
      <circle class="cp-chibi-eye" cx="26.5" cy="28.5" r="3" fill="#2dd4bf"/>
      <circle class="cp-chibi-eye" cx="37.5" cy="28.5" r="3" fill="#2dd4bf"/>
      <path d="M29 32.5 Q32 35.5 35 32.5" stroke="#5eead4" stroke-width="1.8" stroke-linecap="round" fill="none"/>
      <rect x="10" y="24" width="4" height="10" rx="2" fill="#fde047" stroke="#0f172a" stroke-width="1.5"/>
      <rect x="50" y="24" width="4" height="10" rx="2" fill="#fde047" stroke="#0f172a" stroke-width="1.5"/>
      <rect x="21" y="44" width="22" height="13" rx="6.5" fill="#ffffff" stroke="#0f172a" stroke-width="2"/>
      <circle cx="32" cy="50.5" r="3" fill="#0d9488"/>
      <rect class="cp-chibi-arm" x="45" y="42" width="10" height="5" rx="2.5" fill="#fde047" stroke="#0f172a" stroke-width="1.6"/>
      <rect x="9" y="45" width="10" height="5" rx="2.5" fill="#fde047" stroke="#0f172a" stroke-width="1.6"/>
    </svg>`;

    const WITTY_LINES = [
        "Bíp bíp! Bạn có cần mình giúp soi chỉ số ΔE*₀₀ hay pH không nè? 🤖",
        "Miếng gạc đổi màu rồi kìa, bấm đo thử xem axit hay kiềm nào! 🧪",
        "Chỉnh thanh trượt ROI hoặc ô cắt gọt lõi gạc bên dưới để bắt đúng miếng gạc nhé! ✂️",
        "Hôm nay phòng lab năng suất quá ta, cần mình tóm tắt số liệu không? 📊"
    ];

    if (!window.__cpGlobalDragLock) {
        window.__cpGlobalDragLock = true;
        document.addEventListener('dragstart', (e) => {
            if (e.target && e.target.closest && (e.target.closest('#cp-live-roi-img') || e.target.closest('#cp-cropped-swatch-img'))) {
                e.preventDefault();
            }
        }, true);
    }

    const disableNativeImgDrag = () => {
        ['cp-live-roi-img', 'cp-cropped-swatch-img'].forEach((id) => {
            const host = document.getElementById(id);
            if (!host) return;
            host.querySelectorAll('img').forEach((im) => {
                im.setAttribute('draggable', 'false');
                im.draggable = false;
                im.ondragstart = () => false;
            });
        });
    };

    const setDrawerSizePreset = (drawer, w, h) => {
        if (!drawer) return;
        const finalW = Math.min(window.innerWidth * 0.95, w);
        const finalH = Math.min(window.innerHeight * 0.90, h);
        drawer.style.setProperty('width', finalW + 'px', 'important');
        drawer.style.setProperty('height', finalH + 'px', 'important');
        drawer.style.setProperty('right', '24px', 'important');
        drawer.style.setProperty('bottom', '112px', 'important');
        drawer.style.setProperty('left', 'auto', 'important');
        drawer.style.setProperty('top', 'auto', 'important');
        localStorage.setItem('cp_drawer_rect_v32', JSON.stringify({ w: Math.round(finalW), h: Math.round(finalH) }));
    };

    const applySavedDrawerRect = (drawer) => {
        if (!drawer) return;
        const saved = localStorage.getItem('cp_drawer_rect_v32');
        if (!saved) return;
        try {
            const r = JSON.parse(saved);
            if (r.w) drawer.style.setProperty('width', r.w + 'px', 'important');
            if (r.h) drawer.style.setProperty('height', r.h + 'px', 'important');
            if (typeof r.l === 'number' && typeof r.t === 'number') {
                drawer.style.setProperty('left', r.l + 'px', 'important');
                drawer.style.setProperty('top', r.t + 'px', 'important');
                drawer.style.setProperty('right', 'auto', 'important');
                drawer.style.setProperty('bottom', 'auto', 'important');
            }
        } catch (_) {}
    };

    const saveDrawerRect = (drawer) => {
        if (!drawer) return;
        const r = drawer.getBoundingClientRect();
        if (r.width < 120 || r.height < 120) return;
        localStorage.setItem('cp_drawer_rect_v32', JSON.stringify({
            w: Math.round(r.width),
            h: Math.round(r.height),
            l: Math.round(r.left),
            t: Math.round(r.top),
        }));
    };

    const toggleChatDrawer = () => {
        const hiddenBtn = document.querySelector('#cp-chat-fab button') || document.getElementById('cp-chat-fab');
        if (hiddenBtn) hiddenBtn.click();
    };

    const setupWidgets = () => {
        ensureStyleInjected();
        disableNativeImgDrag();

        let launcher = document.getElementById('cp-chibi-launcher');
        if (!launcher) {
            launcher = document.createElement('div');
            launcher.id = 'cp-chibi-launcher';
            launcher.title = 'Chibi Lab Bot (Nhấp để chat • Kéo để di chuyển)';
            launcher.innerHTML = CHIBI_SVG + '<span id="cp-chibi-badge">AI Bot</span>';
            document.body.appendChild(launcher);

            const savedPos = localStorage.getItem('cp_fab_pos_v32');
            if (savedPos) {
                try {
                    const p = JSON.parse(savedPos);
                    launcher.style.left = p.left + 'px';
                    launcher.style.top = p.top + 'px';
                    launcher.style.right = 'auto';
                    launcher.style.bottom = 'auto';
                } catch (_) {}
            }

            let dragging = false, moved = false, sx = 0, sy = 0, startL = 0, startT = 0;
            launcher.addEventListener('pointerdown', (e) => {
                dragging = true;
                moved = false;
                sx = e.clientX;
                sy = e.clientY;
                const r = launcher.getBoundingClientRect();
                startL = r.left;
                startT = r.top;
                launcher.setPointerCapture(e.pointerId);
            });
            window.addEventListener('pointermove', (e) => {
                if (!dragging) return;
                const dx = e.clientX - sx, dy = e.clientY - sy;
                if (Math.hypot(dx, dy) > 5) moved = true;
                if (!moved) return;
                const nl = Math.max(8, Math.min(window.innerWidth - 86, startL + dx));
                const nt = Math.max(8, Math.min(window.innerHeight - 86, startT + dy));
                launcher.style.left = nl + 'px';
                launcher.style.top = nt + 'px';
                launcher.style.right = 'auto';
                launcher.style.bottom = 'auto';
            });
            window.addEventListener('pointerup', () => {
                if (!dragging) return;
                dragging = false;
                if (moved) {
                    const r = launcher.getBoundingClientRect();
                    const snapL = (r.left + r.width / 2 < window.innerWidth / 2) ? 18 : (window.innerWidth - r.width - 18);
                    launcher.style.left = snapL + 'px';
                    localStorage.setItem('cp_fab_pos_v32', JSON.stringify({ left: snapL, top: r.top }));
                } else {
                    const nudge = document.getElementById('cp-bot-nudge');
                    if (nudge) nudge.style.display = 'none';
                    toggleChatDrawer();
                }
            });

            let nudgeIdx = 0;
            const showNudge = () => {
                const drawerEl = document.getElementById('cp-chat-drawer');
                if (drawerEl && drawerEl.style.display !== 'none' && drawerEl.offsetParent !== null) return;
                let nudge = document.getElementById('cp-bot-nudge');
                if (!nudge) {
                    nudge = document.createElement('div');
                    nudge.id = 'cp-bot-nudge';
                    document.body.appendChild(nudge);
                }
                const fr = launcher.getBoundingClientRect();
                const onLeft = fr.left < window.innerWidth / 2;
                nudge.style.left = onLeft ? Math.max(12, fr.left) + 'px' : 'auto';
                nudge.style.right = onLeft ? 'auto' : Math.max(12, window.innerWidth - fr.right) + 'px';
                nudge.style.top = Math.max(12, fr.top - 72) + 'px';
                nudge.style.bottom = 'auto';
                nudge.style.display = 'block';
                nudge.innerHTML = `<span>${WITTY_LINES[nudgeIdx % WITTY_LINES.length]}</span><span id="cp-bot-nudge-close" title="Ẩn">×</span>`;
                nudgeIdx++;

                nudge.onclick = (ev) => {
                    if (ev.target && ev.target.id === 'cp-bot-nudge-close') {
                        ev.stopPropagation();
                        nudge.style.display = 'none';
                        return;
                    }
                    nudge.style.display = 'none';
                    toggleChatDrawer();
                };
                clearTimeout(window.__cpNudgeHideTimer);
                window.__cpNudgeHideTimer = setTimeout(() => {
                    if (nudge) nudge.style.display = 'none';
                }, 9500);
            };

            if (!window.__cpNudgeInterval) {
                setTimeout(showNudge, 3500);
                window.__cpNudgeInterval = setInterval(showNudge, 30000);
            }
        }

        const drawer = document.getElementById('cp-chat-drawer');
        if (drawer && !drawer.dataset.resizeBound) {
            drawer.dataset.resizeBound = '1';
            applySavedDrawerRect(drawer);

            new MutationObserver(() => {
                if (drawer.style.display !== 'none') {
                    applySavedDrawerRect(drawer);
                }
            }).observe(drawer, { attributes: true, attributeFilter: ['style', 'class'] });

            const gripTL = document.createElement('div');
            gripTL.id = 'cp-resize-grip-tl';
            gripTL.title = 'Kéo góc này để phóng to / thu nhỏ khung chat';
            gripTL.textContent = '↖';

            const edgeL = document.createElement('div');
            edgeL.id = 'cp-resize-edge-left';
            const edgeT = document.createElement('div');
            edgeT.id = 'cp-resize-edge-top';

            drawer.appendChild(gripTL);
            drawer.appendChild(edgeL);
            drawer.appendChild(edgeT);

            let rMode = null, rStartX = 0, rStartY = 0, rStartW = 0, rStartH = 0, rStartL = 0, rStartT = 0;
            const startResize = (modeName, e) => {
                e.stopPropagation();
                e.preventDefault();
                rMode = modeName;
                rStartX = e.clientX;
                rStartY = e.clientY;
                const rect = drawer.getBoundingClientRect();
                rStartW = rect.width;
                rStartH = rect.height;
                rStartL = rect.left;
                rStartT = rect.top;
                e.currentTarget.setPointerCapture(e.pointerId);
            };

            gripTL.addEventListener('pointerdown', (e) => startResize('tl', e));
            edgeL.addEventListener('pointerdown', (e) => startResize('l', e));
            edgeT.addEventListener('pointerdown', (e) => startResize('t', e));

            window.addEventListener('pointermove', (e) => {
                if (!rMode) return;
                const dx = rStartX - e.clientX;
                const dy = rStartY - e.clientY;
                if (rMode === 'tl' || rMode === 'l') {
                    const nw = Math.max(330, Math.min(window.innerWidth * 0.95, rStartW + dx));
                    const nl = Math.max(8, rStartL - (nw - rStartW));
                    drawer.style.setProperty('width', nw + 'px', 'important');
                    drawer.style.setProperty('left', nl + 'px', 'important');
                    drawer.style.setProperty('right', 'auto', 'important');
                }
                if (rMode === 'tl' || rMode === 't') {
                    const nh = Math.max(380, Math.min(window.innerHeight * 0.90, rStartH + dy));
                    const nt = Math.max(8, rStartT - (nh - rStartH));
                    drawer.style.setProperty('height', nh + 'px', 'important');
                    drawer.style.setProperty('top', nt + 'px', 'important');
                    drawer.style.setProperty('bottom', 'auto', 'important');
                }
            });
            window.addEventListener('pointerup', () => {
                if (!rMode) return;
                rMode = null;
                saveDrawerRect(drawer);
            });

            const hdr = document.getElementById('cp-chat-header-bar');
            if (hdr) {
                hdr.querySelectorAll('[data-cp-size]').forEach((btn) => {
                    btn.addEventListener('click', (ev) => {
                        ev.stopPropagation();
                        const sz = btn.dataset.cpSize;
                        if (sz === 's') setDrawerSizePreset(drawer, 360, 440);
                        if (sz === 'm') setDrawerSizePreset(drawer, 460, 570);
                        if (sz === 'l') setDrawerSizePreset(drawer, 640, 720);
                    });
                });

                let movingWin = false, mx = 0, my = 0, wl = 0, wt = 0;
                hdr.addEventListener('pointerdown', (e) => {
                    if (e.target.closest('button') || e.target.closest('[data-cp-size]')) return;
                    movingWin = true;
                    mx = e.clientX;
                    my = e.clientY;
                    const r = drawer.getBoundingClientRect();
                    wl = r.left;
                    wt = r.top;
                    hdr.setPointerCapture(e.pointerId);
                });
                window.addEventListener('pointermove', (e) => {
                    if (!movingWin) return;
                    const nl = Math.max(6, Math.min(window.innerWidth - 200, wl + (e.clientX - mx)));
                    const nt = Math.max(6, Math.min(window.innerHeight - 120, wt + (e.clientY - my)));
                    drawer.style.setProperty('left', nl + 'px', 'important');
                    drawer.style.setProperty('top', nt + 'px', 'important');
                    drawer.style.setProperty('right', 'auto', 'important');
                    drawer.style.setProperty('bottom', 'auto', 'important');
                });
                window.addEventListener('pointerup', () => {
                    if (!movingWin) return;
                    movingWin = false;
                    saveDrawerRect(drawer);
                });
            }
        }

        const replyBar = document.querySelector('.cp-reply-bar');
        if (replyBar && !replyBar.dataset.jumpBound) {
            replyBar.dataset.jumpBound = '1';
            replyBar.addEventListener('click', () => {
                const idx = parseInt(replyBar.dataset.msgIdx || '-1', 10);
                if (idx < 0 || !drawer) return;
                const msgs = drawer.querySelectorAll('[data-testid="bot"], [data-testid="user"], .message');
                if (msgs[idx]) {
                    msgs[idx].scrollIntoView({ behavior: 'smooth', block: 'center' });
                    msgs[idx].classList.add('cp-flash-msg');
                    setTimeout(() => msgs[idx].classList.remove('cp-flash-msg'), 1200);
                }
            });
        }
    };

    ensureStyleInjected();
    window.addEventListener('DOMContentLoaded', () => {
        setupWidgets();
        new MutationObserver(setupWidgets).observe(document.body, { childList: true, subtree: true });
    });
    setInterval(setupWidgets, 1000);
})();
</script>
"""

CP_HEAD_JS = '<style id="cp-injected-css">' + CP_CSS + "</style>" + CP_JS + '<script>\n(() => {\n    const setSliderVal = (elemId, val) => {\n        const root = document.getElementById(elemId);\n        if (!root) return;\n        const num = Number(val);\n        if (!Number.isFinite(num)) return;\n        root.querySelectorAll(\'input\').forEach((inp) => {\n            const min = inp.min !== \'\' ? Number(inp.min) : -Infinity;\n            const max = inp.max !== \'\' ? Number(inp.max) : Infinity;\n            const clamped = Math.max(min, Math.min(max, num));\n            const rounded = Math.round(clamped * 10) / 10;\n            if (inp.type === \'range\' || inp.type === \'number\') {\n                const setter = Object.getOwnPropertyDescriptor(window.HTMLInputElement.prototype, \'value\')?.set;\n                if (setter) setter.call(inp, String(rounded));\n                else inp.value = String(rounded);\n                inp.dispatchEvent(new Event(\'input\', { bubbles: true }));\n                inp.dispatchEvent(new Event(\'change\', { bubbles: true }));\n            }\n        });\n    };\n\n    const getSliderVal = (elemId, fallback) => {\n        const root = document.getElementById(elemId);\n        if (!root) return fallback;\n        const inp = root.querySelector(\'input[type="number"]\') || root.querySelector(\'input[type="range"]\');\n        const v = inp ? Number(inp.value) : NaN;\n        return Number.isFinite(v) ? v : fallback;\n    };\n\n    const getImgRect = (containerId) => {\n        const host = document.getElementById(containerId);\n        if (!host) return null;\n        const img = host.querySelector(\'img\');\n        if (!img || !img.getBoundingClientRect) return null;\n        const ir = img.getBoundingClientRect();\n        const hr = host.getBoundingClientRect();\n        if (ir.width < 20 || ir.height < 20) return null;\n        return {\n            host, img,\n            left: ir.left - hr.left,\n            top: ir.top - hr.top,\n            width: ir.width,\n            height: ir.height,\n        };\n    };\n\n    const mountRoiOverlay = () => {\n        const info = getImgRect(\'cp-live-roi-img\');\n        if (!info) return;\n        const { host, img } = info;\n        img.draggable = false;\n        img.style.webkitUserDrag = \'none\';\n\n        let svg = host.querySelector(\'.cp-roi-interactive-svg\');\n        if (!svg) {\n            if (getComputedStyle(host).position === \'static\') host.style.position = \'relative\';\n            svg = document.createElementNS(\'http://www.w3.org/2000/svg\', \'svg\');\n            svg.setAttribute(\'class\', \'cp-roi-interactive-svg\');\n            svg.style.position = \'absolute\';\n            svg.style.zIndex = \'25\';\n            svg.style.overflow = \'visible\';\n            svg.style.pointerEvents = \'none\';\n            svg.innerHTML = `\n              <g class="cp-roi-group" style="pointer-events:auto;cursor:move;touch-action:none;">\n                <rect class="cp-roi-box" fill="rgba(16,185,129,0.14)" stroke="#10b981" stroke-width="2.5"></rect>\n                <line class="cp-roi-rot-stem" stroke="#facc15" stroke-width="2"></line>\n                <circle class="cp-roi-rot-handle" r="8" fill="#facc15" stroke="#0f172a" stroke-width="2" style="cursor:grab;"></circle>\n                <rect class="cp-roi-nw" width="11" height="11" x="-5.5" y="-5.5" fill="#ffffff" stroke="#0f172a" stroke-width="2" style="cursor:nwse-resize;"></rect>\n                <rect class="cp-roi-ne" width="11" height="11" x="-5.5" y="-5.5" fill="#ffffff" stroke="#0f172a" stroke-width="2" style="cursor:nesw-resize;"></rect>\n                <rect class="cp-roi-se" width="11" height="11" x="-5.5" y="-5.5" fill="#ffffff" stroke="#0f172a" stroke-width="2" style="cursor:nwse-resize;"></rect>\n                <rect class="cp-roi-sw" width="11" height="11" x="-5.5" y="-5.5" fill="#ffffff" stroke="#0f172a" stroke-width="2" style="cursor:nesw-resize;"></rect>\n              </g>\n            `;\n            host.appendChild(svg);\n\n            let mode = null;\n            let startClientX = 0, startClientY = 0;\n            let initCx = 50, initCy = 50, initW = 16, initH = 16, initAng = 0;\n\n            const beginDrag = (m, e) => {\n                e.preventDefault();\n                e.stopPropagation();\n                mode = m;\n                startClientX = e.clientX;\n                startClientY = e.clientY;\n                initCx = getSliderVal(\'cp-roi-cx\', 50);\n                initCy = getSliderVal(\'cp-roi-cy\', 50);\n                initW = getSliderVal(\'cp-roi-w\', 16);\n                initH = getSliderVal(\'cp-roi-h\', 16);\n                initAng = getSliderVal(\'cp-roi-ang\', 0);\n                svg.setPointerCapture?.(e.pointerId);\n            };\n\n            svg.querySelector(\'.cp-roi-box\').addEventListener(\'pointerdown\', (e) => beginDrag(\'move\', e));\n            svg.querySelector(\'.cp-roi-rot-handle\').addEventListener(\'pointerdown\', (e) => beginDrag(\'rotate\', e));\n            svg.querySelector(\'.cp-roi-nw\').addEventListener(\'pointerdown\', (e) => beginDrag(\'nw\', e));\n            svg.querySelector(\'.cp-roi-ne\').addEventListener(\'pointerdown\', (e) => beginDrag(\'ne\', e));\n            svg.querySelector(\'.cp-roi-se\').addEventListener(\'pointerdown\', (e) => beginDrag(\'se\', e));\n            svg.querySelector(\'.cp-roi-sw\').addEventListener(\'pointerdown\', (e) => beginDrag(\'sw\', e));\n\n            window.addEventListener(\'pointermove\', (e) => {\n                if (!mode) return;\n                const cur = getImgRect(\'cp-live-roi-img\');\n                if (!cur) return;\n                const dxPx = e.clientX - startClientX;\n                const dyPx = e.clientY - startClientY;\n                const dxPct = (dxPx / cur.width) * 100;\n                const dyPct = (dyPx / cur.height) * 100;\n\n                if (mode === \'move\') {\n                    setSliderVal(\'cp-roi-cx\', initCx + dxPct);\n                    setSliderVal(\'cp-roi-cy\', initCy + dyPct);\n                } else if (mode === \'rotate\') {\n                    const cxPx = cur.left + (initCx / 100) * cur.width + cur.host.getBoundingClientRect().left;\n                    const cyPx = cur.top + (initCy / 100) * cur.height + cur.host.getBoundingClientRect().top;\n                    const deg = (Math.atan2(e.clientY - cyPx, e.clientX - cxPx) * 180) / Math.PI + 90;\n                    let norm = ((deg + 180) % 360) - 180;\n                    if (norm < -90) norm += 180;\n                    if (norm > 90) norm -= 180;\n                    setSliderVal(\'cp-roi-ang\', norm);\n                } else {\n                    const dw = mode.includes(\'e\') ? dxPct : -dxPct;\n                    const dh = mode.includes(\'s\') ? dyPct : -dyPct;\n                    setSliderVal(\'cp-roi-w\', Math.max(5, Math.min(90, initW + dw)));\n                    setSliderVal(\'cp-roi-h\', Math.max(5, Math.min(90, initH + dh)));\n                }\n            });\n\n            window.addEventListener(\'pointerup\', () => {\n                mode = null;\n            });\n        }\n\n        const fresh = getImgRect(\'cp-live-roi-img\');\n        if (!fresh) return;\n        svg.style.left = fresh.left + \'px\';\n        svg.style.top = fresh.top + \'px\';\n        svg.style.width = fresh.width + \'px\';\n        svg.style.height = fresh.height + \'px\';\n\n        const cx = (getSliderVal(\'cp-roi-cx\', 50) / 100) * fresh.width;\n        const cy = (getSliderVal(\'cp-roi-cy\', 50) / 100) * fresh.height;\n        const w = (getSliderVal(\'cp-roi-w\', 16) / 100) * fresh.width;\n        const h = (getSliderVal(\'cp-roi-h\', 16) / 100) * fresh.height;\n        const ang = getSliderVal(\'cp-roi-ang\', 0);\n\n        const grp = svg.querySelector(\'.cp-roi-group\');\n        grp.setAttribute(\'transform\', `translate(${cx},${cy}) rotate(${ang})`);\n\n        const box = svg.querySelector(\'.cp-roi-box\');\n        box.setAttribute(\'x\', -w / 2);\n        box.setAttribute(\'y\', -h / 2);\n        box.setAttribute(\'width\', w);\n        box.setAttribute(\'height\', h);\n\n        const stem = svg.querySelector(\'.cp-roi-rot-stem\');\n        stem.setAttribute(\'x1\', 0);\n        stem.setAttribute(\'y1\', -h / 2);\n        stem.setAttribute(\'x2\', 0);\n        stem.setAttribute(\'y2\', -h / 2 - 22);\n\n        const rot = svg.querySelector(\'.cp-roi-rot-handle\');\n        rot.setAttribute(\'cx\', 0);\n        rot.setAttribute(\'cy\', -h / 2 - 24);\n\n        const corners = {\n            \'.cp-roi-nw\': [-w / 2, -h / 2],\n            \'.cp-roi-ne\': [w / 2, -h / 2],\n            \'.cp-roi-se\': [w / 2, h / 2],\n            \'.cp-roi-sw\': [-w / 2, h / 2],\n        };\n        Object.entries(corners).forEach(([sel, [px, py]]) => {\n            const el = svg.querySelector(sel);\n            if (el) el.setAttribute(\'transform\', `translate(${px},${py})`);\n        });\n    };\n\n    const mountTrimOverlay = () => {\n        const info = getImgRect(\'cp-cropped-swatch-img\');\n        if (!info) return;\n        const { host, img } = info;\n        img.draggable = false;\n        img.style.webkitUserDrag = \'none\';\n\n        let svg = host.querySelector(\'.cp-trim-interactive-svg\');\n        if (!svg) {\n            if (getComputedStyle(host).position === \'static\') host.style.position = \'relative\';\n            svg = document.createElementNS(\'http://www.w3.org/2000/svg\', \'svg\');\n            svg.setAttribute(\'class\', \'cp-trim-interactive-svg\');\n            svg.style.position = \'absolute\';\n            svg.style.zIndex = \'25\';\n            svg.style.overflow = \'visible\';\n            svg.style.pointerEvents = \'none\';\n            svg.innerHTML = `\n              <rect class="cp-trim-rect" fill="rgba(2,132,199,0.12)" stroke="#38bdf8" stroke-width="2" stroke-dasharray="5 3" style="pointer-events:auto;cursor:move;touch-action:none;"></rect>\n              <circle class="cp-trim-tl" r="6" fill="#38bdf8" stroke="#ffffff" stroke-width="1.5" style="pointer-events:auto;cursor:nwse-resize;touch-action:none;"></circle>\n              <circle class="cp-trim-br" r="6" fill="#38bdf8" stroke="#ffffff" stroke-width="1.5" style="pointer-events:auto;cursor:nwse-resize;touch-action:none;"></circle>\n            `;\n            host.appendChild(svg);\n\n            let tMode = null;\n            let sx = 0, sy = 0;\n            let i1 = 0, j1 = 0, i2 = 100, j2 = 100;\n\n            const startT = (m, e) => {\n                e.preventDefault();\n                e.stopPropagation();\n                tMode = m;\n                sx = e.clientX;\n                sy = e.clientY;\n                i1 = getSliderVal(\'cp-trim-x1\', 0);\n                j1 = getSliderVal(\'cp-trim-y1\', 0);\n                i2 = getSliderVal(\'cp-trim-x2\', 100);\n                j2 = getSliderVal(\'cp-trim-y2\', 100);\n                svg.setPointerCapture?.(e.pointerId);\n            };\n\n            svg.querySelector(\'.cp-trim-rect\').addEventListener(\'pointerdown\', (e) => startT(\'move\', e));\n            svg.querySelector(\'.cp-trim-tl\').addEventListener(\'pointerdown\', (e) => startT(\'tl\', e));\n            svg.querySelector(\'.cp-trim-br\').addEventListener(\'pointerdown\', (e) => startT(\'br\', e));\n\n            window.addEventListener(\'pointermove\', (e) => {\n                if (!tMode) return;\n                const cur = getImgRect(\'cp-cropped-swatch-img\');\n                if (!cur) return;\n                const dx = ((e.clientX - sx) / cur.width) * 100;\n                const dy = ((e.clientY - sy) / cur.height) * 100;\n                if (tMode === \'move\') {\n                    const w = i2 - i1, h = j2 - j1;\n                    const nx1 = Math.max(0, Math.min(100 - w, i1 + dx));\n                    const ny1 = Math.max(0, Math.min(100 - h, j1 + dy));\n                    setSliderVal(\'cp-trim-x1\', nx1);\n                    setSliderVal(\'cp-trim-y1\', ny1);\n                    setSliderVal(\'cp-trim-x2\', nx1 + w);\n                    setSliderVal(\'cp-trim-y2\', ny1 + h);\n                } else if (tMode === \'tl\') {\n                    setSliderVal(\'cp-trim-x1\', Math.max(0, Math.min(i2 - 15, i1 + dx)));\n                    setSliderVal(\'cp-trim-y1\', Math.max(0, Math.min(j2 - 15, j1 + dy)));\n                } else if (tMode === \'br\') {\n                    setSliderVal(\'cp-trim-x2\', Math.max(i1 + 15, Math.min(100, i2 + dx)));\n                    setSliderVal(\'cp-trim-y2\', Math.max(j1 + 15, Math.min(100, j2 + dy)));\n                }\n            });\n\n            window.addEventListener(\'pointerup\', () => {\n                tMode = null;\n            });\n        }\n\n        const fresh = getImgRect(\'cp-cropped-swatch-img\');\n        if (!fresh) return;\n        svg.style.left = fresh.left + \'px\';\n        svg.style.top = fresh.top + \'px\';\n        svg.style.width = fresh.width + \'px\';\n        svg.style.height = fresh.height + \'px\';\n\n        const x1 = (getSliderVal(\'cp-trim-x1\', 0) / 100) * fresh.width;\n        const y1 = (getSliderVal(\'cp-trim-y1\', 0) / 100) * fresh.height;\n        const x2 = (getSliderVal(\'cp-trim-x2\', 100) / 100) * fresh.width;\n        const y2 = (getSliderVal(\'cp-trim-y2\', 100) / 100) * fresh.height;\n\n        const rect = svg.querySelector(\'.cp-trim-rect\');\n        rect.setAttribute(\'x\', x1);\n        rect.setAttribute(\'y\', y1);\n        rect.setAttribute(\'width\', Math.max(8, x2 - x1));\n        rect.setAttribute(\'height\', Math.max(8, y2 - y1));\n\n        const tl = svg.querySelector(\'.cp-trim-tl\');\n        tl.setAttribute(\'cx\', x1);\n        tl.setAttribute(\'cy\', y1);\n\n        const br = svg.querySelector(\'.cp-trim-br\');\n        br.setAttribute(\'cx\', x2);\n        br.setAttribute(\'cy\', y2);\n    };\n\n    const tick = () => {\n        mountRoiOverlay();\n        mountTrimOverlay();\n    };\n\n    window.addEventListener(\'DOMContentLoaded\', () => {\n        tick();\n        new MutationObserver(tick).observe(document.body, { childList: true, subtree: true });\n    });\n    setInterval(tick, 400);\n})();\n</script>\n'

CP_CSS = CP_CSS + r"""
/* === CHROMAPATCH FULL DARK MODE & EYE-COMFORT THEME === */
html.dark, body.dark, .dark .gradio-container {
    --body-background-fill: #0b1120 !important;
    --background-fill-primary: #0f172a !important;
    --background-fill-secondary: #1e293b !important;
    --block-background-fill: #131c31 !important;
    --block-border-color: #2d3b55 !important;
    --border-color-primary: #334155 !important;
    --body-text-color: #f1f5f9 !important;
    --body-text-color-subdued: #94a3b8 !important;
    --block-title-text-color: #e2e8f0 !important;
    --block-label-text-color: #cbd5e1 !important;
    --input-background-fill: #1e293b !important;
    --input-border-color: #475569 !important;
    background-color: #0b1120 !important;
    color: #f1f5f9 !important;
}
.dark .gradio-container .gr-box,
.dark .gradio-container .gr-panel,
.dark .gradio-container .gr-form,
.dark .gradio-container .block,
.dark .gradio-container .tabitem,
.dark .gradio-container .cp-spec-card {
    background-color: #131c31 !important;
    border-color: #2d3b55 !important;
    color: #f1f5f9 !important;
}
.dark .gradio-container .prose,
.dark .gradio-container .prose p,
.dark .gradio-container .prose li,
.dark .gradio-container .prose strong,
.dark .gradio-container .prose h1,
.dark .gradio-container .prose h2,
.dark .gradio-container .prose h3,
.dark .gradio-container label,
.dark .gradio-container span {
    color: #e2e8f0 !important;
}
.dark .gradio-container code {
    background-color: #1e293b !important;
    color: #7dd3fc !important;
    border: 1px solid #334155 !important;
}
.dark .gradio-container table {
    background-color: #0f172a !important;
    color: #f1f5f9 !important;
    border-color: #334155 !important;
}
.dark .gradio-container thead th {
    background-color: #1e293b !important;
    color: #f8fafc !important;
    border-bottom: 1px solid #475569 !important;
}
.dark .gradio-container tbody tr {
    background-color: #0f172a !important;
    border-bottom: 1px solid #1e293b !important;
}
.dark .gradio-container tbody tr:hover {
    background-color: #1e293b !important;
}
.dark .gradio-container button.secondary {
    background: #1e293b !important;
    color: #f1f5f9 !important;
    border: 1px solid #475569 !important;
}
.dark .gradio-container button.secondary:hover {
    background: #334155 !important;
}
"""

CP_HEAD_JS = CP_HEAD_JS + """
<script>
window.cpToggleDarkMode = function() {
    const isDark = document.documentElement.classList.toggle('dark');
    document.body.classList.toggle('dark', isDark);
    const gc = document.querySelector('.gradio-container');
    if (gc) gc.classList.toggle('dark', isDark);
    try { localStorage.setItem('cp_theme', isDark ? 'dark' : 'light'); } catch(e) {}
    return isDark ? '🌙 Đang bật Dark Mode dịu mắt' : '☀️ Đang bật Light Mode';
};
window.addEventListener('DOMContentLoaded', () => {
    try {
        if (localStorage.getItem('cp_theme') === 'dark') {
            document.documentElement.classList.add('dark');
            document.body.classList.add('dark');
        }
    } catch(e) {}
});
</script>
"""

CP_CSS = CP_CSS + r"""

/* === RESIZABLE & EXPANDABLE CHIBI LAB BOT PANEL === */
#cp-chat-panel,
.cp-chat-panel,
.cp-chatbot-popup,
[id*="chat-panel"],
[class*="chat-panel"],
[class*="chatbot-window"] {
    resize: both !important;
    overflow: auto !important;
    min-width: 320px !important;
    min-height: 360px !important;
    max-width: 92vw !important;
    max-height: 88vh !important;
    display: flex !important;
    flex-direction: column !important;
}

#cp-chat-panel .chatbot,
.cp-chat-panel .chatbot,
.cp-chatbot-popup .chatbot,
[id*="chat-panel"] .chatbot,
[class*="chat-panel"] .chatbot,
[id*="chat-panel"] [data-testid="chatbot"],
[class*="chat-panel"] [data-testid="chatbot"] {
    flex: 1 1 auto !important;
    height: auto !important;
    min-height: 210px !important;
    max-height: none !important;
}

#cp-chat-panel.cp-chat-expanded,
.cp-chat-panel.cp-chat-expanded,
[id*="chat-panel"].cp-chat-expanded,
[class*="chat-panel"].cp-chat-expanded {
    width: min(560px, 90vw) !important;
    height: min(680px, 84vh) !important;
}

.cp-chat-resize-btn {
    margin-left: auto;
    margin-right: 6px;
    padding: 2px 8px;
    font-size: 12px;
    font-weight: 700;
    border-radius: 6px;
    border: 1px solid rgba(255, 255, 255, 0.35);
    background: rgba(15, 23, 42, 0.25);
    color: inherit;
    cursor: pointer;
}
.cp-chat-resize-btn:hover {
    background: rgba(15, 23, 42, 0.45);
}
"""

CP_HEAD_JS = CP_HEAD_JS + r"""
<script>
(function() {
    function findChatContainer() {
        const cb = document.querySelector('[data-testid="chatbot"], .chatbot');
        if (!cb) return null;
        let el = cb.parentElement;
        while (el && el !== document.body) {
            const st = window.getComputedStyle(el);
            if (st.position === 'fixed' || el.id.includes('chat') || (el.className && String(el.className).includes('chat'))) {
                return el;
            }
            el = el.parentElement;
        }
        return cb.parentElement;
    }

    function enhanceChatBox() {
        const panel = findChatContainer();
        if (!panel || panel.dataset.cpResizableReady === '1') return;
        panel.dataset.cpResizableReady = '1';
        panel.style.resize = 'both';
        panel.style.overflow = 'auto';
        panel.style.minWidth = '320px';
        panel.style.minHeight = '360px';
        panel.style.maxWidth = '92vw';
        panel.style.maxHeight = '88vh';

        // Tìm thanh header đầu tiên bên trong khung chat để gắn nút Phóng to / Thu nhỏ & hỗ trợ kéo di chuyển
        const header = panel.firstElementChild;
        if (header && !header.querySelector('.cp-chat-resize-btn')) {
            header.style.cursor = 'move';
            header.style.display = 'flex';
            header.style.alignItems = 'center';

            const btn = document.createElement('button');
            btn.type = 'button';
            btn.className = 'cp-chat-resize-btn';
            btn.title = 'Phóng to / Thu nhỏ khung chat';
            btn.textContent = '⤢ Phóng to';
            btn.addEventListener('click', (e) => {
                e.stopPropagation();
                const expanded = panel.classList.toggle('cp-chat-expanded');
                if (expanded) {
                    panel.style.width = 'min(560px, 90vw)';
                    panel.style.height = 'min(680px, 84vh)';
                    btn.textContent = '⤡ Thu nhỏ';
                } else {
                    panel.style.width = '380px';
                    panel.style.height = '460px';
                    btn.textContent = '⤢ Phóng to';
                }
            });
            header.appendChild(btn);

            // Cho phép kéo thanh header để dời vị trí khung chat nếu che nút bên dưới
            let dragging = false, startX = 0, startY = 0, origLeft = 0, origTop = 0;
            header.addEventListener('mousedown', (e) => {
                if (e.target.closest('button, input, textarea')) return;
                const rect = panel.getBoundingClientRect();
                dragging = true;
                startX = e.clientX;
                startY = e.clientY;
                origLeft = rect.left;
                origTop = rect.top;
                panel.style.right = 'auto';
                panel.style.bottom = 'auto';
                panel.style.left = origLeft + 'px';
                panel.style.top = origTop + 'px';
                e.preventDefault();
            });
            window.addEventListener('mousemove', (e) => {
                if (!dragging) return;
                const nx = Math.max(8, Math.min(window.innerWidth - 120, origLeft + (e.clientX - startX)));
                const ny = Math.max(8, Math.min(window.innerHeight - 80, origTop + (e.clientY - startY)));
                panel.style.left = nx + 'px';
                panel.style.top = ny + 'px';
            });
            window.addEventListener('mouseup', () => { dragging = false; });
        }
    }

    const obs = new MutationObserver(() => enhanceChatBox());
    window.addEventListener('DOMContentLoaded', () => {
        enhanceChatBox();
        obs.observe(document.body, { childList: true, subtree: true });
    });
    setInterval(enhanceChatBox, 1200);
})();
</script>
"""

CP_CSS = CP_CSS + r"""

/* ============================================================================
   CHROMAPATCH DUAL VIEWPORT MODES (PC & MOBILE) + ANTHOCYANIN AMBIENT MOTION
   ============================================================================ */

@keyframes cpOrbFloatA {
    0%   { transform: translate3d(-4%, -3%, 0) scale(1); }
    50%  { transform: translate3d(6%, 5%, 0) scale(1.12); }
    100% { transform: translate3d(-4%, -3%, 0) scale(1); }
}
@keyframes cpOrbFloatB {
    0%   { transform: translate3d(5%, 4%, 0) scale(1.06); }
    50%  { transform: translate3d(-6%, -4%, 0) scale(0.94); }
    100% { transform: translate3d(5%, 4%, 0) scale(1.06); }
}
@keyframes cpOrbFloatC {
    0%   { transform: translate3d(0%, 6%, 0) scale(0.96); }
    50%  { transform: translate3d(4%, -5%, 0) scale(1.08); }
    100% { transform: translate3d(0%, 6%, 0) scale(0.96); }
}
@keyframes cpSpectrumSweep {
    0%   { background-position: 0% 50%; }
    50%  { background-position: 100% 50%; }
    100% { background-position: 0% 50%; }
}

#cp-ambient-bg {
    position: fixed !important;
    inset: 0 !important;
    z-index: 0 !important;
    pointer-events: none !important;
    overflow: hidden !important;
    background: linear-gradient(135deg, #e0f2fe 0%, #f0fdfa 38%, #ffe4e6 72%, #e0e7ff 100%) !important;
    background-size: 240% 240% !important;
    animation: cpSpectrumSweep 22s ease-in-out infinite !important;
}
body.cp-dark-mode #cp-ambient-bg,
.dark #cp-ambient-bg {
    background: linear-gradient(135deg, #07111e 0%, #0b2229 40%, #1d1024 75%, #091326 100%) !important;
    background-size: 240% 240% !important;
}

#cp-ambient-bg .cp-orb {
    position: absolute;
    border-radius: 9999px;
    filter: blur(56px);
    opacity: 0.42;
    will-change: transform;
}
body.cp-dark-mode #cp-ambient-bg .cp-orb,
.dark #cp-ambient-bg .cp-orb {
    opacity: 0.28;
}

#cp-ambient-bg .cp-orb-acid {
    width: 44vw;
    height: 44vw;
    max-width: 540px;
    max-height: 540px;
    top: -10%;
    right: -6%;
    background: radial-gradient(circle, rgba(244, 63, 94, 0.55) 0%, rgba(251, 113, 133, 0.08) 72%);
    animation: cpOrbFloatA 16s ease-in-out infinite;
}
#cp-ambient-bg .cp-orb-neutral {
    width: 48vw;
    height: 48vw;
    max-width: 600px;
    max-height: 600px;
    bottom: -14%;
    left: -8%;
    background: radial-gradient(circle, rgba(14, 165, 233, 0.55) 0%, rgba(56, 189, 248, 0.08) 72%);
    animation: cpOrbFloatB 19s ease-in-out infinite;
}
#cp-ambient-bg .cp-orb-alkaline {
    width: 38vw;
    height: 38vw;
    max-width: 460px;
    max-height: 460px;
    top: 34%;
    left: 32%;
    background: radial-gradient(circle, rgba(20, 184, 166, 0.46) 0%, rgba(45, 212, 191, 0.06) 72%);
    animation: cpOrbFloatC 21s ease-in-out infinite;
}
#cp-ambient-bg .cp-grid-mesh {
    position: absolute;
    inset: 0;
    background-image: radial-gradient(rgba(15, 23, 42, 0.08) 1px, transparent 1px);
    background-size: 24px 24px;
    opacity: 0.55;
}
body.cp-dark-mode #cp-ambient-bg .cp-grid-mesh,
.dark #cp-ambient-bg .cp-grid-mesh {
    background-image: radial-gradient(rgba(148, 163, 184, 0.12) 1px, transparent 1px);
}

/* Nâng lớp giao diện lên trên nền động để thẻ và nút luôn sắc nét, không bị chìm */
body, .gradio-container, gradio-app {
    background: transparent !important;
}
.gradio-container {
    position: relative !important;
    z-index: 2 !important;
}

.gradio-container .block,
.gradio-container .form,
.gradio-container .gr-box,
.gradio-container .gr-panel,
.gradio-container .tabitem {
    background: rgba(255, 255, 255, 0.93) !important;
    backdrop-filter: blur(10px) !important;
    -webkit-backdrop-filter: blur(10px) !important;
    border-color: rgba(148, 163, 184, 0.42) !important;
    box-shadow: 0 6px 20px -6px rgba(15, 23, 42, 0.10) !important;
}
body.cp-dark-mode .gradio-container .block,
body.cp-dark-mode .gradio-container .form,
body.cp-dark-mode .gradio-container .gr-box,
body.cp-dark-mode .gradio-container .gr-panel,
body.cp-dark-mode .gradio-container .tabitem {
    background: rgba(15, 23, 42, 0.90) !important;
    border-color: rgba(71, 85, 105, 0.55) !important;
    box-shadow: 0 8px 24px -6px rgba(0, 0, 0, 0.45) !important;
}

.gradio-container button.primary,
.gradio-container .gr-button-primary {
    position: relative !important;
    z-index: 3 !important;
    background: linear-gradient(135deg, #0d9488 0%, #0284c7 100%) !important;
    color: #ffffff !important;
    border: 1.5px solid rgba(255, 255, 255, 0.45) !important;
    box-shadow: 0 6px 18px rgba(2, 132, 199, 0.36), inset 0 1px 0 rgba(255, 255, 255, 0.3) !important;
    text-shadow: 0 1px 2px rgba(15, 23, 42, 0.25) !important;
}
.gradio-container button.secondary,
.gradio-container .gr-button-secondary,
.gradio-container button:not(.primary):not(.cp-zoom-btn):not(.cp-mode-btn) {
    position: relative !important;
    z-index: 3 !important;
    background: #ffffff !important;
    color: #0f172a !important;
    border: 1.5px solid #94a3b8 !important;
    box-shadow: 0 3px 10px rgba(15, 23, 42, 0.09) !important;
}
body.cp-dark-mode .gradio-container button.secondary,
body.cp-dark-mode .gradio-container .gr-button-secondary,
body.cp-dark-mode .gradio-container button:not(.primary):not(.cp-zoom-btn):not(.cp-mode-btn) {
    background: #1e293b !important;
    color: #f8fafc !important;
    border: 1.5px solid #475569 !important;
    box-shadow: 0 4px 12px rgba(0, 0, 0, 0.35) !important;
}

/* Thanh chuyển đổi 2 mode PC / Điện thoại */
.cp-hero-top-flex {
    display: flex !important;
    align-items: center !important;
    justify-content: space-between !important;
    gap: 12px !important;
    flex-wrap: wrap !important;
}
.cp-mode-switcher {
    display: inline-flex !important;
    align-items: center !important;
    gap: 6px !important;
    background: rgba(15, 23, 42, 0.45) !important;
    padding: 5px !important;
    border-radius: 12px !important;
    border: 1px solid rgba(255, 255, 255, 0.3) !important;
    backdrop-filter: blur(8px) !important;
}
.cp-mode-btn {
    border: none !important;
    border-radius: 8px !important;
    padding: 7px 13px !important;
    font-size: 13px !important;
    font-weight: 700 !important;
    cursor: pointer !important;
    transition: all 0.2s ease !important;
    background: transparent !important;
    color: #e2e8f0 !important;
    line-height: 1.2 !important;
}
.cp-mode-btn:hover {
    background: rgba(255, 255, 255, 0.14) !important;
    color: #ffffff !important;
}
.cp-mode-btn.active {
    background: linear-gradient(135deg, #14b8a6 0%, #38bdf8 100%) !important;
    color: #06202a !important;
    box-shadow: 0 3px 10px rgba(20, 184, 166, 0.45) !important;
}

/* MODE PC */
body.cp-mode-pc .gradio-container {
    max-width: 1440px !important;
    padding: 14px 20px 44px 20px !important;
}

/* MODE ĐIỆN THOẠI (Xếp dọc 1 cột, chữ to rõ, nút chạm lớn 48px) */
body.cp-mode-mobile .gradio-container {
    max-width: 100vw !important;
    width: 100% !important;
    padding: 8px 10px 84px 10px !important;
    font-size: 16px !important;
}
body.cp-mode-mobile .cp-hero-banner {
    padding: 14px 14px !important;
    border-radius: 14px !important;
}
body.cp-mode-mobile .cp-hero-banner h2 {
    font-size: 18px !important;
    line-height: 1.32 !important;
}
body.cp-mode-mobile .cp-hero-sub {
    font-size: 12.5px !important;
}
body.cp-mode-mobile .cp-mode-switcher {
    width: 100% !important;
    justify-content: stretch !important;
}
body.cp-mode-mobile .cp-mode-btn {
    flex: 1 1 50% !important;
    padding: 10px 10px !important;
    font-size: 14px !important;
    text-align: center !important;
}
body.cp-mode-mobile .cp-kpi-card {
    font-size: 14px !important;
    line-height: 1.45 !important;
    padding: 10px 12px !important;
}
body.cp-mode-mobile .gradio-container .row,
body.cp-mode-mobile .gradio-container [class*="row"] {
    flex-direction: column !important;
    gap: 10px !important;
}
body.cp-mode-mobile .gradio-container .column,
body.cp-mode-mobile .gradio-container [class*="column"] {
    width: 100% !important;
    min-width: 100% !important;
    max-width: 100% !important;
    flex: 1 1 100% !important;
}
body.cp-mode-mobile input,
body.cp-mode-mobile textarea,
body.cp-mode-mobile select {
    font-size: 16px !important;
    min-height: 44px !important;
}
body.cp-mode-mobile label,
body.cp-mode-mobile .label-wrap span {
    font-size: 14.5px !important;
    font-weight: 600 !important;
}
body.cp-mode-mobile .gradio-container button.primary,
body.cp-mode-mobile .gradio-container button.secondary,
body.cp-mode-mobile .gradio-container button:not(.cp-zoom-btn):not(.cp-mode-btn) {
    min-height: 48px !important;
    font-size: 15px !important;
    padding: 11px 14px !important;
    border-radius: 12px !important;
    width: 100% !important;
}
body.cp-mode-mobile .tab-nav {
    display: flex !important;
    flex-wrap: nowrap !important;
    overflow-x: auto !important;
    -webkit-overflow-scrolling: touch !important;
    gap: 6px !important;
    padding-bottom: 4px !important;
}
body.cp-mode-mobile .tab-nav button {
    flex: 0 0 auto !important;
    font-size: 14px !important;
    padding: 10px 14px !important;
    white-space: nowrap !important;
    min-height: 42px !important;
    width: auto !important;
}
body.cp-mode-mobile #cp-chat-drawer,
body.cp-mode-mobile #cp-chat-panel,
body.cp-mode-mobile .cp-chat-panel {
    width: 94vw !important;
    max-width: 94vw !important;
    left: 3vw !important;
    right: 3vw !important;
    bottom: 74px !important;
    height: 68vh !important;
    max-height: 74vh !important;
}
body.cp-mode-mobile #cp-chat-fab {
    width: 56px !important;
    height: 56px !important;
    right: 14px !important;
    bottom: 14px !important;
}

/* Phóng to / Thu nhỏ & kéo giãn khung chatbox */
#cp-chat-drawer,
#cp-chat-panel,
.cp-chat-panel {
    resize: both !important;
    overflow: hidden !important;
    min-width: 320px !important;
    min-height: 360px !important;
    max-width: 94vw !important;
    max-height: 88vh !important;
}
.cp-chat-zoomed {
    width: min(600px, 92vw) !important;
    height: min(720px, 85vh) !important;
}
.cp-zoom-btn {
    margin-left: auto;
    margin-right: 6px;
    padding: 4px 10px;
    font-size: 12px;
    font-weight: 700;
    line-height: 1.2;
    border-radius: 8px;
    border: 1px solid rgba(13, 148, 136, 0.55);
    background: #0f766e;
    color: #ffffff;
    cursor: pointer;
    z-index: 20;
}
.cp-zoom-btn:hover {
    background: #0284c7;
}

/* Thẻ thông báo xác nhận khi bấm Lưu nhanh kết quả đúng */
.cp-instant-confirm-card {
    margin-top: 8px;
    padding: 12px 15px;
    border-radius: 12px;
    background: linear-gradient(135deg, #ecfdf5 0%, #d1fae5 100%);
    border: 1.5px solid #10b981;
    border-left: 5px solid #059669;
    color: #064e3b;
    font-size: 14px;
    line-height: 1.45;
    box-shadow: 0 6px 16px rgba(16, 185, 129, 0.22);
    animation: cpConfirmPop 0.28s cubic-bezier(0.22, 1, 0.36, 1);
}
.cp-instant-warn-card {
    margin-top: 8px;
    padding: 12px 15px;
    border-radius: 12px;
    background: #fffbeb;
    border: 1.5px solid #f59e0b;
    border-left: 5px solid #d97706;
    color: #78350f;
    font-size: 14px;
    line-height: 1.45;
    box-shadow: 0 6px 16px rgba(245, 158, 11, 0.18);
}
@keyframes cpConfirmPop {
    0%   { opacity: 0; transform: translateY(-6px) scale(0.98); }
    100% { opacity: 1; transform: translateY(0) scale(1); }
}
"""

CP_HEAD_JS = CP_HEAD_JS + r"""
<script>
(function() {
    if (window.__cpDualModeReady) return;
    window.__cpDualModeReady = true;

    function ensureViewportMeta() {
        let meta = document.querySelector('meta[name="viewport"]');
        if (!meta) {
            meta = document.createElement('meta');
            meta.name = 'viewport';
            document.head.appendChild(meta);
        }
        meta.content = 'width=device-width, initial-scale=1.0, maximum-scale=5.0, user-scalable=yes';
    }
    ensureViewportMeta();

    function ensureAmbientBackground() {
        if (!document.body || document.getElementById('cp-ambient-bg')) return;
        const bg = document.createElement('div');
        bg.id = 'cp-ambient-bg';
        bg.setAttribute('aria-hidden', 'true');
        bg.innerHTML = [
            '<div class="cp-orb cp-orb-acid"></div>',
            '<div class="cp-orb cp-orb-neutral"></div>',
            '<div class="cp-orb cp-orb-alkaline"></div>',
            '<div class="cp-grid-mesh"></div>'
        ].join('');
        document.body.insertBefore(bg, document.body.firstChild);
    }

    function detectInitialMode() {
        try {
            const saved = localStorage.getItem('cp_device_mode');
            if (saved === 'pc' || saved === 'mobile') return saved;
        } catch (e) {}
        return (window.innerWidth <= 820) ? 'mobile' : 'pc';
    }

    function applyDeviceMode(mode) {
        if (!document.body) return;
        const m = (mode === 'mobile') ? 'mobile' : 'pc';
        document.body.classList.remove('cp-mode-pc', 'cp-mode-mobile');
        document.body.classList.add(m === 'mobile' ? 'cp-mode-mobile' : 'cp-mode-pc');
        try { localStorage.setItem('cp_device_mode', m); } catch (e) {}
        document.querySelectorAll('.cp-mode-btn').forEach(function(btn) {
            btn.classList.toggle('active', btn.getAttribute('data-cp-mode') === m);
        });
    }

    window.__cpSetDeviceMode = function(mode) {
        applyDeviceMode(mode);
    };

    function attachChatZoomButton() {
        const panel = document.querySelector('#cp-chat-drawer, #cp-chat-panel, .cp-chat-panel');
        if (!panel) return;
        const header = document.getElementById('cp-chat-header-bar') || panel.firstElementChild;
        if (!header || header.querySelector('.cp-zoom-btn')) return;

        const btn = document.createElement('button');
        btn.type = 'button';
        btn.className = 'cp-zoom-btn';
        btn.textContent = '⤢ Phóng to';
        btn.title = 'Phóng to / Thu nhỏ khung chat';

        btn.addEventListener('click', function(ev) {
            ev.preventDefault();
            ev.stopPropagation();
            const isZoomed = panel.classList.toggle('cp-chat-zoomed');
            if (isZoomed) {
                panel.style.width = 'min(600px, 92vw)';
                panel.style.height = 'min(720px, 85vh)';
                btn.textContent = '⤡ Thu nhỏ';
            } else {
                panel.style.width = '';
                panel.style.height = '';
                btn.textContent = '⤢ Phóng to';
            }
        }, true);

        header.appendChild(btn);
    }

    function bootstrapUI() {
        ensureViewportMeta();
        ensureAmbientBackground();
        applyDeviceMode(detectInitialMode());
        attachChatZoomButton();
    }

    window.addEventListener('DOMContentLoaded', bootstrapUI);
    setTimeout(bootstrapUI, 350);
    setTimeout(bootstrapUI, 1200);
    document.addEventListener('click', function(ev) {
        const modeBtn = ev.target && ev.target.closest && ev.target.closest('.cp-mode-btn');
        if (modeBtn) {
            applyDeviceMode(modeBtn.getAttribute('data-cp-mode'));
            return;
        }
        if (ev.target && ev.target.closest && ev.target.closest('input, textarea')) return;
        setTimeout(attachChatZoomButton, 120);
    }, true);
})();
</script>
"""

CP_CSS = CP_CSS + r'''

/* ============================================================================
   MOBILE APP MODE ONLY (max-width: 768px) — PC MODE (>768px) GIỮ NGUYÊN 100%
   ============================================================================ */
@media (max-width: 768px) {
    .gradio-container {
        padding: 8px 8px 84px 8px !important;
        max-width: 100vw !important;
        overflow-x: hidden !important;
    }

    /* 1. Header App gọn + Thanh chọn công thức G0/G1/G2/G2+Ca 1 hàng */
    #cp-top-header-row {
        display: flex !important;
        flex-direction: column !important;
        gap: 6px !important;
        margin-bottom: 4px !important;
    }
    .cp-hero-banner {
        padding: 9px 12px !important;
        border-radius: 13px !important;
        margin-bottom: 4px !important;
    }
    .cp-hero-banner h2 {
        font-size: 15.5px !important;
        margin: 0 !important;
        line-height: 1.25 !important;
    }
    .cp-hero-sub {
        display: none !important;
    }
    .cp-kpi-card {
        padding: 5px 10px !important;
        font-size: 11.5px !important;
        border-radius: 10px !important;
        line-height: 1.35 !important;
    }
    #cp-fg-selector {
        padding: 6px 8px !important;
        border-radius: 12px !important;
    }
    #cp-fg-selector .wrap {
        display: grid !important;
        grid-template-columns: repeat(4, 1fr) !important;
        gap: 4px !important;
    }
    #cp-fg-selector .wrap > label {
        justify-content: center !important;
        text-align: center !important;
        padding: 6px 4px !important;
        font-size: 12.5px !important;
        font-weight: 700 !important;
        border-radius: 9px !important;
        margin: 0 !important;
    }

    /* 2. Thanh điều hướng Bottom Tab Bar chuẩn App điện thoại */
    .tab-nav {
        position: fixed !important;
        bottom: 0 !important;
        left: 0 !important;
        right: 0 !important;
        z-index: 9990 !important;
        background: rgba(255, 255, 255, 0.95) !important;
        backdrop-filter: blur(14px) !important;
        -webkit-backdrop-filter: blur(14px) !important;
        border-top: 1px solid #cbd5e1 !important;
        border-bottom: none !important;
        display: grid !important;
        grid-template-columns: repeat(4, 1fr) !important;
        gap: 3px !important;
        padding: 5px 6px calc(5px + env(safe-area-inset-bottom, 0px)) 6px !important;
        box-shadow: 0 -6px 20px rgba(15, 23, 42, 0.09) !important;
        margin: 0 !important;
    }
    .dark .tab-nav {
        background: rgba(15, 23, 42, 0.95) !important;
        border-top-color: #334155 !important;
    }
    .tab-nav button {
        font-size: 10.5px !important;
        line-height: 1.2 !important;
        padding: 6px 3px !important;
        border-radius: 10px !important;
        border: none !important;
        white-space: normal !important;
        text-align: center !important;
        min-height: 40px !important;
        display: flex !important;
        align-items: center !important;
        justify-content: center !important;
    }
    .tab-nav button.selected {
        background: #ccfbf1 !important;
        color: #0f766e !important;
        border-bottom: none !important;
        box-shadow: inset 0 0 0 1px #5eead4 !important;
    }
    .dark .tab-nav button.selected {
        background: #134e4a !important;
        color: #5eead4 !important;
    }

    /* 3. Tab 1: Dồn toàn bộ thao tác quan trọng lên 1 màn hình & ẩn tọa độ XYZ */
    #cp-tab1-main-row {
        display: flex !important;
        flex-direction: column !important;
        gap: 8px !important;
    }
    #cp-tab1-left-col,
    #cp-tab1-right-col {
        display: contents !important;
    }
    #cp-roi-sliders-accordion,
    #cp-mob-run-id {
        display: none !important;
    }

    #cp-mob-img-in {
        order: 1 !important;
        max-height: 185px !important;
    }
    #cp-mob-img-in .image-container,
    #cp-mob-img-in [data-testid="image"] {
        max-height: 165px !important;
    }
    #cp-mob-qa {
        order: 2 !important;
        font-size: 12px !important;
        padding: 4px 10px !important;
        background: #ffffff !important;
        border-radius: 10px !important;
        border: 1px solid #cbd5e1 !important;
    }
    #cp-live-roi-img {
        order: 3 !important;
        height: 235px !important;
        max-height: 245px !important;
        border-radius: 14px !important;
        overflow: hidden !important;
        border: 1.5px solid #0d9488 !important;
    }
    #cp-live-roi-img img {
        max-height: 210px !important;
        object-fit: contain !important;
    }
    #cp-live-roi-img .cp-roi-rot-handle {
        r: 11px !important;
    }

    /* Thanh nút Đo & Load ROI ngay dưới ảnh */
    #cp-mob-action-row {
        order: 4 !important;
        display: grid !important;
        grid-template-columns: 1.45fr 1fr !important;
        gap: 6px !important;
        align-items: stretch !important;
    }
    #cp-mob-action-row button {
        min-height: 44px !important;
        font-size: 13.5px !important;
        padding: 8px 10px !important;
        border-radius: 12px !important;
    }

    /* Thẻ kết quả pH & CIELAB nổi bật ngay dưới nút Đo */
    #cp-mob-result-card {
        order: 5 !important;
        background: #ffffff !important;
        border: 1.5px solid #0d9488 !important;
        border-radius: 14px !important;
        padding: 10px 12px !important;
        box-shadow: 0 6px 18px rgba(13, 148, 136, 0.12) !important;
        font-size: 13px !important;
    }
    #cp-mob-result-card h3 {
        font-size: 15px !important;
        margin: 0 0 4px 0 !important;
        color: #0f766e !important;
    }

    /* Gạc cắt gọn + Thanh quang phổ xếp ngang 2 cột */
    #cp-mob-swatch-spec-row {
        order: 6 !important;
        display: grid !important;
        grid-template-columns: 115px 1fr !important;
        gap: 8px !important;
        align-items: center !important;
    }
    #cp-cropped-swatch-img {
        height: 125px !important;
        min-height: 115px !important;
        border-radius: 12px !important;
    }
    #cp-cropped-swatch-img img {
        max-height: 105px !important;
        object-fit: contain !important;
    }

    #cp-mob-instant-learn {
        order: 7 !important;
        min-height: 40px !important;
        font-size: 13px !important;
        border-radius: 11px !important;
    }
    #cp-mob-instant-status {
        order: 8 !important;
        font-size: 12px !important;
    }

    /* Nhóm Mã mẫu + pH đo máy + Chế độ đo & Ánh sáng gọn 2 cột */
    #cp-mob-code-row {
        order: 9 !important;
        display: grid !important;
        grid-template-columns: 1.6fr 1fr !important;
        gap: 6px !important;
        align-items: end !important;
        background: #ffffff !important;
        padding: 8px !important;
        border-radius: 12px !important;
        border: 1px solid #cbd5e1 !important;
    }
    #cp-mob-meta-3 {
        order: 10 !important;
        display: grid !important;
        grid-template-columns: 1fr 1fr !important;
        gap: 6px !important;
        background: #ffffff !important;
        padding: 8px !important;
        border-radius: 12px !important;
        border: 1px solid #cbd5e1 !important;
    }
    #cp-mob-roi-mode,
    #cp-mob-lighting {
        order: 11 !important;
        padding: 8px !important;
        border-radius: 12px !important;
    }
    #cp-mob-roi-mode .wrap,
    #cp-mob-lighting .wrap {
        display: grid !important;
        grid-template-columns: 1fr 1fr !important;
        gap: 6px !important;
    }
    #cp-mob-roi-mode .wrap > label,
    #cp-mob-lighting .wrap > label {
        font-size: 12px !important;
        padding: 7px 8px !important;
        border-radius: 9px !important;
        line-height: 1.25 !important;
    }

    #cp-mob-quick-ph {
        order: 12 !important;
        background: #ffffff !important;
        padding: 8px !important;
        border-radius: 12px !important;
        border: 1px solid #cbd5e1 !important;
    }
    #cp-mob-quick-msg {
        order: 13 !important;
        font-size: 12px !important;
    }

    /* Các trường phụ & đo hàng loạt xếp gọn phía dưới */
    #cp-mob-meta-1 {
        order: 14 !important;
        display: grid !important;
        grid-template-columns: 1fr 1fr !important;
        gap: 6px !important;
    }
    #cp-mob-meta-2 {
        order: 15 !important;
        display: grid !important;
        grid-template-columns: 1.3fr 1fr !important;
        gap: 6px !important;
        align-items: center !important;
    }
    #cp-mob-method-row {
        order: 16 !important;
        display: grid !important;
        grid-template-columns: 1fr 1fr !important;
        gap: 6px !important;
    }
    #cp-mob-batch-box {
        order: 17 !important;
    }
    #cp-mob-batch-tbl {
        order: 18 !important;
    }

    /* 4. Tab 2 gọn cho điện thoại */
    #cp-tab2-nav-row {
        display: flex !important;
        flex-wrap: wrap !important;
        gap: 6px !important;
    }
    #cp-tab2-nav-row > div:first-child {
        flex: 1 1 100% !important;
    }
    #cp-tab2-nav-row > button {
        flex: 1 1 22% !important;
        min-height: 38px !important;
        font-size: 12px !important;
        padding: 6px 4px !important;
    }
    #cp-tab2-imgs-row {
        display: grid !important;
        grid-template-columns: 1fr 1fr !important;
        gap: 6px !important;
    }
    #cp-tab2-imgs-row img {
        max-height: 135px !important;
        object-fit: contain !important;
    }

    /* 5. Nút Chibi AI Bot & Khung chat gọn trên điện thoại */
    #cp-chibi-launcher {
        bottom: 66px !important;
        right: 12px !important;
        width: 56px !important;
        height: 56px !important;
    }
    #cp-chibi-launcher svg {
        width: 40px !important;
        height: 40px !important;
    }
    #cp-chibi-badge {
        font-size: 9px !important;
        padding: 1px 6px !important;
    }
    #cp-bot-nudge {
        bottom: 130px !important;
        right: 12px !important;
        max-width: 225px !important;
        font-size: 11.5px !important;
    }
    #cp-chat-drawer {
        left: 8px !important;
        right: 8px !important;
        bottom: 66px !important;
        top: auto !important;
        width: auto !important;
        min-width: 0 !important;
        max-width: calc(100vw - 16px) !important;
        height: 68vh !important;
        min-height: 320px !important;
        max-height: 76vh !important;
        border-radius: 16px !important;
        padding: 8px 10px !important;
    }
    #cp-resize-grip-tl,
    #cp-resize-edge-left,
    #cp-resize-edge-top,
    .cp-size-pill {
        display: none !important;
    }
}
'''

CP_HEAD_JS = CP_HEAD_JS + '<style id="cp-mobile-app-css">' + r'''

/* ============================================================================
   MOBILE APP MODE ONLY (max-width: 768px) — PC MODE (>768px) GIỮ NGUYÊN 100%
   ============================================================================ */
@media (max-width: 768px) {
    .gradio-container {
        padding: 8px 8px 84px 8px !important;
        max-width: 100vw !important;
        overflow-x: hidden !important;
    }

    /* 1. Header App gọn + Thanh chọn công thức G0/G1/G2/G2+Ca 1 hàng */
    #cp-top-header-row {
        display: flex !important;
        flex-direction: column !important;
        gap: 6px !important;
        margin-bottom: 4px !important;
    }
    .cp-hero-banner {
        padding: 9px 12px !important;
        border-radius: 13px !important;
        margin-bottom: 4px !important;
    }
    .cp-hero-banner h2 {
        font-size: 15.5px !important;
        margin: 0 !important;
        line-height: 1.25 !important;
    }
    .cp-hero-sub {
        display: none !important;
    }
    .cp-kpi-card {
        padding: 5px 10px !important;
        font-size: 11.5px !important;
        border-radius: 10px !important;
        line-height: 1.35 !important;
    }
    #cp-fg-selector {
        padding: 6px 8px !important;
        border-radius: 12px !important;
    }
    #cp-fg-selector .wrap {
        display: grid !important;
        grid-template-columns: repeat(4, 1fr) !important;
        gap: 4px !important;
    }
    #cp-fg-selector .wrap > label {
        justify-content: center !important;
        text-align: center !important;
        padding: 6px 4px !important;
        font-size: 12.5px !important;
        font-weight: 700 !important;
        border-radius: 9px !important;
        margin: 0 !important;
    }

    /* 2. Thanh điều hướng Bottom Tab Bar chuẩn App điện thoại */
    .tab-nav {
        position: fixed !important;
        bottom: 0 !important;
        left: 0 !important;
        right: 0 !important;
        z-index: 9990 !important;
        background: rgba(255, 255, 255, 0.95) !important;
        backdrop-filter: blur(14px) !important;
        -webkit-backdrop-filter: blur(14px) !important;
        border-top: 1px solid #cbd5e1 !important;
        border-bottom: none !important;
        display: grid !important;
        grid-template-columns: repeat(4, 1fr) !important;
        gap: 3px !important;
        padding: 5px 6px calc(5px + env(safe-area-inset-bottom, 0px)) 6px !important;
        box-shadow: 0 -6px 20px rgba(15, 23, 42, 0.09) !important;
        margin: 0 !important;
    }
    .dark .tab-nav {
        background: rgba(15, 23, 42, 0.95) !important;
        border-top-color: #334155 !important;
    }
    .tab-nav button {
        font-size: 10.5px !important;
        line-height: 1.2 !important;
        padding: 6px 3px !important;
        border-radius: 10px !important;
        border: none !important;
        white-space: normal !important;
        text-align: center !important;
        min-height: 40px !important;
        display: flex !important;
        align-items: center !important;
        justify-content: center !important;
    }
    .tab-nav button.selected {
        background: #ccfbf1 !important;
        color: #0f766e !important;
        border-bottom: none !important;
        box-shadow: inset 0 0 0 1px #5eead4 !important;
    }
    .dark .tab-nav button.selected {
        background: #134e4a !important;
        color: #5eead4 !important;
    }

    /* 3. Tab 1: Dồn toàn bộ thao tác quan trọng lên 1 màn hình & ẩn tọa độ XYZ */
    #cp-tab1-main-row {
        display: flex !important;
        flex-direction: column !important;
        gap: 8px !important;
    }
    #cp-tab1-left-col,
    #cp-tab1-right-col {
        display: contents !important;
    }
    #cp-roi-sliders-accordion,
    #cp-mob-run-id {
        display: none !important;
    }

    #cp-mob-img-in {
        order: 1 !important;
        max-height: 185px !important;
    }
    #cp-mob-img-in .image-container,
    #cp-mob-img-in [data-testid="image"] {
        max-height: 165px !important;
    }
    #cp-mob-qa {
        order: 2 !important;
        font-size: 12px !important;
        padding: 4px 10px !important;
        background: #ffffff !important;
        border-radius: 10px !important;
        border: 1px solid #cbd5e1 !important;
    }
    #cp-live-roi-img {
        order: 3 !important;
        height: 235px !important;
        max-height: 245px !important;
        border-radius: 14px !important;
        overflow: hidden !important;
        border: 1.5px solid #0d9488 !important;
    }
    #cp-live-roi-img img {
        max-height: 210px !important;
        object-fit: contain !important;
    }
    #cp-live-roi-img .cp-roi-rot-handle {
        r: 11px !important;
    }

    /* Thanh nút Đo & Load ROI ngay dưới ảnh */
    #cp-mob-action-row {
        order: 4 !important;
        display: grid !important;
        grid-template-columns: 1.45fr 1fr !important;
        gap: 6px !important;
        align-items: stretch !important;
    }
    #cp-mob-action-row button {
        min-height: 44px !important;
        font-size: 13.5px !important;
        padding: 8px 10px !important;
        border-radius: 12px !important;
    }

    /* Thẻ kết quả pH & CIELAB nổi bật ngay dưới nút Đo */
    #cp-mob-result-card {
        order: 5 !important;
        background: #ffffff !important;
        border: 1.5px solid #0d9488 !important;
        border-radius: 14px !important;
        padding: 10px 12px !important;
        box-shadow: 0 6px 18px rgba(13, 148, 136, 0.12) !important;
        font-size: 13px !important;
    }
    #cp-mob-result-card h3 {
        font-size: 15px !important;
        margin: 0 0 4px 0 !important;
        color: #0f766e !important;
    }

    /* Gạc cắt gọn + Thanh quang phổ xếp ngang 2 cột */
    #cp-mob-swatch-spec-row {
        order: 6 !important;
        display: grid !important;
        grid-template-columns: 115px 1fr !important;
        gap: 8px !important;
        align-items: center !important;
    }
    #cp-cropped-swatch-img {
        height: 125px !important;
        min-height: 115px !important;
        border-radius: 12px !important;
    }
    #cp-cropped-swatch-img img {
        max-height: 105px !important;
        object-fit: contain !important;
    }

    #cp-mob-instant-learn {
        order: 7 !important;
        min-height: 40px !important;
        font-size: 13px !important;
        border-radius: 11px !important;
    }
    #cp-mob-instant-status {
        order: 8 !important;
        font-size: 12px !important;
    }

    /* Nhóm Mã mẫu + pH đo máy + Chế độ đo & Ánh sáng gọn 2 cột */
    #cp-mob-code-row {
        order: 9 !important;
        display: grid !important;
        grid-template-columns: 1.6fr 1fr !important;
        gap: 6px !important;
        align-items: end !important;
        background: #ffffff !important;
        padding: 8px !important;
        border-radius: 12px !important;
        border: 1px solid #cbd5e1 !important;
    }
    #cp-mob-meta-3 {
        order: 10 !important;
        display: grid !important;
        grid-template-columns: 1fr 1fr !important;
        gap: 6px !important;
        background: #ffffff !important;
        padding: 8px !important;
        border-radius: 12px !important;
        border: 1px solid #cbd5e1 !important;
    }
    #cp-mob-roi-mode,
    #cp-mob-lighting {
        order: 11 !important;
        padding: 8px !important;
        border-radius: 12px !important;
    }
    #cp-mob-roi-mode .wrap,
    #cp-mob-lighting .wrap {
        display: grid !important;
        grid-template-columns: 1fr 1fr !important;
        gap: 6px !important;
    }
    #cp-mob-roi-mode .wrap > label,
    #cp-mob-lighting .wrap > label {
        font-size: 12px !important;
        padding: 7px 8px !important;
        border-radius: 9px !important;
        line-height: 1.25 !important;
    }

    #cp-mob-quick-ph {
        order: 12 !important;
        background: #ffffff !important;
        padding: 8px !important;
        border-radius: 12px !important;
        border: 1px solid #cbd5e1 !important;
    }
    #cp-mob-quick-msg {
        order: 13 !important;
        font-size: 12px !important;
    }

    /* Các trường phụ & đo hàng loạt xếp gọn phía dưới */
    #cp-mob-meta-1 {
        order: 14 !important;
        display: grid !important;
        grid-template-columns: 1fr 1fr !important;
        gap: 6px !important;
    }
    #cp-mob-meta-2 {
        order: 15 !important;
        display: grid !important;
        grid-template-columns: 1.3fr 1fr !important;
        gap: 6px !important;
        align-items: center !important;
    }
    #cp-mob-method-row {
        order: 16 !important;
        display: grid !important;
        grid-template-columns: 1fr 1fr !important;
        gap: 6px !important;
    }
    #cp-mob-batch-box {
        order: 17 !important;
    }
    #cp-mob-batch-tbl {
        order: 18 !important;
    }

    /* 4. Tab 2 gọn cho điện thoại */
    #cp-tab2-nav-row {
        display: flex !important;
        flex-wrap: wrap !important;
        gap: 6px !important;
    }
    #cp-tab2-nav-row > div:first-child {
        flex: 1 1 100% !important;
    }
    #cp-tab2-nav-row > button {
        flex: 1 1 22% !important;
        min-height: 38px !important;
        font-size: 12px !important;
        padding: 6px 4px !important;
    }
    #cp-tab2-imgs-row {
        display: grid !important;
        grid-template-columns: 1fr 1fr !important;
        gap: 6px !important;
    }
    #cp-tab2-imgs-row img {
        max-height: 135px !important;
        object-fit: contain !important;
    }

    /* 5. Nút Chibi AI Bot & Khung chat gọn trên điện thoại */
    #cp-chibi-launcher {
        bottom: 66px !important;
        right: 12px !important;
        width: 56px !important;
        height: 56px !important;
    }
    #cp-chibi-launcher svg {
        width: 40px !important;
        height: 40px !important;
    }
    #cp-chibi-badge {
        font-size: 9px !important;
        padding: 1px 6px !important;
    }
    #cp-bot-nudge {
        bottom: 130px !important;
        right: 12px !important;
        max-width: 225px !important;
        font-size: 11.5px !important;
    }
    #cp-chat-drawer {
        left: 8px !important;
        right: 8px !important;
        bottom: 66px !important;
        top: auto !important;
        width: auto !important;
        min-width: 0 !important;
        max-width: calc(100vw - 16px) !important;
        height: 68vh !important;
        min-height: 320px !important;
        max-height: 76vh !important;
        border-radius: 16px !important;
        padding: 8px 10px !important;
    }
    #cp-resize-grip-tl,
    #cp-resize-edge-left,
    #cp-resize-edge-top,
    .cp-size-pill {
        display: none !important;
    }
}
''' + '</style>'
