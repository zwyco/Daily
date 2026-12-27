# 🤖 Low-Token Daily Generation Prompt (`Daily · 每日早报`)

Copy and paste the short prompt below into Antigravity (or run `./system/run_news.sh daily`) whenever you want to generate a new day's edition using **minimal AI tokens** without redesigning anything:

---

## 📋 Copy-Paste Prompt

```text
Generate today's Daily newspaper editions (`docs/YYYY-MM-DD-en.md` and `docs/YYYY-MM-DD-zh.md`) strictly following `system/templates/TEMPLATE-en.md` and `system/templates/TEMPLATE-zh.md`:

1. Collect & Verify First:
   - Run `python3 system/collect_feeds.py daily` (or use web search if offline in sandbox) to gather ~75–85 verified Malaysia & World stories from the last 24–36 hours across all 7 desks.
   - Use `python3 system/official_resources.py` for government/regulator portals and `python3 system/wikimedia_lookup.py` for legal Wikimedia Commons photo URLs.

2. Strict Editorial & Quality Rules (enforced by `system/build_index.py --strict`):
   - Frontmatter `title`: short & punchy (<= 52 chars EN, <= 26 chars ZH).
   - Verify current Malaysian Cabinet portfolios accurately—never guess outdated minister titles.
   - In Chinese (`-zh.md`): NEVER write "国行" (ambiguous with Mainland China); always write "国家银行（BNM）".
   - NEVER use inline code backticks (`...`) inside article prose (readers mistake grey pills for broken buttons).
   - NEVER cite `wikipedia.org/wiki/` for facts (use official portals) and NEVER embed raw `.svg` charts (use clean Light/Dark-adaptive Markdown tables and GitHub `[!TIP]`/`[!NOTE]`/`[!IMPORTANT]` callouts).
   - Include >= 55 links total and >= 45 deep article/resource URLs (no lazy bare homepages), at least 1 `👤` background dossier, `💡 What Most People Don't Know / 多数人不知道的冷知识`, `🎁 Deals / 省钱与好康`, and the legal disclaimer footer.

3. Publish:
   - Run `python3 system/build_index.py --strict` until `"warnings": []`, then commit and push `docs/` and `README.md` to `main`.
```
