/**
 * docs/markdown.js
 * Zero-dependency Markdown + GitHub Callouts + GFM Table Renderer for MalaysianNews PWA.
 *
 * Beginner Note:
 * Why write this ourselves (~190 lines) instead of loading big external libraries?
 * 1. Zero third-party scripts that might break or change years from now.
 * 2. Tailored specifically for our newspaper's GitHub callouts (> [!TIP]), tables,
 *    numbered stories (1..41), and instant in-app language switching!
 */

(function (global) {
  "use strict";

  function escapeHtml(str) {
    return String(str || "")
      .replace(/&/g, "&amp;")
      .replace(/</g, "&lt;")
      .replace(/>/g, "&gt;")
      .replace(/"/g, "&quot;");
  }

  /**
   * Splits YAML frontmatter (`--- ... ---`) from the Markdown body.
   */
  function parseFrontmatter(raw) {
    const meta = {};
    let body = raw || "";
    if (body.startsWith("---\n")) {
      const end = body.indexOf("\n---\n", 4);
      if (end !== -1) {
        const yaml = body.slice(4, end);
        body = body.slice(end + 5);
        yaml.split("\n").forEach((line) => {
          const idx = line.indexOf(":");
          if (idx > 0 && !line.trim().startsWith("#")) {
            const key = line.slice(0, idx).trim();
            let val = line.slice(idx + 1).trim();
            if (val.startsWith("[") && val.endsWith("]")) {
              meta[key] = val
                .slice(1, -1)
                .split(",")
                .map((s) => s.trim().replace(/^["']|["']$/g, ""))
                .filter(Boolean);
            } else {
              meta[key] = val.replace(/^["']|["']$/g, "");
            }
          }
        });
      }
    }
    return { meta, body };
  }

  /**
   * Converts inline Markdown (**bold**, *italic*, ![img](url), [link](url), <br>, <sub>).
   */
  function renderInline(rawText) {
    if (!rawText) return "";
    const tokens = [];
    const stash = (html) => {
      const id = `@@TOK_${tokens.length}@@`;
      tokens.push(html);
      return id;
    };

    let s = String(rawText).replace(/\\\$/g, "$");

    // 1. Preserve inline images ![alt](url) before escaping
    s = s.replace(/!\[([^\]]*)\]\(([^)\s]+)\)/g, (_, alt, url) => {
      return stash(
        `<img class="inline-photo" src="${escapeHtml(url)}" alt="${escapeHtml(alt)}" loading="lazy">`
      );
    });

    // 2. Preserve Markdown links [label](url) (allowing **bold** inside labels)
    s = s.replace(/\[([^\]]+)\]\(([^)\s]+)\)/g, (_, label, url) => {
      const cleanUrl = url.trim();
      const renderedLabel = escapeHtml(label)
        .replace(/\*\*(.+?)\*\*/g, "<strong>$1</strong>")
        .replace(/\*(.+?)\*/g, "<em>$1</em>");

      // Sibling language link (e.g. 2026-12-26-zh.md or ./2026-12-26-zh.md) -> switch inside PWA!
      const sibMatch = cleanUrl.match(/^(?:\.\/)?(\d{4}-\d{2}-\d{2})-(en|zh)\.md$/);
      if (sibMatch) {
        return stash(
          `<a href="#${sibMatch[1]}-${sibMatch[2]}" class="internal-switch" data-date="${sibMatch[1]}" data-lang="${sibMatch[2]}">${renderedLabel}</a>`
        );
      }
      // Back to README archive (EN or ZH) -> open Archive Drawer!
      if (/README(?:\.zh)?\.md$/.test(cleanUrl)) {
        return stash(
          `<a href="#archive" class="internal-archive" data-open-archive="1">${renderedLabel}</a>`
        );
      }
      return stash(
        `<a href="${escapeHtml(cleanUrl)}" target="_blank" rel="noopener noreferrer">${renderedLabel}</a>`
      );
    });

    // 3. Escape remaining HTML, then restore safe <br> and <sub> tags
    s = escapeHtml(s)
      .replace(/&lt;br\s*\/?&gt;/gi, "<br>")
      .replace(/&lt;sub&gt;/gi, "<sub>")
      .replace(/&lt;\/sub&gt;/gi, "</sub>");

    // 4. Bold & Italic
    s = s.replace(/\*\*(.+?)\*\*/g, "<strong>$1</strong>");
    s = s.replace(/(^|[^*])\*([^*\n]+)\*/g, "$1<em>$2</em>");

    // 5. Restore stashed links & images
    tokens.forEach((html, idx) => {
      s = s.replace(`@@TOK_${idx}@@`, html);
    });
    return s;
  }

  function splitTableRow(line) {
    let trimmed = line.trim();
    if (trimmed.startsWith("|")) trimmed = trimmed.slice(1);
    if (trimmed.endsWith("|")) trimmed = trimmed.slice(0, -1);
    return trimmed.split("|").map((c) => c.trim());
  }

  function isTableSeparator(line) {
    if (!line || !line.includes("|")) return false;
    const cells = splitTableRow(line);
    return cells.length >= 2 && cells.every((c) => /^:?-{2,}:?$/.test(c));
  }

  const CALLOUT_LABELS = {
    TIP: { icon: "💡", cls: "tip", en: "Quick Toolkit", zh: "实用工具箱" },
    NOTE: { icon: "📌", cls: "note", en: "Did You Know", zh: "多数人不知道" },
    IMPORTANT: { icon: "⚡", cls: "important", en: "Key Mechanism", zh: "关键潜规则" },
    WARNING: { icon: "⚠️", cls: "warning", en: "Legal / Security Alert", zh: "法律与资安提醒" },
    CAUTION: { icon: "🚨", cls: "warning", en: "Caution", zh: "重要警示" },
  };

  /**
   * Main block parser: converts lines of Markdown into HTML + extracts TOC headings.
   */
  function renderBlocks(lines, tocList, idCounter) {
    const out = [];
    let i = 0;

    while (i < lines.length) {
      const line = lines[i];
      const trimmed = line.trim();

      // Blank line
      if (!trimmed) {
        i++;
        continue;
      }

      // Horizontal Rule `---`
      if (/^-{3,}$/.test(trimmed)) {
        out.push('<hr class="section-divider">');
        i++;
        continue;
      }

      // Headings `#` .. `####`
      const hMatch = trimmed.match(/^(#{1,4})\s+(.+)$/);
      if (hMatch) {
        const level = hMatch[1].length;
        const rawTitle = hMatch[2].trim();
        idCounter.n += 1;
        const secId = `sec-${idCounter.n}`;
        if ((level === 2 || level === 3) && tocList) {
          // Strip markdown links [text](url) for clean nav pill labels
          const plain = rawTitle
            .replace(/\[([^\]]+)\]\([^)]+\)/g, "$1")
            .replace(/\*\*/g, "")
            .trim();
          tocList.push({ level, id: secId, text: plain });
        }
        out.push(`<h${level} id="${secId}">${renderInline(rawTitle)}</h${level}>`);
        i++;
        continue;
      }

      // Standalone Block Image `![alt](url)`
      const imgMatch = trimmed.match(/^!\[([^\]]*)\]\(([^)\s]+)\)$/);
      if (imgMatch) {
        const alt = escapeHtml(imgMatch[1]);
        const url = escapeHtml(imgMatch[2]);
        out.push(
          `<figure class="article-figure"><img src="${url}" alt="${alt}" loading="lazy"></figure>`
        );
        i++;
        continue;
      }

      // Blockquote or GitHub Callout `> [!TIP]`
      if (trimmed.startsWith(">")) {
        const bqLines = [];
        while (i < lines.length && lines[i].trim().startsWith(">")) {
          bqLines.push(lines[i].trim().replace(/^>\s?/, ""));
          i++;
        }
        const alertMatch = (bqLines[0] || "").match(/^\[!(TIP|NOTE|IMPORTANT|WARNING|CAUTION)\]\s*$/i);
        if (alertMatch) {
          const kind = alertMatch[1].toUpperCase();
          const info = CALLOUT_LABELS[kind] || CALLOUT_LABELS.NOTE;
          const innerHtml = renderBlocks(bqLines.slice(1), null, idCounter);
          out.push(
            `<aside class="callout callout-${info.cls}"><div class="callout-body">${innerHtml}</div></aside>`
          );
        } else {
          const innerHtml = renderBlocks(bqLines, null, idCounter);
          out.push(`<blockquote class="editorial-quote">${innerHtml}</blockquote>`);
        }
        continue;
      }

      // GFM Pipe Table
      if (trimmed.includes("|") && i + 1 < lines.length && isTableSeparator(lines[i + 1])) {
        const headers = splitTableRow(lines[i]);
        const aligns = splitTableRow(lines[i + 1]).map((c) => {
          if (c.startsWith(":") && c.endsWith(":")) return "center";
          if (c.endsWith(":")) return "right";
          return "left";
        });
        i += 2;
        const rows = [];
        while (i < lines.length && lines[i].trim().includes("|") && lines[i].trim() !== "") {
          rows.push(splitTableRow(lines[i]));
          i++;
        }
        const thHtml = headers
          .map((h, idx) => `<th style="text-align:${aligns[idx] || "left"}">${renderInline(h)}</th>`)
          .join("");
        const trHtml = rows
          .map(
            (r) =>
              "<tr>" +
              headers
                .map(
                  (_, idx) =>
                    `<td style="text-align:${aligns[idx] || "left"}">${renderInline(r[idx] || "")}</td>`
                )
                .join("") +
              "</tr>"
          )
          .join("");
        out.push(
          `<div class="table-wrap"><table class="news-table cols-${headers.length}"><thead><tr>${thHtml}</tr></thead><tbody>${trHtml}</tbody></table></div>`
        );
        continue;
      }

      // Unordered List `- item`
      if (/^[-*]\s+/.test(trimmed)) {
        const items = [];
        while (i < lines.length && /^[-*]\s+/.test(lines[i].trim())) {
          items.push(`<li>${renderInline(lines[i].trim().replace(/^[-*]\s+/, ""))}</li>`);
          i++;
        }
        out.push(`<ul class="news-list">${items.join("")}</ul>`);
        continue;
      }

      // Ordered Story List `1. item` (Preserves exact story number `value="N"` across paragraphs!)
      const olMatch = trimmed.match(/^(\d+)\.\s+(.+)$/);
      if (olMatch) {
        const items = [];
        while (i < lines.length) {
          const m = lines[i].trim().match(/^(\d+)\.\s+(.+)$/);
          if (!m) break;
          items.push(`<li value="${m[1]}" class="numbered-story">${renderInline(m[2])}</li>`);
          i++;
        }
        out.push(`<ol class="story-ol">${items.join("")}</ol>`);
        continue;
      }

      // Standard Paragraph
      const pLines = [];
      while (
        i < lines.length &&
        lines[i].trim() !== "" &&
        !/^(#{1,4}\s|-{3,}$|>|[-*]\s|\d+\.\s|!\[[^\]]*\]\([^)]+\)$)/.test(lines[i].trim()) &&
        !(lines[i].trim().includes("|") && i + 1 < lines.length && isTableSeparator(lines[i + 1]))
      ) {
        pLines.push(lines[i].trim());
        i++;
      }
      if (pLines.length) {
        out.push(`<p>${renderInline(pLines.join(" "))}</p>`);
      } else {
        i++;
      }
    }

    return out.join("\n");
  }

  function renderNewspaperMarkdown(rawMd) {
    const { meta, body } = parseFrontmatter(rawMd);
    const toc = [];
    const html = renderBlocks(body.split("\n"), toc, { n: 0 });
    return { meta, html, toc };
  }

  global.MYNewsMarkdown = { renderNewspaperMarkdown };
})(window);
