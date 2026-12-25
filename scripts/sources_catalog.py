#!/usr/bin/env python3
"""All-Field Source Registry for MalaysianNews (Weekly & Daily Intelligence).

Designed around two core goals:
  1. Broad All-Field Knowledge: Macro, SME/Business, Law/Tax/Parliament, States/Infra/Property,
     Healthcare/Education/Talent, Tech/AI/Cyber, and ASEAN/Global Spillover.
  2. Real Malaysia Ground Practice: Combines official data & mainstream trilingual press
     (Chinese, English, Malay) with investigative journalism (CodeBlue, Macaranga) and
     practitioner/grassroots forums (r/malaysia, r/MalaysianPF, Lowyat, Soyacincau).

All endpoints are 100% free RSS/Atom feeds requiring ZERO API keys.
"""
import urllib.parse
from typing import List, Tuple


def gnews(query: str, lang: str = "en-MY", gl: str = "MY", ceid: str = "MY:en") -> str:
    return (
        "https://news.google.com/rss/search?q="
        + urllib.parse.quote(query)
        + f"&hl={lang}&gl={gl}&ceid={ceid}"
    )


def gnews_zh(query: str, gl: str = "MY") -> str:
    ceid = f"{gl}:zh-Hans"
    return (
        "https://news.google.com/rss/search?q="
        + urllib.parse.quote(query)
        + f"&hl=zh-CN&gl={gl}&ceid={ceid}"
    )


def build_feeds(mode: str = "weekly") -> List[Tuple[str, str, str, int]]:
    """Returns (domain, source_name, url, weight) tuned to `weekly` (7d) or `daily` (2d) lookback."""
    span = "7d" if mode == "weekly" else "2d"
    span_gov = "7d" if mode == "weekly" else "4d"
    span_wire = "7d" if mode == "weekly" else "1d"

    return [
        # --- 1. Malaysia Chinese Media (大马华文主流与深度媒体) ---
        ("my_zh", "中国报 China Press", "https://www.chinapress.com.my/feed/", 5),
        ("my_zh", "东方日报 Oriental Daily", gnews_zh(f"site:orientaldaily.com.my when:{span}"), 5),
        ("my_zh", "星洲日报 Sin Chew", gnews_zh(f"site:sinchew.com.my when:{span}"), 5),
        ("my_zh", "南洋商报 eNanyang", gnews_zh(f"site:enanyang.my when:{span}"), 5),
        ("my_zh", "访问 The Interview", "https://theinterview.asia/feed/", 5),
        ("my_zh", "光华日报 Kwong Wah", "https://www.kwongwah.com.my/feed/", 4),
        ("my_zh", "诗华日报 See Hua (Borneo)", "https://news.seehua.com/feed/", 4),
        ("my_zh", "马新社中文 Bernama ZH", gnews_zh(f"site:bernama.com/chi when:{span}"), 4),
        ("my_zh", "当今大马中文 Malaysiakini ZH", "https://www.malaysiakini.com/rss/zh/news.rss", 5),

        # --- 2. Malaysia English, Business & Corporate (大马英文财经与综合媒体) ---
        ("my_en", "The Edge Malaysia", gnews(f"site:theedgemalaysia.com when:{span}"), 5),
        ("my_en", "FMT (Free Malaysia Today)", "https://www.freemalaysiatoday.com/feed/", 5),
        ("my_en", "The Star", gnews(f"site:thestar.com.my when:{span}"), 5),
        ("my_en", "New Straits Times", gnews(f"site:nst.com.my when:{span}"), 4),
        ("my_en", "Malay Mail", "https://www.malaymail.com/feed/rss/malaysia", 4),
        ("my_en", "Bernama EN", "https://www.bernama.com/en/rssfeed.php", 4),
        ("my_en", "Malaysiakini EN", "https://www.malaysiakini.com/rss/en/news.rss", 5),
        ("my_en", "Focus Malaysia", "https://focusmalaysia.my/feed/", 3),

        # --- 3. Malaysia Malay-Language Mainstream (马来主流政经与民生舆情) ---
        ("my_bm", "Utusan Malaysia", "https://www.utusan.com.my/feed/", 5),
        ("my_bm", "Berita Harian", gnews(f"site:bharian.com.my when:{span}"), 5),
        ("my_bm", "Sinar Harian", gnews(f"site:sinarharian.com.my when:{span}"), 4),
        ("my_bm", "Astro Awani", gnews(f"site:astroawani.com when:{span}"), 4),

        # --- 4. Official Data, Law, Tax, Parliament & Courts (官方一手监管、税务与司法) ---
        ("my_gov_law", "BNM / MOF / DOSM Official", gnews(f"site:bnm.gov.my OR site:dosm.gov.my OR site:mof.gov.my OR site:mida.gov.my when:{span_gov}"), 5),
        ("my_gov_law", "LHDN / MyInvois / Customs SST", gnews(f"\"LHDN\" OR \"MyInvois\" OR \"e-Invoice\" OR \"SST\" OR site:hasil.gov.my when:{span_gov}"), 5),
        ("my_gov_law", "Bursa & Securities Commission", gnews(f"\"Bursa Malaysia\" OR \"Securities Commission Malaysia\" OR \"Bank Negara\" when:{span}"), 5),
        ("my_gov_law", "Parliament, Bills & Courts", gnews(f"\"Dewan Rakyat\" OR \"Federal Court\" OR \"Court of Appeal\" OR \"MACC\" Malaysia when:{span}"), 5),

        # --- 5. Real Economy: States (Penang/Johor/Sarawak/Sabah), Infra, Property & SME ---
        ("my_states_infra", "The Borneo Post (Sarawak/Sabah)", gnews(f"site:theborneopost.com when:{span}"), 5),
        ("my_states_infra", "Daily Express Sabah", gnews(f"site:dailyexpress.com.my when:{span}"), 4),
        ("my_states_infra", "JS-SEZ / Penang / Industrial Corridors", gnews(f"\"JS-SEZ\" OR \"Johor-Singapore\" OR \"Penang\" semiconductor OR \"Kulim\" OR \"Sarawak\" energy when:{span}"), 5),
        ("my_states_infra", "Property, TNB Grid, Water & Transport", gnews(f"(\"Tenaga Nasional\" OR \"TNB\" OR \"RTS Link\" OR \"LRT\" OR \"data centre\" OR \"property overhang\") Malaysia when:{span}"), 4),
        ("my_states_infra", "Malaysia SME & Retail Ground Reality", gnews(f"(\"SME Malaysia\" OR \"FMM\" OR \"MEF\" OR \"hawker\" OR \"minimum wage\" OR \"foreign worker quota\") when:{span}"), 5),

        # --- 6. Healthcare, Education, Talent & Investigative Journalism (医疗、教育、职场与深度调查) ---
        ("my_health_edu_soc", "CodeBlue (MY Healthcare & Insurance)", "https://codeblue.galencentre.org/feed/", 5),
        ("my_health_edu_soc", "Macaranga (MY Environment & Land Investigative)", "https://www.macaranga.org/feed/", 5),
        ("my_health_edu_soc", "EPF / KWSP / Cost of Living / Wages", gnews(f"(\"EPF\" OR \"KWSP\" OR \"SOCSO\" OR \"PERKESO\" OR \"medical inflation\" OR \"brain drain\") Malaysia when:{span}"), 5),
        ("my_health_edu_soc", "Education, Universities & TVET", gnews(f"(\"MOHE\" OR \"PTPTN\" OR \"TVET\" OR \"SPM\" OR \"university\" Malaysia) when:{span}"), 4),

        # --- 7. Grassroots, Consumer Tech & Real Practitioner Pulse (大马民间实战与消费科技) ---
        ("my_grassroots", "Reddit r/MalaysianPF (Finance/Tax/Career Reality)", "https://www.reddit.com/r/MalaysianPF/top/.rss?t=week", 5),
        ("my_grassroots", "Reddit r/malaysia (Top Discussions)", "https://www.reddit.com/r/malaysia/top/.rss?t=week", 4),
        ("my_grassroots", "Soyacincau (MY Telco, EV, Digital & GovTech)", "https://soyacincau.com/feed/", 5),
        ("my_grassroots", "Lowyat.NET (MY Tech & Consumer)", "https://www.lowyat.net/feed/", 4),
        ("my_grassroots", "Digital News Asia", "https://www.digitalnewsasia.com/rss.xml", 4),

        # --- 8. ASEAN, Singapore Think Tanks & Greater China Spillover (东盟智库与中港台外溢) ---
        ("asean_cn", "CNA Asia", "https://www.channelnewsasia.com/api/v1/rss-outbound-feed?_format=xml&category=6511", 5),
        ("asean_cn", "CNA Business", "https://www.channelnewsasia.com/api/v1/rss-outbound-feed?_format=xml&category=6936", 5),
        ("asean_cn", "联合早报 Zaobao", gnews_zh(f"site:zaobao.com.sg when:{span}", gl="SG"), 5),
        ("asean_cn", "Fulcrum ISEAS Think Tank", "https://fulcrum.sg/feed/", 5),
        ("asean_cn", "East Asia Forum", "https://eastasiaforum.org/feed/", 5),
        ("asean_cn", "SCMP Asia & China", "https://www.scmp.com/rss/91/feed", 5),
        ("asean_cn", "Nikkei Asia", gnews(f"site:asia.nikkei.com when:{span}", lang="en-US", gl="US", ceid="US:en"), 5),
        ("asean_cn", "Caixin Global 财新", gnews(f"site:caixinglobal.com when:{span}", lang="en-US", gl="US", ceid="US:en"), 4),

        # --- 9. Global Macro, Commodities & Central Banks (全球宏观、大宗商品与央行) ---
        ("global_macro", "Reuters World & Markets", gnews(f"site:reuters.com when:{span_wire}", lang="en-US", gl="US", ceid="US:en"), 5),
        ("global_macro", "AP News", gnews(f"site:apnews.com when:{span_wire}", lang="en-US", gl="US", ceid="US:en"), 4),
        ("global_macro", "BBC Business", "https://feeds.bbci.co.uk/news/business/rss.xml", 5),
        ("global_macro", "BBC World", "https://feeds.bbci.co.uk/news/world/rss.xml", 4),
        ("global_macro", "CNBC Global Markets", "https://www.cnbc.com/id/100003114/device/rss/rss.html", 4),
        ("global_macro", "US Federal Reserve", "https://www.federalreserve.gov/feeds/press_all.xml", 5),
        ("global_macro", "BIS Central Bank Research", "https://www.bis.org/doclist/rss_all_categories.rss", 5),

        # --- 10. Hardcore Tech, AI Engineering, Linux & Cybersecurity (科技、AI与资安) ---
        ("tech_ai_cyber", "MyCERT / CyberSecurity Malaysia & Scams", gnews(f"(\"MyCERT\" OR \"CyberSecurity Malaysia\" OR \"NACSA\" OR \"data breach\" Malaysia) when:{span_gov}"), 5),
        ("tech_ai_cyber", "Ars Technica", "https://feeds.arstechnica.com/arstechnica/index", 5),
        ("tech_ai_cyber", "MIT Technology Review", "https://www.technologyreview.com/feed/", 5),
        ("tech_ai_cyber", "IEEE Spectrum", "https://spectrum.ieee.org/feeds/feed.rss", 4),
        ("tech_ai_cyber", "Phoronix Linux & Infra", "https://www.phoronix.com/rss.php", 4),
        ("tech_ai_cyber", "BleepingComputer Security", "https://www.bleepingcomputer.com/feed/", 5),
        ("tech_ai_cyber", "Krebs on Security", "https://krebsonsecurity.com/feed/", 5),
        ("tech_ai_cyber", "Simon Willison AI Engineering", "https://simonwillison.net/atom/everything/", 4),
        ("tech_ai_cyber", "Hugging Face Blog", "https://huggingface.co/blog/feed.xml", 5),

        # --- 11. Peer-Reviewed Science & Economics Working Papers (顶刊与学术工作论文) ---
        ("papers_sci", "NBER Economics Working Papers", "https://www.nber.org/rss/new.xml", 5),
        ("papers_sci", "Nature Journal", "https://www.nature.com/nature.rss", 5),
        ("papers_sci", "Science AAAS", "https://www.science.org/rss/news_current.xml", 5),
        ("papers_sci", "Quanta Magazine", "https://www.quantamagazine.org/feed/", 5),
    ]
