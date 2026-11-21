#!/usr/bin/env python3
"""Playwright visual capture tool for Desenvolve TO UI review.

Captures desktop (1440x900) and mobile (390x844) full-page and region/state
screenshots of the running Desenvolve TO app (default http://127.0.0.1:8000).
Also measures horizontal overflow, detects any residual emoji characters in
rendered DOM text, and verifies zero console/page errors.
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path
from playwright.sync_api import sync_playwright

EMOJI_RE = re.compile(
    r"[\U0001F300-\U0001FAFF\u2600-\u27BF\u231A-\u23FA\u25AA-\u25FE\u2B05-\u2B55\uFE0F]"
)


def audit_page(page, label: str) -> dict:
    metrics = page.evaluate(
        """() => {
            const docEl = document.documentElement;
            const body = document.body;
            const visibleText = body ? body.innerText : '';
            const svgs = document.querySelectorAll('svg.ico, svg.dto-ico').length;
            return {
                viewportWidth: window.innerWidth,
                scrollWidth: Math.max(docEl.scrollWidth, body ? body.scrollWidth : 0),
                scrollHeight: Math.max(docEl.scrollHeight, body ? body.scrollHeight : 0),
                visibleText: visibleText,
                svgIconCount: svgs,
            };
        }"""
    )
    emojis = sorted(set(EMOJI_RE.findall(metrics["visibleText"])))
    return {
        "label": label,
        "viewportWidth": metrics["viewportWidth"],
        "scrollWidth": metrics["scrollWidth"],
        "overflowPx": max(0, metrics["scrollWidth"] - metrics["viewportWidth"]),
        "scrollHeight": metrics["scrollHeight"],
        "svgIconCount": metrics["svgIconCount"],
        "renderedEmojis": emojis,
    }


def capture(url: str, out_dir: Path) -> dict:
    out_dir.mkdir(parents=True, exist_ok=True)
    report: dict = {"url": url, "out_dir": str(out_dir), "views": [], "errors": []}

    with sync_playwright() as p:
        browser = p.chromium.launch(headless=True)

        # --- DESKTOP 1440x900 ---
        ctx_d = browser.new_context(viewport={"width": 1440, "height": 900}, device_scale_factor=1)
        page = ctx_d.new_page()
        page.on("pageerror", lambda err: report["errors"].append(f"desktop:pageerror:{err}"))
        page.on(
            "console",
            lambda msg: report["errors"].append(f"desktop:console:{msg.text}")
            if msg.type == "error"
            else None,
        )

        page.goto(url, wait_until="networkidle", timeout=30000)
        page.wait_for_timeout(500)

        # 1. Desktop Trilha Step 1 (hero + topbar + step 1)
        page.screenshot(path=str(out_dir / "desktop-trilha-step1-above-fold.png"))
        page.screenshot(path=str(out_dir / "desktop-trilha-step1-full.png"), full_page=True)
        report["views"].append(audit_page(page, "desktop-trilha-step1"))

        # Topbar + header crop
        topbar_clip = page.evaluate(
            """() => {
                const h = document.querySelector('header');
                const r = h ? h.getBoundingClientRect() : { bottom: 180 };
                return { x: 0, y: 0, width: 1440, height: Math.min(260, Math.ceil(r.bottom + 12)) };
            }"""
        )
        page.screenshot(path=str(out_dir / "desktop-topbar-header.png"), clip=topbar_clip)

        # 2. Desktop Trilha Step 2 (select preset & inspect form)
        page.fill("#trilhaNome", "Queijaria Capim Dourado Ltda")
        page.evaluate("trilhaGoTo(2)")
        page.wait_for_timeout(400)
        page.screenshot(path=str(out_dir / "desktop-trilha-step2-full.png"), full_page=True)
        report["views"].append(audit_page(page, "desktop-trilha-step2"))

        # 2b. Desktop Trilha Step 4 (populate via preset & evaluate -> real verdict, KPIs, What-If, Agency Dispatch)
        page.select_option("#trilhaPreset", index=1)
        page.wait_for_timeout(300)
        page.evaluate("trilhaFinish()")
        page.wait_for_timeout(1600)
        page.screenshot(path=str(out_dir / "desktop-trilha-step4-full.png"), full_page=True)
        report["views"].append(audit_page(page, "desktop-trilha-step4"))

        # 3. Desktop Modo Tecnico — new page so #tecnico triggers DOMContentLoaded + Duty Charque evaluate
        page2 = ctx_d.new_page()
        page2.on("pageerror", lambda err: report["errors"].append(f"desktop-tec:pageerror:{err}"))
        page2.goto(url + "/#tecnico", wait_until="networkidle", timeout=30000)
        page2.wait_for_timeout(1400)
        page2.screenshot(path=str(out_dir / "desktop-tecnico-simulador-top.png"))
        page2.screenshot(path=str(out_dir / "desktop-tecnico-resultados.png"), full_page=True)
        report["views"].append(audit_page(page2, "desktop-tecnico-resultados"))

        # Switch to Demonstrativos (table density check)
        page2.evaluate("switchTab('planilha')")
        page2.wait_for_timeout(700)
        page2.screenshot(path=str(out_dir / "desktop-tecnico-demonstrativos.png"))
        report["views"].append(audit_page(page2, "desktop-tecnico-demonstrativos"))

        # Switch to Documentos & Liberacao (populated with Duty Charque checklist & badges!)
        page2.evaluate("switchTab('liberacao')")
        page2.wait_for_timeout(800)
        page2.screenshot(path=str(out_dir / "desktop-tecnico-liberacao.png"), full_page=True)
        report["views"].append(audit_page(page2, "desktop-tecnico-liberacao"))

        # Switch to Gestao de Atendimento (empty/auth states + buttons)
        page2.evaluate("switchTab('processos')")
        page2.wait_for_timeout(500)
        page2.screenshot(path=str(out_dir / "desktop-tecnico-processos.png"))
        report["views"].append(audit_page(page2, "desktop-tecnico-processos"))
        page2.close()

        ctx_d.close()

        # --- MOBILE 390x844 ---
        ctx_m = browser.new_context(viewport={"width": 390, "height": 844}, device_scale_factor=1)
        mpage = ctx_m.new_page()
        mpage.on("pageerror", lambda err: report["errors"].append(f"mobile:pageerror:{err}"))
        mpage.goto(url, wait_until="networkidle", timeout=30000)
        mpage.wait_for_timeout(450)
        mpage.screenshot(path=str(out_dir / "mobile-trilha-step1-top.png"))
        mpage.screenshot(path=str(out_dir / "mobile-trilha-step1-full.png"), full_page=True)
        report["views"].append(audit_page(mpage, "mobile-trilha-step1"))

        # Mobile 360px overflow check (spec §3: Responsivo 360px sem overflow horizontal)
        mpage.set_viewport_size({"width": 360, "height": 800})
        mpage.wait_for_timeout(250)
        report["views"].append(audit_page(mpage, "mobile-360-trilha-step1"))

        mpage.evaluate("toggleExpertMode(true)")
        mpage.wait_for_timeout(500)
        report["views"].append(audit_page(mpage, "mobile-360-tecnico-simulador"))
        mpage.set_viewport_size({"width": 390, "height": 844})
        mpage.wait_for_timeout(250)
        mpage.screenshot(path=str(out_dir / "mobile-tecnico-simulador-top.png"))

        ctx_m.close()
        browser.close()

    (out_dir / "report.json").write_text(
        json.dumps(report, indent=2, ensure_ascii=False), encoding="utf-8"
    )
    return report


def main() -> int:
    parser = argparse.ArgumentParser(description="Capture Desenvolve TO UI screenshots.")
    parser.add_argument("--url", default="http://127.0.0.1:8000", help="Target app URL")
    parser.add_argument("--out", required=True, help="Output directory for PNGs and report.json")
    args = parser.parse_args()
    rep = capture(args.url, Path(args.out))
    print(json.dumps(rep, indent=2, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    sys.exit(main())
