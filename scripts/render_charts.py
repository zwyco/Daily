#!/usr/bin/env python3
"""Pixel-Perfect 2x Retina PNG Infographic Renderer (`docs/assets/*.png`).

Why PNG via Headless Chrome/Chromium + Pillow instead of raw SVG?
  Raw `<svg>` files rendered inside GitHub `<img>` tags suffer from unpredictable
  browser default font widths—causing titles to clip off the right edge and pill
  labels to collide. By laying out cards in real responsive HTML/CSS Flexbox and
  capturing a 2x Retina screenshot cropped tightly around `#card` via Pillow, text
  wraps naturally and NEVER clips or overlaps on any phone or desktop screen!
"""
import os
import pathlib
import shutil
import subprocess
import tempfile
from typing import Optional

from PIL import Image, ImageChops

ROOT = pathlib.Path(__file__).resolve().parent.parent
ASSETS_DIR = ROOT / "docs" / "assets"
ASSETS_DIR.mkdir(parents=True, exist_ok=True)


def find_browser() -> Optional[str]:
    candidates = [
        "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome",
        "/Applications/Brave Browser.app/Contents/MacOS/Brave Browser",
        shutil.which("chromium-browser"),
        shutil.which("chromium"),
        shutil.which("google-chrome"),
    ]
    return next((c for c in candidates if c and os.path.exists(c)), None)


def render_html_card_to_png(html_body: str, out_png: pathlib.Path, width_px: int = 860) -> pathlib.Path:
    browser = find_browser()
    if not browser:
        raise RuntimeError("No Chrome/Chromium binary found for Retina PNG rendering.")

    full_html = f"""<!DOCTYPE html>
<html>
<head>
<meta charset="utf-8">
<style>
  * {{ box-sizing: border-box; margin: 0; padding: 0; }}
  body {{
    background: #020617;
    padding: 24px;
    font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, "PingFang SC", "Hiragino Sans GB", "Noto Sans CJK SC", sans-serif;
    width: {width_px + 48}px;
  }}
  .card {{
    width: {width_px}px;
    background: linear-gradient(145deg, #0f172a 0%, #111c33 100%);
    border: 1.5px solid #334155;
    border-radius: 16px;
    padding: 24px 26px;
    color: #f8fafc;
  }}
  .eyebrow {{
    font-size: 11px;
    font-weight: 700;
    letter-spacing: 0.08em;
    text-transform: uppercase;
    color: #38bdf8;
    margin-bottom: 6px;
  }}
  .title {{
    font-size: 19px;
    font-weight: 800;
    line-height: 1.32;
    color: #ffffff;
    margin-bottom: 6px;
  }}
  .subtitle {{
    font-size: 12.8px;
    line-height: 1.45;
    color: #94a3b8;
    margin-bottom: 18px;
  }}
  .grid-2 {{
    display: grid;
    grid-template-columns: 1fr 1fr;
    gap: 16px;
  }}
  .grid-3 {{
    display: grid;
    grid-template-columns: 1fr 1fr 1fr;
    gap: 14px;
  }}
  .panel {{
    background: #1e293b;
    border-radius: 12px;
    padding: 16px;
    display: flex;
    flex-direction: column;
    gap: 10px;
  }}
  .panel.blue {{ border: 1.5px solid #38bdf8; }}
  .panel.amber {{ border: 1.5px solid #f59e0b; }}
  .panel.green {{ border: 1.5px solid #10b981; }}
  .panel-title {{
    font-size: 14.5px;
    font-weight: 800;
    line-height: 1.3;
  }}
  .blue .panel-title {{ color: #38bdf8; }}
  .amber .panel-title {{ color: #fbbf24; }}
  .green .panel-title {{ color: #34d399; }}
  .panel-sub {{
    font-size: 11.8px;
    color: #cbd5e1;
  }}
  .bar-row {{
    display: flex;
    gap: 6px;
    width: 100%;
  }}
  .pill {{
    padding: 7px 10px;
    border-radius: 7px;
    font-size: 11.2px;
    font-weight: 700;
    line-height: 1.25;
    color: #ffffff;
    text-align: center;
  }}
  .pill.doc {{ background: #0284c7; flex: 0 0 auto; }}
  .pill.lab {{ background: #0ea5e9; flex: 1; }}
  .pill.uncapped {{ background: #d97706; flex: 1; }}
  .highlight-stat {{
    font-size: 13.5px;
    font-weight: 800;
    color: #f8fafc;
  }}
  .amber .highlight-stat {{ color: #fde68a; }}
  ul.clean {{
    list-style: none;
    display: flex;
    flex-direction: column;
    gap: 6px;
    font-size: 11.8px;
    line-height: 1.4;
    color: #cbd5e1;
  }}
  .tag-box {{
    margin-top: auto;
    background: #0f172a;
    border-radius: 8px;
    padding: 9px 11px;
    font-size: 11.2px;
    line-height: 1.4;
    color: #cbd5e1;
  }}
  .tag-label-bad {{ color: #fca5a5; font-weight: 700; display: block; margin-bottom: 2px; }}
  .tag-label-good {{ color: #6ee7b7; font-weight: 700; display: block; margin-bottom: 2px; }}
  .footer {{
    margin-top: 16px;
    padding-top: 10px;
    border-top: 1px solid #1e293b;
    font-size: 11px;
    color: #64748b;
    display: flex;
    justify-content: space-between;
  }}
</style>
</head>
<body>
{html_body}
</body>
</html>"""

    with tempfile.TemporaryDirectory() as td:
        html_path = pathlib.Path(td) / "card.html"
        raw_png = pathlib.Path(td) / "raw.png"
        html_path.write_text(full_html, encoding="utf-8")

        cmd = [
            browser,
            "--headless",
            "--disable-gpu",
            "--hide-scrollbars",
            "--force-device-scale-factor=2",
            f"--window-size={width_px + 96},1100",
            f"--screenshot={raw_png}",
            f"file://{html_path}",
        ]
        subprocess.run(cmd, check=True, capture_output=True, timeout=30)

        # Auto-trim dark outer background (#020617) cleanly with 16px padding
        im = Image.open(raw_png).convert("RGB")
        bg = Image.new("RGB", im.size, im.getpixel((2, 2)))
        diff = ImageChops.difference(im, bg)
        bbox = diff.getbbox()
        if bbox:
            pad = 16
            left = max(0, bbox[0] - pad)
            top = max(0, bbox[1] - pad)
            right = min(im.width, bbox[2] + pad)
            bottom = min(im.height, bbox[3] + pad)
            im = im.crop((left, top, right, bottom))
        out_png.parent.mkdir(parents=True, exist_ok=True)
        im.save(out_png, format="PNG", optimize=True)
    return out_png


def build_2026_12_26_charts() -> None:
    # Chart 1: Malaysian Private Hospital Billing Paradox
    hospital_html = """
    <div class="card">
      <div class="eyebrow">MalaysianNews Data Breakdown · Healthcare &amp; Insurance</div>
      <div class="title">Why Malaysian Private Hospital Bills Jump With a Medical Card (Schedule 13 Paradox)</div>
      <div class="subtitle">World Bank Malaysia MHIT Claims Study: ~75% of Malaysia's ~15% annual medical inflation comes from volume &amp; itemized utilization intensity—not doctor consultation fees.</div>
      <div class="grid-2">
        <div class="panel blue">
          <div class="panel-title">💵 Cash / Self-Pay Patient (自费现金价)</div>
          <div class="panel-sub">Same Minor Procedure · Daycare / Lean Package</div>
          <div class="bar-row">
            <div class="pill doc">Doctor Fee (Capped)</div>
            <div class="pill lab">Essential Labs &amp; Meds</div>
          </div>
          <div class="highlight-stat">Typical Total: RM 4,500 – RM 6,000</div>
          <ul class="clean">
            <li>• Done as Daycare (no unnecessary overnight ward stay)</li>
            <li>• Upfront package pricing; patient checks every line item</li>
            <li>• Lean consumables &amp; standard medication list</li>
          </ul>
        </div>
        <div class="panel amber">
          <div class="panel-title">💳 Cashless Guarantee Letter / GL (医药卡担保信)</div>
          <div class="panel-sub">Same Procedure · Admitted Inpatient + Full Itemization</div>
          <div class="bar-row">
            <div class="pill doc">Doctor (Capped)</div>
            <div class="pill uncapped">Uncapped Supplies, Scans, Drugs &amp; Ward</div>
          </div>
          <div class="highlight-stat">Typical Total: RM 9,500 – RM 14,000 (+80% to +130%)</div>
          <ul class="clean">
            <li>• Doctor fee legally capped under PHFSA 1998 Schedule 13</li>
            <li>• Hospital shifts profit engine to uncapped swabs/labs/drugs</li>
            <li>• BNM regulates insurers; MOH regulates hospitals (split power!)</li>
          </ul>
        </div>
      </div>
      <div class="footer">
        <span>Sources: World Bank Malaysia MHIT Claims Study · BNM RESET Strategy · PHFSA 1998 Schedule 13</span>
        <span>MalaysianNews (CC BY-NC 4.0)</span>
      </div>
    </div>
    """
    render_html_card_to_png(hospital_html, ASSETS_DIR / "2026-12-26-hospital-bill-paradox.png")

    # Chart 2: Malaysia's 2027 Three-Engine Semiconductor & AI Map
    poles_html = """
    <div class="card">
      <div class="eyebrow">MalaysianNews Industrial Map · Semiconductors, Energy &amp; FDI</div>
      <div class="title">Malaysia's 2027 Three-Engine Semiconductor &amp; AI Corridor Map</div>
      <div class="subtitle">How multinational chipmakers arbitrage engineering talent, Singapore proximity, and green hydropower across West &amp; East Malaysia.</div>
      <div class="grid-3">
        <div class="panel blue">
          <div class="panel-title">1. Penang + Kedah Kulim</div>
          <div class="panel-sub">IC Design &amp; Advanced OSAT Core</div>
          <ul class="clean">
            <li>• 50-year E&amp;E supplier density</li>
            <li>• Penang 2040 IC design push</li>
            <li>• Anchors ~13% global ATP trade</li>
          </ul>
          <div class="tag-box">
            <span class="tag-label-bad">Ground Bottleneck (现实瓶颈):</span>
            Tight industrial land &amp; intense fab-to-fab engineer poaching.
          </div>
        </div>
        <div class="panel amber">
          <div class="panel-title">2. Johor (JS-SEZ Corridor)</div>
          <div class="panel-sub">SG Spillover, AI Data Centres &amp; Mfg</div>
          <ul class="clean">
            <li>• Joint launch: Early 2027 + RTS Link</li>
            <li>• ~45% approved FDI in execution</li>
            <li>• 7-day 'Johor Super Lane' permits</li>
          </ul>
          <div class="tag-box">
            <span class="tag-label-bad">Ground Bottleneck (现实瓶颈):</span>
            TNB grid/water screening &amp; 3.2x SGD wage pull on local SMEs.
          </div>
        </div>
        <div class="panel green">
          <div class="panel-title">3. Sarawak (Kuching / Bintulu)</div>
          <div class="panel-sub">Green Hydro Wafer &amp; Power Chips</div>
          <ul class="clean">
            <li>• WD RM 1.8B glass substrate plant</li>
            <li>• OCI Tokuyama RM 2B polysilicon</li>
            <li>• Local 'keteq.GaN' + US$1B AI hub</li>
          </ul>
          <div class="tag-box">
            <span class="tag-label-good">Secret Edge (核心杀手锏):</span>
            Low-cost renewable hydropower meets EU/US clean-chip rules.
          </div>
        </div>
      </div>
      <div class="footer">
        <span>Sources: MIDA · 13th Malaysia-Singapore Leaders' Retreat · Sarawak Gov &amp; SMD Semiconductor</span>
        <span>MalaysianNews (CC BY-NC 4.0)</span>
      </div>
    </div>
    """
    render_html_card_to_png(poles_html, ASSETS_DIR / "2026-12-26-malaysia-3-tech-poles.png")

    # Chart 3: World & ASEAN Geopolitical Spillover to Malaysia
    world_html = """
    <div class="card">
      <div class="eyebrow">MalaysianNews Global Desk · World Events &amp; Malaysian Spillover</div>
      <div class="title">Four Global &amp; ASEAN Shifts Moving the World Today (26 Dec 2026)</div>
      <div class="subtitle">Why international headlines from Kyiv and Helsinki to Washington, Beijing, Tehran, and Hanoi directly ripple into Malaysian pockets in 2027.</div>
      <div class="grid-2">
        <div class="panel amber">
          <div class="panel-title">1. Europe: Kyiv Truce Collapse &amp; Finland Intercept</div>
          <ul class="clean">
            <li>• 48h Christmas truce expired Dec 25; Russian missiles hit Kyiv</li>
            <li>• Finland intercepted suspected armed Kh-101 cruise missile</li>
            <li>• <strong>MY Impact:</strong> Keeps global gold ($3,642) &amp; defence risk high</li>
          </ul>
        </div>
        <div class="panel blue">
          <div class="panel-title">2. US-China: Tougher AI Chip Curbs &amp; Warnings</div>
          <ul class="clean">
            <li>• Washington signals stricter advanced AI chip export controls</li>
            <li>• Beijing warns of global semiconductor supply-chain disruption</li>
            <li>• <strong>MY Impact:</strong> Tighter end-user audits on MY data centres/OSAT</li>
          </ul>
        </div>
        <div class="panel amber">
          <div class="panel-title">3. Middle East: Hormuz Standoff &amp; $90.80 Brent</div>
          <ul class="clean">
            <li>• Iran rules out active US talks; Saudi intercepts Houthi missile</li>
            <li>• Maritime risk props Brent crude near $90.80/bbl into year-end</li>
            <li>• <strong>MY Impact:</strong> Lifts Petronas LNG revenue; tests 2027 RON95 float</li>
          </ul>
        </div>
        <div class="panel green">
          <div class="panel-title">4. ASEAN: Vietnam Passes Thailand as #2 Economy</div>
          <ul class="clean">
            <li>• IMF PPP projection: Vietnam ($2.06T) overtakes Thailand ($1.98T)</li>
            <li>• Bangkok launches 'Reinvent Thailand 2030' 7-sector tax push</li>
            <li>• <strong>MY Impact:</strong> Fiercer ASEAN battle for electronics &amp; EV FDI</li>
          </ul>
        </div>
      </div>
      <div class="footer">
        <span>Sources: Reuters · BBC World · The Guardian · Al Jazeera · IMF WEO · ASEAN Secretariat</span>
        <span>MalaysianNews (CC BY-NC 4.0)</span>
      </div>
    </div>
    """
    render_html_card_to_png(world_html, ASSETS_DIR / "2026-12-26-world-asean-radar.png")
    print("Rendered Retina PNG charts successfully.")


if __name__ == "__main__":
    build_2026_12_26_charts()
