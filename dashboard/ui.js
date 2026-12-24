/* Shared display helpers for every dashboard page (index, calendar, top_strategies).
 *
 * Two jobs:
 *  1. One date format. Feeds carry UTC instants (`2027-01-21T00:00:00Z`); those are shown on a
 *     New York clock as `YYYY-MM-DD HH:MM:SS EST`. A value at exactly 00:00:00 UTC is a date of
 *     record (a bar date, a season open/close), so it keeps its UTC calendar date and the tooltip
 *     carries the exact instant instead of shifting the day backwards by five hours.
 *  2. Human labels for asset classes and symbols, plus the hover explanation for each.
 */
(function () {
  const ZONE = "America/New_York";

  const stampFmt = new Intl.DateTimeFormat("en-CA", {
    timeZone: ZONE, year: "numeric", month: "2-digit", day: "2-digit",
    hour: "2-digit", minute: "2-digit", second: "2-digit", hourCycle: "h23", timeZoneName: "short",
  });
  const utcDayFmt = new Intl.DateTimeFormat("en-CA", {
    timeZone: "UTC", year: "numeric", month: "2-digit", day: "2-digit",
  });

  function parse(iso) {
    if (iso == null || iso === "") return null;
    const t = Date.parse(iso);
    return isFinite(t) ? t : null;
  }

  function parts(t) {
    const out = {};
    for (const p of stampFmt.formatToParts(new Date(t))) out[p.type] = p.value;
    if (out.hour === "24") out.hour = "00"; // some ICU builds emit 24:00 for midnight
    return out;
  }

  // 2026-12-24T07:16:28Z -> "2026-12-24 02:16:28 EST"
  function ts(iso) {
    const t = parse(iso);
    if (t == null) return iso == null ? "" : String(iso);
    const p = parts(t);
    return `${p.year}-${p.month}-${p.day} ${p.hour}:${p.minute}:${p.second} ${p.timeZoneName}`;
  }

  // Date of record: the UTC calendar date the feed wrote, never shifted into the previous evening.
  function day(iso) {
    const t = parse(iso);
    if (t == null) return iso == null ? "" : String(iso);
    return utcDayFmt.format(new Date(t));
  }

  // True when the instant carries no time of day, i.e. it is a date written as midnight UTC.
  function isDateOnly(iso) {
    const t = parse(iso);
    return t != null && t % 86400000 === 0;
  }

  // Hover text for one instant: what the feed wrote, and what a New York clock reads.
  function tip(iso) {
    const t = parse(iso);
    if (t == null) return "";
    const p = parts(t);
    return `${String(iso).trim()} (UTC) — on a New York clock ${p.year}-${p.month}-${p.day} ${p.hour}:${p.minute}:${p.second} ${p.timeZoneName}`;
  }

  // Render one feed date: time-of-day values get the full stamp, date-only values keep their date.
  function when(iso) {
    if (iso == null || iso === "") return "";
    return isDateOnly(iso) ? day(iso) : ts(iso);
  }

  // <span> carrying the value and its instant tooltip.
  function span(iso, extraTip) {
    const text = when(iso);
    if (!text) return "";
    const t = [extraTip, tip(iso)].filter(Boolean).join(" — ");
    return `<span class="dt" title="${attr(t)}">${attr(text)}</span>`;
  }

  /* ---------------------------------------------------------------- labels */

  const CLASSES = {
    CRYPTO: "Crypto — spot pairs against USDT, traded 24/7",
    MEMECOIN: "Memecoin — crypto sub-class with the highest cost of record (70 bp per round trip)",
    EQUITY: "Equity — US single stocks, one daily bar per session",
    ETF: "ETF — exchange-traded funds, priced like equities with a lower cost of record",
    FOREX: "Forex — spot currency pairs, priced off daily closes",
    COMMODITY: "Commodity — metals and energy, continuous front-month quotes",
    BOND: "Bond — US Treasury bond ETFs, the lowest cost of record on the board",
    FUTURES: "Futures — listed contracts, one bar per trading session, no padded bars",
  };

  const SYMBOLS = {
    BTCUSDT: "Bitcoin vs USDT",
    ETHUSDT: "Ethereum vs USDT",
    SOLUSDT: "Solana vs USDT",
    DOGEUSDT: "Dogecoin vs USDT",
    SHIBUSDT: "Shiba Inu vs USDT",
    PEPEUSDT: "Pepe vs USDT",
    WIFUSDT: "dogwifhat vs USDT",
    BONKUSDT: "Bonk vs USDT",
    AAPL: "Apple Inc. (single stock)",
    MSFT: "Microsoft Corp. (single stock)",
    NVDA: "Nvidia Corp. (single stock)",
    SPY: "SPDR S&P 500 ETF — the broad US large-cap index",
    QQQ: "Invesco QQQ — the Nasdaq-100 index",
    GLD: "SPDR Gold Shares — gold price as an ETF",
    "GC=F": "Gold, continuous front-month future (COMEX)",
    "CL=F": "WTI crude oil, continuous front-month future (NYMEX)",
    EURUSD: "Euro vs US dollar, spot FX",
    GBPUSD: "British pound vs US dollar, spot FX",
    USDJPY: "US dollar vs Japanese yen, spot FX",
    TLT: "iShares 20+ year Treasury bond ETF — long-duration US rates",
    IEF: "iShares 7-10 year Treasury bond ETF — intermediate US rates",
    ES_FUT: "E-mini S&P 500 future (ES=F)",
    CL_FUT: "WTI crude oil future (CL=F)",
    GC_FUT: "Gold future (GC=F)",
    HG_FUT: "Copper future (HG=F)",
    ZW_FUT: "Chicago wheat future (ZW=F)",
    ZB_FUT: "30-year US Treasury bond future (ZB=F)",
    EURUSD_FUT: "Euro FX future (6E=F)",
    JPYUSD_FUT: "Japanese yen future (6J=F)",
  };

  function attr(s) {
    return String(s == null ? "" : s).replace(/[&<>"']/g, c => (
      { "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
  }

  // Label for a class: the full explanation in the tooltip, the class name as the text.
  function classSpan(cls) {
    const why = CLASSES[cls];
    return why
      ? `<span class="dt" title="${attr(why)}">${attr(cls)}</span>`
      : attr(cls);
  }

  // "PEPEUSDT (Pepe vs USDT)" — the readable name lives in the same span, so it is copyable.
  function symbolSpan(sym) {
    const what = SYMBOLS[sym];
    return what
      ? `<span class="dt" title="${attr(sym + " = " + what)}">${attr(sym)}</span>`
      : attr(sym);
  }

  function classTooltip(cls) { return CLASSES[cls] || ""; }
  function symbolTooltip(sym) { return SYMBOLS[sym] ? `${sym} = ${SYMBOLS[sym]}` : ""; }

  window.tcfUi = { ts, day, when, span, tip, isDateOnly, classSpan, symbolSpan, classTooltip, symbolTooltip, attr,
                   ZONE, CLASSES, SYMBOLS };

  // Static prose dates: any element carrying data-iso="<instant>" is rewritten in place, keeping the
  // exact instant in its tooltip. Lets a sentence in the HTML stop showing 2027-01-21T00:00:00Z.
  function hydrate(root) {
    for (const el of (root || document).querySelectorAll("[data-iso]")) {
      const iso = el.getAttribute("data-iso");
      const text = el.getAttribute("data-iso-date") === "1" ? day(iso) : when(iso);
      el.textContent = text;
      el.className = "dt";
      el.title = tip(iso);
    }
  }
  window.tcfUi.hydrate = hydrate;
  if (document.readyState === "loading") document.addEventListener("DOMContentLoaded", () => hydrate());
  else hydrate();
})();
