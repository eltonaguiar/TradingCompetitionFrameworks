/* Shared table helpers for the TCF dashboard pages (calendar.html, top_strategies.html, whatif.html).
 *
 * Defines window.tcf:
 *   makeSortable(tableEl)          click a header cell to sort its tbody; works for tables whose
 *                                    rows are rendered later (event delegation on the table element).
 *   addTLDR(rootEl, lines)         insert a plain-English TL;DR block at the top of rootEl.
 *   makeNumericChips(rowEl, schema) wire .tcf-num[data-tcf-key] chips inside rowEl to a popover
 *                                    built from schema[key].label / schema[key].lines.
 *
 * This file must be served beside the pages as dashboard/table_utils.js: GitHub Pages uploads
 * dashboard/ as the site root.
 */
(function () {
  "use strict";

  if (!window.tcf) window.tcf = {};

  function ensureStyles() {
    if (document.getElementById("tcf-table-utils-style")) return;
    var st = document.createElement("style");
    st.id = "tcf-table-utils-style";
    st.textContent = [
      ".tcf-sorted thead th { cursor: pointer; user-select: none; }",
      ".tcf-sorted thead th.tcf-sort-asc::after { content: ' \\25B2'; }",
      ".tcf-sorted thead th.tcf-sort-desc::after { content: ' \\25BC'; }",
      ".tcf-tldr { background: var(--card, #161b22); border: 1px solid var(--border, #30363d);",
      "  border-radius: 10px; padding: 12px 16px; margin: 12px 0; font-size: 12.5px; line-height: 1.6;",
      "  color: var(--fg, #e6edf3); }",
      ".tcf-tldr h3 { margin: 0 0 6px; font-size: 13.5px; color: var(--accent, #58a6ff); }",
      ".tcf-tldr ul { margin: 0; padding-left: 18px; }",
      ".tcf-tldr li { margin: 3px 0; }",
      ".tcf-num { border-bottom: 1px dotted var(--accent, #58a6ff); cursor: help; }",
      ".tcf-detail-pop { position: fixed; z-index: 90; max-width: 380px; background: #0b1220;",
      "  border: 1px solid var(--accent, #58a6ff); border-radius: 8px; padding: 10px 12px;",
      "  font-size: 12px; line-height: 1.5; color: var(--fg, #e6edf3);",
      "  box-shadow: 0 6px 24px rgba(0,0,0,.5); }",
      ".tcf-detail-pop h4 { margin: 0 0 6px; font-size: 12.5px; color: var(--accent, #58a6ff); }",
      ".tcf-detail-pop ul { margin: 0; padding-left: 16px; }",
    ].join("\n");
    document.head.appendChild(st);
  }

  // ---- sorting -----------------------------------------------------------

  function cellSortValue(row, idx) {
    var cell = row.cells[idx];
    if (!cell) return "";
    var text = (cell.textContent || "").trim();
    var cleaned = text.replace(/[$,%+\s]/g, "");
    if (cleaned !== "" && cleaned !== "-" && cleaned !== "\u2014" && isFinite(Number(cleaned))) {
      return Number(cleaned);
    }
    return text.toLowerCase();
  }

  function compareValues(a, b) {
    var an = typeof a === "number", bn = typeof b === "number";
    if (an && bn) return a - b;
    if (an !== bn) return an ? -1 : 1; // numbers sort before text
    return String(a).localeCompare(String(b));
  }

  function makeSortable(table) {
    if (!table || table.dataset.tcfSortable === "1") return;
    ensureStyles();
    table.dataset.tcfSortable = "1";
    table.classList.add("tcf-sorted");
    table.addEventListener("click", function (ev) {
      var target = ev.target && ev.target.closest ? ev.target.closest("thead th") : null;
      if (!target || target.closest("table") !== table) return;
      var headerRow = target.parentElement;
      if (!headerRow) return;
      var idx = Array.prototype.indexOf.call(headerRow.children, target);
      var tbody = table.tBodies && table.tBodies[0];
      if (!tbody) return;
      var dir = target.dataset.tcfDir === "asc" ? "desc" : "asc";
      Array.prototype.forEach.call(table.querySelectorAll("thead th"), function (th) {
        th.classList.remove("tcf-sort-asc", "tcf-sort-desc");
        delete th.dataset.tcfDir;
      });
      target.dataset.tcfDir = dir;
      target.classList.add(dir === "asc" ? "tcf-sort-asc" : "tcf-sort-desc");
      var rows = Array.prototype.slice.call(tbody.rows);
      rows.sort(function (ra, rb) {
        var c = compareValues(cellSortValue(ra, idx), cellSortValue(rb, idx));
        return dir === "asc" ? c : -c;
      });
      rows.forEach(function (r) { tbody.appendChild(r); });
    });
  }

  // ---- TL;DR block ------------------------------------------------------

  function addTLDR(root, lines) {
    if (!root || !Array.isArray(lines) || !lines.length) return;
    ensureStyles();
    var existing = root.querySelector("#tcf-tldr");
    if (existing) existing.remove();
    var el = document.createElement("section");
    el.id = "tcf-tldr";
    el.className = "tcf-tldr";
    el.innerHTML = "<h3>TL;DR</h3><ul>" + lines.map(function (l) {
      return "<li>" + l + "</li>";
    }).join("") + "</ul>";
    root.insertBefore(el, root.firstChild);
  }

  // ---- numeric drill-down chips ------------------------------------------

  var pop = null;

  function closePop() {
    if (pop) { pop.remove(); pop = null; }
  }

  function substitute(line, values) {
    return String(line).replace(/\$\{([A-Za-z_][A-Za-z0-9_]*)\}/g, function (_m, key) {
      var v = values[key];
      return (v == null || v === "") ? "\u2014" : String(v);
    });
  }

  function makeNumericChips(row, schema) {
    if (!row || !schema) return;
    ensureStyles();
    Array.prototype.forEach.call(row.querySelectorAll(".tcf-num[data-tcf-key]"), function (chip) {
      if (chip.dataset.tcfWired === "1") return;
      chip.dataset.tcfWired = "1";
      chip.addEventListener("click", function (ev) {
        ev.stopPropagation();
        var key = chip.dataset.tcfKey;
        var spec = schema[key];
        if (!spec) return;
        closePop();
        var items = (spec.lines || []).map(function (line) {
          return "<li>" + substitute(line, spec) + "</li>";
        }).join("");
        pop = document.createElement("div");
        pop.className = "tcf-detail-pop";
        pop.innerHTML = "<h4>" + (spec.label || key) + "</h4><ul>" + items + "</ul>";
        document.body.appendChild(pop);
        var rect = chip.getBoundingClientRect();
        var maxW = Math.min(380, window.innerWidth - 16);
        pop.style.maxWidth = maxW + "px";
        var w = pop.offsetWidth || 300, h = pop.offsetHeight || 120;
        pop.style.left = Math.max(8, Math.min(window.innerWidth - w - 8, rect.left)) + "px";
        var top = rect.bottom + 8;
        if (top + h > window.innerHeight - 8) top = Math.max(8, rect.top - h - 8);
        pop.style.top = top + "px";
      });
    });
  }

  document.addEventListener("click", closePop);

  window.tcf.makeSortable = makeSortable;
  window.tcf.addTLDR = addTLDR;
  window.tcf.makeNumericChips = makeNumericChips;
})();
