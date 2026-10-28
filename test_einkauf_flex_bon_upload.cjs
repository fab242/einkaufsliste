"use strict";
// Contract tests for the iPhone-only Kaufland PDF upload in the Flex card.
// No Home Assistant server, browser or real receipt required (synthetic data).
const assert = require("node:assert/strict");
const fs = require("node:fs");
const vm = require("node:vm");
const path = require("node:path");

const source = fs.readFileSync(path.join(__dirname,
  "custom_components/einkaufsliste/www/einkauf-flex-card.js"), "utf8");

const UA_IPHONE = "Mozilla/5.0 (iPhone; CPU iPhone OS 18_0 like Mac OS X) AppleWebKit/605.1.15 " +
  "(KHTML, like Gecko) Mobile/15E148 Home Assistant/2025.10 (io.robbie.HomeAssistant; iOS 18.0.0)";
const UA_IPAD = "Mozilla/5.0 (iPad; CPU OS 18_0 like Mac OS X) AppleWebKit/605.1.15 (KHTML, like Gecko) Mobile/15E148";
const UA_MAC = "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/605.1.15 (KHTML, like Gecko)";
const UA_ANDROID = "Mozilla/5.0 (Linux; Android 14; Pixel 8) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/129 Mobile";
const UA_WINDOWS = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/129";

function load(ua, win) {
  const elements = new Map();
  const sandbox = {
    HTMLElement: class {},
    customElements: { get: n => elements.get(n), define: (n, c) => elements.set(n, c) },
    window: win || { customCards: [] },
    console, setTimeout, clearTimeout, btoa,
  };
  if (ua !== undefined) sandbox.navigator = { userAgent: ua };
  vm.runInNewContext(source, sandbox, { filename: "einkauf-flex-card.js" });
  return elements.get("einkauf-flex-card");
}

const FP = "a".repeat(64);
function pendingReceipt(manual = false) {
  return {
    bon_fingerprint: FP, bon_date: "2026-10-25", bon_store: "Kaufland",
    manual_price_required: manual,
    items: [
      { name: "Synthetisches Produkt A", quantity: "1", total_eur: "1.29", unit_eur: "1.29",
        product_code: null, eligible: true, reason: null },
      { name: "Pfand Synthetisch", quantity: "1", total_eur: "0.25", unit_eur: "0.25",
        product_code: null, eligible: false, reason: "Rueckgabe/Pfand" },
      { name: "Synthetisches Produkt B", quantity: "2", total_eur: "1.98", unit_eur: "0.99",
        product_code: null, eligible: true, reason: null },
    ],
  };
}

function makeCard(Flex, { enabled = true, inputs = [] } = {}) {
  const card = new Flex();
  card.setConfig({});
  card._bonEnabled = enabled;
  const fields = {
    bonbody: { innerHTML: "" }, bonshade: { hidden: true },
    bonbadge: { textContent: "", hidden: true }, bonfile: { clicks: 0, click() { this.clicks++; } },
  };
  card.shadowRoot = {
    getElementById: id => fields[id] || null,
    querySelectorAll: () => inputs,
  };
  card._priceEntry = "test-entry";
  card._toast = () => {};
  return { card, fields };
}

const input = (attr, key, value) => ({ dataset: { [attr]: key }, value });
const fileOf = (bytes) => ({ size: bytes.length, arrayBuffer: async () => bytes.buffer.slice(bytes.byteOffset, bytes.byteOffset + bytes.length) });

async function run() {
  // 1. Button only on iPhone (HA iOS app and Safari), not on iPad, Mac, Android, Windows or tests without navigator.
  for (const [ua, expected] of [[UA_IPHONE, true], [UA_IPAD, false], [UA_MAC, false],
                                [UA_ANDROID, false], [UA_WINDOWS, false], [undefined, false]]) {
    const card = new (load(ua))();
    card.setConfig({});
    assert.equal(card._bonEnabled, expected, `iPhone detection for ${ua}`);
    const html = card._bonButtonHtml();
    if (expected) assert.match(html, /data-act="bonopen"/);
    else assert.equal(html, "", "no upload button outside iPhone view");
  }
  assert.match(source, /\$\{this\._bonButtonHtml\(\)\}/, "header renders the gated button");
  assert.match(source, /this\._bonEnabled \? '<input type="file" id="bonfile" accept="application\/pdf,\.pdf" hidden>'/);

  const Flex = load(UA_IPHONE);

  // 2. Upload: PDF bytes -> exact base64 -> import_receipt_pdf with response.
  {
    const { card, fields } = makeCard(Flex);
    const bytes = Buffer.concat([Buffer.from("%PDF-1.4\n"), Buffer.from(Array.from({ length: 70000 }, (_, i) => i % 256))]);
    const calls = [];
    card._hass = { callWS: async msg => { calls.push(msg); return { response: { bon_date: "2026-10-25", item_count: 3 } }; } };
    await card._uploadBon(fileOf(new Uint8Array(bytes)));
    assert.equal(calls.length, 1);
    assert.equal(calls[0].type, "call_service");
    assert.equal(calls[0].domain, "einkaufsliste");
    assert.equal(calls[0].service, "import_receipt_pdf");
    assert.equal(calls[0].return_response, true);
    assert.equal(calls[0].service_data.entry_id, "test-entry");
    assert.equal(calls[0].service_data.pdf_base64, bytes.toString("base64"), "chunked base64 must be exact");
    assert.equal(card._bonBusy, false);
    assert.match(fields.bonbody.innerHTML, /Bon vom 25\.10\.2026 gelesen \(3 Positionen\)/);
  }

  // 3. Too large / not a PDF / empty: no service call.
  for (const [bytes, pattern] of [
    [new Uint8Array(512001).fill(37), /zu groß/],
    [new Uint8Array(Buffer.from("PK\u0003\u0004 kein pdf")), /Keine PDF-Datei/],
    [new Uint8Array(0), /leer/],
  ]) {
    const { card, fields } = makeCard(Flex);
    let writes = 0;
    card._hass = { callWS: async () => { writes++; return {}; } };
    await card._uploadBon(fileOf(bytes));
    assert.equal(writes, 0);
    assert.match(fields.bonbody.innerHTML, pattern);
    assert.match(fields.bonbody.innerHTML, /role="alert"/);
  }

  // 4. Backend errors are shown, busy state resets.
  {
    const { card, fields } = makeCard(Flex);
    card._hass = { callWS: async () => { throw new Error("Bon konnte nicht gelesen werden: Kein unterstützter deutscher Kaufland-Kassenbon"); } };
    await card._uploadBon(fileOf(new Uint8Array(Buffer.from("%PDF-1.4\n"))));
    assert.equal(card._bonBusy, false);
    assert.match(fields.bonbody.innerHTML, /Kein unterstützter deutscher Kaufland-Kassenbon/);
  }

  // 5. Pending sensor is picked up from hass and drives the badge.
  {
    const { card, fields } = makeCard(Flex);
    card._build = () => {}; card._subscribe = () => {}; card._built = true;
    card.hass = { states: {
      "sensor.einkaufsliste_bon_ausstehend": { entity_id: "sensor.einkaufsliste_bon_ausstehend",
        last_updated: "t1", attributes: { entry_id: "test-entry", pending_receipts: [pendingReceipt()] } },
    } };
    assert.equal(card._bonReceipts.length, 1);
    assert.equal(fields.bonbadge.hidden, false);
    assert.equal(fields.bonbadge.textContent, "1");
    const off = makeCard(Flex, { enabled: false });
    off.card._build = () => {}; off.card._subscribe = () => {}; off.card._built = true;
    off.card.hass = { states: {
      "sensor.x": { entity_id: "sensor.x", last_updated: "t1", attributes: { entry_id: "test-entry", pending_receipts: [pendingReceipt()] } },
    } };
    assert.equal(off.card._bonReceipts.length, 0, "no pending tracking outside iPhone view");
  }

  // Helper: card with list items/favourites and a hass mock answering by service.
  const EAN1 = "4006381333931";
  function flowCard(FlexCls, { manual = false, suggestions, scan, save, external } = {}) {
    const made = makeCard(FlexCls);
    const { card } = made;
    card._items = [{ summary: "Produkt A", status: "completed" }, { summary: "Brot", status: "needs_action" }];
    card._favs = [{ summary: "Produkt B" }, { summary: "Kaffee" }];
    card._bonReceipts = [pendingReceipt(manual)];
    const calls = [];
    card._hass = {
      ...(external ? { auth: { external } } : {}),
      callWS: async msg => {
        calls.push(JSON.parse(JSON.stringify(msg)));
        if (msg.service === "receipt_suggestions") return { response: { assignments: suggestions || [
          { name: "Produkt A", index: 0, source: "remembered", product_code: EAN1, ean_source: "remembered" },
          { name: "Brot", index: null, source: null, product_code: null },
          { name: "Produkt B", index: 2, source: "similar", product_code: null },
          { name: "Kaffee", index: null, source: null, product_code: null },
        ] } };
        if (msg.service === "receipt_match_scan") return { response: scan };
        if (msg.service === "save_receipt_items") return { response: save || { saved: 2, with_ean: 1 } };
        return { response: {} };
      },
      callService: async () => {},
    };
    return { ...made, calls };
  }

  // 6. Suggestions: names = list (open + done) + favourites; one row per list entry
  //    and per favourite that was found; ineligible bon lines never selectable.
  {
    const { card, fields, calls } = flowCard(Flex);
    card._drawBonDialog();
    assert.match(fields.bonbody.innerHTML, /Ordne Bon-Zeilen zu/);
    await card._bonDraftsReady();
    const sug = calls.find(c => c.service === "receipt_suggestions");
    assert.deepEqual(sug.service_data.names, ["Produkt A", "Brot", "Produkt B", "Kaffee"]);
    assert.equal(sug.service_data.fingerprint, FP);
    const html = fields.bonbody.innerHTML;
    assert.match(html, /Was hast du gekauft\?/);
    assert.match(html, /2 von 3 Einträgen auf dem Bon gefunden/);
    assert.match(html, /<b>Produkt A<\/b><small>gemerkt<\/small>/);
    assert.match(html, /<b>Produkt B ☆<\/b><small>Vorschlag – prüfen<\/small>/);
    assert.match(html, /bonitem bonmuted"><b>Brot<\/b>/);
    assert.doesNotMatch(html, /<b>Kaffee/, "unmatched favourites are not listed");
    assert.doesNotMatch(html, /<option value="1"/, "deposit line is not selectable");
    assert.match(html, new RegExp(`data-bonean="${FP}:r0"[^>]*value="${EAN1}"`));
    assert.match(html, /EAN ✓ gemerkt/);
    assert.match(html, new RegExp(`data-bonprice="${FP}:r0"[^>]*readonly[^>]*value="1,29"`));
    assert.doesNotMatch(html, new RegExp(`data-bonean="${FP}:r2"`), "no EAN field without bon line");
    assert.doesNotMatch(html, /Weitere Bon-Positionen/, "all eligible lines assigned");
    assert.match(html, /data-act="bonconfirm"[^>]*>Preise speichern/);
    assert.doesNotMatch(html, /data-act="bonscan"|bonseries/, "no scan without app scanner");
  }

  // 7. Save: one call with reviewed assignments, bon unit price, optional EAN.
  {
    const { card, fields, calls } = flowCard(Flex);
    await card._bonDraftsReady();
    await card._confirmBon(FP);
    const save = calls.find(c => c.service === "save_receipt_items");
    assert.equal(save.return_response, true);
    assert.equal(save.service_data.fingerprint, FP);
    assert.deepEqual(JSON.parse(save.service_data.assignments_json), [
      { index: 0, name: "Produkt A", product_code: EAN1, price_eur: "1.29" },
      { index: 2, name: "Produkt B", product_code: "", price_eur: "0.99" },
    ]);
    assert.equal(card._bonReceipts.length, 0);
    assert.match(fields.bonbody.innerHTML, /2 Preise gespeichert/);
    assert.equal(calls.some(c => c.service === "confirm_receipt_pending"), false);
  }

  // 8. Changing a line moves it (unique), "nicht gekauft" frees it, extras get a name.
  {
    const { card, fields, calls } = flowCard(Flex);
    await card._bonDraftsReady();
    card._onBonField({ dataset: { bonline: `${FP}:r2` }, value: "2" }, true); // Brot <- line 2
    let html = fields.bonbody.innerHTML;
    assert.match(html, /bonitem bonmuted"><b>Produkt B ☆/, "line taken from Produkt B");
    card._onBonField({ dataset: { bonline: `${FP}:r2` }, value: "" }, true);
    html = fields.bonbody.innerHTML;
    assert.match(html, /Weitere Bon-Positionen \(1\)/);
    card._onBonField({ dataset: { bonextra: `${FP}:x2` }, value: "Kekse" }, true);
    card._onBonField({ dataset: { bonean: `${FP}:x2` }, value: " 4006381333931 " }, false);
    await card._confirmBon(FP);
    const save = calls.find(c => c.service === "save_receipt_items");
    assert.deepEqual(JSON.parse(save.service_data.assignments_json), [
      { index: 0, name: "Produkt A", product_code: EAN1, price_eur: "1.29" },
      { index: 2, name: "Kekse", product_code: EAN1, price_eur: "0.99" },
    ]);
  }

  // 9. Invalid EAN, nothing assigned, discounted price above bon price: nothing is written.
  for (const [manual, edit, pattern] of [
    [false, c => c._onBonField({ dataset: { bonean: `${FP}:r0` }, value: "4006381333932" }, false), /ungültig/],
    [false, c => { c._onBonField({ dataset: { bonline: `${FP}:r0` }, value: "" }, true);
                   c._onBonField({ dataset: { bonline: `${FP}:r1` }, value: "" }, true); }, /Noch keine Bon-Zeile/],
    [true, c => c._onBonField({ dataset: { bonprice: `${FP}:r0` }, value: "1,30" }, false), /Preis bei „Produkt A“ prüfen \(höchstens 1,29 €\)/],
  ]) {
    const { card, fields, calls } = flowCard(Flex, { manual });
    await card._bonDraftsReady();
    edit(card);
    await card._confirmBon(FP);
    assert.equal(calls.filter(c => c.service === "save_receipt_items").length, 0);
    assert.match(fields.bonbody.innerHTML, pattern);
  }

  // 10. Discounted bon: price editable, prefilled; entered paid price is sent.
  {
    const { card, fields, calls } = flowCard(Flex, { manual: true });
    await card._bonDraftsReady();
    assert.match(fields.bonbody.innerHTML, /Rabatte/);
    assert.match(fields.bonbody.innerHTML, new RegExp(`data-bonprice="${FP}:r1"[^>]*placeholder="max\\. 0,99 €"[^>]*value="0,99"`));
    card._onBonField({ dataset: { bonprice: `${FP}:r1` }, value: "0,8" }, false);
    await card._confirmBon(FP);
    const rows = JSON.parse(calls.find(c => c.service === "save_receipt_items").service_data.assignments_json);
    assert.equal(rows[1].price_eur, "0.80");
  }

  // 11. Discard calls clear_receipt_pending only for that receipt.
  {
    const { card, fields } = makeCard(Flex);
    card._bonReceipts = [pendingReceipt()];
    const calls = [];
    card._hass = { callService: async (...args) => { calls.push(args); } };
    await card._discardBon(FP);
    assert.deepEqual(JSON.parse(JSON.stringify(calls)),
      [["einkaufsliste", "clear_receipt_pending", { entry_id: "test-entry", fingerprint: FP }]]);
    assert.equal(card._bonReceipts.length, 0);
    assert.match(fields.bonbody.innerHTML, /Bon verworfen/);
  }

  // 12. Open dialog, file picker is triggered synchronously, close via action.
  {
    const { card, fields } = makeCard(Flex);
    card._hass = { callWS: async () => ({ response: {} }) };
    await card._act("bonopen", {});
    assert.equal(fields.bonshade.hidden, false);
    assert.match(fields.bonbody.innerHTML, /PDF wählen/);
    card._act("bonpick", {});
    assert.equal(fields.bonfile.clicks, 1);
    card._act("bonclose", {});
    assert.equal(fields.bonshade.hidden, true);
    assert.equal(card._bonOpen, false);
  }

  // 13. Single scan via the HA app external bus: only while scanning, messages pass through.
  {
    const forwarded = [];
    const win = { customCards: [] };
    win.externalBus = msg => { forwarded.push(msg); };
    const original = win.externalBus;
    const FlexApp = load(UA_IPHONE, win);
    const sent = [];
    const { card, fields } = flowCard(FlexApp, { external: { config: { hasBarCodeScanner: 1 }, fireMessage: m => sent.push(m) } });
    await card._bonDraftsReady();
    assert.match(fields.bonbody.innerHTML, new RegExp(`data-act="bonscan" data-key="${FP}:r1"`));
    assert.match(fields.bonbody.innerHTML, /data-act="bonseries"/);
    card._act("bonscan", { key: `${FP}:r1` });
    assert.equal(sent[0].type, "bar_code/scan");
    assert.notEqual(win.externalBus, original, "listens only during the scan");
    win.externalBus({ type: "command", id: 1, command: "navigate", payload: { path: "/x" } });
    assert.equal(forwarded.length, 1);
    win.externalBus({ type: "command", id: 2, command: "bar_code/scan_result", payload: { rawValue: "https://x", format: "qr_code" } });
    assert.equal(sent[1].type, "bar_code/notify");
    win.externalBus({ type: "command", id: 3, command: "bar_code/scan_result", payload: { rawValue: "036000291452", format: "upc_a" } });
    assert.equal(sent[2].type, "bar_code/close");
    assert.equal(win.externalBus, original, "original bus restored");
    assert.equal(forwarded.length, 3, "every message still reaches Home Assistant");
    assert.match(fields.bonbody.innerHTML, new RegExp(`data-bonean="${FP}:r1"[^>]*value="0036000291452"`));
    assert.match(fields.bonbody.innerHTML, /EAN ✓ gescannt/);
    card._act("bonscan", { key: `${FP}:r1` });
    win.externalBus({ type: "command", id: 4, command: "bar_code/aborted", payload: { reason: "canceled" } });
    assert.equal(win.externalBus, original);
    card._act("bonscan", { key: `${FP}:r1` });
    card._act("bonclose", {});
    assert.equal(win.externalBus, original);
  }

  // 14. Scan series: scanner stays open, each scan is matched by the backend.
  {
    const win = { customCards: [], externalBus: () => {} };
    const original = win.externalBus;
    const FlexApp = load(UA_IPHONE, win);
    const sent = [];
    let scan = { index: 2, name: "Brot", source: "ean", product_code: EAN1, product_name: null };
    const made = flowCard(FlexApp, { external: { config: { hasBarCodeScanner: 1 }, fireMessage: m => sent.push(m) } });
    const { card, fields, calls } = made;
    const base = card._hass.callWS;
    card._hass.callWS = async msg => (msg.service === "receipt_match_scan" ? { response: scan } : base(msg));
    await card._bonDraftsReady();
    card._act("bonseries", { fp: FP });
    assert.equal(sent[0].type, "bar_code/scan");
    win.externalBus({ type: "command", id: 1, command: "bar_code/scan_result", payload: { rawValue: EAN1 } });
    await card._bonSeriesQueue;
    assert.ok(sent.some(m => m.type === "bar_code/notify" && /✓ Brot · 0,99 €/.test(m.payload.message)));
    assert.ok(!sent.some(m => m.type === "bar_code/close"), "scanner stays open in series mode");
    assert.match(fields.bonbody.innerHTML, /bonitem bonmuted"><b>Produkt B ☆/, "line moved to scanned entry");
    scan = { index: null, name: null, source: null, product_code: "4066447319637", product_name: "Unbekannt" };
    win.externalBus({ type: "command", id: 2, command: "bar_code/scan_result", payload: { rawValue: "4066447319637" } });
    await card._bonSeriesQueue;
    assert.match(sent[sent.length - 1].payload.message, /„Unbekannt“ nicht auf diesem Bon/);
    win.externalBus({ type: "command", id: 3, command: "bar_code/aborted", payload: {} });
    assert.equal(win.externalBus, original);
    await card._confirmBon(FP);
    const rows = JSON.parse(calls.find(c => c.service === "save_receipt_items").service_data.assignments_json);
    assert.deepEqual(rows.find(r => r.name === "Brot"), { index: 2, name: "Brot", product_code: EAN1, price_eur: "0.99" });
  }

  console.log("einkauf-flex bon upload contract tests passed");
}

run().catch(err => { console.error(err); process.exit(1); });
