#!/usr/bin/env python3
"""Complete 6-Desk Malaysia & World Newspaper Source Registry (`MalaysianNews`).

Covers BOTH Malaysia AND the entire World across 6 full newspaper desks (~82 feeds):
  Desk 1: Malaysia National, Politics, Parliament, Courts & Anti-Corruption
  Desk 2: Malaysian States (Penang, Johor, Sarawak, Sabah, Klang Valley, East Coast), Floods & Local Life
  Desk 3: Malaysia Business, Bursa, SMEs, Taxes, Fuel & Personal Finance
  Desk 4: International & World News (US, China, Europe, Russia-Ukraine, Middle East, ASEAN, East Asia)
  Desk 5: Global Tech, AI Frontier, Chips, EVs, Science & Cybersecurity
  Desk 6: Health, Education, Sports (Badminton, Football, EPL) & Society

All feeds are 100% free RSS/Atom endpoints requiring ZERO API keys.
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


def build_feeds(mode: str = "daily") -> List[Tuple[str, str, str, int]]:
    """Returns (desk_domain, source_name, url, weight)."""
    span = "2d" if mode == "daily" else "7d"
    span_gov = "4d" if mode == "daily" else "7d"

    return [
        # === DESK 1: Malaysia National, Trilingual Press, Politics, Law & Courts ===
        ("desk1_my_national", "中国报 China Press", gnews_zh(f"site:chinapress.com.my when:{span}"), 5),
        ("desk1_my_national", "星洲日报 Sin Chew", gnews_zh(f"site:sinchew.com.my when:{span}"), 5),
        ("desk1_my_national", "东方日报 Oriental Daily", gnews_zh(f"site:orientaldaily.com.my when:{span}"), 5),
        ("desk1_my_national", "当今大马中文 Malaysiakini ZH", "https://www.malaysiakini.com/rss/zh/news.rss", 5),
        ("desk1_my_national", "访问 The Interview", "https://theinterview.asia/feed/", 4),
        ("desk1_my_national", "FMT (Free Malaysia Today)", "https://www.freemalaysiatoday.com/feed/", 5),
        ("desk1_my_national", "The Star", gnews(f"site:thestar.com.my when:{span}"), 5),
        ("desk1_my_national", "New Straits Times", gnews(f"site:nst.com.my when:{span}"), 5),
        ("desk1_my_national", "Malay Mail", "https://www.malaymail.com/feed/rss/malaysia", 4),
        ("desk1_my_national", "Bernama EN", "https://www.bernama.com/en/rssfeed.php", 5),
        ("desk1_my_national", "Malaysiakini EN", "https://www.malaysiakini.com/rss/en/news.rss", 5),
        ("desk1_my_national", "Utusan Malaysia", "https://www.utusan.com.my/feed/", 4),
        ("desk1_my_national", "Berita Harian", gnews(f"site:bharian.com.my when:{span}"), 4),
        ("desk1_my_national", "Sinar Harian", gnews(f"site:sinarharian.com.my when:{span}"), 4),
        ("desk1_my_national", "Astro Awani", gnews(f"site:astroawani.com when:{span}"), 4),
        ("desk1_my_national", "Parliament, Courts & MACC Radar", gnews(f"(\"Dewan Rakyat\" OR \"Federal Court\" OR \"MACC\" OR \"SPRM\" OR \"ESSCOM\") Malaysia when:{span_gov}"), 5),

        # === DESK 2: Malaysian States, Monsoon/Floods, Transport & Local Life ===
        ("desk2_my_states", "The Borneo Post (Sarawak & Sabah)", gnews(f"site:theborneopost.com when:{span}"), 5),
        ("desk2_my_states", "诗华日报 See Hua (Borneo ZH)", "https://news.seehua.com/feed/", 4),
        ("desk2_my_states", "Daily Express Sabah", gnews(f"site:dailyexpress.com.my when:{span}"), 4),
        ("desk2_my_states", "光华日报 Kwong Wah (Penang/North)", gnews_zh(f"site:kwongwah.com.my when:{span}"), 4),
        ("desk2_my_states", "JS-SEZ, Penang & Sarawak Corridors", gnews(f"(\"JS-SEZ\" OR \"RTS Link\" OR \"Penang\" OR \"Sarawak\" OR \"Sabah\" OR \"Selangor\") Malaysia when:{span}"), 5),
        ("desk2_my_states", "Monsoon, JPS Floods & MetMalaysia", gnews(f"(\"flood\" OR \"banjir\" OR \"MetMalaysia\" OR \"Sungai\" danger level) Malaysia when:{span}"), 5),
        ("desk2_my_states", "Transport, Aviation, LRT/KTM & Highways", gnews(f"(\"KLIA\" OR \"MAHB\" OR \"AirAsia\" OR \"Malaysia Airlines\" OR \"PLUS highway\" OR \"Prasarana\") when:{span}"), 4),
        ("desk2_my_states", "Macaranga (Environment & Land Investigative)", "https://www.macaranga.org/feed/", 5),
        ("desk2_my_states", "Malaysia Viral & Community Radar", gnews(f"(site:weirdkaya.com OR site:says.com/my) Malaysia when:{span}"), 4),

        # === DESK 3: Malaysia Business, Bursa, SMEs, Taxes & Wallet ===
        ("desk3_my_business", "The Edge Malaysia", gnews(f"site:theedgemalaysia.com when:{span}"), 5),
        ("desk3_my_business", "南洋商报 eNanyang", gnews_zh(f"site:enanyang.my when:{span}"), 5),
        ("desk3_my_business", "Bernama Biz", gnews(f"site:bernamabiz.com when:{span}"), 5),
        ("desk3_my_business", "The Malaysian Reserve", gnews(f"site:themalaysianreserve.com when:{span}"), 4),
        ("desk3_my_business", "Focus Malaysia", "https://focusmalaysia.my/feed/", 3),
        ("desk3_my_business", "BNM, MOF, DOSM & Bursa Official Radar", gnews(f"(site:bnm.gov.my OR site:dosm.gov.my OR site:bursamalaysia.com OR \"FBM KLCI\") when:{span_gov}"), 5),
        ("desk3_my_business", "LHDN MyInvois, BUDI95, EPF & SME Costs", gnews(f"(\"LHDN\" OR \"MyInvois\" OR \"BUDI95\" OR \"RON95\" OR \"EPF\" OR \"KWSP\" OR \"minimum wage\") Malaysia when:{span_gov}"), 5),
        ("desk3_my_business", "Malaysia Banking, Payments & Outage Radar", gnews(f"(\"Maybank\" OR \"CIMB\" OR \"Public Bank\" OR \"RHB\" OR \"Hong Leong\" OR \"DuitNow\" OR \"Touch 'n Go\") (cyberattack OR breach OR outage OR down OR scam OR limit OR BNM OR MAS) when:{span_gov}"), 6),
        ("desk3_my_business", "马来西亚银行与系统突发雷达 (ZH)", gnews_zh(f"(\"马银行\" OR \"Maybank\" OR \"联昌\" OR \"大众银行\" OR \"国行\" OR \"DuitNow\") (网络攻击 OR 骇客 OR 瘫痪 OR 故障 OR 盗提 OR 诈骗) when:{span_gov}"), 6),
        ("desk3_my_business", "Paul Tan Automotive & EV Malaysia", "https://paultan.org/feed/", 5),
        ("desk3_my_business", "Malaysia Personal Finance & Consumer Pulse", gnews(f"(site:ringgitplus.com OR site:imoney.my OR \"EPF dividend\" OR \"e-invoicing\") Malaysia when:{span_gov}"), 4),

        # === DESK 4: International & World News (Global Geopolitics, Macro & ASEAN) ===
        ("desk4_world", "Reuters World News", gnews(f"site:reuters.com world when:{span}", lang="en-US", gl="US", ceid="US:en"), 5),
        ("desk4_world", "AP Top World News", gnews(f"site:apnews.com when:{span}", lang="en-US", gl="US", ceid="US:en"), 5),
        ("desk4_world", "BBC World", "https://feeds.bbci.co.uk/news/world/rss.xml", 5),
        ("desk4_world", "BBC Global Business", "https://feeds.bbci.co.uk/news/business/rss.xml", 5),
        ("desk4_world", "The Guardian World", "https://www.theguardian.com/world/rss", 5),
        ("desk4_world", "Al Jazeera Global", "https://www.aljazeera.com/xml/rss/all.xml", 5),
        ("desk4_world", "CNBC Global Economy", "https://www.cnbc.com/id/100003114/device/rss/rss.html", 4),
        ("desk4_world", "DW (Deutsche Welle) Europe & World", "https://rss.dw.com/rdf/rss-en-all", 4),
        ("desk4_world", "CNA Asia (Singapore & ASEAN)", "https://www.channelnewsasia.com/api/v1/rss-outbound-feed?_format=xml&category=6511", 5),
        ("desk4_world", "CNA Business", "https://www.channelnewsasia.com/api/v1/rss-outbound-feed?_format=xml&category=6936", 5),
        ("desk4_world", "联合早报 Lianhe Zaobao", gnews_zh(f"site:zaobao.com.sg when:{span}", gl="SG"), 5),
        ("desk4_world", "The Straits Times Asia", gnews(f"site:straitstimes.com/asia when:{span}", lang="en-SG", gl="SG", ceid="SG:en"), 5),
        ("desk4_world", "SCMP China & Asia", "https://www.scmp.com/rss/91/feed", 5),
        ("desk4_world", "Nikkei Asia", gnews(f"site:asia.nikkei.com when:{span}", lang="en-US", gl="US", ceid="US:en"), 5),
        ("desk4_world", "Caixin Global 财新", gnews(f"site:caixinglobal.com when:{span}", lang="en-US", gl="US", ceid="US:en"), 4),
        ("desk4_world", "Fulcrum ISEAS ASEAN Think Tank", "https://fulcrum.sg/feed/", 5),
        ("desk4_world", "East Asia Forum", gnews(f"site:eastasiaforum.org when:{span_gov}", lang="en-US", gl="US", ceid="US:en"), 4),
        ("desk4_world", "ASEAN Neighbours (Indonesia/Vietnam/Thailand)", gnews(f"(Indonesia OR Vietnam OR Thailand) economy OR trade when:{span}", lang="en-US", gl="US", ceid="US:en"), 4),
        ("desk4_world", "US Federal Reserve", "https://www.federalreserve.gov/feeds/press_all.xml", 5),
        ("desk4_world", "BIS Central Bank Research", gnews(f"site:bis.org when:{span_gov}", lang="en-US", gl="US", ceid="US:en"), 4),

        # === DESK 5: Global Tech, AI Frontier, Science & Cybersecurity ===
        ("desk5_tech_ai_sci", "Ars Technica", "https://feeds.arstechnica.com/arstechnica/index", 5),
        ("desk5_tech_ai_sci", "MIT Technology Review", "https://www.technologyreview.com/feed/", 5),
        ("desk5_tech_ai_sci", "TechCrunch", "https://techcrunch.com/feed/", 5),
        ("desk5_tech_ai_sci", "The Verge", "https://www.theverge.com/rss/index.xml", 4),
        ("desk5_tech_ai_sci", "IEEE Spectrum", "https://spectrum.ieee.org/feeds/feed.rss", 4),
        ("desk5_tech_ai_sci", "The Hacker News (Global Cyber)", "https://feeds.feedburner.com/TheHackersNews", 5),
        ("desk5_tech_ai_sci", "BleepingComputer Security", "https://www.bleepingcomputer.com/feed/", 5),
        ("desk5_tech_ai_sci", "Krebs on Security", "https://krebsonsecurity.com/feed/", 5),
        ("desk5_tech_ai_sci", "MyCERT & Malaysia Cyber Alerts", gnews(f"(\"MyCERT\" OR \"CyberSecurity Malaysia\" OR \"NACSA\" OR \"cyberattack\" OR \"ransomware\" OR \"data breach\" OR \"scam\") (Malaysia OR Singapore) when:{span_gov}"), 6),
        ("desk5_tech_ai_sci", "大马与新加坡网安及黑客警报 (ZH)", gnews_zh(f"(\"网络攻击\" OR \"勒索软件\" OR \"资料外泄\" OR \"黑客\" OR \"系统故障\") (马来西亚 OR 新加坡) when:{span_gov}"), 5),
        ("desk5_tech_ai_sci", "Soyacincau (Malaysia Tech & Telco)", "https://soyacincau.com/feed/", 5),
        ("desk5_tech_ai_sci", "Lowyat.NET", "https://www.lowyat.net/feed/", 4),
        ("desk5_tech_ai_sci", "Hugging Face Blog", "https://huggingface.co/blog/feed.xml", 5),
        ("desk5_tech_ai_sci", "Simon Willison AI Engineering", "https://simonwillison.net/atom/everything/", 4),
        ("desk5_tech_ai_sci", "Phoronix Linux & Hardware", "https://www.phoronix.com/rss.php", 4),
        ("desk5_tech_ai_sci", "Nature Journal", "https://www.nature.com/nature.rss", 5),
        ("desk5_tech_ai_sci", "Science AAAS", gnews(f"site:science.org/content/article when:{span_gov}", lang="en-US", gl="US", ceid="US:en"), 5),
        ("desk5_tech_ai_sci", "Quanta Magazine", "https://www.quantamagazine.org/feed/", 5),
        ("desk5_tech_ai_sci", "NBER Economics Working Papers", "https://www.nber.org/rss/new.xml", 5),

        # === DESK 6: Health, Education, Sports, Entertainment & Lifestyle ===
        ("desk6_health_edu_sports", "CodeBlue (Malaysia Healthcare & Insurance)", gnews(f"site:codeblue.galencentre.org when:{span_gov}"), 5),
        ("desk6_health_edu_sports", "MOH Malaysia & Medical Alerts", gnews(f"(\"Ministry of Health\" OR \"Dzulkefly\" OR \"MeRITS\" OR \"dengue\" OR \"hospital\") Malaysia when:{span_gov}"), 5),
        ("desk6_health_edu_sports", "Malaysia Education, SPM, PTPTN & Universities", gnews(f"(\"PTPTN\" OR \"SPM\" OR \"MOHE\" OR \"Ministry of Education\" OR \"scholarship\") Malaysia when:{span_gov}"), 5),
        ("desk6_health_edu_sports", "Malaysia Badminton (BWF & National Stars)", gnews(f"(\"BWF\" OR \"badminton\" OR \"Pearly\" OR \"Aaron Chia\" OR \"Lee Zii Jia\") Malaysia when:{span}"), 5),
        ("desk6_health_edu_sports", "Harimau Malaya, Sepang F1 & Malaysian Sports", gnews(f"(\"Harimau Malaya\" OR \"FAM\" OR \"Bojan Hodak\" OR \"Sepang\" F1 OR \"Malaysia Super League\") when:{span}"), 5),
        ("desk6_health_edu_sports", "BBC Sport Global & Football", "https://feeds.bbci.co.uk/sport/rss.xml", 5),
        ("desk6_health_edu_sports", "BBC Premier League", "https://feeds.bbci.co.uk/sport/football/premier-league/rss.xml", 4),
        ("desk6_health_edu_sports", "星洲娱乐与副刊 Sin Chew Ent & Lifestyle", gnews_zh(f"site:sinchew.com.my (娱乐 OR 副刊 OR 演唱会 OR 电影) when:{span}"), 4),
        ("desk6_health_edu_sports", "Malaysia Showbiz, Culture & Viral (The Star / NST / FMT)", gnews(f"(entertainment OR concert OR celebrity OR box office OR lifestyle) (site:thestar.com.my OR site:nst.com.my OR site:freemalaysiatoday.com) when:{span}"), 4),
        ("desk6_health_edu_sports", "BBC Entertainment & Arts", "https://feeds.bbci.co.uk/news/entertainment_and_arts/rss.xml", 4),

        # === DESK 7: Worthwhile Malaysia Deals, Rebates, Cashback & Freebies ===
        ("desk7_deals_promos", "RinggitPlus Promos, Cashback & Finance Tips", "https://ringgitplus.com/en/blog/feed/", 5),
        ("desk7_deals_promos", "EverydayOnSales Malaysia Verified Deals", gnews(f"site:everydayonsales.com when:{span_gov}"), 4),
        ("desk7_deals_promos", "Malaysia Gov Rebates, Toll Discounts & Subsidies", gnews(f"(\"toll discount\" OR \"Jualan Rahmah\" OR \"rebate\" OR \"cashback\" OR \"free seats\") Malaysia when:{span_gov}"), 5),
        ("desk7_deals_promos", "AirAsia & Malaysia Airlines Fare Promos", gnews(f"(\"AirAsia\" OR \"Malaysia Airlines\" OR \"Batik Air\") (promo OR sale OR discount) Malaysia when:{span_gov}"), 4),
        ("desk7_deals_promos", "Free PC Games & Digital Perks Radar", gnews(f"(\"Epic Games\" free game OR \"PlayStation Plus\" OR \"Steam\" free) when:{span_gov}", lang="en-US", gl="US", ceid="US:en"), 3),
    ]
