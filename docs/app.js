/**
 * docs/app.js
 * Main Controller for "Daily" Newspaper PWA.
 *
 * Key Capabilities:
 * 1. Honest Live Sync & Wi-Fi Verification Badge (`🟢 Up to date` vs `🟠 Offline Cache`)
 *    - Probes `./index.json?live=1&t=...` bypassing Service Worker cache masking
 * 2. Dual Audio Engine (`⚙️ Settings` -> Choose Studio Anchor MP3 or Zero-Data Online Voice Picker!)
 *    - Mode A ("studio"): Cloud-generated Neural News-Anchor MP3s (`preload="none"`, 0 MB used until tapped)
 *    - Mode B ("online"): Live zero-data paragraph reader with custom Voice Style Picker (Male/Female/Siri/Enhanced/Natural)
 * 3. Unified Responsive Settings Drawer (`⚙️`)
 *    - Separates Update Notifications (`🔔`) from Device-Aware App Install (`📲` auto-tailored for iPhone vs Android vs Desktop)
 */

(function () {
  "use strict";

  const SPEEDS = [1.0, 1.25, 1.5, 1.75];

  const state = {
    manifest: null,
    articles: [],
    currentDate: null,
    lang: localStorage.getItem("daily_lang") || (navigator.language.startsWith("zh") ? "zh" : "en"),
    theme:
      localStorage.getItem("daily_theme") ||
      (window.matchMedia("(prefers-color-scheme: dark)").matches ? "dark" : "light"),
    fontScale: parseFloat(localStorage.getItem("daily_font") || "16.5"),
    // Audio preferences ("studio" = Cloud Neural MP3, "online" = Zero-data Live Voice Picker)
    preferredAudioEngine: localStorage.getItem("daily_audio_engine") || "studio",
    selectedVoiceURI_zh: localStorage.getItem("daily_voice_zh") || "",
    selectedVoiceURI_en: localStorage.getItem("daily_voice_en") || "",
    deferredInstallPrompt: null,
    rawRenderedHtml: "",
    // Sync health state
    syncStatus: "syncing", // "live" | "offline" | "syncing"
    lastVerifiedAt: null,
    lastSyncError: "",
    articleFromCache: false,
    pendingNewDate: null,
    // Active audio playback state
    audioMode: "none", // "mp3" | "tts" | "none"
    speedIdx: 0,
    ttsBlocks: [],
    ttsIndex: 0,
    ttsPlaying: false,
  };

  // DOM References
  const elBody = document.getElementById("article-body");
  const elMeta = document.getElementById("meta-strip");
  const elDeskNav = document.getElementById("desk-nav");
  const elDateSelect = document.getElementById("date-select");
  const elBtnZh = document.getElementById("btn-zh");
  const elBtnEn = document.getElementById("btn-en");
  const elBtnListen = document.getElementById("btn-listen");
  const elBtnSearch = document.getElementById("btn-search");
  const elBtnSettings = document.getElementById("btn-settings");
  const elSearchDrawer = document.getElementById("search-drawer");
  const elSearchInput = document.getElementById("search-input");
  const elSearchCount = document.getElementById("search-count");
  const elToast = document.getElementById("update-toast");
  const elToastText = document.getElementById("toast-text");
  const elToastReload = document.getElementById("toast-reload");
  const elProgress = document.getElementById("progress-bar");
  const elArchiveModal = document.getElementById("archive-modal");
  const elArchiveList = document.getElementById("archive-list");
  const elSyncBadge = document.getElementById("sync-badge");
  const elSyncText = document.getElementById("sync-text");
  const elSyncModal = document.getElementById("sync-modal");
  const elSyncDetails = document.getElementById("sync-details");

  // Settings Modal DOM
  const elSettingsModal = document.getElementById("settings-modal");
  const elSetThemeLight = document.getElementById("set-theme-light");
  const elSetThemeDark = document.getElementById("set-theme-dark");
  const elFontSizeVal = document.getElementById("font-size-val");
  const elSetAudioStudio = document.getElementById("set-audio-studio");
  const elSetAudioOnline = document.getElementById("set-audio-online");
  const elAudioModeDesc = document.getElementById("audio-mode-desc");
  const elVoicePickerWrap = document.getElementById("voice-picker-wrap");
  const elVoiceSelect = document.getElementById("voice-select");
  const elNotifTitle = document.getElementById("notif-status-title");
  const elNotifHint = document.getElementById("notif-status-hint");
  const elBtnEnableNotif = document.getElementById("btn-enable-notif");
  const elBtnTestNotif = document.getElementById("btn-test-notif");
  const elInstallCard = document.getElementById("install-card");

  // Audio DOM
  const elAudioBar = document.getElementById("audio-bar");
  const elAudioEl = document.getElementById("studio-audio");
  const elAudioBadge = document.getElementById("audio-badge");
  const elAudioTitle = document.getElementById("audio-track-title") || document.getElementById("audio-title");
  const elAudioPlay = document.getElementById("audio-play");
  const elAudioSeek = document.getElementById("audio-seek");
  const elAudioTime = document.getElementById("audio-time");
  const elAudioSpeed = document.getElementById("audio-speed");

  function fmtClock(dateObj) {
    if (!dateObj) return "--:--";
    return dateObj.toLocaleTimeString([], { hour: "2-digit", minute: "2-digit" });
  }

  function fmtDuration(sec) {
    if (!isFinite(sec) || sec < 0) return "00:00";
    const m = Math.floor(sec / 60);
    const s = Math.floor(sec % 60);
    return `${String(m).padStart(2, "0")}:${String(s).padStart(2, "0")}`;
  }

  function isStandalonePWA() {
    return (
      window.matchMedia("(display-mode: standalone)").matches ||
      window.navigator.standalone === true
    );
  }

  function detectPlatform() {
    const ua = navigator.userAgent || "";
    const isIOS = /iPad|iPhone|iPod/.test(ua) || (navigator.platform === "MacIntel" && navigator.maxTouchPoints > 1);
    const isAndroid = /Android/i.test(ua);
    if (isIOS) return "ios";
    if (isAndroid) return "android";
    return "desktop";
  }

  function applyPreferences() {
    document.documentElement.setAttribute("data-theme", state.theme);
    document.documentElement.style.setProperty("--base-font", `${state.fontScale}px`);
    elBtnZh.classList.toggle("active", state.lang === "zh");
    elBtnEn.classList.toggle("active", state.lang === "en");
    elBtnListen.textContent = state.lang === "zh" ? "🎧 听早报" : "🎧 Listen";
    if (elFontSizeVal) elFontSizeVal.textContent = `${state.fontScale}px`;
    if (elSetThemeLight && elSetThemeDark) {
      elSetThemeLight.classList.toggle("active", state.theme === "light");
      elSetThemeDark.classList.toggle("active", state.theme === "dark");
    }
    renderSyncBadge();
    if (elSettingsModal && elSettingsModal.classList.contains("open")) {
      renderSettingsUI();
    }
  }

  function renderSyncBadge() {
    elSyncBadge.classList.remove("live", "offline", "syncing");
    elSyncBadge.classList.add(state.syncStatus);

    if (state.syncStatus === "syncing") {
      elSyncText.textContent = state.lang === "zh" ? "同步中..." : "Checking...";
    } else if (state.syncStatus === "live" && !state.articleFromCache) {
      const t = fmtClock(state.lastVerifiedAt);
      elSyncText.textContent =
        state.lang === "zh" ? `最新 · ${t}` : `Live · ${t}`;
    } else {
      elSyncText.textContent =
        state.lang === "zh" ? "离线缓存" : "Offline Copy";
      elSyncBadge.classList.remove("live");
      elSyncBadge.classList.add("offline");
    }
  }

  function toWebPath(repoPath) {
    return "./" + String(repoPath || "").replace(/^docs\//, "");
  }

  async function fetchWithTimeout(url, options = {}, timeoutMs = 6500) {
    const ctrl = new AbortController();
    const timer = setTimeout(() => ctrl.abort(), timeoutMs);
    try {
      return await fetch(url, { ...options, signal: ctrl.signal });
    } finally {
      clearTimeout(timer);
    }
  }

  async function verifyLiveCatalog(isBackgroundPoll = false) {
    state.syncStatus = "syncing";
    renderSyncBadge();

    let data = null;
    try {
      const resp = await fetchWithTimeout(
        `./index.json?live=1&t=${Date.now()}`,
        { cache: "no-store" },
        6500
      );
      if (!resp.ok) throw new Error(`HTTP ${resp.status}`);
      data = await resp.json();
      state.syncStatus = "live";
      state.lastVerifiedAt = new Date();
      state.lastSyncError = "";
    } catch (liveErr) {
      state.syncStatus = "offline";
      state.lastSyncError = liveErr.message || "Network unreachable";
      if (!state.manifest) {
        try {
          const cachedResp = await fetch("./index.json");
          if (cachedResp.ok) data = await cachedResp.json();
        } catch (_) {}
      }
    }

    renderSyncBadge();
    if (!data) {
      if (!isBackgroundPoll && !state.articles.length) {
        elBody.innerHTML =
          state.lang === "zh"
            ? "<p>⚠️ 无法连接网络且本地尚无离线缓存。请检查 Wi-Fi 或移动数据后点击上方状态栏重试。</p>"
            : "<p>⚠️ Network unreachable and no offline copy cached yet. Check Wi-Fi and tap the status pill above to retry.</p>";
      }
      return false;
    }

    const prevUpdated = state.manifest ? state.manifest.updated_at : null;
    state.manifest = data;
    state.articles = data.articles || [];
    populateDateSelector();

    if (isBackgroundPoll && prevUpdated && data.updated_at !== prevUpdated) {
      const latest = state.articles[0];
      if (latest) {
        state.pendingNewDate = latest.date;
        const headline = state.lang === "zh" ? latest.title_zh : latest.title_en;
        elToastText.textContent =
          state.lang === "zh"
            ? `🔴 GitHub 刚刚发布了新版本（${latest.date}）：${headline}`
            : `🔴 New GitHub Update Published (${latest.date}): ${headline}`;
        elToastReload.textContent = state.lang === "zh" ? "立即加载" : "Load Now";
        elToast.classList.add("show");
        notifyUser(latest, headline);
      }
    }

    return state.syncStatus === "live";
  }

  function notifyUser(latest, headline) {
    if ("Notification" in window && Notification.permission === "granted") {
      try {
        new Notification(`Daily (${latest.short_badge})`, {
          body: headline,
          icon: "./icons/icon-192.png",
        });
      } catch (_) {}
    }
  }

  async function initialBoot() {
    await verifyLiveCatalog(false);
    if (!state.articles.length) return;

    checkNewSinceLastVisit();

    const hashMatch = location.hash.match(/^#(\d{4}-\d{2}-\d{2})-(en|zh)$/);
    if (hashMatch) {
      state.currentDate = hashMatch[1];
      state.lang = hashMatch[2];
    } else {
      state.currentDate = state.articles[0].date;
    }

    applyPreferences();
    await loadEdition(state.currentDate, state.lang);
  }

  function populateDateSelector() {
    const cur = state.currentDate;
    elDateSelect.innerHTML = state.articles
      .map((a) => `<option value="${a.date}">${a.short_badge} (${a.date.slice(0, 4)})</option>`)
      .join("");
    if (cur) elDateSelect.value = cur;
  }

  function checkNewSinceLastVisit() {
    const latest = state.articles[0];
    if (!latest) return;
    const prevSeen = localStorage.getItem("daily_last_seen_date");
    if (prevSeen && prevSeen !== latest.date) {
      state.pendingNewDate = latest.date;
      const headline = state.lang === "zh" ? latest.title_zh : latest.title_en;
      elToastText.textContent =
        state.lang === "zh"
          ? `🔴 最新早报已更新（${latest.date}）：${headline}`
          : `🔴 New Daily Edition Out (${latest.date}): ${headline}`;
      elToastReload.textContent = state.lang === "zh" ? "阅读最新期" : "Read Latest";
      elToast.classList.add("show");
      notifyUser(latest, headline);
    }
    localStorage.setItem("daily_last_seen_date", latest.date);
  }

  async function loadEdition(dateStr, lang) {
    const record = state.articles.find((a) => a.date === dateStr) || state.articles[0];
    if (!record) return;

    stopAudioPlayback(false);
    state.currentDate = record.date;
    state.lang = lang;
    localStorage.setItem("daily_lang", lang);
    elDateSelect.value = record.date;
    applyPreferences();
    history.replaceState(null, "", `#${record.date}-${lang}`);

    elBody.innerHTML = `<p style="color:var(--ink-muted)">Loading ${record.date} (${lang.toUpperCase()})...</p>`;

    const mdUrl = toWebPath(record.paths[lang] || record.paths.en);
    const bust =
      state.syncStatus === "live" && state.manifest
        ? `?t=${encodeURIComponent(state.manifest.updated_at || Date.now())}`
        : "";
    try {
      const resp = await fetch(`${mdUrl}${bust}`);
      if (!resp.ok) throw new Error(`HTTP ${resp.status}`);
      state.articleFromCache = resp.headers.get("X-Served-From") === "sw-cache";
      renderSyncBadge();

      const rawMd = await resp.text();
      const { meta, html, toc } = window.MYNewsMarkdown.renderNewspaperMarkdown(rawMd);

      state.rawRenderedHtml = html;
      elBody.innerHTML = html;
      document.title = `${meta.title || record.title_en} — Daily`;

      const storyLabel = lang === "zh" ? `${record.story_count} 条海内外要闻` : `${record.story_count} Stories`;
      const readLabel = lang === "zh" ? `约 ${record.read_time_min} 分钟通览` : `~${record.read_time_min} min scan`;
      const cacheTag = state.articleFromCache
        ? `<span class="meta-badge" style="border-color:#f59e0b;color:#d97706;">📦 ${
            lang === "zh" ? "离线缓存副本" : "Offline Saved Copy"
          }</span>`
        : "";

      elMeta.innerHTML = `
        <span class="meta-badge">📅 ${record.date} (${record.weekday})</span>
        <span class="meta-badge">📰 ${storyLabel}</span>
        <span class="meta-badge">⏱ ${readLabel}</span>
        ${cacheTag}
      `;

      buildDeskJumpBar(toc);
      wireInternalArticleLinks();
      window.scrollTo({ top: 0, behavior: "instant" });
    } catch (err) {
      elBody.innerHTML = `<p>⚠️ Unable to load ${mdUrl} (${err.message}). Check Wi-Fi and tap the sync status badge above.</p>`;
    }
  }

  function buildDeskJumpBar(toc) {
    const chips = toc.filter((item) => {
      if (item.level === 2) return true;
      return /^(🇲🇾|🏙|💼|🌍|💻|🏥|🎁|📖|💬|⚡|Desk\s|第[一二三四五六七]版)/.test(item.text);
    });

    elDeskNav.innerHTML = chips
      .map((c) => {
        let shortText = c.text
          .replace(/^Part \d+:\s*/i, "")
          .replace(/^第[一二三]部分：/, "")
          .split(/\s+(?:—|&|\(|（)/)[0]
          .trim();
        if (shortText.length > 24) {
          shortText = shortText.slice(0, 22).replace(/\s+\S*$/, "") + "…";
        }
        return `<a class="desk-chip" href="#${c.id}">${shortText}</a>`;
      })
      .join("");
  }

  function wireInternalArticleLinks() {
    elBody.querySelectorAll("a.internal-switch").forEach((a) => {
      a.addEventListener("click", (e) => {
        e.preventDefault();
        loadEdition(a.dataset.date, a.dataset.lang);
      });
    });
    elBody.querySelectorAll("a.internal-archive").forEach((a) => {
      a.addEventListener("click", (e) => {
        e.preventDefault();
        openArchiveModal();
      });
    });
  }

  // =========================================================================
  // DUAL AUDIO ENGINE: STUDIO NEURAL MP3 + ZERO-DATA ONLINE VOICE PICKER
  // =========================================================================

  function scoreSystemVoice(v) {
    const n = `${v.name} ${v.voiceURI}`.toLowerCase();
    let s = 0;
    if (n.includes("natural") || n.includes("neural")) s += 50;
    if (n.includes("online")) s += 35;
    if (n.includes("premium") || n.includes("enhanced") || n.includes("siri")) s += 30;
    if (n.includes("yunxi") || n.includes("xiaoxiao") || n.includes("andrew") || n.includes("ava")) s += 40;
    if (n.includes("tingting") || n.includes("meijia") || n.includes("sinji") || n.includes("samantha") || n.includes("daniel")) s += 18;
    if (n.includes("google")) s += 15;
    if (n.includes("compact") || n.includes("espeak")) s -= 40;
    return s;
  }

  function getRankedVoicesForLang(lang) {
    if (!("speechSynthesis" in window)) return [];
    const voices = window.speechSynthesis.getVoices() || [];
    const prefix = lang === "zh" ? "zh" : "en";
    const matching = voices.filter((v) => v.lang && v.lang.toLowerCase().startsWith(prefix));
    matching.sort((a, b) => scoreSystemVoice(b) - scoreSystemVoice(a));
    return matching;
  }

  function getChosenVoiceForLang(lang) {
    const ranked = getRankedVoicesForLang(lang);
    if (!ranked.length) return null;
    const savedURI = lang === "zh" ? state.selectedVoiceURI_zh : state.selectedVoiceURI_en;
    if (savedURI) {
      const exact = ranked.find((v) => v.voiceURI === savedURI || v.name === savedURI);
      if (exact) return exact;
    }
    return ranked[0];
  }

  function setupMediaSession(record) {
    if (!("mediaSession" in navigator) || !record) return;
    const title = state.lang === "zh" ? record.title_zh : record.title_en;
    navigator.mediaSession.metadata = new MediaMetadata({
      title: `${record.date} · ${title}`,
      artist: state.lang === "zh" ? "Daily 每日早报 · 专业主播" : "Daily · Studio News Anchor",
      album: "Daily Malaysia & World",
      artwork: [
        { src: "./icons/icon-192.png", sizes: "192x192", type: "image/png" },
        { src: "./icons/icon-512.png", sizes: "512x512", type: "image/png" },
      ],
    });
    navigator.mediaSession.setActionHandler("play", () => togglePlayPause());
    navigator.mediaSession.setActionHandler("pause", () => togglePlayPause());
    navigator.mediaSession.setActionHandler("seekbackward", () => skipSeconds(-15));
    navigator.mediaSession.setActionHandler("seekforward", () => skipSeconds(15));
  }

  function startListening() {
    const record = state.articles.find((a) => a.date === state.currentDate) || state.articles[0];
    if (!record) return;

    elAudioBar.classList.add("open");
    const headline = state.lang === "zh" ? record.title_zh : record.title_en;
    elAudioTitle.textContent = `${record.date} · ${headline}`;

    // If user explicitly chose Online Voice Reader in Settings -> use zero-data chosen voice!
    if (state.preferredAudioEngine === "online") {
      elAudioEl.pause();
      startOnlineVoiceReader();
      return;
    }

    // Studio Neural Anchor MP3 mode (synchronous play() inside click gesture for iOS Safari)
    const mp3Url = `./audio/${record.date}-${state.lang}.mp3`;
    stopOnlineVoiceReader();
    state.audioMode = "mp3";
    elAudioBadge.textContent = state.lang === "zh" ? "🎙 专业主播 MP3" : "🎙 Studio MP3";
    if (elAudioEl.dataset.loadedSrc !== mp3Url) {
      elAudioEl.src = mp3Url;
      elAudioEl.dataset.loadedSrc = mp3Url;
    }
    elAudioEl.playbackRate = SPEEDS[state.speedIdx];
    setupMediaSession(record);

    const onMp3Unavailable = () => {
      if (state.audioMode !== "mp3") return;
      elAudioEl.dataset.loadedSrc = "";
      startOnlineVoiceReader();
    };

    elAudioEl.onerror = onMp3Unavailable;
    const playPromise = elAudioEl.play();
    if (playPromise && typeof playPromise.then === "function") {
      playPromise
        .then(() => {
          elAudioPlay.textContent = "⏸";
        })
        .catch((err) => {
          if (err && err.name === "NotAllowedError") {
            elAudioPlay.textContent = "▶";
            return;
          }
          onMp3Unavailable();
        });
    } else {
      elAudioPlay.textContent = "⏸";
    }
  }

  function startOnlineVoiceReader() {
    if (!("speechSynthesis" in window)) {
      elAudioBadge.textContent = "⚠️ No System TTS";
      elAudioTitle.textContent =
        state.lang === "zh"
          ? "当前浏览器不支持本地语音，请在设置切回 Studio MP3 模式"
          : "Device voice unavailable—switch back to Studio MP3 in Settings";
      return;
    }
    state.audioMode = "tts";
    const chosen = getChosenVoiceForLang(state.lang);
    const shortVoiceName = chosen ? chosen.name.replace(/Microsoft |Apple |Google /g, "").slice(0, 16) : "Voice";
    elAudioBadge.textContent = `🗣 ${shortVoiceName}`;

    const nodes = Array.from(
      elBody.querySelectorAll("h1, h2, h3, p, li.numbered-story")
    ).filter((n) => n.innerText && n.innerText.trim().length > 4 && !n.closest("sub"));

    state.ttsBlocks = nodes;
    state.ttsIndex = 0;
    state.ttsPlaying = true;
    elAudioPlay.textContent = "⏸";
    speakNextTtsBlock();
  }

  function speakNextTtsBlock() {
    if (!state.ttsPlaying || state.ttsIndex >= state.ttsBlocks.length) {
      stopOnlineVoiceReader();
      return;
    }
    window.speechSynthesis.cancel();
    elBody.querySelectorAll(".currently-speaking").forEach((n) => n.classList.remove("currently-speaking"));

    const node = state.ttsBlocks[state.ttsIndex];
    node.classList.add("currently-speaking");
    const cleanText = node.innerText.replace(/https?:\/\/\S+/g, "").trim();

    const utter = new SpeechSynthesisUtterance(cleanText);
    utter.lang = state.lang === "zh" ? "zh-CN" : "en-US";
    const chosen = getChosenVoiceForLang(state.lang);
    if (chosen) utter.voice = chosen;
    utter.rate = SPEEDS[state.speedIdx];

    const pct = ((state.ttsIndex + 1) / state.ttsBlocks.length) * 100;
    elAudioSeek.value = String(pct);
    elAudioTime.textContent = `${state.ttsIndex + 1} / ${state.ttsBlocks.length}`;

    utter.onend = () => {
      if (state.ttsPlaying) {
        state.ttsIndex += 1;
        speakNextTtsBlock();
      }
    };
    window.speechSynthesis.speak(utter);
  }

  function stopOnlineVoiceReader() {
    state.ttsPlaying = false;
    if ("speechSynthesis" in window) window.speechSynthesis.cancel();
    elBody.querySelectorAll(".currently-speaking").forEach((n) => n.classList.remove("currently-speaking"));
    elAudioPlay.textContent = "▶";
  }

  function stopAudioPlayback(hideBar = true) {
    elAudioEl.pause();
    stopOnlineVoiceReader();
    state.audioMode = "none";
    if (hideBar) elAudioBar.classList.remove("open");
  }

  function togglePlayPause() {
    if (state.audioMode === "mp3") {
      if (elAudioEl.paused) {
        elAudioEl.play();
        elAudioPlay.textContent = "⏸";
      } else {
        elAudioEl.pause();
        elAudioPlay.textContent = "▶";
      }
    } else if (state.audioMode === "tts") {
      if (state.ttsPlaying) {
        state.ttsPlaying = false;
        window.speechSynthesis.cancel();
        elAudioPlay.textContent = "▶";
      } else {
        state.ttsPlaying = true;
        elAudioPlay.textContent = "⏸";
        speakNextTtsBlock();
      }
    } else {
      startListening();
    }
  }

  function skipSeconds(delta) {
    if (state.audioMode === "mp3" && isFinite(elAudioEl.duration)) {
      elAudioEl.currentTime = Math.max(0, Math.min(elAudioEl.duration, elAudioEl.currentTime + delta));
    } else if (state.audioMode === "tts" && state.ttsBlocks.length) {
      const step = delta > 0 ? 1 : -1;
      state.ttsIndex = Math.max(0, Math.min(state.ttsBlocks.length - 1, state.ttsIndex + step));
      if (state.ttsPlaying) speakNextTtsBlock();
    }
  }

  elAudioEl.addEventListener("timeupdate", () => {
    if (!isFinite(elAudioEl.duration) || elAudioEl.duration <= 0) return;
    elAudioSeek.value = String((elAudioEl.currentTime / elAudioEl.duration) * 100);
    elAudioTime.textContent = `${fmtDuration(elAudioEl.currentTime)} / ${fmtDuration(elAudioEl.duration)}`;
  });

  elAudioEl.addEventListener("ended", () => {
    elAudioPlay.textContent = "▶";
  });

  elAudioSeek.addEventListener("input", (e) => {
    const pct = parseFloat(e.target.value) / 100;
    if (state.audioMode === "mp3" && isFinite(elAudioEl.duration)) {
      elAudioEl.currentTime = pct * elAudioEl.duration;
    } else if (state.audioMode === "tts" && state.ttsBlocks.length) {
      state.ttsIndex = Math.min(state.ttsBlocks.length - 1, Math.floor(pct * state.ttsBlocks.length));
      if (state.ttsPlaying) speakNextTtsBlock();
    }
  });

  elBtnListen.addEventListener("click", () => {
    if (elAudioBar.classList.contains("open")) {
      togglePlayPause();
    } else {
      startListening();
    }
  });

  elAudioPlay.addEventListener("click", togglePlayPause);
  document.getElementById("audio-back").addEventListener("click", () => skipSeconds(-15));
  document.getElementById("audio-fwd").addEventListener("click", () => skipSeconds(15));
  document.getElementById("audio-close").addEventListener("click", () => stopAudioPlayback(true));
  document.getElementById("audio-voice-cfg").addEventListener("click", openSettingsModal);

  elAudioSpeed.addEventListener("click", () => {
    state.speedIdx = (state.speedIdx + 1) % SPEEDS.length;
    const spd = SPEEDS[state.speedIdx];
    elAudioSpeed.textContent = `${spd.toFixed(spd % 1 === 0 ? 1 : 2)}×`;
    elAudioEl.playbackRate = spd;
    if (state.audioMode === "tts" && state.ttsPlaying) speakNextTtsBlock();
  });

  // =========================================================================
  // UNIFIED RESPONSIVE SETTINGS MODAL (VOICE, THEME, FONT, NOTIF, INSTALL)
  // =========================================================================

  function populateVoiceDropdown() {
    const voices = getRankedVoicesForLang(state.lang);
    const saved = state.lang === "zh" ? state.selectedVoiceURI_zh : state.selectedVoiceURI_en;

    if (!voices.length) {
      elVoiceSelect.innerHTML = `<option value="">${
        state.lang === "zh" ? "系统默认语音（或使用 Studio MP3）" : "System Default Voice"
      }</option>`;
      return;
    }

    elVoiceSelect.innerHTML = voices
      .map((v, idx) => {
        const score = scoreSystemVoice(v);
        const tag = score >= 30 ? "★ Natural/Enhanced" : v.localService ? "Device" : "Online";
        const isSel = saved ? v.voiceURI === saved : idx === 0;
        return `<option value="${v.voiceURI.replace(/"/g, "&quot;")}" ${isSel ? "selected" : ""}>${v.name} (${v.lang} · ${tag})</option>`;
      })
      .join("");
  }

  function renderNotificationSection() {
    const zh = state.lang === "zh";
    const platform = detectPlatform();
    const standalone = isStandalonePWA();

    if (!("Notification" in window)) {
      if (platform === "ios" && !standalone) {
        elNotifTitle.textContent = zh ? "📱 需先添加到 iPhone 主屏幕" : "📱 Add to iPhone Home Screen First";
        elNotifHint.textContent = zh
          ? "苹果 iOS 规定：网页添加到主屏幕成为桌面 App 后，即可在此开启新早报推送通知。"
          : "Apple iOS enables web notifications once you add Daily to your Home Screen below.";
      } else {
        elNotifTitle.textContent = zh ? "当前浏览器不支持系统通知" : "Browser notifications unavailable";
        elNotifHint.textContent = zh
          ? "应用顶部的 🟢 实时状态灯仍会在每次打开时自动检测新版本。"
          : "The top 🟢 live sync badge will still alert you whenever a new edition arrives.";
      }
      elBtnEnableNotif.style.display = "none";
      elBtnTestNotif.style.display = "none";
      return;
    }

    const perm = Notification.permission;
    if (perm === "granted") {
      elNotifTitle.textContent = zh ? "✅ 更新通知已开启" : "✅ Update Alerts Enabled";
      elNotifHint.textContent = zh
        ? "每当检测到新一期早报发布时，系统会自动弹出提醒。"
        : "You'll receive an alert whenever a new Daily edition is published.";
      elBtnEnableNotif.style.display = "none";
      elBtnTestNotif.style.display = "inline-block";
      elBtnTestNotif.textContent = zh ? "📨 测试通知" : "📨 Test Alert";
    } else if (perm === "denied") {
      elNotifTitle.textContent = zh ? "🚫 通知已被浏览器静音" : "🚫 Notifications Blocked in Browser";
      elNotifHint.textContent = zh
        ? "如需恢复，请在浏览器地址栏左侧“网站设置”中允许通知。"
        : "To re-enable, allow Notifications in your browser's site lock/settings menu.";
      elBtnEnableNotif.style.display = "none";
      elBtnTestNotif.style.display = "none";
    } else {
      elNotifTitle.textContent = zh ? "🔕 尚未开启新早报提醒" : "🔕 Update Alerts Off";
      elNotifHint.textContent = zh
        ? "开启后（独立于安装按钮），新早报上线时自动通知您。"
        : "Turn on alerts separately here to get notified when new editions drop.";
      elBtnEnableNotif.style.display = "inline-block";
      elBtnEnableNotif.textContent = zh ? "🔔 开启通知" : "🔔 Enable";
      elBtnTestNotif.style.display = "none";
    }
  }

  function renderDeviceInstallCard() {
    const zh = state.lang === "zh";
    const platform = detectPlatform();
    const standalone = isStandalonePWA();

    if (standalone) {
      elInstallCard.innerHTML = zh
        ? `<strong>✅ 已作为独立 App 安装运行中</strong><br><span class="settings-hint">每次 GitHub 提交新早报后无需重装，打开即自动热更新。</span>`
        : `<strong>✅ Running as Installed App</strong><br><span class="settings-hint">New GitHub editions sync automatically—never needs reinstalling.</span>`;
      return;
    }

    if (state.deferredInstallPrompt) {
      elInstallCard.innerHTML = `
        <div style="display:flex;align-items:center;justify-content:space-between;gap:10px;">
          <div>
            <strong>${zh ? "📲 一键安装 Daily 到桌面/主屏幕" : "📲 Install Daily App (1-Click)"}</strong>
            <div class="settings-hint">${zh ? "全屏无广告阅读，支持离线缓存与锁屏听早报。" : "Full-screen newspaper app with offline reading & lock-screen audio."}</div>
          </div>
          <button id="btn-trigger-install" class="pill-btn primary" type="button">${zh ? "立即安装" : "Install"}</button>
        </div>
      `;
      const btn = document.getElementById("btn-trigger-install");
      if (btn) {
        btn.addEventListener("click", async () => {
          state.deferredInstallPrompt.prompt();
          state.deferredInstallPrompt = null;
          setTimeout(renderDeviceInstallCard, 800);
        });
      }
      return;
    }

    if (platform === "ios") {
      elInstallCard.innerHTML = zh
        ? `<strong>📱 iPhone / iPad 安装步骤（Safari）：</strong>
           <ol style="margin:6px 0 0;padding-left:18px;">
             <li>点击底部浏览器栏的 <strong>分享按钮 (↑)</strong></li>
             <li>向下滑动并点击 <strong>“添加到主屏幕” (Add to Home Screen)</strong></li>
             <li>点击右上角 <strong>添加</strong>，即可拥有独立金色日出图标 App</li>
           </ol>`
        : `<strong>📱 Detected iPhone / iPad:</strong>
           <ol style="margin:6px 0 0;padding-left:18px;">
             <li>Tap the <strong>Share (↑)</strong> icon in Safari's bar</li>
             <li>Tap <strong>"Add to Home Screen"</strong> -> <strong>Add</strong></li>
           </ol>`;
    } else if (platform === "android") {
      elInstallCard.innerHTML = zh
        ? `<strong>📱 Android 手机安装步骤：</strong><br>点击浏览器右上角 <strong>⋮ 菜单</strong> → 选择 <strong>“安装应用” (Install app)</strong> 或 <strong>“添加到主屏幕”</strong>。`
        : `<strong>📱 Detected Android:</strong><br>Tap your browser's <strong>⋮ menu</strong> → select <strong>"Install app"</strong> or <strong>"Add to Home screen"</strong>.`;
    } else {
      elInstallCard.innerHTML = zh
        ? `<strong>💻 电脑桌面端（Mac / Windows / Ubuntu）：</strong><br>点击浏览器地址栏右侧的 <strong>安装图标 (⊕ / 🖥)</strong>（Safari 可点“文件 → 添加到程序坞”），即可作为独立桌面早报窗口打开。`
        : `<strong>💻 Detected Desktop (Mac / Windows / Linux):</strong><br>Click the <strong>Install icon</strong> on the right side of your browser's address bar (or Safari: <em>File → Add to Dock</em>).`;
    }
  }

  function renderSettingsUI() {
    const zh = state.lang === "zh";
    document.getElementById("settings-heading").textContent = zh
      ? "⚙️ 设置 · 阅读、音色与通知"
      : "⚙️ Settings · Display, Voice & Alerts";
    document.getElementById("lbl-sec-display").textContent = zh ? "🎨 外观与字号" : "🎨 Display & Reading";
    document.getElementById("lbl-theme").textContent = zh ? "主题模式" : "Theme";
    document.getElementById("lbl-font").textContent = zh ? "字体大小" : "Font Size";
    document.getElementById("lbl-archive-row").textContent = zh ? "历史早报全集" : "Past Editions Archive";
    document.getElementById("btn-open-archive-in-settings").textContent = zh ? "📂 查看往期" : "📂 Open Archive";

    document.getElementById("lbl-sec-audio").textContent = zh ? "🎧 语音播报模式与音色" : "🎧 Audio Engine & Voice Style";
    elSetAudioStudio.textContent = zh ? "🎙 专业主播 MP3" : "🎙 Studio MP3";
    elSetAudioOnline.textContent = zh ? "🗣 自选音色 (零流量)" : "🗣 Pick Voice (0 Data)";
    elSetAudioStudio.classList.toggle("active", state.preferredAudioEngine === "studio");
    elSetAudioOnline.classList.toggle("active", state.preferredAudioEngine === "online");

    if (state.preferredAudioEngine === "studio") {
      elAudioModeDesc.textContent = zh
        ? "✨ 云端 82M 神经网络真人主播原声（未点击播放时 0 流量；点击一次仅约 6–7 MB，支持锁屏后台收听）。"
        : "✨ Human-grade neural news-anchor MP3 (uses 0 MB until you tap Listen; ~6–7 MB stream with lock-screen support).";
      elVoicePickerWrap.style.opacity = "0.85";
    } else {
      elAudioModeDesc.textContent = zh
        ? "✨ 完全零流量消耗！调用您设备上的内置高级语音逐段朗读并高亮正文，可在下方自由挑选男声/女声/Siri 增强音色。"
        : "✨ Zero extra data usage! Reads live paragraph-by-paragraph with text highlighting using any voice style chosen below.";
      elVoicePickerWrap.style.opacity = "1";
    }

    document.getElementById("lbl-voice-select").textContent = zh
      ? `自选音色（当前：${zh ? "中文" : "English"}）`
      : "Preferred Voice Style (for Online Mode)";
    document.getElementById("btn-preview-voice").textContent = zh ? "🔊 试听该音色" : "🔊 Preview Voice";

    populateVoiceDropdown();

    document.getElementById("lbl-sec-notif").textContent = zh ? "🔔 新早报更新通知" : "🔔 Update Notifications";
    renderNotificationSection();

    document.getElementById("lbl-sec-install").textContent = zh ? "📲 安装到手机/电脑桌面" : "📲 Install App";
    renderDeviceInstallCard();
  }

  function openSettingsModal() {
    renderSettingsUI();
    elSettingsModal.classList.add("open");
  }

  elBtnSettings.addEventListener("click", openSettingsModal);
  document.getElementById("close-settings").addEventListener("click", () => elSettingsModal.classList.remove("open"));

  elSetThemeLight.addEventListener("click", () => {
    state.theme = "light";
    localStorage.setItem("daily_theme", "light");
    applyPreferences();
  });

  elSetThemeDark.addEventListener("click", () => {
    state.theme = "dark";
    localStorage.setItem("daily_theme", "dark");
    applyPreferences();
  });

  document.getElementById("btn-font-up").addEventListener("click", () => {
    state.fontScale = Math.min(22, state.fontScale + 1);
    localStorage.setItem("daily_font", String(state.fontScale));
    applyPreferences();
  });

  document.getElementById("btn-font-down").addEventListener("click", () => {
    state.fontScale = Math.max(14, state.fontScale - 1);
    localStorage.setItem("daily_font", String(state.fontScale));
    applyPreferences();
  });

  document.getElementById("btn-font-reset").addEventListener("click", () => {
    state.fontScale = 16.5;
    localStorage.setItem("daily_font", "16.5");
    applyPreferences();
  });

  document.getElementById("btn-open-archive-in-settings").addEventListener("click", () => {
    elSettingsModal.classList.remove("open");
    openArchiveModal();
  });

  elSetAudioStudio.addEventListener("click", () => {
    state.preferredAudioEngine = "studio";
    localStorage.setItem("daily_audio_engine", "studio");
    renderSettingsUI();
    if (elAudioBar.classList.contains("open")) startListening();
  });

  elSetAudioOnline.addEventListener("click", () => {
    state.preferredAudioEngine = "online";
    localStorage.setItem("daily_audio_engine", "online");
    renderSettingsUI();
    if (elAudioBar.classList.contains("open")) startListening();
  });

  elVoiceSelect.addEventListener("change", (e) => {
    const uri = e.target.value;
    if (state.lang === "zh") {
      state.selectedVoiceURI_zh = uri;
      localStorage.setItem("daily_voice_zh", uri);
    } else {
      state.selectedVoiceURI_en = uri;
      localStorage.setItem("daily_voice_en", uri);
    }
    // Automatically switch to Online Voice mode when user picks a specific custom voice!
    state.preferredAudioEngine = "online";
    localStorage.setItem("daily_audio_engine", "online");
    renderSettingsUI();
    if (state.audioMode === "tts" && state.ttsPlaying) speakNextTtsBlock();
  });

  document.getElementById("btn-preview-voice").addEventListener("click", () => {
    if (!("speechSynthesis" in window)) return;
    window.speechSynthesis.cancel();
    const sample =
      state.lang === "zh"
        ? "您好，欢迎收听 Daily 每日早报，这是您当前选择的语音音色。"
        : "Hello! Welcome to Daily. This is a preview of your selected voice style.";
    const utter = new SpeechSynthesisUtterance(sample);
    utter.lang = state.lang === "zh" ? "zh-CN" : "en-US";
    const chosen = getChosenVoiceForLang(state.lang);
    if (chosen) utter.voice = chosen;
    utter.rate = SPEEDS[state.speedIdx];
    window.speechSynthesis.speak(utter);
  });

  if ("speechSynthesis" in window) {
    window.speechSynthesis.onvoiceschanged = () => {
      if (elSettingsModal.classList.contains("open")) populateVoiceDropdown();
    };
  }

  elBtnEnableNotif.addEventListener("click", async () => {
    if (!("Notification" in window)) return;
    try {
      await Notification.requestPermission();
    } catch (_) {}
    renderNotificationSection();
  });

  elBtnTestNotif.addEventListener("click", () => {
    const latest = state.articles[0] || { short_badge: "Today" };
    const msg =
      state.lang === "zh"
        ? "通知功能运行正常！新早报发布时您将收到此类提醒。"
        : "Notifications work! You'll get an alert whenever a new edition is published.";
    notifyUser(latest, msg);
  });

  // =========================================================================
  // SYNC MODAL, ARCHIVE MODAL & SEARCH
  // =========================================================================

  function openSyncModal() {
    const latest = state.articles[0];
    const serverStamp = state.manifest ? state.manifest.updated_at : "Unknown";
    const isLive = state.syncStatus === "live" && !state.articleFromCache;

    if (state.lang === "zh") {
      elSyncDetails.innerHTML = `
        <p style="margin-top:0;"><strong>当前连接状态：</strong> ${
          isLive
            ? '<span style="color:#10b981;font-weight:800;">🟢 实时在线 · 已与 GitHub 服务器同步最新内容</span>'
            : '<span style="color:#f59e0b;font-weight:800;">🟠 网络异常或离线 · 当前显示手机本地缓存副本</span>'
        }</p>
        <ul style="padding-left:18px;">
          <li><strong>服务器最新一期：</strong> ${latest ? `${latest.date}（${latest.title_zh}）` : "--"}</li>
          <li><strong>GitHub 发布时间戳：</strong> ${serverStamp}</li>
          <li><strong>本地最后成功联网校验：</strong> ${state.lastVerifiedAt ? state.lastVerifiedAt.toLocaleString() : "尚未成功联网"}</li>
          ${state.lastSyncError ? `<li style="color:#ef4444;"><strong>网络错误详情：</strong> ${state.lastSyncError}</li>` : ""}
        </ul>
        <p style="font-size:0.82rem;color:var(--ink-muted);margin-bottom:0;">每次打开或切回屏幕时直接向服务器发起无缓存实时校验，绝不会把断网旧缓存误认为“今天没更新”。</p>
      `;
    } else {
      elSyncDetails.innerHTML = `
        <p style="margin-top:0;"><strong>Connection Status:</strong> ${
          isLive
            ? '<span style="color:#10b981;font-weight:800;">🟢 Live Online · Verified Up-to-Date With GitHub</span>'
            : '<span style="color:#f59e0b;font-weight:800;">🟠 Wi-Fi / Network Error · Showing Offline Cached Copy</span>'
        }</p>
        <ul style="padding-left:18px;">
          <li><strong>Latest Edition on Server:</strong> ${latest ? `${latest.date} (${latest.title_en})` : "--"}</li>
          <li><strong>GitHub Publish Timestamp:</strong> ${serverStamp}</li>
          <li><strong>Last Live Network Check:</strong> ${state.lastVerifiedAt ? state.lastVerifiedAt.toLocaleString() : "Not connected yet"}</li>
          ${state.lastSyncError ? `<li style="color:#ef4444;"><strong>Network Error:</strong> ${state.lastSyncError}</li>` : ""}
        </ul>
        <p style="font-size:0.82rem;color:var(--ink-muted);margin-bottom:0;">Every sync check bypasses local cache directly against GitHub Pages—so if your Wi-Fi drops, this badge turns amber immediately instead of silently showing stale news.</p>
      `;
    }
    elSyncModal.classList.add("open");
  }

  elSyncBadge.addEventListener("click", openSyncModal);
  document.getElementById("close-sync").addEventListener("click", () => elSyncModal.classList.remove("open"));
  document.getElementById("force-sync-btn").addEventListener("click", async () => {
    const ok = await verifyLiveCatalog(true);
    if (ok && state.currentDate) {
      await loadEdition(state.articles[0].date, state.lang);
    }
    openSyncModal();
  });

  elToastReload.addEventListener("click", async () => {
    elToast.classList.remove("show");
    const target = state.pendingNewDate || (state.articles[0] && state.articles[0].date);
    if (target) await loadEdition(target, state.lang);
  });

  function openArchiveModal() {
    elArchiveList.innerHTML = state.articles
      .map((a) => {
        const t = state.lang === "zh" ? a.title_zh : a.title_en;
        const s = state.lang === "zh" ? a.summary_zh : a.summary_en;
        return `
          <div class="archive-item" data-date="${a.date}">
            <div style="font-weight:800;margin-bottom:4px;">${a.short_badge} · ${t}</div>
            <div style="font-size:0.8rem;color:var(--ink-muted);line-height:1.45;">${s.slice(0, 140)}...</div>
          </div>
        `;
      })
      .join("");

    elArchiveList.querySelectorAll(".archive-item").forEach((el) => {
      el.addEventListener("click", () => {
        elArchiveModal.classList.remove("open");
        loadEdition(el.dataset.date, state.lang);
      });
    });
    elArchiveModal.classList.add("open");
  }

  function runSearch(query) {
    if (!state.rawRenderedHtml) return;
    const q = (query || "").trim();
    if (!q) {
      elBody.innerHTML = state.rawRenderedHtml;
      wireInternalArticleLinks();
      elSearchCount.textContent = "";
      return;
    }
    const safeRe = new RegExp(`(${q.replace(/[.*+?^${}()|[\]\\]/g, "\\$&")})(?![^<]*>)`, "gi");
    let count = 0;
    elBody.innerHTML = state.rawRenderedHtml.replace(safeRe, (m) => {
      count++;
      return `<mark class="hl">${m}</mark>`;
    });
    wireInternalArticleLinks();
    elSearchCount.textContent = count ? `${count} matches` : "0 matches";
    const first = elBody.querySelector("mark.hl");
    if (first) first.scrollIntoView({ behavior: "smooth", block: "center" });
  }

  elBtnZh.addEventListener("click", () => loadEdition(state.currentDate, "zh"));
  elBtnEn.addEventListener("click", () => loadEdition(state.currentDate, "en"));
  elDateSelect.addEventListener("change", (e) => loadEdition(e.target.value, state.lang));

  elBtnSearch.addEventListener("click", () => {
    elSearchDrawer.classList.toggle("open");
    if (elSearchDrawer.classList.contains("open")) {
      elSearchInput.focus();
    } else {
      elSearchInput.value = "";
      runSearch("");
    }
  });

  elSearchInput.addEventListener("input", (e) => runSearch(e.target.value));
  document.getElementById("btn-archive").addEventListener("click", openArchiveModal);
  document.getElementById("close-archive").addEventListener("click", () => elArchiveModal.classList.remove("open"));
  document.getElementById("toast-close").addEventListener("click", () => elToast.classList.remove("show"));

  // Close any modal when tapping outside the box
  [elSettingsModal, elArchiveModal, elSyncModal].forEach((backdrop) => {
    backdrop.addEventListener("click", (e) => {
      if (e.target === backdrop) backdrop.classList.remove("open");
    });
  });

  window.addEventListener("beforeinstallprompt", (e) => {
    e.preventDefault();
    state.deferredInstallPrompt = e;
    if (elSettingsModal.classList.contains("open")) renderDeviceInstallCard();
  });

  document.addEventListener("visibilitychange", () => {
    if (document.visibilityState === "visible") verifyLiveCatalog(true);
  });
  window.addEventListener("online", () => verifyLiveCatalog(true));
  window.addEventListener("offline", () => {
    state.syncStatus = "offline";
    state.lastSyncError = "Device Wi-Fi / mobile data disconnected";
    renderSyncBadge();
  });
  setInterval(() => {
    if (document.visibilityState === "visible") verifyLiveCatalog(true);
  }, 5 * 60 * 1000);

  window.addEventListener("scroll", () => {
    const docH = document.documentElement.scrollHeight - window.innerHeight;
    const pct = docH > 0 ? Math.min(100, (window.scrollY / docH) * 100) : 0;
    elProgress.style.width = `${pct}%`;
  });

  if ("serviceWorker" in navigator) {
    window.addEventListener("load", () => {
      navigator.serviceWorker.register("./sw.js").catch(() => {});
    });
  }

  applyPreferences();
  initialBoot();
})();
