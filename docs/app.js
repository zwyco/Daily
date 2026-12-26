/**
 * docs/app.js
 * Main Controller for "Daily" Newspaper PWA.
 *
 * Includes:
 * 1. Honest Live Sync & Wi-Fi Verification Badge (`🟢 Up to date` vs `🟠 Offline Cache`)
 *    - Probes `./index.json?live=1&t=...` bypassing Service Worker cache masking
 *    - Auto-checks on app open, tab focus (`visibilitychange`), `online` recovery, and every 5m
 * 2. Studio News-Anchor Audio Player (`./audio/YYYY-MM-DD-{zh,en}.mp3`)
 *    - Plays natural Microsoft Neural Anchor MP3s generated automatically by GitHub Actions
 *    - Supports Lock-Screen MediaSession controls, ±15s skip, scrubber & 1x–1.75x speed
 *    - Intelligent Enhanced-Voice fallback only while a brand-new commit's MP3 is still building!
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
    deferredInstallPrompt: null,
    rawRenderedHtml: "",
    // Sync health state
    syncStatus: "syncing", // "live" | "offline" | "syncing"
    lastVerifiedAt: null,
    lastSyncError: "",
    articleFromCache: false,
    pendingNewDate: null,
    // Audio state
    audioMode: "none", // "mp3" | "tts-fallback" | "none"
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
  const elBtnTheme = document.getElementById("btn-theme");
  const elBtnListen = document.getElementById("btn-listen");
  const elBtnSearch = document.getElementById("btn-search");
  const elSearchDrawer = document.getElementById("search-drawer");
  const elSearchInput = document.getElementById("search-input");
  const elSearchCount = document.getElementById("search-count");
  const elToast = document.getElementById("update-toast");
  const elToastText = document.getElementById("toast-text");
  const elToastReload = document.getElementById("toast-reload");
  const elProgress = document.getElementById("progress-bar");
  const elArchiveModal = document.getElementById("archive-modal");
  const elArchiveList = document.getElementById("archive-list");
  const elInstallModal = document.getElementById("install-modal");
  const elSyncBadge = document.getElementById("sync-badge");
  const elSyncText = document.getElementById("sync-text");
  const elSyncModal = document.getElementById("sync-modal");
  const elSyncDetails = document.getElementById("sync-details");

  // Audio DOM
  const elAudioBar = document.getElementById("audio-bar");
  const elAudioEl = document.getElementById("studio-audio");
  const elAudioBadge = document.getElementById("audio-badge");
  const elAudioTitle = document.getElementById("audio-title");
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

  function applyPreferences() {
    document.documentElement.setAttribute("data-theme", state.theme);
    document.documentElement.style.setProperty("--base-font", `${state.fontScale}px`);
    elBtnTheme.textContent = state.theme === "dark" ? "☀️" : "🌙";
    elBtnZh.classList.toggle("active", state.lang === "zh");
    elBtnEn.classList.toggle("active", state.lang === "en");
    elBtnListen.textContent = state.lang === "zh" ? "🎧 听早报" : "🎧 Listen";
    renderSyncBadge();
  }

  function renderSyncBadge() {
    elSyncBadge.classList.remove("live", "offline", "syncing");
    elSyncBadge.classList.add(state.syncStatus);

    if (state.syncStatus === "syncing") {
      elSyncText.textContent = state.lang === "zh" ? "同步校验中..." : "Checking...";
    } else if (state.syncStatus === "live" && !state.articleFromCache) {
      const t = fmtClock(state.lastVerifiedAt);
      elSyncText.textContent =
        state.lang === "zh" ? `已是最新 · ${t}` : `Up to date · ${t}`;
    } else {
      elSyncText.textContent =
        state.lang === "zh" ? "网络异常 · 离线缓存" : "Offline · Saved Copy";
      elSyncBadge.classList.remove("live");
      elSyncBadge.classList.add("offline");
    }
  }

  function toWebPath(repoPath) {
    return "./" + String(repoPath || "").replace(/^docs\//, "");
  }

  /**
   * Live network probe with 6-second timeout so shaky Wi-Fi never hangs silently!
   */
  async function fetchWithTimeout(url, options = {}, timeoutMs = 6500) {
    const ctrl = new AbortController();
    const timer = setTimeout(() => ctrl.abort(), timeoutMs);
    try {
      return await fetch(url, { ...options, signal: ctrl.signal });
    } finally {
      clearTimeout(timer);
    }
  }

  /**
   * Verifies live connection against GitHub Pages (`./index.json?live=1&t=...`).
   * Distinguishes real live freshness from Wi-Fi failure / offline cache!
   */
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
      // Fall back to Service Worker cached index.json on initial boot if offline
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

    // If background poll discovered a brand-new commit or newer date on GitHub!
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
    const bust = state.syncStatus === "live" ? `?t=${ encodeURIComponent(state.manifest.updated_at || Date.now()) }` : "";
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
  // STUDIO NEWS-ANCHOR AUDIO ENGINE (Neural MP3 Primary + Enhanced Fallback)
  // =========================================================================

  function pickBestEnhancedSystemVoice(lang) {
    if (!("speechSynthesis" in window)) return null;
    const voices = window.speechSynthesis.getVoices() || [];
    const targetPrefix = lang === "zh" ? "zh" : "en";
    const matching = voices.filter((v) => v.lang && v.lang.toLowerCase().startsWith(targetPrefix));
    if (!matching.length) return null;

    // Score neural / natural / enhanced human voices highest; penalize robotic compact voices
    const scoreVoice = (v) => {
      const n = `${v.name} ${v.voiceURI}`.toLowerCase();
      let s = 0;
      if (n.includes("natural") || n.includes("neural")) s += 50;
      if (n.includes("online")) s += 30;
      if (n.includes("premium") || n.includes("enhanced") || n.includes("siri")) s += 25;
      if (n.includes("yunxi") || n.includes("xiaoxiao") || n.includes("andrew") || n.includes("ava")) s += 40;
      if (n.includes("google")) s += 15;
      if (n.includes("compact") || n.includes("espeak")) s -= 40;
      return s;
    };
    matching.sort((a, b) => scoreVoice(b) - scoreVoice(a));
    return matching[0];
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
    const mp3Url = `./audio/${record.date}-${state.lang}.mp3`;

    // If index.json explicitly reports MP3 is still building (audio_ready[lang] === false),
    // still try MP3 first unless offline, and fall back cleanly on error — keeping play()
    // synchronous inside the user tap gesture so iOS Safari / Android Chrome never blocks autoplay!
    stopTtsFallback();
    state.audioMode = "mp3";
    elAudioBadge.textContent = state.lang === "zh" ? "🎙 专业主播原声" : "🎙 Studio Neural Anchor";
    if (elAudioEl.dataset.loadedSrc !== mp3Url) {
      elAudioEl.src = mp3Url;
      elAudioEl.dataset.loadedSrc = mp3Url;
    }
    elAudioEl.playbackRate = SPEEDS[state.speedIdx];
    setupMediaSession(record);

    const onMp3Unavailable = () => {
      if (state.audioMode !== "mp3") return;
      elAudioEl.dataset.loadedSrc = "";
      startEnhancedTtsFallback();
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

  function startEnhancedTtsFallback() {
    if (!("speechSynthesis" in window)) {
      elAudioBadge.textContent = "⏳ Audio Building";
      elAudioTitle.textContent =
        state.lang === "zh"
          ? "云端专业主播音频生成中（约1分钟后刷新即可收听）"
          : "Studio anchor MP3 is building on GitHub (~1 min)—refresh shortly!";
      return;
    }
    state.audioMode = "tts-fallback";
    elAudioBadge.textContent =
      state.lang === "zh" ? "🎙 智能语音播报" : "🎙 Neural Reader";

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
      stopTtsFallback();
      return;
    }
    window.speechSynthesis.cancel();
    elBody.querySelectorAll(".currently-speaking").forEach((n) => n.classList.remove("currently-speaking"));

    const node = state.ttsBlocks[state.ttsIndex];
    node.classList.add("currently-speaking");
    const cleanText = node.innerText.replace(/https?:\/\/\S+/g, "").trim();

    const utter = new SpeechSynthesisUtterance(cleanText);
    utter.lang = state.lang === "zh" ? "zh-CN" : "en-US";
    const bestVoice = pickBestEnhancedSystemVoice(state.lang);
    if (bestVoice) utter.voice = bestVoice;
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

  function stopTtsFallback() {
    state.ttsPlaying = false;
    if ("speechSynthesis" in window) window.speechSynthesis.cancel();
    elBody.querySelectorAll(".currently-speaking").forEach((n) => n.classList.remove("currently-speaking"));
    elAudioPlay.textContent = "▶";
  }

  function stopAudioPlayback(hideBar = true) {
    elAudioEl.pause();
    stopTtsFallback();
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
    } else if (state.audioMode === "tts-fallback") {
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
    } else if (state.audioMode === "tts-fallback" && state.ttsBlocks.length) {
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
    } else if (state.audioMode === "tts-fallback" && state.ttsBlocks.length) {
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

  elAudioSpeed.addEventListener("click", () => {
    state.speedIdx = (state.speedIdx + 1) % SPEEDS.length;
    const spd = SPEEDS[state.speedIdx];
    elAudioSpeed.textContent = `${spd.toFixed(spd % 1 === 0 ? 1 : 2)}×`;
    elAudioEl.playbackRate = spd;
    if (state.audioMode === "tts-fallback" && state.ttsPlaying) speakNextTtsBlock();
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
        <p style="font-size:0.82rem;color:var(--ink-muted);margin-bottom:0;">每次 GitHub 提交新日报后，应用会在打开、切回屏幕或点击下方按钮时直接向服务器发起无缓存实时校验，绝不会把断网旧缓存误认为“今天没更新”。</p>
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

  elBtnTheme.addEventListener("click", () => {
    state.theme = state.theme === "dark" ? "light" : "dark";
    localStorage.setItem("daily_theme", state.theme);
    applyPreferences();
  });

  document.getElementById("btn-font-up").addEventListener("click", () => {
    state.fontScale = Math.min(21, state.fontScale + 1);
    localStorage.setItem("daily_font", String(state.fontScale));
    applyPreferences();
  });

  document.getElementById("btn-font-down").addEventListener("click", () => {
    state.fontScale = Math.max(14, state.fontScale - 1);
    localStorage.setItem("daily_font", String(state.fontScale));
    applyPreferences();
  });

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
  document.getElementById("close-install").addEventListener("click", () => elInstallModal.classList.remove("open"));
  document.getElementById("toast-close").addEventListener("click", () => elToast.classList.remove("show"));

  window.addEventListener("beforeinstallprompt", (e) => {
    e.preventDefault();
    state.deferredInstallPrompt = e;
  });

  document.getElementById("btn-install").addEventListener("click", async () => {
    if ("Notification" in window && Notification.permission === "default") {
      try {
        await Notification.requestPermission();
      } catch (_) {}
    }
    if (state.deferredInstallPrompt) {
      state.deferredInstallPrompt.prompt();
      state.deferredInstallPrompt = null;
    } else {
      elInstallModal.classList.add("open");
    }
  });

  // Automatic Background Sync Verification on Tab Focus, Wi-Fi Recovery & Every 5 Mins!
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
