/* ==========================================================================
   Cuentasol — Calculadora de IVA / IRPF Autónomo (2026)
   --------------------------------------------------------------------------
   Edit this file to change the site URL or the product card.
   No build step: GitHub Pages serves these files as-is.

   1) siteUrl   — canonical · og:url · og:image · share links
   2) promoCard — 2-team Gumroad Kit Autónomo y Emprendedor 2027 (main CTA)
   3) Tax rates and rules live in app.js (IVA 21/10/4/0 % — arts. 90 y 91
      Ley 37/1992; retención IRPF 15/7/1/19/0 % — art. 95/100 RIRPF;
      checked 2026-12-23)
   ========================================================================== */
window.CUENTASOL_CONFIG = {
  siteName: 'Cuentasol — Calculadora de IVA e IRPF para autónomos',
  publisherName: 'KJI Studio',
  siteUrl: 'https://koreansumilim.github.io/iva-irpf-autonomo-calc/',
  updated: '2026-12-23',

  /* Main CTA — 2-team Gumroad Kit Autónomo y Emprendedor 2027 ($12.90) */
  promoCard: {
    enabled: true,
    kicker: 'Kit Autónomo y Emprendedor 2027',
    title: 'Excel 7 hojas (EUR/USD/MXN) + Factura/Presupuesto imprimible + Guía PDF 10 páginas',
    description: 'Tu kit de organización para autónomos y emprendedores en España y Latinoamérica: ingresos, gastos, presupuestos, factura y resumen trimestral en un solo archivo de Excel, con versión imprimible y guía en PDF. Cambia la moneda entre EUR, USD y MXN según tu mercado.',
    bullets: ['Excel 7 hojas (EUR/USD/MXN)', 'Factura y presupuesto imprimibles', 'Resumen trimestral', 'Guía PDF de 10 páginas'],
    ctaLabel: 'Ver el Kit Autónomo por 12,90 $',
    url: 'https://standby76.gumroad.com/l/kit-autonomo-emprendedor-2027',
    note: 'Pago único · descarga inmediata · KJI Studio',
    rel: 'noopener sponsored'
  }
};
