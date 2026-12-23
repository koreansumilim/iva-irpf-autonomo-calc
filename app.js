/* ==========================================================================
   Cuentasol — Calculadora de IVA / IRPF Autónomo (2026)
   --------------------------------------------------------------------------
   Pure client-side calculator. No server, no login, no network calls.
   Inputs are kept in this browser (localStorage "cuentasol:v1").

   Tax basis (checked 2026-12-23):
     IVA — Ley 37/1992, arts. 90 y 91: tipo general 21 %, reducidos 10 % y
       4 %, tipo 0 % (art. 91.Cuatro). Canarias: IGIC (general 7 %).
       México (para facturas en MXN): IVA general 16 %, franja fronteriza 8 %.
     Retención IRPF — RD 439/2007 (RIRPF):
       art. 95.1  15 % general en actividades profesionales
       art. 95.1  7 % nuevos profesionales (año de alta y dos siguientes)
       art. 95.6  1 % estimación objetiva / determinadas actividades empresariales
       art. 100   19 % arrendamiento de local a empresa o autónomo
       art. 76    0 % a particulares y clientes extranjeros
     Neto a cobrar = Total factura (base + IVA) − Retención IRPF (sobre la base).
     Modo inverso: base = total / (1 + tipo IVA / 100).
   ========================================================================== */
(function () {
  'use strict';

  var STORAGE_KEY = 'cuentasol:v1';

  var POLICY = {
    iva: { general: 21, reducido: 10, superreducido: 4, cero: 0, igic: 7, mxGeneral: 16, mxFrontera: 8 },
    irpf: { general: 15, nuevo: 7, objetivos: 1, alquilerLocal: 19, sinRetencion: 0 },
    currencies: ['EUR', 'USD', 'MXN'],
    checked: '2026-12-23'
  };

  var DEFAULTS = {
    mode: 'base',       // 'base' | 'total'
    currency: 'EUR',
    amount: 1000,
    ivaRate: 21,
    irpfRate: 15
  };

  var IVA_HINTS = {
    '21': 'Tipo general: la mayoría de productos y servicios (art. 90 LIVA).',
    '10': 'Tipo reducido: hostelería, transporte de viajeros, obras en viviendas, algunos alimentos.',
    '4': 'Tipo superreducido: pan, leche, huevos, fruta, libros, medicamentos.',
    '0': 'Tipo 0 % o exención: operaciones exentas (art. 20 LIVA) o tipo 0 % (art. 91.Cuatro LIVA).',
    '7': 'IGIC Canarias: tipo general del 7 %. No es IVA; se aplica en Canarias.',
    '16': 'IVA general en México: 16 %.',
    '8': 'IVA en la franja fronteriza de México: 8 %.'
  };
  var IRPF_HINTS = {
    '15': 'Tipo general en actividades profesionales: 15 % sobre la base imponible (art. 95 RIRPF).',
    '7': 'Nuevos profesionales: 7 % el año de alta y los dos siguientes (art. 95 RIRPF). Comunícalo por escrito a tu cliente.',
    '1': 'Estimación objetiva o determinadas actividades empresariales (art. 95.6 RIRPF).',
    '19': 'Arrendamiento de local a empresa o autónomo (art. 100 RIRPF).',
    '0': 'Sin retención: facturas a particulares o a clientes extranjeros (art. 76 RIRPF).'
  };

  /* ------------------------------------------------------------------ utils */
  function $(sel, root) { return (root || document).querySelector(sel); }
  function $all(sel, root) { return Array.prototype.slice.call((root || document).querySelectorAll(sel)); }
  function numOf(v, fallback) {
    var n = Number(String(v == null ? '' : v).replace(/[^0-9.\-]/g, ''));
    if (!isFinite(n)) return fallback == null ? 0 : fallback;
    return n;
  }
  function nonNeg(v) { return Math.max(0, numOf(v, 0)); }
  function esc(s) {
    return String(s == null ? '' : s).replace(/&/g, '&amp;').replace(/</g, '&lt;')
      .replace(/>/g, '&gt;').replace(/"/g, '&quot;').replace(/'/g, '&#39;');
  }
  function clampRate(v) { return Math.min(100, Math.max(0, Number(v) || 0)); }
  function cloneDefaults() { return JSON.parse(JSON.stringify(DEFAULTS)); }

  var FMT = {};
  function money(x, cur) {
    var c = POLICY.currencies.indexOf(cur) >= 0 ? cur : 'EUR';
    if (!FMT[c]) {
      FMT[c] = new Intl.NumberFormat('es-ES', {
        style: 'currency', currency: c, currencyDisplay: 'narrowSymbol',
        useGrouping: true, minimumFractionDigits: 2, maximumFractionDigits: 2
      });
    }
    return FMT[c].format(Number(x) || 0);
  }
  function symbolOf(cur) { return cur === 'EUR' ? '€' : '$'; }
  function pctLabel(rate) {
    var r = Math.round((Number(rate) || 0) * 100) / 100;
    return String(r).replace('.', ',') + ' %';
  }

  /* ------------------------------------------------------------ core logic */
  /**
   * compute(state) — pure. state = { mode, currency, amount, ivaRate, irpfRate }
   */
  function compute(state) {
    state = state || {};
    var mode = state.mode === 'total' ? 'total' : 'base';
    var currency = POLICY.currencies.indexOf(state.currency) >= 0 ? state.currency : 'EUR';
    var amount = Math.max(0, Number(state.amount) || 0);
    var ivaRate = clampRate(state.ivaRate);
    var irpfRate = clampRate(state.irpfRate);

    var base, iva, total;
    if (mode === 'total') {
      total = amount;
      base = amount / (1 + ivaRate / 100);
      iva = total - base;
    } else {
      base = amount;
      iva = base * ivaRate / 100;
      total = base + iva;
    }
    var irpf = base * irpfRate / 100;
    var neto = total - irpf;              // lo que el cliente ingresa en tu cuenta

    return {
      mode: mode, currency: currency, amount: amount, ivaRate: ivaRate, irpfRate: irpfRate,
      base: base, iva: iva, total: total, irpf: irpf, neto: neto,
      baseShare: total > 0 ? base / total : 0,
      ivaShare: total > 0 ? iva / total : 0,
      irpfShare: total > 0 ? irpf / total : 0,
      effectiveIrpfOnTotal: total > 0 ? irpf / total : 0
    };
  }

  /* ------------------------------------------------------------------ state */
  function readForm() {
    var modeEl = $('#mode-total');
    var mode = (modeEl && modeEl.checked) ? 'total' : 'base';
    var cur = 'EUR';
    POLICY.currencies.forEach(function (c) { var el = $('#cur-' + c); if (el && el.checked) cur = c; });
    return {
      mode: mode,
      currency: cur,
      amount: nonNeg(($('#amount') || {}).value),
      ivaRate: clampRate(numOf(($('#iva-rate') || {}).value, 0)),
      irpfRate: clampRate(numOf(($('#irpf-rate') || {}).value, 0))
    };
  }

  function writeForm(st) {
    if (!st) return;
    var setVal = function (sel, v) { var el = $(sel); if (el) el.value = v; };
    var sel = function (id) { var el = $(id); if (el) el.checked = true; };
    setVal('#amount', st.amount);
    setVal('#iva-rate', st.ivaRate);
    setVal('#irpf-rate', st.irpfRate);
    sel(st.mode === 'total' ? '#mode-total' : '#mode-base');
    var c = POLICY.currencies.indexOf(st.currency) >= 0 ? st.currency : 'EUR';
    sel('#cur-' + c);
  }

  function saveLocal(st) {
    try { localStorage.setItem(STORAGE_KEY, JSON.stringify(st)); } catch (e) {}
  }
  function loadLocal() {
    try {
      var raw = localStorage.getItem(STORAGE_KEY);
      if (!raw) return null;
      var s = JSON.parse(raw);
      if (!s || typeof s !== 'object') return null;
      return s;
    } catch (e) { return null; }
  }

  function serializeQuery(s) {
    return ['mo=' + s.mode, 'cu=' + s.currency, 'a=' + s.amount, 'iva=' + s.ivaRate, 'irpf=' + s.irpfRate].join('&');
  }

  function applyQuery() {
    if (!window.URLSearchParams) return null;
    var p = new URLSearchParams(window.location.search);
    if (!p.has('a') && !p.has('iva') && !p.has('irpf')) return null;
    var st = cloneDefaults();
    st.mode = p.get('mo') === 'total' ? 'total' : 'base';
    st.currency = POLICY.currencies.indexOf(p.get('cu')) >= 0 ? p.get('cu') : 'EUR';
    if (p.has('a')) st.amount = Math.min(1000000000000, nonNeg(p.get('a')));
    if (p.has('iva')) st.ivaRate = clampRate(numOf(p.get('iva'), 0));
    if (p.has('irpf')) st.irpfRate = clampRate(numOf(p.get('irpf'), 0));
    saveLocal(st);
    return st;
  }

  /* ------------------------------------------------------------------ toast */
  function toast(msg) {
    var el = $('#toast');
    if (!el) return;
    el.textContent = msg;
    el.hidden = false;
    clearTimeout(toast._t);
    toast._t = setTimeout(function () { el.hidden = true; }, 2200);
  }

  function copyText(text, done) {
    if (navigator.clipboard && navigator.clipboard.writeText) {
      navigator.clipboard.writeText(text).then(function () { toast(done); }, function () { fallbackCopy(text, done); });
    } else { fallbackCopy(text, done); }
  }
  function fallbackCopy(text, done) {
    var ta = document.createElement('textarea');
    ta.value = text; ta.style.position = 'fixed'; ta.style.opacity = '0';
    document.body.appendChild(ta); ta.select();
    try { document.execCommand('copy'); toast(done); } catch (e) { toast('No se pudo copiar: selecciona el texto.'); }
    document.body.removeChild(ta);
  }

  /* ------------------------------------------------------------------ render */
  var lastResult = null;

  function syncCurrencyUI(cur) {
    $all('.pill-mx').forEach(function (b) { b.hidden = cur !== 'MXN'; });
    var sym = symbolOf(cur);
    var ac = $('#amount-cur'); if (ac) ac.textContent = sym;
    var tag = $('#cur-tag'); if (tag) tag.textContent = cur;
  }

  function syncHints(ivaRate, irpfRate) {
    var k1 = String(Math.round(ivaRate * 100) / 100);
    var k2 = String(Math.round(irpfRate * 100) / 100);
    var h1 = $('#iva-hint'), h2 = $('#irpf-hint');
    if (h1) h1.textContent = IVA_HINTS[k1] || 'Tipo personalizado: comprueba que corresponde a tu operación.';
    if (h2) h2.textContent = IRPF_HINTS[k2] || 'Tipo personalizado: comprueba tu caso con tu asesor.';
    $all('.iva-preset').forEach(function (b) { b.setAttribute('aria-pressed', String(Number(b.getAttribute('data-rate')) === ivaRate)); });
    $all('.irpf-preset').forEach(function (b) { b.setAttribute('aria-pressed', String(Number(b.getAttribute('data-rate')) === irpfRate)); });
  }

  function render() {
    var st = readForm();
    var r = compute(st);
    lastResult = { state: st, result: r };
    saveLocal(st);

    var setText = function (sel, v) { var el = $(sel); if (el) el.textContent = v; };
    var m = function (x) { return money(x, r.currency); };

    syncCurrencyUI(r.currency);
    syncHints(r.ivaRate, r.irpfRate);

    var label = $('#amount-label');
    if (label) label.textContent = r.mode === 'total' ? 'Total de la factura (IVA incluido)' : 'Base imponible';
    var badge = $('#mode-badge');
    if (badge) badge.hidden = r.mode !== 'total';

    setText('#out-neto', m(r.neto));
    setText('#out-base', m(r.base));
    setText('#out-iva', m(r.iva));
    setText('#out-total', m(r.total));
    setText('#out-irpf', m(r.irpf));
    setText('#line-base', m(r.base));
    setText('#line-iva', m(r.iva));
    setText('#line-total', m(r.total));
    setText('#line-irpf', '− ' + m(r.irpf));
    setText('#line-neto', m(r.neto));
    setText('#line-iva-label', '(' + pctLabel(r.ivaRate) + ')');
    setText('#line-irpf-label', '(' + pctLabel(r.irpfRate) + ')');

    var note = r.mode === 'total'
      ? 'Modo inverso: el total de ' + m(r.total) + ' incluye ' + m(r.iva) + ' de IVA (' + pctLabel(r.ivaRate) + '). El cliente te transfiere ' + m(r.neto) + ' tras retener ' + m(r.irpf) + ' de IRPF.'
      : 'El cliente te transfiere ' + m(r.neto) + ': ' + m(r.total) + ' de factura menos ' + m(r.irpf) + ' de retención de IRPF. El IVA (' + m(r.iva) + ') lo ingresas tú con el modelo 303.';
    setText('#out-neto-note', note);

    var bb = $('#bar-base'), bi = $('#bar-iva');
    if (bb) bb.style.width = (r.baseShare * 100).toFixed(2) + '%';
    if (bi) bi.style.width = (r.ivaShare * 100).toFixed(2) + '%';
  }

  /* ------------------------------------------------------------------ slots */
  function renderSlots() {
    var CFG = window.CUENTASOL_CONFIG || {};
    var promo = CFG.promoCard || {};
    var promoSlot = document.getElementById('promo-slot');
    if (promoSlot) {
      if (promo.enabled && promo.url) {
        promoSlot.hidden = false; promoSlot.setAttribute('data-slot-state', 'active');
        var bullets = Array.isArray(promo.bullets) && promo.bullets.length
          ? '<ul class="promo-bullets">' + promo.bullets.map(function (x) { return '<li>' + esc(x) + '</li>'; }).join('') + '</ul>' : '';
        promoSlot.innerHTML =
          '<aside class="promo-card" id="promo-card" aria-label="' + esc(promo.title || 'Producto recomendado') + '">' +
            '<div class="promo-body">' +
              '<span class="promo-badge">' + esc(promo.kicker || 'Recomendación') + '</span>' +
              '<h3 class="promo-title">' + esc(promo.title || '') + '</h3>' +
              '<p class="promo-desc">' + esc(promo.description || '') + '</p>' + bullets +
              (promo.note ? '<p class="promo-note">' + esc(promo.note) + '</p>' : '') +
            '</div>' +
            '<div class="promo-action"><a class="btn btn-primary" id="promo-cta" href="' + esc(promo.url) + '" target="_blank" rel="' + esc(promo.rel || 'noopener sponsored') + '">' + esc(promo.ctaLabel || 'Ver') + '</a></div>' +
          '</aside>';
      } else { promoSlot.hidden = true; promoSlot.setAttribute('data-slot-state', 'off'); promoSlot.innerHTML = ''; }
    }
  }

  /* ------------------------------------------------------------------ summary */
  function summaryText() {
    if (!lastResult) return '';
    var r = lastResult.result;
    var m = function (x) { return money(x, r.currency); };
    var lines = [];
    lines.push('Cuentasol — Calculadora de IVA e IRPF (moneda ' + r.currency + ')');
    lines.push('Base imponible: ' + m(r.base));
    lines.push('IVA (' + pctLabel(r.ivaRate) + '): ' + m(r.iva));
    lines.push('Total factura: ' + m(r.total));
    lines.push('Retención IRPF (' + pctLabel(r.irpfRate) + '): −' + m(r.irpf));
    lines.push('Neto a cobrar: ' + m(r.neto));
    lines.push('Orientación gratuita, no es asesoramiento fiscal. ' + ((window.CUENTASOL_CONFIG && window.CUENTASOL_CONFIG.siteUrl) || ''));
    return lines.join('\n');
  }

  /* ------------------------------------------------------------------- init */
  function init() {
    renderSlots();

    var form = $('#calc-form');
    if (form) {
      form.addEventListener('input', function () { render(); });
      form.addEventListener('change', function () { render(); });
      form.addEventListener('submit', function (e) {
        e.preventDefault();
        render();
        var rc = $('#resultado');
        if (rc && rc.scrollIntoView) rc.scrollIntoView({ behavior: 'smooth', block: 'start' });
      });
    }
    $all('input[name="mode"], input[name="currency"]').forEach(function (el) {
      el.addEventListener('change', function () { render(); });
    });
    $all('.iva-preset').forEach(function (b) {
      b.addEventListener('click', function () { var i = $('#iva-rate'); if (i) { i.value = b.getAttribute('data-rate'); render(); } });
    });
    $all('.irpf-preset').forEach(function (b) {
      b.addEventListener('click', function () { var i = $('#irpf-rate'); if (i) { i.value = b.getAttribute('data-rate'); render(); } });
    });
    $all('.quick-amount').forEach(function (b) {
      b.addEventListener('click', function () { var i = $('#amount'); if (i) { i.value = b.getAttribute('data-value'); render(); } });
    });

    var resetBtn = $('#reset-btn');
    if (resetBtn) {
      resetBtn.addEventListener('click', function () {
        writeForm(cloneDefaults());
        render();
        toast('Valores reiniciados.');
      });
    }

    var copyLink = $('#copy-link');
    if (copyLink) {
      copyLink.addEventListener('click', function () {
        var st = readForm();
        var url = (window.CUENTASOL_CONFIG && window.CUENTASOL_CONFIG.siteUrl ? window.CUENTASOL_CONFIG.siteUrl : window.location.origin + window.location.pathname) + '?' + serializeQuery(st);
        copyText(url, 'Enlace copiado.');
      });
    }
    var copyResult = $('#copy-result');
    if (copyResult) {
      copyResult.addEventListener('click', function () { copyText(summaryText(), 'Resultado copiado.'); });
    }

    var applied = applyQuery();
    if (applied) writeForm(applied);
    else {
      var saved = loadLocal();
      writeForm(saved ? saved : cloneDefaults());
    }
    render();
  }

  /* expose for tests and the console */
  window.CUENTASOL = { compute: compute, DEFAULTS: DEFAULTS, POLICY: POLICY, money: money };

  if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', init);
  else init();
})();
