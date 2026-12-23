# Cuentasol — Calculadora de IVA / IRPF Autónomo (2026)

`https://koreansumilim.github.io/iva-irpf-autonomo-calc/` · GitHub 저장소 `koreansumilim/iva-irpf-autonomo-calc` (Public · GitHub Pages `main` / `(root)`)

스페인어(중립 스페인어, `tú` 체) 무료 웹툴 · 브랜드 **Cuentasol** · 배포 **KJI Studio** · 순수 클라이언트 계산기(localStorage, 서버 저장 없음) · 쿠팡 배너 없음 · 해외 제휴 링크 없음(대표님 최종 지시 `[#14502]`).

## 구성

- `index.html` — 히어로·IVA/IRPF 계산기·가이드·세율표·FAQ(10문항, JSON-LD FAQPage 일치)·출처·면책
- `styles.css` — 솔/아쿠아/레몬 파스텔, "app de tarjetas" 레이아웃 + 세그먼트 토글·타일·구성 바
- `app.js` — `compute()` 순수 계산 로직(정산·역산), 통화 포맷(Intl), URL 쿼리 공유, localStorage
- `config.js` — 사이트 URL, 2팀 Gumroad Kit Autónomo y Emprendedor 2027 CTA($12.90)만
- `tests/verify.py` → `tests/report.json` — Playwright 로컬 전수 검증
- `previews/` — og.png(1200×630), landing/result/promo/mobile 캡처

## 기능

- **모드**: «Desde base imponible»(기본) / «Desde total factura»(역산: base = total ÷ (1 + IVA%))
- **IVA / 지방세율**: 기본 21 %, 프리셋 21 · 10 · 4 · 0 % · IGIC 7 %(Canarias), 직접 편집 가능 · MXN 선택 시 멕시코 프리셋 16 % · 8 % 표시
- **IRPF 원천징수**: 기본 15 %, 프리셋 15 · 7 %(신규 자영업자, alta 연도+2년) · 1 · 19 %(임대) · 0 %(개인·해외), 직접 편집 가능 · 요율별 안내 문구
- **통화**: EUR € / USD $ / MXN $ (Intl `es-ES`, narrowSymbol, 천단위 구분)
- 출력: **Base imponible · Cuota IVA · Total factura · Retención IRPF · Neto a cobrar**, 5줄 Desglose, 구성 바, 안내문, 복사·URL 공유·localStorage
- 기준: LIVA( Ley 37/1992) art. 90/91, RIRPF(RD 439/2007) art. 95/100, AEAT 「Tipos IVA 2026」·「Retenciones 2026」 확인

## 수익화

- 메인·유일 CTA: **Kit Autónomo y Emprendedor 2027** ($12.90) — https://standby76.gumroad.com/l/kit-autonomo-emprendedor-2027 (`rel="noopener sponsored"`)
- EverBee/ListingPull 등 해외 제휴 링크 없음

## 기준

- LIVA arts. 90–91 · RIRPF art. 95/100 · AEAT IVA 2026·retenciones 2026 확인: **2026-12-23**
- 면책: Orientación, no es asesoramiento fiscal — 세무·회계·법률 자문 아님, 최신 규정은 AEAT·전문가 확인
