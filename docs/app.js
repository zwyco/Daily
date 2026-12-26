/**
 * docs/app.js
 * Main Controller for MalaysianNews PWA.
 *
 * How it works (Beginner Overview):
 * 1. Fetches `./index.json` (auto-built whenever you add new Markdown articles).
 * 2. Checks if a brand-new daily edition arrived since your last visit -> shows update alert!
 * 3. Fetches the selected Markdown file (`./YYYY-MM-DD-zh.md` or `-en.md`) and renders it.
 * 4. Auto-builds the horizontal Desk Jump Bar so readers tap straight to any newspaper section.
 * 5. Registers `./sw.js` Service Worker so the app installs to Home Screen & works offline!
 */

(function () {
  "use strict";

  const state = {
    manifest: null,
    articles: [],
    currentDate: null,
    lang: localStorage.getItem("mynews_lang") || (navigator.language.startsWith("zh") ? "zh" : "en"),
    theme:
      localStorage.getItem("mynews_theme") ||
      (window.matchMedia("(prefers-color-scheme: dark)").matches ? "dark" : "light"),
    fontScale: parseFloat(localStorage.getItem("mynews_font") || "16.5"),
    deferredInstallPrompt: null,
    rawRenderedHtml: "",
  };

  // DOM References
  const elBody = document.getElementById("article-body");
  const elMeta = document.getElementById("meta-strip");
  const elDeskNav = document.getElementById("desk-nav");
  const elDateSelect = document.getElementById("date-select");
  const elBtnZh = document.getElementById("btn-zh");
  const elBtnEn = document.getElementById("btn-en");
  const elBtnTheme = document.getElementById("btn-theme");
  const elBtnSearch = document.getElementById("btn-search");
  const elSearchDrawer = document.getElementById("search-drawer");
  const elSearchInput = document.getElementById("search-input");
  const elSearchCount = document.getElementById("search-count");
  const elToast = document.getElementById("update-toast");
  const elToastText = document.getElementById("toast-text");
  const elProgress = document.getElementById("progress-bar");
  const elArchiveModal = document.getElementById("archive-modal");
  const elArchiveList = document.getElementById("archive-list");
  const elInstallModal = document.getElementById("install-modal");

  function applyPreferences() {
    document.documentElement.setAttribute("data-theme", state.theme);
    document.documentElement.style.setProperty("--base-font", `${state.fontScale}px`);
    elBtnTheme.textContent = state.theme === "dark" ? "☀️" : "🌙";
    elBtnZh.classList.toggle("active", state.lang === "zh");
    elBtnEn.classList.toggle("active", state.lang === "en");
  }

  /**
   * Converts repo-relative path ("docs/2026-12-26-zh.md") to web-root path ("./2026-12-26-zh.md")
   * so it works identically on localhost, zwyco.github.io/MalaysianNews/, AND news.zwyco.com!
   */
  function toWebPath(repoPath) {
    return "./" + String(repoPath || "").replace(/^docs\//, "");
  }

  async function loadCatalog() {
    try {
      const bust = navigator.onLine ? `?t=${Date.now()}` : "";
      const resp = await fetch(`./index.json${bust}`);
      if (!resp.ok) throw new Error(`HTTP ${resp.status}`);
      const data = await resp.json();
      state.manifest = data;
      state.articles = data.articles || [];

      populateDateSelector();
      checkNewEditionAlert();

      // Check URL hash (e.g. #2026-12-26-zh) or load latest edition
      const hashMatch = location.hash.match(/^#(\d{4}-\d{2}-\d{2})-(en|zh)$/);
      if (hashMatch) {
        state.currentDate = hashMatch[1];
        state.lang = hashMatch[2];
      } else if (state.articles.length > 0) {
        state.currentDate = state.articles[0].date;
      }

      applyPreferences();
      if (state.currentDate) {
        await loadEdition(state.currentDate, state.lang);
      }
    } catch (err) {
      elBody.innerHTML = `<p>Unable to load newspaper catalog (${err.message}). Check your connection and refresh.</p>`;
    }
  }

  function populateDateSelector() {
    elDateSelect.innerHTML = state.articles
      .map((a) => `<option value="${a.date}">${a.short_badge} (${a.date.slice(0, 4)})</option>`)
      .join("");
  }

  /**
   * Detects when a newer daily edition has been pushed to GitHub since the user's last visit,
   * displays an in-app banner, and fires a browser notification if enabled!
   */
  function checkNewEditionAlert() {
    if (!state.articles.length) return;
    const latest = state.articles[0];
    const prevSeen = localStorage.getItem("mynews_last_seen_date");

    if (prevSeen && prevSeen !== latest.date) {
      const headline = state.lang === "zh" ? latest.title_zh : latest.title_en;
      elToastText.textContent =
        state.lang === "zh"
          ? `🔴 最新日报已更新（${latest.date}）：${headline}`
          : `🔴 New Daily Edition Out (${latest.date}): ${headline}`;
      elToast.classList.add("show");

      if ("Notification" in window && Notification.permission === "granted") {
        try {
          new Notification(`🇲🇾 MalaysianNews (${latest.short_badge})`, {
            body: headline,
            icon: "./icons/icon-192.png",
          });
        } catch (_) {}
      }
    }
    localStorage.setItem("mynews_last_seen_date", latest.date);
  }

  async function loadEdition(dateStr, lang) {
    const record = state.articles.find((a) => a.date === dateStr) || state.articles[0];
    if (!record) return;

    state.currentDate = record.date;
    state.lang = lang;
    localStorage.setItem("mynews_lang", lang);
    elDateSelect.value = record.date;
    applyPreferences();
    history.replaceState(null, "", `#${record.date}-${lang}`);

    elBody.innerHTML = `<p style="color:var(--ink-muted)">Loading ${record.date} (${lang.toUpperCase()})...</p>`;

    const mdUrl = toWebPath(record.paths[lang] || record.paths.en);
    const resp = await fetch(mdUrl);
    if (!resp.ok) {
      elBody.innerHTML = `<p>Could not load article file: ${mdUrl}</p>`;
      return;
    }
    const rawMd = await resp.text();
    const { meta, html, toc } = window.MYNewsMarkdown.renderNewspaperMarkdown(rawMd);

    state.rawRenderedHtml = html;
    elBody.innerHTML = html;
    document.title = `${meta.title || record.title_en} — MalaysianNews`;

    // Render top metadata badges
    const storyLabel = lang === "zh" ? `${record.story_count} 条海内外要闻` : `${record.story_count} Stories`;
    const readLabel =
      lang === "zh" ? `约 ${record.read_time_min} 分钟通览` : `~${record.read_time_min} min full scan`;
    elMeta.innerHTML = `
      <span class="meta-badge">📅 ${record.date} (${record.weekday})</span>
      <span class="meta-badge">📰 ${storyLabel}</span>
      <span class="meta-badge">⏱ ${readLabel}</span>
    `;

    buildDeskJumpBar(toc);
    wireInternalArticleLinks();
    window.scrollTo({ top: 0, behavior: "instant" });
  }

  /**
   * Builds the sticky horizontal pill bar from all `##` and `### Desk` headings.
   */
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

  function openArchiveModal() {
    elArchiveList.innerHTML = state.articles
      .map((a) => {
        const t = state.lang === "zh" ? a.title_zh : a.title_en;
        const s = state.lang === "zh" ? a.summary_zh : a.summary_en;
        return `
          <div class="archive-item" data-date="${a.date}">
            <div style="font-weight:800;margin-bottom:4px;"><code>${a.short_badge}</code> · ${t}</div>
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

  // Live Keyword Highlight Search inside current newspaper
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

  // Event Listeners
  elBtnZh.addEventListener("click", () => loadEdition(state.currentDate, "zh"));
  elBtnEn.addEventListener("click", () => loadEdition(state.currentDate, "en"));
  elDateSelect.addEventListener("change", (e) => loadEdition(e.target.value, state.lang));

  elBtnTheme.addEventListener("click", () => {
    state.theme = state.theme === "dark" ? "light" : "dark";
    localStorage.setItem("mynews_theme", state.theme);
    applyPreferences();
  });

  document.getElementById("btn-font-up").addEventListener("click", () => {
    state.fontScale = Math.min(21, state.fontScale + 1);
    localStorage.setItem("mynews_font", String(state.fontScale));
    applyPreferences();
  });

  document.getElementById("btn-font-down").addEventListener("click", () => {
    state.fontScale = Math.max(14, state.fontScale - 1);
    localStorage.setItem("mynews_font", String(state.fontScale));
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

  // PWA Install & Update Notification Button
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

  // Reading Progress Bar
  window.addEventListener("scroll", () => {
    const docH = document.documentElement.scrollHeight - window.innerHeight;
    const pct = docH > 0 ? Math.min(100, (window.scrollY / docH) * 100) : 0;
    elProgress.style.width = `${pct}%`;
  });

  // Register Offline & Auto-Update Service Worker
  if ("serviceWorker" in navigator) {
    window.addEventListener("load", () => {
      navigator.serviceWorker.register("./sw.js").catch(() => {});
    });
  }

  applyPreferences();
  loadCatalog();
})();
