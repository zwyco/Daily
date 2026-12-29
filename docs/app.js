/**
 * docs/app.js
 * Main Controller for "Daily" Malaysia & World Newspaper PWA.
 *
 * Defaults & Highlights:
 * 1. Default Theme = "system" (Auto-follows iPhone / Mac / Android Dark & Light theme live!)
 * 2. Default Audio = "online" (Zero-data Device Voice, auto-selecting Apple's "Yu-shu" for Chinese!)
 * 3. Unobstructed iPhone View = Single-row header that smoothly auto-hides while scrolling down to read
 * 4. Honest Live Sync Badge (`?live=1`) = Distinguishes live GitHub sync from Wi-Fi / offline cache
 */

(function () {
  "use strict";

  const APP_VERSION = "2026.12.29.4";
  const PUSH_API_URLS = [
    "https://push.zwyco.com",
    "https://daily-push.zhiweiyong367.workers.dev",
  ];
  const SPEEDS = [1.0, 1.25, 1.5, 1.75];
  const darkMediaQuery = window.matchMedia("(prefers-color-scheme: dark)");
  let swRegistration = null;
  let activePushSubscription = null;
  const DEFAULT_NOTICE = {
    app_version: APP_VERSION,
    id: "schedule-feedback-v3-push",
    enabled: true,
    update_msg_en: "New app version available! Tap Update to load the latest features.",
    update_msg_zh: "发现应用新版本！点击「立即更新」获取最新功能与改进。",
    schedule_en: "Every morning around 7:30–7:45 AM MYT (GMT+8)",
    schedule_zh: "每日早上约 7:30–7:45（马来西亚时间 GMT+8）",
    title_en: "Daily Update Schedule & Reader Feedback",
    title_zh: "每日更新时间与读者反馈",
    banner_en:
      "Fresh editions publish automatically every morning around 7:30–7:45 AM MYT (GMT+8). Found a mistake, app issue, or want to leave a comment or feedback? Contact me on GitHub (github.com/zwyco/Daily):",
    banner_zh:
      "本早报每天早上约 7:30–7:45（大马时间 GMT+8）自动更新。如发现内容错误、使用故障，或有任何留言、意见与建议，欢迎到 GitHub（github.com/zwyco/Daily）联系我：",
    cta_en: "Contact / Report on GitHub",
    cta_zh: "前往 GitHub 反馈 / 报错",
    feedback_url: "https://github.com/zwyco/Daily/issues/new?template=feedback.yml",
    issues_url: "https://github.com/zwyco/Daily/issues",
    repo_url: "https://github.com/zwyco/Daily",
  };

  const state = {
    manifest: null,
    notice: { ...DEFAULT_NOTICE },
    articles: [],
    currentDate: null,
    lang: localStorage.getItem("daily_lang") || (navigator.language.startsWith("zh") ? "zh" : "en"),
    // Default "system" follows device Dark/Light mode automatically!
    themeMode: localStorage.getItem("daily_theme_mode") || "system", // "system" | "light" | "dark"
    fontScale: parseFloat(localStorage.getItem("daily_font") || "16.5"),
    // Default "online" uses zero-data device voice (auto-picking Yu-shu on Apple devices!)
    preferredAudioEngine: localStorage.getItem("daily_audio_engine_v2") || "online", // "online" | "studio"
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
    pendingAppUpdate: false,
    // Active audio playback state
    audioMode: "none", // "tts" | "mp3" | "none"
    speedIdx: 0,
    ttsBlocks: [],
    ttsIndex: 0,
    ttsPlaying: false,
  };

  // DOM References
  const elTopbar = document.getElementById("topbar");
  const elMetaThemeColor = document.getElementById("meta-theme-color");
  const elBody = document.getElementById("article-body");
  const elMeta = document.getElementById("meta-strip");
  const elDeskNav = document.getElementById("desk-nav");
  const elDateSelect = document.getElementById("date-select");
  const elBtnZh = document.getElementById("btn-zh");
  const elBtnEn = document.getElementById("btn-en");
  const elBtnListen = document.getElementById("btn-listen");
  const elListenLabel = document.getElementById("listen-label");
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
  const elNoticeBanner = document.getElementById("app-notice-banner");
  const elNoticeTitle = document.getElementById("notice-title");
  const elNoticeText = document.getElementById("notice-text");
  const elNoticeCta = document.getElementById("notice-cta");
  const elNoticeDismiss = document.getElementById("notice-dismiss");
  const elAppFooter = document.getElementById("app-footer");

  // Settings Modal DOM
  const elSettingsModal = document.getElementById("settings-modal");
  const elSetThemeSystem = document.getElementById("set-theme-system");
  const elSetThemeLight = document.getElementById("set-theme-light");
  const elSetThemeDark = document.getElementById("set-theme-dark");
  const elFontSizeVal = document.getElementById("font-size-val");
  const elSetAudioStudio = document.getElementById("set-audio-studio");
  const elSetAudioOnline = document.getElementById("set-audio-online");
  const elAudioModeDesc = document.getElementById("audio-mode-desc");
  const elVoicePickerWrap = document.getElementById("voice-picker-wrap");
  const elVoiceSelect = document.getElementById("voice-select");
  const elNotifScheduleBox = document.getElementById("notif-schedule-box");
  const elNotifTitle = document.getElementById("notif-status-title");
  const elNotifHint = document.getElementById("notif-status-hint");
  const elBtnEnableNotif = document.getElementById("btn-enable-notif");
  const elBtnTestNotif = document.getElementById("btn-test-notif");
  const elBtnDisableNotif = document.getElementById("btn-disable-notif");
  const elSettingsFeedbackCard = document.getElementById("settings-feedback-card");
  const elInstallCard = document.getElementById("install-card");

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

  function isMobileViewport() {
    return window.innerWidth <= 680;
  }

  function isStandalonePWA() {
    return (
      window.matchMedia("(display-mode: standalone)").matches ||
      window.navigator.standalone === true
    );
  }

  function detectPlatform() {
    const ua = navigator.userAgent || "";
    const isIOS =
      /iPad|iPhone|iPod/.test(ua) ||
      (navigator.platform === "MacIntel" && navigator.maxTouchPoints > 1);
    const isAndroid = /Android/i.test(ua);
    if (isIOS) return "ios";
    if (isAndroid) return "android";
    return "desktop";
  }

  function resolveEffectiveTheme() {
    if (state.themeMode === "dark") return "dark";
    if (state.themeMode === "light") return "light";
    return darkMediaQuery.matches ? "dark" : "light";
  }

  function applyPreferences() {
    const effectiveTheme = resolveEffectiveTheme();
    document.documentElement.setAttribute("data-theme", effectiveTheme);
    if (elMetaThemeColor) {
      elMetaThemeColor.setAttribute("content", effectiveTheme === "dark" ? "#111827" : "#ffffff");
    }
    document.documentElement.style.setProperty("--base-font", `${state.fontScale}px`);

    elBtnZh.classList.toggle("active", state.lang === "zh");
    elBtnEn.classList.toggle("active", state.lang === "en");
    if (elListenLabel) {
      elListenLabel.textContent = state.lang === "zh" ? " 听早报" : " Listen";
    }
    if (elFontSizeVal) elFontSizeVal.textContent = `${state.fontScale}px`;

    if (elSetThemeSystem && elSetThemeLight && elSetThemeDark) {
      elSetThemeSystem.classList.toggle("active", state.themeMode === "system");
      elSetThemeLight.classList.toggle("active", state.themeMode === "light");
      elSetThemeDark.classList.toggle("active", state.themeMode === "dark");
    }

    populateDateSelector();
    renderSyncBadge();
    renderNoticeAndFooter();
    if (elSettingsModal && elSettingsModal.classList.contains("open")) {
      renderSettingsUI();
    }
    if (elSyncModal && elSyncModal.classList.contains("open")) {
      openSyncModal();
    }
  }

  // React immediately when iPhone / Mac switches Dark <-> Light mode!
  if (darkMediaQuery.addEventListener) {
    darkMediaQuery.addEventListener("change", () => {
      if (state.themeMode === "system") applyPreferences();
    });
  } else if (darkMediaQuery.addListener) {
    darkMediaQuery.addListener(() => {
      if (state.themeMode === "system") applyPreferences();
    });
  }

  function renderSyncBadge() {
    elSyncBadge.classList.remove("live", "offline", "syncing");
    elSyncBadge.classList.add(state.syncStatus);

    if (state.syncStatus === "syncing") {
      elSyncText.textContent = state.lang === "zh" ? "同步中..." : "Syncing...";
    } else if (state.syncStatus === "live" && !state.articleFromCache) {
      const t = fmtClock(state.lastVerifiedAt);
      elSyncText.textContent = state.lang === "zh" ? `最新 · ${t}` : `Live · ${t}`;
    } else {
      elSyncText.textContent = state.lang === "zh" ? "离线缓存" : "Offline";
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
            ? "<p>⚠️ 无法连接网络且本地尚无离线缓存。请检查 Wi-Fi 或移动数据后点击左上角状态点重试。</p>"
            : "<p>⚠️ Network unreachable and no offline copy cached yet. Check Wi-Fi and tap the top status dot to retry.</p>";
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
            ? `🔴 新早报已上线（${latest.date}）：${headline}`
            : `🔴 New Edition Out (${latest.date}): ${headline}`;
        elToastReload.textContent = state.lang === "zh" ? "加载" : "Load";
        elToast.classList.add("show");
        notifyUser(latest, headline);
      }
    }

    return state.syncStatus === "live";
  }

  function urlBase64ToUint8Array(base64String) {
    const clean = String(base64String || "").trim().replace(/-/g, "+").replace(/_/g, "/");
    const pad = "=".repeat((4 - (clean.length % 4)) % 4);
    const raw = window.atob(clean + pad);
    const out = new Uint8Array(raw.length);
    for (let i = 0; i < raw.length; i++) out[i] = raw.charCodeAt(i);
    return out;
  }

  async function pushApiFetch(path, options = {}) {
    let lastErr = null;
    for (const base of PUSH_API_URLS) {
      try {
        const resp = await fetchWithTimeout(`${base}${path}`, options, 8000);
        if (resp.ok) return resp;
        lastErr = new Error(`HTTP ${resp.status}`);
      } catch (err) {
        lastErr = err;
      }
    }
    throw lastErr || new Error("Push service unreachable");
  }

  async function getReadySwReg() {
    if (!("serviceWorker" in navigator)) return null;
    if (swRegistration) return swRegistration;
    try {
      swRegistration = await navigator.serviceWorker.ready;
      return swRegistration;
    } catch (_) {
      return null;
    }
  }

  async function syncPushSubscriptionToCloud(sub, lang) {
    if (!sub) return false;
    const resp = await pushApiFetch("/subscribe", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ subscription: sub.toJSON ? sub.toJSON() : sub, lang }),
    });
    if (resp.ok) {
      activePushSubscription = sub;
      localStorage.removeItem("daily_push_opted_out");
      localStorage.setItem("daily_push_cloud_synced", "1");
      return true;
    }
    return false;
  }

  async function disableCloudPush() {
    localStorage.setItem("daily_push_opted_out", "1");
    localStorage.removeItem("daily_push_cloud_synced");
    let sub = activePushSubscription;
    if (!sub) {
      const reg = await getReadySwReg();
      if (reg && reg.pushManager) {
        sub = await reg.pushManager.getSubscription().catch(() => null);
      }
    }
    if (sub) {
      try {
        await pushApiFetch("/unsubscribe", {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({ endpoint: sub.endpoint }),
        });
      } catch (_) {}
      try {
        await sub.unsubscribe();
      } catch (_) {}
    }
    activePushSubscription = null;
  }

  async function ensureCloudPushSubscribed(askPermission = false) {
    if (!("Notification" in window) || !("serviceWorker" in navigator) || !("PushManager" in window)) {
      return null;
    }
    if (!askPermission && localStorage.getItem("daily_push_opted_out") === "1") {
      return null;
    }
    if (askPermission) {
      localStorage.removeItem("daily_push_opted_out");
    }
    if (Notification.permission !== "granted") {
      if (!askPermission) return null;
      const perm = await Notification.requestPermission();
      if (perm !== "granted") return null;
    }
    const reg = await getReadySwReg();
    if (!reg || !reg.pushManager) return null;

    let sub = await reg.pushManager.getSubscription();
    if (!sub) {
      const keyResp = await pushApiFetch("/vapid-key", { cache: "no-store" });
      const keyData = await keyResp.json();
      if (!keyData.publicKey) throw new Error("Missing VAPID public key");
      sub = await reg.pushManager.subscribe({
        userVisibleOnly: true,
        applicationServerKey: urlBase64ToUint8Array(keyData.publicKey),
      });
    }
    await syncPushSubscriptionToCloud(sub, state.lang);
    return sub;
  }

  function notifyUser(latest, headline) {
    if (!("Notification" in window) || Notification.permission !== "granted") return;
    const title = `Daily (${latest.short_badge || "Today"})`;
    const opts = {
      body: headline,
      icon: "./icons/icon-192.png",
      badge: "./icons/icon-192.png",
      data: { url: "https://news.zwyco.com/" },
    };
    getReadySwReg()
      .then((reg) => {
        if (reg && typeof reg.showNotification === "function") {
          return reg.showNotification(title, opts);
        }
        new Notification(title, opts);
      })
      .catch(() => {
        try {
          new Notification(title, opts);
        } catch (_) {}
      });
  }

  function getNoticeConfig() {
    return Object.assign({}, DEFAULT_NOTICE, state.notice || {});
  }

  async function fetchNoticeConfig() {
    try {
      const resp = await fetchWithTimeout(`./notice.json?live=1&t=${Date.now()}`, { cache: "no-store" }, 4500);
      if (resp.ok) {
        const data = await resp.json();
        if (data && typeof data === "object") {
          state.notice = Object.assign({}, DEFAULT_NOTICE, data);
          if (data.app_version && data.app_version !== APP_VERSION) {
            handleAppUpdateDetected(state.notice);
          }
        }
      }
    } catch (_) {
      try {
        const cached = await fetch("./notice.json");
        if (cached.ok) {
          const data = await cached.json();
          if (data && typeof data === "object") {
            state.notice = Object.assign({}, DEFAULT_NOTICE, data);
          }
        }
      } catch (_) {}
    }
    renderNoticeAndFooter();
  }

  function handleAppUpdateDetected(noticeCfg) {
    state.pendingAppUpdate = true;
    if (swRegistration) {
      swRegistration.update().catch(() => {});
    }
    const zh = state.lang === "zh";
    elToastText.textContent = zh
      ? `✨ ${noticeCfg.update_msg_zh || DEFAULT_NOTICE.update_msg_zh}`
      : `✨ ${noticeCfg.update_msg_en || DEFAULT_NOTICE.update_msg_en}`;
    elToastReload.textContent = zh ? "立即更新" : "Update";
    elToast.classList.add("show");
  }

  async function applyAppUpdateNow() {
    try {
      if ("caches" in window) {
        const keys = await caches.keys();
        await Promise.all(keys.map((k) => caches.delete(k)));
      }
      if (swRegistration) {
        await swRegistration.update();
      }
    } catch (_) {}
    window.location.reload();
  }

  function renderNoticeAndFooter() {
    const n = getNoticeConfig();
    const zh = state.lang === "zh";
    const dismissedId = localStorage.getItem("daily_notice_dismissed_id") || "";

    if (elNoticeBanner) {
      const shouldShow = n.enabled !== false && dismissedId !== n.id;
      if (shouldShow) {
        elNoticeTitle.textContent = zh ? n.title_zh : n.title_en;
        elNoticeText.textContent = zh ? n.banner_zh : n.banner_en;
        elNoticeCta.textContent = zh ? `💬 ${n.cta_zh}` : `💬 ${n.cta_en}`;
        elNoticeCta.href = n.feedback_url;
        elNoticeDismiss.title = zh ? "关闭公告（页尾和设置里仍可随时查看）" : "Dismiss (still available in footer & Settings)";
        elNoticeBanner.style.display = "flex";
      } else {
        elNoticeBanner.style.display = "none";
      }
    }

    if (elAppFooter) {
      const sched = zh ? n.schedule_zh : n.schedule_en;
      const repoLabel = n.repo_url.replace(/^https?:\/\//, "");
      elAppFooter.innerHTML = zh
        ? `
          <div class="app-footer-schedule">
            <span aria-hidden="true">🕒</span>
            <div><strong>每日自动更新时间：</strong>${sched}</div>
          </div>
          <div class="app-footer-feedback">
            <div class="app-footer-copy">
              <strong>💬 反馈、纠错与联系：</strong>发现新闻错误、链接失效、App 使用故障，或想留言、提建议、推荐好康？欢迎直接在 GitHub 联系我：<a href="${n.repo_url}" target="_blank" rel="noopener noreferrer" style="color:var(--link);font-weight:700;">${repoLabel}</a>
            </div>
            <div class="app-footer-links">
              <a class="pill-btn primary" href="${n.feedback_url}" target="_blank" rel="noopener noreferrer">🚩 反馈 / 报错</a>
              <a class="pill-btn" href="${n.issues_url}" target="_blank" rel="noopener noreferrer">🐙 GitHub 留言区</a>
              <a class="pill-btn" href="${n.repo_url}" target="_blank" rel="noopener noreferrer">⭐ GitHub 仓库</a>
            </div>
          </div>
        `
        : `
          <div class="app-footer-schedule">
            <span aria-hidden="true">🕒</span>
            <div><strong>Daily Auto-Update Time:</strong> ${sched}</div>
          </div>
          <div class="app-footer-feedback">
            <div class="app-footer-copy">
              <strong>💬 Feedback, Issues &amp; Contact:</strong> Spot a mistake, broken link, app issue, or want to leave a comment, feedback, or deal tip? Reach out on GitHub anytime: <a href="${n.repo_url}" target="_blank" rel="noopener noreferrer" style="color:var(--link);font-weight:700;">${repoLabel}</a>
            </div>
            <div class="app-footer-links">
              <a class="pill-btn primary" href="${n.feedback_url}" target="_blank" rel="noopener noreferrer">🚩 Report / Feedback</a>
              <a class="pill-btn" href="${n.issues_url}" target="_blank" rel="noopener noreferrer">🐙 GitHub Issues</a>
              <a class="pill-btn" href="${n.repo_url}" target="_blank" rel="noopener noreferrer">⭐ GitHub Repo</a>
            </div>
          </div>
        `;
    }
  }

  async function initialBoot() {
    fetchNoticeConfig();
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
    if (!state.articles.length) return;
    const cur = state.currentDate;
    const compact = isMobileViewport();
    elDateSelect.innerHTML = state.articles
      .map((a) => {
        const label = compact ? a.date.slice(5) : `${a.short_badge} (${a.date.slice(0, 4)})`;
        return `<option value="${a.date}">${label}</option>`;
      })
      .join("");
    if (cur) elDateSelect.value = cur;
  }

  window.addEventListener("resize", () => populateDateSelector());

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
      elToastReload.textContent = state.lang === "zh" ? "阅读" : "Read";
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
    applyPreferences();
    elDateSelect.value = record.date;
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

      const storyLabel = lang === "zh" ? `${record.story_count} 条要闻` : `${record.story_count} Stories`;
      const readLabel = lang === "zh" ? `约 ${record.read_time_min} 分钟` : `~${record.read_time_min}m`;
      const schedTag =
        lang === "zh" ? "🕒 每日 7:30–7:45 更新 (MYT)" : "🕒 Daily ~7:30–7:45 AM MYT";
      const cacheTag = state.articleFromCache
        ? `<span class="meta-badge" style="border-color:#f59e0b;color:#d97706;">📦 ${
            lang === "zh" ? "离线缓存" : "Offline Copy"
          }</span>`
        : "";

      elMeta.innerHTML = `
        <span class="meta-badge">📅 ${record.date} (${record.weekday})</span>
        <span class="meta-badge">📰 ${storyLabel}</span>
        <span class="meta-badge">⏱ ${readLabel}</span>
        <span class="meta-badge">${schedTag}</span>
        ${cacheTag}
      `;

      buildDeskJumpBar(toc);
      wireInternalArticleLinks();
      elTopbar.classList.remove("topbar-hidden");
      window.scrollTo({ top: 0, behavior: "instant" });
    } catch (err) {
      elBody.innerHTML = `<p>⚠️ Unable to load ${mdUrl} (${err.message}). Check Wi-Fi and tap the top sync status dot.</p>`;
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
          .replace(/^第[零一二三]部分：/, "")
          .split(/\s+(?:—|&|\(|（)/)[0]
          .trim();
        if (shortText.length > 22) {
          shortText = shortText.slice(0, 20).replace(/\s+\S*$/, "") + "…";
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
  // AUDIO ENGINE: DEFAULT ZERO-DATA "YU-SHU" / DEVICE VOICE + OPTIONAL MP3
  // =========================================================================

  function scoreSystemVoice(v) {
    const n = `${v.name} ${v.voiceURI}`.toLowerCase();
    let s = 0;
    // Top priority default requested by user: Apple's natural "Yu-shu" (雨舒) voice!
    if (n.includes("yu-shu") || n.includes("yushu") || n.includes("雨舒")) s += 150;
    if (n.includes("siri")) s += 65;
    if (n.includes("natural") || n.includes("neural")) s += 55;
    if (n.includes("online")) s += 40;
    if (n.includes("premium") || n.includes("enhanced")) s += 35;
    if (n.includes("yunxi") || n.includes("xiaoxiao") || n.includes("andrew") || n.includes("ava")) s += 45;
    if (
      n.includes("tingting") ||
      n.includes("ting-ting") ||
      n.includes("meijia") ||
      n.includes("samantha") ||
      n.includes("daniel")
    ) {
      s += 20;
    }
    if (n.includes("google")) s += 18;
    if (n.includes("compact") || n.includes("espeak")) s -= 45;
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
    return ranked[0]; // Automatically picks Yu-shu on iPhone/iPad/Mac!
  }

  function setAudioBarOpen(isOpen) {
    elAudioBar.classList.toggle("open", isOpen);
    document.body.classList.toggle("audio-open", isOpen);
  }

  function setupMediaSession(record) {
    if (!("mediaSession" in navigator) || !record) return;
    const title = state.lang === "zh" ? record.title_zh : record.title_en;
    navigator.mediaSession.metadata = new MediaMetadata({
      title: `${record.date} · ${title}`,
      artist: "Daily · Malaysia & World",
      album: "Daily",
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

    setAudioBarOpen(true);
    const headline = state.lang === "zh" ? record.title_zh : record.title_en;
    elAudioTitle.textContent = `${record.date} · ${headline}`;

    // Default: Zero-data Online Device Voice (auto-picks Yu-shu on Apple devices!)
    if (state.preferredAudioEngine === "online") {
      elAudioEl.pause();
      startOnlineVoiceReader();
      return;
    }

    // Optional Studio MP3 mode
    const mp3Url = `./audio/${record.date}-${state.lang}.mp3`;
    stopOnlineVoiceReader();
    state.audioMode = "mp3";
    elAudioBadge.textContent = state.lang === "zh" ? "🎙 主播 MP3" : "🎙 Studio MP3";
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
      elAudioBadge.textContent = "⚠️ No TTS";
      elAudioTitle.textContent =
        state.lang === "zh" ? "当前浏览器不支持本地语音" : "Device speech synthesis unavailable";
      return;
    }
    state.audioMode = "tts";
    const chosen = getChosenVoiceForLang(state.lang);
    const shortName = chosen
      ? chosen.name.replace(/Microsoft |Apple |Google /g, "").split("(")[0].trim().slice(0, 14)
      : state.lang === "zh"
      ? "语音朗读"
      : "Voice";
    elAudioBadge.textContent = `🗣 ${shortName}`;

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
    elAudioTime.textContent = `${state.ttsIndex + 1}/${state.ttsBlocks.length}`;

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
    if (hideBar) setAudioBarOpen(false);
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
    elAudioTime.textContent = `${fmtDuration(elAudioEl.currentTime)}/${fmtDuration(elAudioEl.duration)}`;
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
  // UNIFIED SETTINGS DRAWER (AUTO THEME, YU-SHU VOICE, NOTIF, DEVICE INSTALL)
  // =========================================================================

  function populateVoiceDropdown() {
    const voices = getRankedVoicesForLang(state.lang);
    const saved = state.lang === "zh" ? state.selectedVoiceURI_zh : state.selectedVoiceURI_en;

    if (!voices.length) {
      elVoiceSelect.innerHTML = `<option value="">${
        state.lang === "zh" ? "系统默认语音" : "System Default Voice"
      }</option>`;
      return;
    }

    elVoiceSelect.innerHTML = voices
      .map((v, idx) => {
        const score = scoreSystemVoice(v);
        const isYushu = /yu-?shu|雨舒/i.test(`${v.name} ${v.voiceURI}`);
        const tag = isYushu
          ? "★ Recommended Default"
          : score >= 35
          ? "★ Natural/Enhanced"
          : v.localService
          ? "Device"
          : "Online";
        const isSel = saved ? v.voiceURI === saved : idx === 0;
        return `<option value="${v.voiceURI.replace(/"/g, "&quot;")}" ${
          isSel ? "selected" : ""
        }>${v.name} (${v.lang} · ${tag})</option>`;
      })
      .join("");
  }

  function renderNotificationSection() {
    const zh = state.lang === "zh";
    const n = getNoticeConfig();
    const platform = detectPlatform();
    const standalone = isStandalonePWA();

    if (elNotifScheduleBox) {
      elNotifScheduleBox.innerHTML = zh
        ? `🕒 <strong>每日自动推送：</strong>${n.schedule_zh}<br><span class="settings-hint">已接入 Cloudflare 云端推送（免费）：开启后即使关闭 App 或锁屏，新早报上线时也会自动弹出通知。</span>`
        : `🕒 <strong>Daily Auto-Push:</strong> ${n.schedule_en}<br><span class="settings-hint">Powered by Cloudflare Web Push: once enabled, your phone gets lock-screen alerts at 07:30 AM even when the app is closed.</span>`;
    }

    if (!("Notification" in window)) {
      if (platform === "ios" && !standalone) {
        elNotifTitle.textContent = zh ? "📱 添加到主屏幕后即可开启" : "📱 Add to Home Screen First";
        elNotifHint.textContent = zh
          ? "iOS 规定：将网页添加到主屏幕成为独立图标后，即可在此开启推送通知。"
          : "On iPhone/iPad, add Daily to your Home Screen below to unlock push alerts.";
      } else {
        elNotifTitle.textContent = zh ? "当前浏览器不支持系统通知" : "Browser notifications unavailable";
        elNotifHint.textContent = zh
          ? "顶部 🟢 状态点仍会在每次打开时自动检测新早报。"
          : "The top 🟢 sync dot still checks automatically whenever you open Daily.";
      }
      elBtnEnableNotif.style.display = "none";
      elBtnTestNotif.style.display = "none";
      if (elBtnDisableNotif) elBtnDisableNotif.style.display = "none";
      return;
    }

    const perm = Notification.permission;
    const optedOut = localStorage.getItem("daily_push_opted_out") === "1";
    const cloudSynced = !optedOut && Boolean(activePushSubscription || localStorage.getItem("daily_push_cloud_synced") === "1");
    if (perm === "granted" && optedOut) {
      elNotifTitle.textContent = zh ? "🔕 云端锁屏推送已关闭" : "🔕 Cloud Push Paused";
      elNotifHint.textContent = zh
        ? "您已退订本设备的云端推送，随时可点击「开启」重新订阅。"
        : "Unsubscribed on this device. Tap Enable anytime to turn morning alerts back on.";
      elBtnEnableNotif.style.display = "inline-flex";
      elBtnEnableNotif.textContent = zh ? "🔔 开启" : "🔔 Enable";
      elBtnTestNotif.style.display = "none";
      if (elBtnDisableNotif) elBtnDisableNotif.style.display = "none";
    } else if (perm === "granted") {
      elNotifTitle.textContent = cloudSynced
        ? zh
          ? "✅ 云端锁屏推送已开启"
          : "✅ Cloud Lock-Screen Push Enabled"
        : zh
        ? "⏳ 正在连接云端推送..."
        : "⏳ Connecting Cloud Push...";
      elNotifHint.textContent = zh
        ? "点击「测试」后可立即锁屏，5 秒后手机将收到真实云端推送提醒；点「关闭」可随时退订。"
        : "Tap Test and lock your phone (arrives in 5s), or tap Off anytime to unsubscribe.";
      elBtnEnableNotif.style.display = cloudSynced ? "none" : "inline-flex";
      elBtnEnableNotif.textContent = zh ? "🔄 绑定推送" : "🔄 Link Push";
      elBtnTestNotif.style.display = "inline-flex";
      elBtnTestNotif.textContent = zh ? "📨 测试 (5s)" : "📨 Test (5s)";
      if (elBtnDisableNotif) {
        elBtnDisableNotif.style.display = "inline-flex";
        elBtnDisableNotif.textContent = zh ? "🔕 关闭" : "🔕 Off";
      }
      if (!activePushSubscription) {
        ensureCloudPushSubscribed(false)
          .then((sub) => {
            if (sub && elSettingsModal.classList.contains("open")) renderNotificationSection();
          })
          .catch(() => {});
      }
    } else if (perm === "denied") {
      elNotifTitle.textContent = zh ? "🚫 通知已被浏览器拦截" : "🚫 Notifications Blocked";
      elNotifHint.textContent = zh
        ? "如需恢复，请在浏览器网站设置中允许通知权限。"
        : "Allow Notifications in your browser's site settings to re-enable.";
      elBtnEnableNotif.style.display = "none";
      elBtnTestNotif.style.display = "none";
      if (elBtnDisableNotif) elBtnDisableNotif.style.display = "none";
    } else {
      elNotifTitle.textContent = zh ? "🔕 更新通知未开启" : "🔕 Update Alerts Off";
      elNotifHint.textContent = zh
        ? "独立开启后，新早报发布时自动通知。"
        : "Enable alerts independently here for new daily editions.";
      elBtnEnableNotif.style.display = "inline-flex";
      elBtnEnableNotif.textContent = zh ? "🔔 开启" : "🔔 Enable";
      elBtnTestNotif.style.display = "none";
      if (elBtnDisableNotif) elBtnDisableNotif.style.display = "none";
    }
  }

  function renderDeviceInstallCard() {
    const zh = state.lang === "zh";
    const platform = detectPlatform();
    const standalone = isStandalonePWA();

    if (standalone) {
      elInstallCard.innerHTML = zh
        ? `<strong>✅ 已作为独立 App 运行中</strong><br><span class="settings-hint">每次 GitHub 更新早报后打开即自动同步，无需重新安装。</span>`
        : `<strong>✅ Running as Installed App</strong><br><span class="settings-hint">New GitHub editions sync automatically whenever you open the app.</span>`;
      return;
    }

    if (state.deferredInstallPrompt) {
      elInstallCard.innerHTML = `
        <div style="display:flex;align-items:center;justify-content:space-between;gap:10px;">
          <div>
            <strong>${zh ? "📲 一键安装 Daily 应用" : "📲 Install Daily App"}</strong>
            <div class="settings-hint">${zh ? "全屏无遮挡阅读，自动深浅色与离线缓存。" : "Full-screen reading, auto dark mode & offline access."}</div>
          </div>
          <button id="btn-trigger-install" class="pill-btn primary" type="button">${zh ? "安装" : "Install"}</button>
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
        ? `<strong>📱 iPhone / iPad 安装步骤：</strong>
           <ol style="margin:6px 0 0;padding-left:18px;">
             <li>点击 Safari 底部的 <strong>分享按钮 (↑)</strong></li>
             <li>下滑点击 <strong>“添加到主屏幕” (Add to Home Screen)</strong> → <strong>添加</strong></li>
           </ol>`
        : `<strong>📱 iPhone / iPad (Safari):</strong>
           <ol style="margin:6px 0 0;padding-left:18px;">
             <li>Tap <strong>Share (↑)</strong> in Safari's bar</li>
             <li>Tap <strong>"Add to Home Screen"</strong> → <strong>Add</strong></li>
           </ol>`;
    } else if (platform === "android") {
      elInstallCard.innerHTML = zh
        ? `<strong>📱 Android 安装步骤：</strong><br>点击浏览器右上角 <strong>⋮ 菜单</strong> → 选择 <strong>“安装应用”</strong> 或 <strong>“添加到主屏幕”</strong>。`
        : `<strong>📱 Android:</strong><br>Tap browser <strong>⋮ menu</strong> → <strong>"Install app"</strong> or <strong>"Add to Home screen"</strong>.`;
    } else {
      elInstallCard.innerHTML = zh
        ? `<strong>💻 电脑桌面端：</strong><br>点击浏览器地址栏右侧的 <strong>安装图标 (⊕)</strong>（Safari 点“文件 → 添加到程序坞”）。`
        : `<strong>💻 Desktop (Mac / Windows / Linux):</strong><br>Click the <strong>Install icon</strong> in your browser's address bar (Safari: <em>File → Add to Dock</em>).`;
    }
  }

  function renderFeedbackSection() {
    if (!elSettingsFeedbackCard) return;
    const zh = state.lang === "zh";
    const n = getNoticeConfig();
    const isDismissed = (localStorage.getItem("daily_notice_dismissed_id") || "") === n.id;
    const repoLabel = n.repo_url.replace(/^https?:\/\//, "");

    elSettingsFeedbackCard.innerHTML = zh
      ? `
        <strong>发现错误、遇到问题或有建议？</strong>
        <div class="settings-hint" style="margin-top:3px;">
          无论是内容纠错、App 故障、留言评论、功能建议还是好康投稿，都欢迎到 GitHub 联系我（<a href="${n.repo_url}" target="_blank" rel="noopener noreferrer" style="color:var(--link);font-weight:700;">${repoLabel}</a>，需登录免费 GitHub 账号）。
        </div>
        <div class="feedback-btn-row">
          <a class="pill-btn primary" href="${n.feedback_url}" target="_blank" rel="noopener noreferrer">🚩 前往 GitHub 反馈 / 报错</a>
          <a class="pill-btn" href="${n.issues_url}" target="_blank" rel="noopener noreferrer">🐙 查看所有留言</a>
          <a class="pill-btn" href="${n.repo_url}" target="_blank" rel="noopener noreferrer">⭐ GitHub 仓库</a>
          ${isDismissed ? '<button id="btn-reshow-notice" class="pill-btn" type="button">📢 重新显示顶部公告</button>' : ""}
        </div>
      `
      : `
        <strong>Spot a mistake, issue, or have feedback?</strong>
        <div class="settings-hint" style="margin-top:3px;">
          Report factual errors, app bugs, leave comments/suggestions, or share tips directly on GitHub (<a href="${n.repo_url}" target="_blank" rel="noopener noreferrer" style="color:var(--link);font-weight:700;">${repoLabel}</a> · requires a free GitHub account).
        </div>
        <div class="feedback-btn-row">
          <a class="pill-btn primary" href="${n.feedback_url}" target="_blank" rel="noopener noreferrer">🚩 Contact / Report on GitHub</a>
          <a class="pill-btn" href="${n.issues_url}" target="_blank" rel="noopener noreferrer">🐙 View Issues</a>
          <a class="pill-btn" href="${n.repo_url}" target="_blank" rel="noopener noreferrer">⭐ GitHub Repo</a>
          ${isDismissed ? '<button id="btn-reshow-notice" class="pill-btn" type="button">📢 Show Top Notice Again</button>' : ""}
        </div>
      `;

    const reshowBtn = document.getElementById("btn-reshow-notice");
    if (reshowBtn) {
      reshowBtn.addEventListener("click", () => {
        localStorage.removeItem("daily_notice_dismissed_id");
        renderNoticeAndFooter();
        renderFeedbackSection();
      });
    }
  }

  function renderSettingsUI() {
    const zh = state.lang === "zh";
    document.getElementById("settings-heading").textContent = zh
      ? "⚙️ 设置 · 外观、音色与通知"
      : "⚙️ Settings · Theme, Voice & Alerts";
    document.getElementById("lbl-sec-display").textContent = zh ? "🎨 外观与字号" : "🎨 Appearance & Reading";
    document.getElementById("lbl-theme").textContent = zh
      ? "主题模式（默认自动跟随手机/电脑深浅色）"
      : "Theme (Default: Auto Follow Device)";
    elSetThemeSystem.textContent = zh ? "🖥 跟随系统" : "🖥 Auto";
    elSetThemeLight.textContent = zh ? "☀️ 浅色" : "☀️ Light";
    elSetThemeDark.textContent = zh ? "🌙 深色" : "🌙 Dark";
    elSetThemeSystem.classList.toggle("active", state.themeMode === "system");
    elSetThemeLight.classList.toggle("active", state.themeMode === "light");
    elSetThemeDark.classList.toggle("active", state.themeMode === "dark");

    document.getElementById("lbl-font").textContent = zh ? "字体大小" : "Font Size";
    document.getElementById("lbl-archive-row").textContent = zh ? "历史早报目录" : "Past Editions";
    document.getElementById("btn-open-archive-in-settings").textContent = zh ? "📂 查看往期" : "📂 Archive";

    document.getElementById("lbl-sec-audio").textContent = zh ? "🎧 语音朗读与音色" : "🎧 Voice & Audio";
    document.getElementById("lbl-voice-select").textContent = zh
      ? "自选音色（默认优先 Yu-shu）"
      : "Voice Style (Zero-Data Reader)";
    document.getElementById("btn-preview-voice").textContent = zh ? "🔊 试听" : "🔊 Preview";

    elSetAudioOnline.textContent = zh ? "🗣 设备音色 (默认·零流量)" : "🗣 Device Voice (Default · 0 MB)";
    elSetAudioStudio.textContent = zh ? "🎙 云端 MP3" : "🎙 Studio MP3";
    elSetAudioOnline.classList.toggle("active", state.preferredAudioEngine === "online");
    elSetAudioStudio.classList.toggle("active", state.preferredAudioEngine === "studio");

    elAudioModeDesc.textContent =
      state.preferredAudioEngine === "online"
        ? zh
          ? "✨ 默认零流量模式：优先使用 Yu-shu 等自然音色逐段朗读并高亮正文，也可随时切换上方任意音色。"
          : "✨ Default 0-MB mode: speaks live with paragraph highlighting using your chosen device voice above."
        : zh
        ? "✨ 云端预生成 MP3 主播音频（若该期未生成 MP3 将自动无缝切回上方自选音色）。"
        : "✨ Streams cloud neural MP3 when available (automatically falls back to your chosen voice above).";

    populateVoiceDropdown();

    document.getElementById("lbl-sec-notif").textContent = zh ? "🔔 更新通知提醒" : "🔔 Update Notifications";
    renderNotificationSection();

    document.getElementById("lbl-sec-feedback").textContent = zh ? "💬 反馈、报错与联系" : "💬 Feedback, Issues & Contact";
    renderFeedbackSection();

    document.getElementById("lbl-sec-install").textContent = zh ? "📲 安装到主屏幕 / 桌面" : "📲 Install App";
    renderDeviceInstallCard();
  }

  function openSettingsModal() {
    renderSettingsUI();
    elSettingsModal.classList.add("open");
  }

  elBtnSettings.addEventListener("click", openSettingsModal);
  document.getElementById("close-settings").addEventListener("click", () => elSettingsModal.classList.remove("open"));

  function setThemeMode(mode) {
    state.themeMode = mode;
    localStorage.setItem("daily_theme_mode", mode);
    applyPreferences();
  }

  elSetThemeSystem.addEventListener("click", () => setThemeMode("system"));
  elSetThemeLight.addEventListener("click", () => setThemeMode("light"));
  elSetThemeDark.addEventListener("click", () => setThemeMode("dark"));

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

  elSetAudioOnline.addEventListener("click", () => {
    state.preferredAudioEngine = "online";
    localStorage.setItem("daily_audio_engine_v2", "online");
    renderSettingsUI();
    if (elAudioBar.classList.contains("open")) startListening();
  });

  elSetAudioStudio.addEventListener("click", () => {
    state.preferredAudioEngine = "studio";
    localStorage.setItem("daily_audio_engine_v2", "studio");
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
    state.preferredAudioEngine = "online";
    localStorage.setItem("daily_audio_engine_v2", "online");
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
    const zh = state.lang === "zh";
    elBtnEnableNotif.disabled = true;
    elNotifHint.textContent = zh ? "正在注册云端推送..." : "Subscribing to Cloudflare Web Push...";
    try {
      const sub = await ensureCloudPushSubscribed(true);
      if (!sub && Notification.permission === "granted") {
        elNotifHint.textContent = zh
          ? "已允许浏览器通知，但当前环境不支持后台 PushManager（iPhone 请先添加到主屏幕）。"
          : "Permission granted, but background PushManager is unavailable here (on iOS, add to Home Screen first).";
      }
    } catch (err) {
      elNotifHint.textContent = zh
        ? `云端推送绑定失败：${err.message || err}`
        : `Cloud push setup failed: ${err.message || err}`;
    } finally {
      elBtnEnableNotif.disabled = false;
      renderNotificationSection();
    }
  });

  elBtnTestNotif.addEventListener("click", async () => {
    const zh = state.lang === "zh";
    elBtnTestNotif.disabled = true;
    try {
      const sub = await ensureCloudPushSubscribed(false);
      if (sub) {
        await pushApiFetch("/test", {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({
            subscription: sub.toJSON ? sub.toJSON() : sub,
            lang: state.lang,
            delay_ms: 5000,
          }),
        });
        elNotifHint.textContent = zh
          ? "🚀 已发送真实云端推送！请现在锁屏或退回主屏幕，5 秒后手机将弹出提醒！"
          : "🚀 Real cloud push scheduled! Lock your phone now — it will buzz in 5 seconds!";
      } else {
        const latest = state.articles[0] || { short_badge: "Today" };
        notifyUser(
          latest,
          zh
            ? "本地通知正常！（iPhone 如需锁屏推送请从主屏幕图标打开）"
            : "Local notification works! (Open from Home Screen icon on iPhone for lock-screen push.)"
        );
      }
    } catch (err) {
      elNotifHint.textContent = zh
        ? `测试推送失败：${err.message || err}`
        : `Test push failed: ${err.message || err}`;
    } finally {
      setTimeout(() => {
        elBtnTestNotif.disabled = false;
      }, 3000);
    }
  });

  if (elBtnDisableNotif) {
    elBtnDisableNotif.addEventListener("click", async () => {
      const zh = state.lang === "zh";
      elBtnDisableNotif.disabled = true;
      elNotifHint.textContent = zh ? "正在关闭并退订云端推送..." : "Unsubscribing from cloud push...";
      try {
        await disableCloudPush();
      } finally {
        elBtnDisableNotif.disabled = false;
        renderNotificationSection();
      }
    });
  }

  // =========================================================================
  // SYNC MODAL, ARCHIVE MODAL, SEARCH & SMART SCROLL AUTO-HIDE HEADER
  // =========================================================================

  function openSyncModal() {
    const latest = state.articles[0];
    const n = getNoticeConfig();
    const serverStamp = state.manifest ? state.manifest.updated_at : "Unknown";
    const isLive = state.syncStatus === "live" && !state.articleFromCache;

    if (state.lang === "zh") {
      elSyncDetails.innerHTML = `
        <p style="margin-top:0;"><strong>当前连接状态：</strong> ${
          isLive
            ? '<span style="color:#10b981;font-weight:800;">🟢 实时在线 · 已与 GitHub 同步最新内容</span>'
            : '<span style="color:#f59e0b;font-weight:800;">🟠 网络异常或离线 · 当前显示设备缓存副本</span>'
        }</p>
        <ul style="padding-left:18px;">
          <li><strong>每日更新时间：</strong> ${n.schedule_zh}</li>
          <li><strong>应用版本：</strong> v${APP_VERSION}${state.pendingAppUpdate ? ' <span style="color:#f59e0b;font-weight:700;">（有新版本可用）</span>' : ""}</li>
          <li><strong>服务器最新一期：</strong> ${latest ? `${latest.date}（${latest.title_zh}）` : "--"}</li>
          <li><strong>GitHub 发布时间：</strong> ${serverStamp}</li>
          <li><strong>最后联网校验：</strong> ${state.lastVerifiedAt ? state.lastVerifiedAt.toLocaleString() : "尚未联网"}</li>
          ${state.lastSyncError ? `<li style="color:#ef4444;"><strong>网络错误：</strong> ${state.lastSyncError}</li>` : ""}
        </ul>
        <p style="margin:10px 0 0;font-size:0.82rem;color:var(--ink-muted);">
          遇到无法更新或内容问题？<a href="${n.feedback_url}" target="_blank" rel="noopener noreferrer" style="color:var(--link);font-weight:700;">前往 GitHub 反馈 / 报错 ↗</a> · <a href="${n.repo_url}" target="_blank" rel="noopener noreferrer" style="color:var(--link);font-weight:700;">github.com/zwyco/Daily ↗</a>
        </p>
      `;
    } else {
      elSyncDetails.innerHTML = `
        <p style="margin-top:0;"><strong>Connection Status:</strong> ${
          isLive
            ? '<span style="color:#10b981;font-weight:800;">🟢 Live Online · Verified Up-to-Date With GitHub</span>'
            : '<span style="color:#f59e0b;font-weight:800;">🟠 Wi-Fi / Network Error · Showing Offline Cached Copy</span>'
        }</p>
        <ul style="padding-left:18px;">
          <li><strong>Daily Update Schedule:</strong> ${n.schedule_en}</li>
          <li><strong>App Version:</strong> v${APP_VERSION}${state.pendingAppUpdate ? ' <span style="color:#f59e0b;font-weight:700;">(Update available)</span>' : ""}</li>
          <li><strong>Latest Edition:</strong> ${latest ? `${latest.date} (${latest.title_en})` : "--"}</li>
          <li><strong>GitHub Timestamp:</strong> ${serverStamp}</li>
          <li><strong>Last Live Check:</strong> ${state.lastVerifiedAt ? state.lastVerifiedAt.toLocaleString() : "Not connected yet"}</li>
          ${state.lastSyncError ? `<li style="color:#ef4444;"><strong>Network Error:</strong> ${state.lastSyncError}</li>` : ""}
        </ul>
        <p style="margin:10px 0 0;font-size:0.82rem;color:var(--ink-muted);">
          Having sync issues or spotted a mistake? <a href="${n.feedback_url}" target="_blank" rel="noopener noreferrer" style="color:var(--link);font-weight:700;">Report / Contact on GitHub ↗</a> · <a href="${n.repo_url}" target="_blank" rel="noopener noreferrer" style="color:var(--link);font-weight:700;">github.com/zwyco/Daily ↗</a>
        </p>
      `;
    }
    elSyncModal.classList.add("open");
  }

  elSyncBadge.addEventListener("click", openSyncModal);
  document.getElementById("close-sync").addEventListener("click", () => elSyncModal.classList.remove("open"));
  document.getElementById("force-sync-btn").addEventListener("click", async () => {
    fetchNoticeConfig();
    const ok = await verifyLiveCatalog(true);
    if (ok && state.currentDate) {
      await loadEdition(state.articles[0].date, state.lang);
    }
    openSyncModal();
  });

  elToastReload.addEventListener("click", async () => {
    elToast.classList.remove("show");
    if (state.pendingAppUpdate) {
      await applyAppUpdateNow();
      return;
    }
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
    elSearchCount.textContent = count ? `${count}` : "0";
    const first = elBody.querySelector("mark.hl");
    if (first) first.scrollIntoView({ behavior: "smooth", block: "center" });
  }

  elBtnZh.addEventListener("click", () => {
    loadEdition(state.currentDate, "zh");
    if (activePushSubscription) syncPushSubscriptionToCloud(activePushSubscription, "zh").catch(() => {});
  });
  elBtnEn.addEventListener("click", () => {
    loadEdition(state.currentDate, "en");
    if (activePushSubscription) syncPushSubscriptionToCloud(activePushSubscription, "en").catch(() => {});
  });
  elDateSelect.addEventListener("change", (e) => loadEdition(e.target.value, state.lang));

  elBtnSearch.addEventListener("click", () => {
    elTopbar.classList.remove("topbar-hidden");
    elSearchDrawer.classList.toggle("open");
    if (elSearchDrawer.classList.contains("open")) {
      elSearchInput.focus();
    } else {
      elSearchInput.value = "";
      runSearch("");
    }
  });

  document.getElementById("search-close").addEventListener("click", () => {
    elSearchDrawer.classList.remove("open");
    elSearchInput.value = "";
    runSearch("");
  });

  elSearchInput.addEventListener("input", (e) => runSearch(e.target.value));
  document.getElementById("btn-archive").addEventListener("click", openArchiveModal);
  document.getElementById("close-archive").addEventListener("click", () => elArchiveModal.classList.remove("open"));
  document.getElementById("toast-close").addEventListener("click", () => elToast.classList.remove("show"));
  if (elNoticeDismiss) {
    elNoticeDismiss.addEventListener("click", () => {
      const n = getNoticeConfig();
      localStorage.setItem("daily_notice_dismissed_id", n.id);
      renderNoticeAndFooter();
      if (elSettingsModal && elSettingsModal.classList.contains("open")) {
        renderFeedbackSection();
      }
    });
  }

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
    if (document.visibilityState === "visible") {
      verifyLiveCatalog(true);
      fetchNoticeConfig();
    }
  });
  window.addEventListener("online", () => {
    verifyLiveCatalog(true);
    fetchNoticeConfig();
  });
  window.addEventListener("offline", () => {
    state.syncStatus = "offline";
    state.lastSyncError = "Device Wi-Fi / mobile data disconnected";
    renderSyncBadge();
  });
  setInterval(() => {
    if (document.visibilityState === "visible") {
      verifyLiveCatalog(true);
      fetchNoticeConfig();
    }
  }, 5 * 60 * 1000);

  // Smart Auto-Hiding Header: hides smoothly when scrolling down to read, reveals immediately on scroll up!
  let lastScrollY = window.scrollY;
  window.addEventListener(
    "scroll",
    () => {
      const curY = Math.max(0, window.scrollY);
      const docH = document.documentElement.scrollHeight - window.innerHeight;
      const pct = docH > 0 ? Math.min(100, (curY / docH) * 100) : 0;
      elProgress.style.width = `${pct}%`;

      const delta = curY - lastScrollY;
      if (curY < 70 || elSearchDrawer.classList.contains("open")) {
        elTopbar.classList.remove("topbar-hidden");
      } else if (delta > 9) {
        elTopbar.classList.add("topbar-hidden");
      } else if (delta < -7) {
        elTopbar.classList.remove("topbar-hidden");
      }
      lastScrollY = curY;
    },
    { passive: true }
  );

  if ("serviceWorker" in navigator) {
    const hadController = Boolean(navigator.serviceWorker.controller);
    window.addEventListener("load", () => {
      navigator.serviceWorker
        .register("./sw.js", { updateViaCache: "none" })
        .then((reg) => {
          swRegistration = reg;
          reg.update().catch(() => {});
          if ("Notification" in window && Notification.permission === "granted") {
            ensureCloudPushSubscribed(false).catch(() => {});
          }
        })
        .catch(() => {});
    });
    document.addEventListener("visibilitychange", () => {
      if (document.visibilityState === "visible" && swRegistration) {
        swRegistration.update().catch(() => {});
      }
    });
    navigator.serviceWorker.addEventListener("controllerchange", () => {
      if (hadController && !sessionStorage.getItem("daily_sw_reloaded_v10")) {
        sessionStorage.setItem("daily_sw_reloaded_v10", "1");
        window.location.reload();
      }
    });
  }

  applyPreferences();
  initialBoot();
})();
