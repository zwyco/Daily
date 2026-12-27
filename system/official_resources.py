#!/usr/bin/env python3
"""Coded Registry of Official Malaysian & International Primary Portals & Citizen Tools.

Replaces Wikipedia reliance with authoritative primary sources:
  - Statutory regulators, ministries, data dashboards & gazettes
  - Practical citizen action portals (scam checkers, doctor registration lookup,
    flood river sensors, tax/e-invoice portals, loan relief, retirement insurance)
  - International multilateral institutions & research repositories

CLI Usage:
  python3 scripts/official_resources.py "PTPTN" "MeRITS" "BNM"
"""
import json
import sys
from typing import Dict, List

OFFICIAL_RESOURCES: Dict[str, Dict[str, str]] = {
    # --- Macro, Finance, Central Bank & Markets ---
    "BNM": {
        "name_en": "Bank Negara Malaysia (Central Bank of Malaysia)",
        "name_zh": "马来西亚国家银行 (BNM)",
        "role": "Regulates monetary policy (OPR), FX, commercial banks, and insurance/takaful operators under FSA/IFSA 2013.",
        "official_url": "https://www.bnm.gov.my/",
        "tool_url": "https://www.bnm.gov.my/exchange-rates",
    },
    "BURSA": {
        "name_en": "Bursa Malaysia & FTSE Bursa Malaysia Index Series",
        "name_zh": "马来西亚股票交易所 (Bursa Malaysia)",
        "role": "Operates Malaysia's securities & derivatives exchange; co-manages the 50-stock FBM KLCI benchmark with FTSE Russell.",
        "official_url": "https://www.bursamalaysia.com/",
        "tool_url": "https://www.bursamalaysia.com/market_information/announcements/company_announcement",
    },
    "OPENDOSM": {
        "name_en": "OpenDOSM — Department of Statistics Malaysia",
        "name_zh": "大马统计局开放数据平台 (OpenDOSM)",
        "role": "Primary open-data portal for Malaysia's GDP, CPI inflation, Leading Index, trade, and labor statistics.",
        "official_url": "https://open.dosm.gov.my/",
        "tool_url": "https://open.dosm.gov.my/data-catalogue",
    },
    "MOF": {
        "name_en": "Ministry of Finance Malaysia (Perbendaharaan)",
        "name_zh": "马来西亚财政部 (MOF)",
        "role": "Oversees federal budgets, targeted fuel subsidies (BUDI95), fiscal policy, and statutory tax agencies.",
        "official_url": "https://www.mof.gov.my/",
        "tool_url": "https://budimadani.gov.my/",
    },
    "LHDN": {
        "name_en": "Inland Revenue Board of Malaysia (LHDN / Hasil)",
        "name_zh": "马来西亚内陆税收局 (LHDN)",
        "role": "Administers direct taxes, MyTax personal tax reliefs, and the nationwide MyInvois electronic invoicing system.",
        "official_url": "https://www.hasil.gov.my/",
        "tool_url": "https://www.hasil.gov.my/en/e-invoice/",
    },
    "MYTAX": {
        "name_en": "LHDN MyTax & e-Invoicing Portal",
        "name_zh": "LHDN MyTax 电子报税与扣税门户",
        "role": "Official taxpayer portal for filing income tax, checking TIN numbers, and managing MyInvois submissions.",
        "official_url": "https://mytax.hasil.gov.my/",
        "tool_url": "https://mytax.hasil.gov.my/",
    },
    "MIDA": {
        "name_en": "Malaysian Investment Development Authority (MIDA)",
        "name_zh": "大马投资发展局 (MIDA)",
        "role": "Principal investment promotion agency tracking approved manufacturing, semiconductor, JS-SEZ, and digital FDI.",
        "official_url": "https://www.mida.gov.my/",
        "tool_url": "https://www.mida.gov.my/publications/",
    },

    # --- Citizen Welfare, Retirement, Education & Healthcare Verification ---
    "EPF_ILINDUNG": {
        "name_en": "Employees Provident Fund (EPF / KWSP) — i-Lindung",
        "name_zh": "雇员公积金局 (KWSP) — i-Lindung 保险平台",
        "role": "Mandatory retirement fund; i-Lindung lets members buy approved medical/critical-illness cover via Akaun Sejahtera.",
        "official_url": "https://www.kwsp.gov.my/",
        "tool_url": "https://www.kwsp.gov.my/en/member/healthcare/i-lindung",
    },
    "PTPTN": {
        "name_en": "National Higher Education Fund Corporation (PTPTN)",
        "name_zh": "国家高等教育基金局 (PTPTN)",
        "role": "Manages federal higher-education study loans, SSPN education savings, and Budget 2027 loan deferment/relief.",
        "official_url": "https://www.ptptn.gov.my/",
        "tool_url": "https://myptptn.ptptn.gov.my/",
    },
    "MOH_MERITS": {
        "name_en": "Ministry of Health (MOH) & Malaysian Medical Council MeRITS Register",
        "name_zh": "大马卫生部 (MOH) 与医药理事会 MeRITS 医生注册核查系统",
        "role": "Regulates public/private hospitals (PHFSA 1998); MeRITS lets citizens verify if any doctor/locum has a valid Annual Practicing Certificate.",
        "official_url": "https://www.moh.gov.my/",
        "tool_url": "https://merits.mmc.gov.my/",
    },
    "MOE_LP": {
        "name_en": "Ministry of Education (MOE) & Examination Board (Lembaga Peperiksaan)",
        "name_zh": "大马教育部与考试局 (Lembaga Peperiksaan)",
        "role": "Administers national schools and public examinations including SPM timetables and official circulars.",
        "official_url": "https://www.moe.gov.my/",
        "tool_url": "https://lp.moe.gov.my/",
    },

    # --- Law, Anti-Corruption, Floods, Security & Anti-Scam ---
    "PARLIAMENT": {
        "name_en": "Parliament of Malaysia (Dewan Rakyat & Dewan Negara)",
        "name_zh": "马来西亚国会 (下议院与上议院)",
        "role": "Publishes official Bills, Acts (e.g., Cybercrimes Bill 2026), Order Papers, and Hansard verbatim debates.",
        "official_url": "https://www.parlimen.gov.my/",
        "tool_url": "https://www.parlimen.gov.my/bills-dewan-rakyat.html?uweb=dr",
    },
    "MACC": {
        "name_en": "Malaysian Anti-Corruption Commission (MACC / SPRM)",
        "name_zh": "马来西亚反贪污委员会 (MACC / SPRM)",
        "role": "Investigates public- and private-sector bribery and abuse of power under the MACC Act 2009.",
        "official_url": "https://www.sprm.gov.my/",
        "tool_url": "https://portaladuan.sprm.gov.my/",
    },
    "INFOBANJIR": {
        "name_en": "JPS Public InfoBanjir (Live River & Flood Telemetry)",
        "name_zh": "水利灌溉局全国实时河流水位与水灾预警网 (Public InfoBanjir)",
        "role": "Real-time Department of Irrigation and Drainage river danger-level telemetry and monsoon rainfall alerts across all states.",
        "official_url": "https://publicinfobanjir.water.gov.my/",
        "tool_url": "https://publicinfobanjir.water.gov.my/",
    },
    "MYCERT": {
        "name_en": "MyCERT (CyberSecurity Malaysia) & SemakMule / NSRC 997",
        "name_zh": "大马网络安全紧急响应中心 (MyCERT) 与皇家警察 SemakMule 查诈系统",
        "role": "National cyber threat advisories; dial 997 (NSRC) for urgent scam bank freezes and check mule accounts on RMP SemakMule.",
        "official_url": "https://www.mycert.org.my/",
        "tool_url": "https://semakmule.rmp.gov.my/",
    },
    "JPDP": {
        "name_en": "Department of Personal Data Protection Malaysia (JPDP)",
        "name_zh": "大马个人资料保护局 (JPDP)",
        "role": "Enforces the Personal Data Protection Act (PDPA), including mandatory 72-hour data breach notifications (Section 12B).",
        "official_url": "https://www.pdp.gov.my/",
        "tool_url": "https://www.pdp.gov.my/",
    },
    "SARAWAK_GOV": {
        "name_en": "Official Portal of the Sarawak Government",
        "name_zh": "砂拉越州政府官方门户",
        "role": "Publishes Premier's Office policies, Sama Jaya / Samalaju industrial updates, PETROS, and SMD Semiconductor initiatives.",
        "official_url": "https://sarawak.gov.my/",
        "tool_url": "https://smdsemiconductor.com/",
    },
    "PMO_SG": {
        "name_en": "Prime Minister's Office Singapore & MTI (JS-SEZ Partner)",
        "name_zh": "新加坡总理公署与贸工部",
        "role": "Official Singapore releases on Leaders' Retreats, RTS Link milestones, and Johor-Singapore SEZ joint frameworks.",
        "official_url": "https://www.pmo.gov.sg/",
        "tool_url": "https://www.mti.gov.sg/",
    },

    # --- International Multilateral, Research & Sports Bodies ---
    "WORLDBANK_MY": {
        "name_en": "World Bank in Malaysia — Research & Economic Monitor",
        "name_zh": "世界银行马来西亚经济与政策研究库",
        "role": "Publishes Malaysia Economic Monitor and empirical sector diagnostics (including the MHIT healthcare claims study).",
        "official_url": "https://www.worldbank.org/en/country/malaysia",
        "tool_url": "https://openknowledge.worldbank.org/",
    },
    "IMF": {
        "name_en": "International Monetary Fund (IMF) — Malaysia & World Economic Outlook",
        "name_zh": "国际货币基金组织 (IMF)",
        "role": "Article IV consultations and World Economic Outlook GDP/PPP forecasts across Malaysia, ASEAN, and major economies.",
        "official_url": "https://www.imf.org/en/Countries/MYS",
        "tool_url": "https://www.imf.org/en/Publications/WEO",
    },
    "ASEAN": {
        "name_en": "ASEAN Secretariat",
        "name_zh": "东盟秘书处 (ASEAN Secretariat)",
        "role": "Official releases on RCEP, ASEAN-Korea FTA (AKFTA), digital economy frameworks, and regional summits.",
        "official_url": "https://asean.org/",
        "tool_url": "https://asean.org/",
    },
    "BWF": {
        "name_en": "Badminton World Federation (BWF)",
        "name_zh": "世界羽联 (BWF)",
        "role": "Headquartered in Kuala Lumpur; official World Tour Finals results, rankings, and tournament calendars.",
        "official_url": "https://bwfbadminton.com/",
        "tool_url": "https://bwfworldtourfinals.bwfbadminton.com/",
    },
    "FIFA_FAM": {
        "name_en": "Football Association of Malaysia (FAM) & FIFA World Rankings",
        "name_zh": "马来西亚足总 (FAM) 与国际足联排名",
        "role": "Official Harimau Malaya national squad updates and FIFA Men's World Ranking tables.",
        "official_url": "https://fam.org.my/",
        "tool_url": "https://inside.fifa.com/fifa-world-ranking/men",
    },
    "EPL": {
        "name_en": "Premier League Official Match Centre",
        "name_zh": "英格兰足球超级联赛官网",
        "role": "Official Premier League fixtures, live tables, and matchweek schedules.",
        "official_url": "https://www.premierleague.com/",
        "tool_url": "https://www.premierleague.com/fixtures",
    },
}


def search_resources(queries: List[str]) -> Dict[str, Dict]:
    if not queries:
        return OFFICIAL_RESOURCES
    out: Dict[str, Dict] = {}
    for q in queries:
        ql = q.lower()
        for key, val in OFFICIAL_RESOURCES.items():
            blob = f"{key} {val['name_en']} {val['name_zh']} {val['role']}".lower()
            if ql in blob:
                out[key] = val
    return out


if __name__ == "__main__":
    print(json.dumps(search_resources(sys.argv[1:]), ensure_ascii=False, indent=2))
