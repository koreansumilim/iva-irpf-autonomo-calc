#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Cuentasol — Calculadora de IVA / IRPF Autónomo (iva-irpf-autonomo-calc)
로컬 Playwright 전수 검증

실행 (프로젝트 루트 기준):
    python3 tests/verify.py
"""
import json
import os
import re
import socket
import subprocess
import sys
import time
from decimal import Decimal, ROUND_HALF_UP

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
PREVIEWS = os.path.join(ROOT, "previews")
REPORT_PATH = os.path.join(HERE, "report.json")
TODAY = "2026-12-23"
DEPLOY_URL = "https://koreansumilim.github.io/iva-irpf-autonomo-calc/"
PROMO_URL = "https://standby76.gumroad.com/l/kit-autonomo-emprendedor-2027"

BUNDLED_LIBS = "/workspace/.local/chromium-deps/root/usr/lib/x86_64-linux-gnu"
if os.path.isdir(BUNDLED_LIBS):
    cur = os.environ.get("LD_LIBRARY_PATH", "")
    if BUNDLED_LIBS not in cur:
        os.environ["LD_LIBRARY_PATH"] = BUNDLED_LIBS + (":" + cur if cur else "")

from playwright.sync_api import sync_playwright  # noqa: E402

results = []


def check(cid, name, cond, detail=""):
    ok = bool(cond)
    results.append({"id": cid, "name": name, "ok": ok, "detail": str(detail)[:500]})
    print(f"[{'PASS' if ok else 'FAIL'}] {cid} — {name}" + (f" :: {detail}" if detail else ""))
    return ok


def N(s):
    return re.sub(r"\s+", " ", str(s).replace("\u00a0", " ").replace("\u202f", " ")).strip()


def free_port():
    s = socket.socket(); s.bind(("127.0.0.1", 0)); port = s.getsockname()[1]; s.close(); return port


def start_server():
    port = free_port()
    proc = subprocess.Popen([sys.executable, "-m", "http.server", str(port), "--bind", "127.0.0.1"], cwd=ROOT,
                            stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    end = time.time() + 10
    while time.time() < end:
        with socket.socket() as s:
            if s.connect_ex(("127.0.0.1", port)) == 0:
                return proc, f"http://127.0.0.1:{port}"
        time.sleep(0.1)
    raise RuntimeError("server did not start")


class ConsoleTracker:
    def __init__(self, base_origin):
        self.base_origin = base_origin
        self.console_errors = []; self.page_errors = []; self.external_requests = []; self.failed_requests = []

    def attach(self, page, label=""):
        def on_console(msg):
            if msg.type == "error":
                self.console_errors.append(f"{label}: {msg.text}")

        def on_pageerror(err):
            self.page_errors.append(f"{label}: {err}")

        def on_request(req):
            url = req.url
            if url.startswith("data:") or url.startswith("blob:"):
                return
            if not url.startswith(self.base_origin):
                (self.external_requests.append(f"{label}: {url}") if ("goatcounter" not in url and "gc.zgo.at" not in url) else None)

        def on_failed(req):
            if req.url.startswith("data:"):
                return
            self.failed_requests.append(f"{label}: {req.url}")

        page.on("console", on_console); page.on("pageerror", on_pageerror)
        page.on("request", on_request); page.on("requestfailed", on_failed)


def overflow_info(page):
    return page.evaluate("""() => {
        const de = document.documentElement; const win = window.innerWidth; const offenders = [];
        document.querySelectorAll('body *').forEach(el => {
            if (el.closest('.skip-link')) return;
            const cs = getComputedStyle(el);
            if (cs.display === 'none' || cs.visibility === 'hidden') return;
            let anc = el.parentElement, inScroll = false;
            while (anc && anc !== document.body) {
                const acs = getComputedStyle(anc);
                if (/(auto|scroll|hidden)/.test(acs.overflowX)) { inScroll = true; break; }
                anc = anc.parentElement;
            }
            if (inScroll) return;
            const r = el.getBoundingClientRect();
            if (r.width > 0 && (r.right > win + 1 || r.left < -1)) {
                offenders.push({tag: el.tagName, cls: el.className && String(el.className).slice(0, 60), left: Math.round(r.left), right: Math.round(r.right)});
            }
        });
        return {docScrollWidth: de.scrollWidth, innerWidth: win, offenders: offenders.slice(0, 8)};
    }""")


def text_overflow(page):
    return page.evaluate("""() => {
        const out = [];
        document.querySelectorAll('body *').forEach(el => {
            const cs = getComputedStyle(el);
            if (cs.display === 'none' || cs.visibility === 'hidden') return;
            if (/(auto|scroll|hidden)/.test(cs.overflowX)) return;
            if (el.scrollWidth > el.clientWidth + 2 && el.clientWidth > 0) {
                out.push({tag: el.tagName, cls: String(el.className || '').slice(0, 40), sw: el.scrollWidth, cw: el.clientWidth});
            }
        });
        return out.slice(0, 6);
    }""")


def no_overflow(page, label):
    o = overflow_info(page)
    check("overflow." + label, f"가로 스크롤 없음 ({label})",
          o["docScrollWidth"] <= o["innerWidth"] + 1 and not o["offenders"] and o["innerWidth"] <= 390 + 1 if "mobile" in label else
          o["docScrollWidth"] <= o["innerWidth"] + 1 and not o["offenders"], o)


# ---------------- Independent Python reference ----------------
def ref_compute(mode="base", currency="EUR", amount=1000, iva_rate=21, irpf_rate=15):
    if mode == "total":
        total = amount
        base = amount / (1 + iva_rate / 100.0)
        iva = total - base
    else:
        base = amount
        iva = base * iva_rate / 100.0
        total = base + iva
    irpf = base * irpf_rate / 100.0
    neto = total - irpf
    return {"base": base, "iva": iva, "total": total, "irpf": irpf, "neto": neto,
            "baseShare": base / total if total > 0 else 0, "ivaShare": iva / total if total > 0 else 0}


def r2(x):
    return float(Decimal(str(float(x))).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP))


def es_money(x, cur="EUR"):
    d = Decimal(str(r2(x))).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
    s = f"{d:,.2f}".replace(",", "X").replace(".", ",").replace("X", ".")
    sym = "€" if cur == "EUR" else "$"
    return s + " " + sym


def make_og_image(browser, path):
    html_tpl = """<!DOCTYPE html><html lang="es"><head><meta charset="utf-8"><style>
      *{box-sizing:border-box;margin:0;padding:0}
      body{width:1200px;height:630px;overflow:hidden;font-family:"Segoe UI","Liberation Sans",FreeSans,Arial,sans-serif;background:#F2FBF8;position:relative}
      .d1{position:absolute;right:-110px;top:-120px;width:460px;height:460px;border-radius:50%;background:#FFF3C7}
      .d2{position:absolute;left:-100px;bottom:-130px;width:380px;height:380px;border-radius:50%;background:#DCEFFA}
      .wrap{position:relative;width:100%;height:100%;padding:48px 64px;display:flex;flex-direction:column;justify-content:space-between}
      .brand{display:flex;align-items:center;gap:14px;font-weight:800;font-size:30px;color:#1E3038}
      .mark{width:56px;height:56px;border-radius:18px;background:#FFF1BF;display:flex;align-items:center;justify-content:center}
      .eyebrow{display:inline-block;margin-top:16px;padding:6px 14px;background:#D6F2EC;border-radius:999px;color:#167067;font-weight:800;font-size:15px;letter-spacing:1.2px;text-transform:uppercase}
      h1{font-weight:800;font-size:66px;line-height:1.02;letter-spacing:-2px;color:#1E3038;margin-top:14px}
      h1 em{font-style:normal;color:#C9502F;background:linear-gradient(transparent 62%, #FFF3C7 62%)}
      p.sub{margin-top:12px;font-size:21px;color:#5C7179;font-weight:600}
      .chips{display:flex;gap:10px;margin-top:16px;flex-wrap:wrap}
      .chips span{font-size:15px;font-weight:800;padding:6px 13px;border-radius:999px}
      .c1{background:#FFF3C7;color:#7A5A0A;border:1px solid #F0DA98}
      .c2{background:#FFE4DB;color:#C9502F;border:1px solid #F7C5B5}
      .c3{background:#D6F2EC;color:#167067;border:1px solid #B4E1D7}
      .panel{position:absolute;right:64px;top:104px;width:340px;background:#fff;border:1px solid #D6ECE6;border-top:7px solid #FFC94A;border-radius:24px;padding:20px;box-shadow:0 22px 44px -26px rgba(20,74,68,.4)}
      .ph{display:flex;justify-content:space-between;align-items:center;font-size:11px;font-weight:800;letter-spacing:1px;text-transform:uppercase;color:#5C7179}
      .ph span{background:#D6F2EC;color:#167067;border-radius:999px;padding:3px 9px;letter-spacing:0}
      .big{font-size:46px;font-weight:800;color:#167067;letter-spacing:-1px;margin-top:2px}
      .row{display:flex;justify-content:space-between;font-size:13px;color:#5C7179;padding:6px 0;border-bottom:1px dashed #D6ECE6}
      .row b{color:#1E3038}
      .tot{font-weight:800}.net{font-weight:800;color:#167067;border-bottom:0;font-size:16px}
    </style></head><body>
    <div class="d1"></div><div class="d2"></div>
    <div class="wrap">
      <div>
        <div class="brand"><span class="mark"><svg width="34" height="34" viewBox="0 0 40 40" fill="none"><circle cx="20" cy="20" r="10" fill="#FFB347"/><g stroke="#F2765A" stroke-width="3" stroke-linecap="round"><path d="M20 4v4M20 32v4M4 20h4M32 20h4M8.7 8.7l2.8 2.8M28.5 28.5l2.8 2.8M31.3 8.7l-2.8 2.8M11.5 28.5l-2.8 2.8"/></g></svg></span>Cuentasol <span style="font-weight:600;font-size:18px;color:#5C7179">· por KJI Studio</span></div>
        <div class="eyebrow">IVA e IRPF · Autónomos · 2026</div>
        <h1 style="max-width:720px">Tu factura,<br><em>al céntimo</em></h1>
        <p class="sub">Base imponible · IVA · Retención IRPF → Neto a cobrar</p>
        <div class="chips"><span class="c1">IVA 21 / 10 / 4 / 0 %</span><span class="c2">IRPF 15 / 7 / 0 %</span><span class="c3">EUR · USD · MXN</span></div>
      </div>
    </div>
      <div class="panel">
        <div class="ph">Ejemplo de factura <span>IVA 21 % · IRPF 15 %</span></div>
        <div class="big">1.060,00 €</div>
        <div class="row"><span>Base imponible</span><b>1.000,00 €</b></div>
        <div class="row"><span>+ IVA 21 %</span><b>210,00 €</b></div>
        <div class="row tot"><span>Total factura</span><b>1.210,00 €</b></div>
        <div class="row"><span>− Retención 15 %</span><b>150,00 €</b></div>
        <div class="row net"><span>Neto a cobrar</span><b>1.060,00 €</b></div>
      </div>
    </body></html>"""
    page = browser.new_page(viewport={"width": 1200, "height": 630}, device_scale_factor=1)
    page.set_content(html_tpl, wait_until="load")
    page.wait_for_timeout(200)
    page.screenshot(path=path)
    page.close()


def main():
    os.makedirs(PREVIEWS, exist_ok=True)
    proc, base = start_server()
    origin = base
    try:
        html = open(os.path.join(ROOT, "index.html"), encoding="utf-8").read()
        cfg_src = open(os.path.join(ROOT, "config.js"), encoding="utf-8").read()
        app_src = open(os.path.join(ROOT, "app.js"), encoding="utf-8").read()
        css_src = open(os.path.join(ROOT, "styles.css"), encoding="utf-8").read()
        robots = open(os.path.join(ROOT, "robots.txt"), encoding="utf-8").read()
        sitemap = open(os.path.join(ROOT, "sitemap.xml"), encoding="utf-8").read()
        allsrc = html + cfg_src + app_src + css_src

        check("static.files", "핵심 파일 존재", all(os.path.exists(os.path.join(ROOT, f)) for f in
              ["index.html", "styles.css", "app.js", "config.js", "robots.txt", "sitemap.xml", ".nojekyll"]))
        check("seo.lang", "html lang=es", '<html lang="es">' in html)
        check("seo.title", "title에 Calculadora de IVA e IRPF·Autónomos·Factura·Neto a Cobrar·Cuentasol",
              all(x in html for x in ["<title>", "Calculadora de IVA e IRPF", "Autónomos", "Factura", "Neto a Cobrar", "Cuentasol"]))
        check("seo.description", "meta description 포함", 'name="description"' in html and "Calculadora gratuita de factura" in html and "retención de IRPF" in html and "MXN" in html)
        check("seo.keywords", "meta keywords 포함", 'name="keywords"' in html)
        check("seo.canonical", "canonical = 배포 URL", f'rel="canonical" href="{DEPLOY_URL}"' in html)
        check("seo.og", "OG title/description/url/image/type/locale es_ES", all(x in html for x in [
            'property="og:title"', 'property="og:description"', f'property="og:url" content="{DEPLOY_URL}"',
            f'property="og:image" content="{DEPLOY_URL}previews/og.png"', 'property="og:type" content="website"', 'property="og:locale" content="es_ES"']))
        check("seo.twitter", "twitter summary_large_image", 'name="twitter:card" content="summary_large_image"' in html and f'name="twitter:image" content="{DEPLOY_URL}previews/og.png"' in html)
        check("seo.verify_meta", "google-site-verification meta tag", '<meta name="google-site-verification" content="mgAqCzNkf-Hafx-MFRhesnmiX5JUXHTx2pTtI01GIb0" />' in html)
        check("seo.robots_txt", "robots.txt Allow + Sitemap", "Allow: /" in robots and "iva-irpf-autonomo-calc/sitemap.xml" in robots)
        check("seo.sitemap", "sitemap.xml loc + lastmod 2026-12-23", f"<loc>{DEPLOY_URL}</loc>" in sitemap and f"<lastmod>{TODAY}</lastmod>" in sitemap)
        check("rules.no_coupang", "쿠팡 문자열 0건", "coupang" not in allsrc.lower())
        check("rules.no_affiliate", "해외 제휴 링크(EverBee·ListingPull·via=sumi) 0건 — 최종 지시 반영",
              "everbee" not in allsrc.lower() and "listingpull" not in allsrc.lower() and "via=sumi" not in allsrc.lower())
        check("rules.brand", "브랜드 KJI Studio + 실명·개인 공방명 0건",
              "KJI Studio" in html and "KJI Studio" in cfg_src and all(x not in html for x in ["임총괄", "경자이", "atelierbloom", "sooml"]))
        bad = ["100 % exacto", "100% exacto", "100 % exacta", "validez legal", "validez jurídica", "gobd",
               "garantizado", "sin riesgo de multa", "libre de sanciones", "cálculo definitivo"]
        check("rules.no_forbidden", "금지 표현 0건", not any(w.lower() in (html + cfg_src + app_src).lower() for w in bad))
        text_only = re.sub(r"<script.*?</script>", " ", html, flags=re.S)
        text_only = re.sub(r"<style.*?</style>", " ", text_only, flags=re.S)
        text_only = re.sub(r"<[^>]+>", " ", text_only)
        vos = re.findall(r"\b(vosotros|vosotras|os)\b", text_only, flags=re.I)
        check("rules.neutral_es", "중립 스페인어 (vosotros/vosotras 0건)", len(vos) == 0, vos[:8])
        check("rules.official_links", "공식 출처 링크(Tipos IVA 2026 AEAT·Retenciones AEAT·BOE LIVA·BOE RIRPF·AEAT IVA·IRPF) 포함",
              "Tipos_IVA_2026.pdf" in html and "7_1-cuadro-relacion-tipos-retencion-porcentaje.html" in html
              and "boe.es/buscar/act.php?id=BOE-A-1992-28740" in html and "boe.es/buscar/act.php?id=BOE-A-2007-6820" in html
              and "sede.agenciatributaria.gob.es/Sede/iva.html" in html and "sede.agenciatributaria.gob.es/Sede/irpf.html" in html)
        check("rules.disclaimer", "면책 문구(세무 자문 아님·운영 참고용·공식 기관/전문가 확인) 포함",
              "Orientación, no es asesoramiento fiscal" in html and "No sustituye el asesoramiento fiscal" in html
              and "Agencia Tributaria o con un profesional" in html)
        check("rules.checked_date", "2026-12-23 확인·기준 표기", "23 de diciembre de 2026" in html and "Ley 37/1992" in html and "RD 439/2007" in html)
        check("rules.rates", "IVA 21/10/4/0·IRPF 15/7/1/19/0·MX 16/8 명시",
              all(x in html for x in ["21 %", "10 %", "4 %", "0 %", "15 %", "7 %", "1 %", "19 %", "16 %", "8 %", "IGIC"]))

        blocks = re.findall(r'<script type="application/ld\+json">(.*?)</script>', html, re.S)
        ld = [json.loads(b) for b in blocks]
        faq = next((x for x in ld if x.get("@type") == "FAQPage"), None)
        appld = next((x for x in ld if x.get("@type") == "WebApplication"), None)
        check("jsonld.faq_count", "JSON-LD FAQPage 10문항", faq is not None and len(faq["mainEntity"]) == 10, len(faq["mainEntity"]) if faq else 0)
        check("jsonld.webapp", "JSON-LD WebApplication (es · EUR · KJI Studio)",
              appld is not None and appld.get("url") == DEPLOY_URL and appld.get("inLanguage") == "es"
              and appld.get("publisher", {}).get("name") == "KJI Studio" and appld.get("offers", {}).get("priceCurrency") == "EUR")
        summaries = re.findall(r"<summary>(.*?)</summary>", html, re.S)
        answers = re.findall(r"<details>\s*<summary>.*?</summary>\s*<p>(.*?)</p>\s*</details>", html, re.S)
        norm = lambda s: re.sub(r"\s+", " ", re.sub(r"<[^>]+>", "", s)).strip()
        match = len(summaries) == 10 and len(answers) == 10
        for i, q in enumerate(faq["mainEntity"] if faq else []):
            if i >= len(summaries):
                match = False; break
            if norm(q["name"]) != norm(summaries[i]) or norm(q["acceptedAnswer"]["text"]) != norm(answers[i]):
                match = False
                check("jsonld.faq_match_" + str(i + 1), f"FAQ {i + 1} JSON-LD ↔ 화면 일치", False,
                      f"Q:{norm(q['name'])} vs {norm(summaries[i])}")
        check("jsonld.faq_match", "JSON-LD FAQ 10문항이 화면 summary/답변과 완전 일치", match)
        check("config.promo", "config: 2팀 Kit Autónomo y Emprendedor 2027·12,90 $·CTA 문구",
              PROMO_URL in cfg_src and "Kit Autónomo y Emprendedor 2027" in cfg_src and "12,90 $" in cfg_src
              and "Excel 7 hojas (EUR/USD/MXN) + Factura/Presupuesto imprimible + Guía PDF 10 páginas" in cfg_src)
        check("html.no_affiliate_slot", "affiliate 슬롯 자체 없음 (promo-slot만)", 'id="promo-slot"' in html and 'affiliate' not in html.lower())

        with sync_playwright() as pw:
            browser = pw.chromium.launch(headless=True)
            ctx = browser.new_context(viewport={"width": 1280, "height": 900})
            page = ctx.new_page()
            tracker = ConsoleTracker(origin); tracker.attach(page, "desktop")
            page.goto(base + "/", wait_until="load")
            page.evaluate("() => { try { localStorage.clear(); } catch(e) {} }")
            page.goto(base + "/", wait_until="load")
            page.wait_for_timeout(350)

            T = lambda sel: N(page.inner_text(sel))

            # ---- default: base 1.000 €, IVA 21 %, IRPF 15 % ----
            check("ui.default_neto", "기본: Neto a cobrar 1.060,00 €", T("#out-neto") == "1.060,00 €", T("#out-neto"))
            check("ui.default_base", "기본: Base imponible 1.000,00 €", T("#out-base") == "1.000,00 €", T("#out-base"))
            check("ui.default_iva", "기본: Cuota IVA 210,00 €", T("#out-iva") == "210,00 €", T("#out-iva"))
            check("ui.default_total", "기본: Total factura 1.210,00 €", T("#out-total") == "1.210,00 €", T("#out-total"))
            check("ui.default_irpf", "기본: Retención IRPF 150,00 €", T("#out-irpf") == "150,00 €", T("#out-irpf"))
            check("ui.default_lines", "기본: Desglose 5줄 (1.000,00 € · 210,00 € · 1.210,00 € · − 150,00 € · 1.060,00 €)",
                  T("#line-base") == "1.000,00 €" and T("#line-iva") == "210,00 €" and T("#line-total") == "1.210,00 €"
                  and T("#line-irpf") == "− 150,00 €" and T("#line-neto") == "1.060,00 €",
                  T("#line-base") + " | " + T("#line-iva") + " | " + T("#line-irpf"))
            check("ui.default_rate_labels", "기본: 요율 라벨 (21 %) · (15 %)",
                  T("#line-iva-label") == "(21 %)" and T("#line-irpf-label") == "(15 %)", T("#line-iva-label") + " " + T("#line-irpf-label"))
            check("ui.default_note", "기본: 안내문에 'modelo 303'·1.060,00 €·150,00 €",
                  "modelo 303" in T("#out-neto-note") and "1.060,00 €" in T("#out-neto-note") and "150,00 €" in T("#out-neto-note"), T("#out-neto-note")[:140])
            check("ui.default_cur", "기본: 통화 EUR · 기호 €", T("#cur-tag") == "EUR" and T("#amount-cur") == "€", T("#cur-tag") + " " + T("#amount-cur"))
            check("ui.default_label", "기본: 금액 라벨 'Base imponible' · mode-badge 숨김", T("#amount-label") == "Base imponible" and page.is_hidden("#mode-badge"), T("#amount-label"))
            check("ui.default_presets", "기본: IVA 21 %·IRPF 15 % 프리셋 aria-pressed",
                  page.get_attribute('.iva-preset[data-rate="21"]', "aria-pressed") == "true"
                  and page.get_attribute('.irpf-preset[data-rate="15"]', "aria-pressed") == "true")
            check("ui.default_hints", "기본: 힌트 'Tipo general' · 'actividades profesionales'",
                  "Tipo general" in T("#iva-hint") and "actividades profesionales" in T("#irpf-hint"), T("#iva-hint"))
            check("ui.default_pills_mx_hidden", "기본: MXN 전용 프리셋 숨김", page.is_hidden('.pill-mx[data-rate="16"]') and page.is_hidden('.pill-mx[data-rate="8"]'))
            bar = page.evaluate("""() => ({b: document.getElementById('bar-base').style.width, i: document.getElementById('bar-iva').style.width})""")
            check("ui.default_bar", "기본: 구성 바 base 82.64 % · iva 17.36 %", bar["b"] == "82.64%" and bar["i"] == "17.36%", bar)

            # ---- IVA presets ----
            page.click('.iva-preset[data-rate="10"]')
            page.wait_for_timeout(120)
            check("ui.iva10", "IVA 10 % → 100,00 € · total 1.100,00 € · neto 950,00 €",
                  T("#out-iva") == "100,00 €" and T("#out-total") == "1.100,00 €" and T("#out-neto") == "950,00 €"
                  and page.input_value("#iva-rate") == "10", T("#out-iva") + " | " + T("#out-neto"))
            check("ui.iva10_hint", "IVA 10 % 힌트 'Tipo reducido'", "Tipo reducido" in T("#iva-hint"), T("#iva-hint"))
            page.click('.iva-preset[data-rate="4"]')
            page.wait_for_timeout(120)
            check("ui.iva4", "IVA 4 % → 40,00 € · total 1.040,00 € · neto 890,00 €",
                  T("#out-iva") == "40,00 €" and T("#out-total") == "1.040,00 €" and T("#out-neto") == "890,00 €", T("#out-neto"))
            page.click('.iva-preset[data-rate="0"]')
            page.wait_for_timeout(120)
            check("ui.iva0", "IVA 0 % → 0,00 € · total 1.000,00 € · neto 850,00 €",
                  T("#out-iva") == "0,00 €" and T("#out-total") == "1.000,00 €" and T("#out-neto") == "850,00 €", T("#out-neto"))
            page.click('.iva-preset[data-rate="7"]')
            page.wait_for_timeout(120)
            check("ui.igic7", "IGIC 7 % → 70,00 € · total 1.070,00 € · neto 920,00 € · 힌트 IGIC",
                  T("#out-iva") == "70,00 €" and T("#out-total") == "1.070,00 €" and T("#out-neto") == "920,00 €" and "IGIC" in T("#iva-hint"), T("#out-neto"))
            page.fill("#iva-rate", "13.5")
            page.wait_for_timeout(120)
            check("ui.iva_custom", "IVA 직접입력 13,5 % → 135,00 € · total 1.135,00 € · 힌트 'personalizado'",
                  T("#out-iva") == "135,00 €" and T("#out-total") == "1.135,00 €" and "personalizado" in T("#iva-hint"), T("#out-iva") + " | " + T("#iva-hint"))
            page.click('.iva-preset[data-rate="21"]')
            page.wait_for_timeout(120)

            # ---- IRPF presets ----
            page.click('.irpf-preset[data-rate="7"]')
            page.wait_for_timeout(120)
            check("ui.irpf7", "IRPF 7 % → 70,00 € · neto 1.140,00 € · 힌트 'Nuevos profesionales'",
                  T("#out-irpf") == "70,00 €" and T("#out-neto") == "1.140,00 €" and "Nuevos profesionales" in T("#irpf-hint"), T("#out-neto"))
            page.click('.irpf-preset[data-rate="1"]')
            page.wait_for_timeout(120)
            check("ui.irpf1", "IRPF 1 % → 10,00 € · neto 1.200,00 € · 힌트 'Estimación objetiva'",
                  T("#out-irpf") == "10,00 €" and T("#out-neto") == "1.200,00 €" and "Estimación objetiva" in T("#irpf-hint"), T("#out-neto"))
            page.click('.irpf-preset[data-rate="19"]')
            page.wait_for_timeout(120)
            check("ui.irpf19", "IRPF 19 % → 190,00 € · neto 1.020,00 € · 힌트 'Arrendamiento'",
                  T("#out-irpf") == "190,00 €" and T("#out-neto") == "1.020,00 €" and "Arrendamiento" in T("#irpf-hint"), T("#out-neto"))
            page.click('.irpf-preset[data-rate="0"]')
            page.wait_for_timeout(120)
            check("ui.irpf0", "IRPF 0 % → 0,00 € · neto 1.210,00 € · 힌트 'Sin retención'",
                  T("#out-irpf") == "0,00 €" and T("#out-neto") == "1.210,00 €" and "Sin retención" in T("#irpf-hint"), T("#out-neto"))
            page.click('.irpf-preset[data-rate="15"]')
            page.wait_for_timeout(120)

            # ---- quick amount ----
            page.click('.quick-amount[data-value="2500"]')
            page.wait_for_timeout(120)
            check("ui.quick_2500", "빠른 금액 2.500 → IVA 525,00 € · total 3.025,00 € · IRPF 375,00 € · neto 2.650,00 €",
                  T("#out-iva") == "525,00 €" and T("#out-total") == "3.025,00 €" and T("#out-irpf") == "375,00 €" and T("#out-neto") == "2.650,00 €", T("#out-neto"))

            # ---- reset ----
            page.click("#reset-btn")
            page.wait_for_timeout(150)
            check("ui.reset", "Reiniciar → 기본값·1.060,00 €", page.input_value("#amount") == "1000" and page.input_value("#iva-rate") == "21" and page.input_value("#irpf-rate") == "15" and T("#out-neto") == "1.060,00 €", T("#out-neto"))

            # ---- reverse mode ----
            page.click("#mode-total")
            page.wait_for_timeout(150)
            check("ui.reverse_label", "역산 모드: 라벨 'Total de la factura (IVA incluido)' · 배지 표시",
                  T("#amount-label") == "Total de la factura (IVA incluido)" and page.is_visible("#mode-badge") and "Modo inverso" in T("#mode-badge"), T("#amount-label"))
            check("ui.reverse_1000", "역산 1.000 € @21 %: base 826,45 € · IVA 173,55 € · total 1.000,00 € · IRPF 123,97 € · neto 876,03 €",
                  T("#out-base") == "826,45 €" and T("#out-iva") == "173,55 €" and T("#out-total") == "1.000,00 €"
                  and T("#out-irpf") == "123,97 €" and T("#out-neto") == "876,03 €",
                  T("#out-base") + " | " + T("#out-iva") + " | " + T("#out-irpf") + " | " + T("#out-neto"))
            check("ui.reverse_note", "역산 안내문에 'Modo inverso'", "Modo inverso" in T("#out-neto-note"), T("#out-neto-note")[:80])
            page.fill("#amount", "1210")
            page.wait_for_timeout(150)
            check("ui.reverse_1210", "역산 1.210 € @21 % → base 1.000,00 € · IVA 210,00 € · neto 1.060,00 €",
                  T("#out-base") == "1.000,00 €" and T("#out-iva") == "210,00 €" and T("#out-neto") == "1.060,00 €", T("#out-base") + " | " + T("#out-neto"))
            page.click("#mode-base")
            page.click("#reset-btn")
            page.wait_for_timeout(150)

            # ---- currency ----
            page.click("#cur-USD")
            page.wait_for_timeout(150)
            check("ui.usd", "USD 전환 → 1.060,00 $ · cur-tag USD · 기호 $",
                  T("#out-neto") == "1.060,00 $" and T("#cur-tag") == "USD" and T("#amount-cur") == "$", T("#out-neto") + " | " + T("#cur-tag"))
            page.click("#cur-MXN")
            page.wait_for_timeout(150)
            check("ui.mxn", "MXN 전환 → 1.060,00 $ · cur-tag MXN · MX 프리셋 표시",
                  T("#out-neto") == "1.060,00 $" and T("#cur-tag") == "MXN" and page.is_visible('.pill-mx[data-rate="16"]') and page.is_visible('.pill-mx[data-rate="8"]'), T("#out-neto"))
            page.click('.pill-mx[data-rate="16"]')
            page.wait_for_timeout(150)
            check("ui.mx16", "MXN IVA 16 % → IVA 160,00 $ · total 1.160,00 $ · neto 1.010,00 $ · 힌트 México",
                  T("#out-iva") == "160,00 $" and T("#out-total") == "1.160,00 $" and T("#out-neto") == "1.010,00 $" and "México" in T("#iva-hint"), T("#out-neto"))
            page.click('.pill-mx[data-rate="8"]')
            page.wait_for_timeout(150)
            check("ui.mx8", "MXN IVA 8 % → IVA 80,00 $ · total 1.080,00 $ · neto 930,00 $",
                  T("#out-iva") == "80,00 $" and T("#out-total") == "1.080,00 $" and T("#out-neto") == "930,00 $", T("#out-neto"))
            page.click("#cur-EUR")
            page.wait_for_timeout(150)
            check("ui.eur_back", "EUR 복귀 → MX 프리셋 숨김 (요율 8 % 유지 → neto 930,00 €)",
                  page.is_hidden('.pill-mx[data-rate="16"]') and T("#out-neto") == "930,00 €" and T("#cur-tag") == "EUR", T("#out-neto"))
            page.click("#reset-btn")
            page.wait_for_timeout(150)

            # ---- JS vs Python model ----
            scenarios = [
                dict(mode="base", currency="EUR", amount=1000, iva_rate=21, irpf_rate=15),
                dict(mode="base", currency="EUR", amount=1000, iva_rate=10, irpf_rate=15),
                dict(mode="base", currency="EUR", amount=1000, iva_rate=4, irpf_rate=7),
                dict(mode="base", currency="EUR", amount=1000, iva_rate=0, irpf_rate=0),
                dict(mode="base", currency="EUR", amount=2500, iva_rate=21, irpf_rate=15),
                dict(mode="base", currency="MXN", amount=5000, iva_rate=16, irpf_rate=0),
                dict(mode="base", currency="USD", amount=1234.56, iva_rate=13.5, irpf_rate=19),
                dict(mode="total", currency="EUR", amount=1210, iva_rate=21, irpf_rate=15),
                dict(mode="total", currency="EUR", amount=1000, iva_rate=21, irpf_rate=15),
                dict(mode="total", currency="EUR", amount=1100, iva_rate=10, irpf_rate=7),
                dict(mode="total", currency="MXN", amount=2500, iva_rate=16, irpf_rate=0),
                dict(mode="base", currency="EUR", amount=0, iva_rate=21, irpf_rate=15),
                dict(mode="total", currency="EUR", amount=0, iva_rate=21, irpf_rate=15),
                dict(mode="base", currency="EUR", amount=999.99, iva_rate=21, irpf_rate=1),
            ]
            all_match = True
            for i, s in enumerate(scenarios):
                payload = {"mode": s["mode"], "currency": s["currency"], "amount": s["amount"], "ivaRate": s["iva_rate"], "irpfRate": s["irpf_rate"]}
                js = page.evaluate("(p) => window.CUENTASOL.compute(p)", payload)
                py = ref_compute(**s)
                ok = all(abs(js[k] - py[k]) < 0.011 for k in ["base", "iva", "total", "irpf", "neto"]) and \
                    abs(js["baseShare"] - py["baseShare"]) < 0.0001 and abs(js["ivaShare"] - py["ivaShare"]) < 0.0001
                if not ok:
                    all_match = False
                    check(f"model.scenario_{i + 1}", f"시나리오 {i + 1} JS↔Python 일치", False, f"{s} js={ {k: js[k] for k in ['base','iva','total','irpf','neto']} } py={py}")
            check("model.all_match", f"JS↔Python 독립모델 {len(scenarios)}시나리오 일치", all_match)

            # ---- URL query ----
            page.goto(base + "/?mo=total&cu=MXN&a=2500&iva=16&irpf=0", wait_until="load")
            page.wait_for_timeout(250)
            check("ui.query_applied", "URL 쿼리 복원: total · MXN · 2500 · IVA 16 · IRPF 0",
                  page.is_checked("#mode-total") and page.is_checked("#cur-MXN") and page.input_value("#amount") == "2500"
                  and page.input_value("#iva-rate") == "16" and page.input_value("#irpf-rate") == "0", page.input_value("#amount"))
            check("ui.query_result", "URL 쿼리 결과: base 2.155,17 $ · IVA 344,83 $ · total 2.500,00 $ · neto 2.500,00 $",
                  T("#out-base") == "2.155,17 $" and T("#out-iva") == "344,83 $" and T("#out-total") == "2.500,00 $"
                  and T("#out-neto") == "2.500,00 $", T("#out-base") + " | " + T("#out-neto"))

            # ---- localStorage ----
            page.goto(base + "/", wait_until="load")
            page.evaluate("() => { try { localStorage.clear(); } catch(e) {} }")
            page.goto(base + "/", wait_until="load")
            page.wait_for_timeout(250)
            page.fill("#amount", "4321")
            page.wait_for_timeout(150)
            ls = page.evaluate("() => { try { return JSON.parse(localStorage.getItem('cuentasol:v1')).amount; } catch(e) { return null; } }")
            check("ui.localstorage", "localStorage에 상태 저장 (amount 4321)", ls == 4321, ls)
            page.goto(base + "/", wait_until="load")
            page.wait_for_timeout(300)
            check("ui.localstorage_restore", "재방문 시 저장값 복원 (4321)", page.input_value("#amount") == "4321" and T("#out-base") == "4.321,00 €", page.input_value("#amount") + " | " + T("#out-base"))
            page.evaluate("() => { try { localStorage.clear(); } catch(e) {} }")
            page.goto(base + "/", wait_until="load")
            page.wait_for_timeout(300)

            # ---- copy buttons ----
            page.click("#copy-link")
            page.wait_for_timeout(200)
            check("ui.copy_link_toast", "Copiar enlace → 토스트", page.is_visible("#toast") and "Enlace copiado" in T("#toast"), T("#toast"))
            page.click("#copy-result")
            page.wait_for_timeout(200)
            check("ui.copy_result_toast", "Copiar resultado → 토스트", page.is_visible("#toast") and "Resultado copiado" in T("#toast"), T("#toast"))

            # ---- promo card (only CTA) ----
            promo = page.evaluate("""() => { const a = document.getElementById('promo-card'); if (!a) return null; return {text: a.innerText.replace(/\\s+/g,' ').trim()}; }""")
            cta = page.get_attribute("#promo-cta", "href")
            rel = page.get_attribute("#promo-cta", "rel") or ""
            check("slot.promo_exists", "키트 CTA 카드 렌더링", promo is not None and "kit autónomo y emprendedor 2027" in promo["text"].lower(), promo and promo["text"][:80])
            check("slot.promo_cta", "CTA 링크·rel·문구 (12,90 $)", cta == PROMO_URL and "noopener" in rel and "sponsored" in rel and "12,90 $" in N(page.inner_text("#promo-cta")), f"{cta} | {rel}")
            check("slot.promo_title", "CTA 취지 문구: Excel 7 hojas (EUR/USD/MXN) · Factura/Presupuesto imprimible · Guía PDF 10 páginas",
                  all(x in N(promo["text"]) for x in ["Excel 7 hojas (EUR/USD/MXN)", "Factura/Presupuesto imprimible", "Guía PDF 10 páginas"]), N(promo["text"])[:170])
            check("slot.no_affiliate_dom", "페이지 내 제휴(EverBee) 요소 0건", page.evaluate("() => document.querySelectorAll('[id*=affiliate], [class*=affiliate]').length") == 0 and "everbee" not in page.content().lower())

            # ---- FAQ open ----
            page.eval_on_selector_all("#faq details", "els => els.forEach(e => e.open = true)")
            page.wait_for_timeout(100)
            fs = page.eval_on_selector_all("#faq details", "els => els.map(e => e.open && e.querySelector('p').getBoundingClientRect().height > 10)")
            check("ui.faq_all_open", "FAQ 10문항 모두 펼침·답변 표시", len(fs) == 10 and all(fs), len(fs))

            # ---- screenshots desktop ----
            page.goto(base + "/", wait_until="load")
            page.wait_for_timeout(300)
            page.screenshot(path=os.path.join(PREVIEWS, "landing.png"), full_page=False)
            page.screenshot(path=os.path.join(PREVIEWS, "landing_full.png"), full_page=True)
            page.locator("#resultado").screenshot(path=os.path.join(PREVIEWS, "result.png"))
            page.locator("#promo-card").screenshot(path=os.path.join(PREVIEWS, "promo.png"))

            no_overflow(page, "desktop-1280")
            to1 = text_overflow(page)
            check("overflow.text_desktop", "데스크톱 텍스트 넘침 0", len(to1) == 0, to1)
            check("console.desktop_errors", "데스크톱 콘솔 에러 0", len(tracker.console_errors) == 0, tracker.console_errors[:3])
            check("console.desktop_pageerrors", "데스크톱 페이지 예외 0", len(tracker.page_errors) == 0, tracker.page_errors[:3])
            check("console.desktop_external", "데스크톱 외부 요청 0", len(tracker.external_requests) == 0, tracker.external_requests[:3])
            check("console.desktop_failed", "데스크톱 리소스 실패 0", len(tracker.failed_requests) == 0, tracker.failed_requests[:3])

            # ---- mobile 390 ----
            ctx2 = browser.new_context(viewport={"width": 390, "height": 844}, device_scale_factor=2, is_mobile=True, has_touch=True)
            page2 = ctx2.new_page()
            tracker2 = ConsoleTracker(origin); tracker2.attach(page2, "mobile")
            page2.goto(base + "/", wait_until="load")
            page2.wait_for_timeout(350)
            page2.screenshot(path=os.path.join(PREVIEWS, "mobile_landing.png"), full_page=False)
            no_overflow(page2, "mobile-390")
            page2.click("#mode-total")
            page2.wait_for_timeout(150)
            no_overflow(page2, "mobile-390-reverse")
            page2.click("#cur-MXN")
            page2.wait_for_timeout(150)
            no_overflow(page2, "mobile-390-mxn")
            page2.click("#cur-EUR")
            page2.click("#mode-base")
            page2.fill("#amount", "2500")
            page2.wait_for_timeout(150)
            no_overflow(page2, "mobile-390-2500")
            page2.eval_on_selector_all("#faq details", "els => els.forEach(e => e.open = true)")
            page2.wait_for_timeout(100)
            no_overflow(page2, "mobile-390-faq-open")
            to2 = text_overflow(page2)
            check("overflow.text_mobile", "모바일 텍스트 넘침 0", len(to2) == 0, to2)
            h1fit = page2.evaluate("() => { const h = document.querySelector('#hero-title'); return {sw: h.scrollWidth, cw: h.clientWidth}; }")
            check("overflow.h1_fit", "모바일 h1 컨테이너 안에 맞음", h1fit["sw"] <= h1fit["cw"] + 1, h1fit)

            sizes = page2.evaluate("""() => {
                const pix = s => Array.from(document.querySelectorAll(s)).map(e => { const r = e.getBoundingClientRect(); return {w: Math.round(r.width), h: Math.round(r.height)}; }).filter(x => x.w > 0);
                return {btns: pix('.form-actions .btn'), inputs: pix('input[type=number]'), pills: pix('.pill'), segs: pix('.seg-opt')};
            }""")
            check("touch.buttons", "모바일 버튼 터치 높이 ≥ 44px", all(x["h"] >= 44 for x in sizes["btns"]), sizes["btns"])
            check("touch.inputs", "모바일 입력 높이 ≥ 44px", all(x["h"] >= 44 for x in sizes["inputs"]), sizes["inputs"][:5])
            check("touch.pills", "모바일 프리셋 알약 높이 ≥ 44px", all(x["h"] >= 44 for x in sizes["pills"]), sizes["pills"][:5])
            check("touch.segs", "모바일 세그먼트 높이 ≥ 44px", all(x["h"] >= 44 for x in sizes["segs"]), sizes["segs"][:6])

            page2.click("#reset-btn")
            page2.wait_for_timeout(150)
            page2.locator("#resultado").screenshot(path=os.path.join(PREVIEWS, "mobile_result.png"))
            page2.screenshot(path=os.path.join(PREVIEWS, "mobile_full.png"), full_page=True)
            check("console.mobile_errors", "모바일 콘솔 에러 0", len(tracker2.console_errors) == 0, tracker2.console_errors[:3])
            check("console.mobile_pageerrors", "모바일 페이지 예외 0", len(tracker2.page_errors) == 0, tracker2.page_errors[:3])
            check("console.mobile_external", "모바일 외부 요청 0", len(tracker2.external_requests) == 0, tracker2.external_requests[:3])

            # ---- OG image ----
            make_og_image(browser, os.path.join(PREVIEWS, "og.png"))
            from PIL import Image
            og = Image.open(os.path.join(PREVIEWS, "og.png"))
            check("og.size", "og.png 1200×630", og.size == (1200, 630), og.size)

            ctx.close(); ctx2.close(); browser.close()
    finally:
        proc.terminate()
        try:
            proc.wait(timeout=3)
        except Exception:
            pass

    passed = sum(1 for r in results if r["ok"])
    total = len(results)
    report = {"site": "iva-irpf-autonomo-calc", "date": TODAY, "passed": passed, "total": total,
              "failed": [r for r in results if not r["ok"]], "results": results}
    with open(REPORT_PATH, "w", encoding="utf-8") as f:
        json.dump(report, f, ensure_ascii=False, indent=2)
    print(f"\n=== {passed}/{total} passed ===")
    if passed != total:
        print("FAILED:", [r["id"] for r in results if not r["ok"]])
        sys.exit(1)


if __name__ == "__main__":
    main()
