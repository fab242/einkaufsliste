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
    assert.match(fields.bonbody.innerHTML, /Bon vom 25\.10\.2026 gelesen: 3 Positionen/);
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

  // 6. Dialog lists positions; ineligible rows have no inputs; price readonly without discounts.
  {
    const { card, fields } = makeCard(Flex);
    card._bonReceipts = [pendingReceipt(false)];
    card._drawBonDialog();
    const html = fields.bonbody.innerHTML;
    assert.match(html, /Bon vom 25\.10\.2026 · 3 Positionen/);
    assert.match(html, /Synthetisches Produkt A/);
    assert.match(html, /Pfand Synthetisch.*nicht übernehmbar \(Rueckgabe\/Pfand\)/);
    assert.equal((html.match(/data-bonean=/g) || []).length, 2);
    assert.doesNotMatch(html, new RegExp(`data-bonean="${FP}:1"`));
    assert.match(html, new RegExp(`data-bonprice="${FP}:0"[^>]*readonly[^>]*value="1,29"`));
    assert.match(html, /data-act="bonconfirm"/);
    assert.match(html, /data-act="bondiscard"/);
    assert.match(html, /data-act="bonpick"/);

    const manual = makeCard(Flex);
    manual.card._bonReceipts = [pendingReceipt(true)];
    manual.card._drawBonDialog();
    assert.match(manual.fields.bonbody.innerHTML, /enthält Rabatte/);
    assert.match(manual.fields.bonbody.innerHTML, new RegExp(`data-bonprice="${FP}:0"[^>]*placeholder="max\\. 1,29 €"[^>]*value=""`));
  }

  // 7. Confirm sends only explicitly entered, valid EANs with bon unit price.
  {
    const inputs = [
      input("bonean", `${FP}:0`, " 4006381333931 "),
      input("bonprice", `${FP}:0`, "1,29"),
      input("bonean", `${FP}:2`, ""),
    ];
    const { card, fields } = makeCard(Flex, { inputs });
    card._bonReceipts = [pendingReceipt(false)];
    const calls = [];
    card._hass = { callWS: async msg => { calls.push(msg); return { response: { imported: 1, market: "kaufland" } }; } };
    await card._confirmBon(FP);
    assert.equal(calls.length, 1);
    assert.equal(calls[0].service, "confirm_receipt_pending");
    assert.equal(calls[0].return_response, true);
    assert.equal(calls[0].service_data.fingerprint, FP);
    assert.deepEqual(JSON.parse(calls[0].service_data.selections_json),
      [{ index: 0, product_code: "4006381333931", price_eur: "1.29" }]);
    assert.equal(card._bonReceipts.length, 0);
    assert.match(fields.bonbody.innerHTML, /1 Bonpreise übernommen/);
  }

  // 8. Invalid EAN, no EAN, or discounted price above bon price: nothing is written.
  for (const [manual, inputs, pattern] of [
    [false, [input("bonean", `${FP}:0`, "4006381333932")], /ungültig/],
    [false, [], /Mindestens bei einem Artikel/],
    [true, [input("bonean", `${FP}:0`, "4006381333931"), input("bonprice", `${FP}:0`, "1,30")], /Einzelpreis.*max\. 1,29/],
  ]) {
    const { card, fields } = makeCard(Flex, { inputs });
    card._bonReceipts = [pendingReceipt(manual)];
    let writes = 0;
    card._hass = { callWS: async () => { writes++; return {}; } };
    await card._confirmBon(FP);
    assert.equal(writes, 0);
    assert.match(fields.bonbody.innerHTML, pattern);
  }

  // 9. Discounted receipt: explicitly entered paid price is sent.
  {
    const inputs = [input("bonean", `${FP}:2`, "4006381333931"), input("bonprice", `${FP}:2`, "0,8")];
    const { card } = makeCard(Flex, { inputs });
    card._bonReceipts = [pendingReceipt(true)];
    const calls = [];
    card._hass = { callWS: async msg => { calls.push(msg); return { response: { imported: 1 } }; } };
    await card._confirmBon(FP);
    assert.deepEqual(JSON.parse(calls[0].service_data.selections_json),
      [{ index: 2, product_code: "4006381333931", price_eur: "0.80" }]);
  }

  // 10. Discard calls clear_receipt_pending only for that receipt.
  {
    const { card, fields } = makeCard(Flex);
    card._bonReceipts = [pendingReceipt()];
    const calls = [];
    card._hass = { callService: async (...args) => { calls.push(args); } };
    await card._discardBon(FP);
    // JSON round trip: objects created inside the vm context have a foreign prototype.
    assert.deepEqual(JSON.parse(JSON.stringify(calls)),
      [["einkaufsliste", "clear_receipt_pending", { entry_id: "test-entry", fingerprint: FP }]]);
    assert.equal(card._bonReceipts.length, 0);
    assert.match(fields.bonbody.innerHTML, /Bon verworfen/);
  }

  // 11. Open dialog, file picker is triggered synchronously, close via action.
  {
    const { card, fields } = makeCard(Flex);
    card._hass = { callWS: async () => ({ response: { variants: [{ variant_id: "v1", name: "Milch 1 l" }],
      confirmed: [{ product_code: "4006381333931", variant_id: "v1", pack_quantity: 1000, pack_unit: "ml" }] } }) };
    await card._act("bonopen", {});
    assert.equal(fields.bonshade.hidden, false);
    assert.match(fields.bonbody.innerHTML, /<option value="4006381333931">Milch 1 l · 1000 ml<\/option>/);
    card._act("bonpick", {});
    assert.equal(fields.bonfile.clicks, 1);
    card._act("bonclose", {});
    assert.equal(fields.bonshade.hidden, true);
    assert.equal(card._bonOpen, false);
  }


  // 12. Remembered EAN is pre-filled and marked; product_code on the bon wins.
  {
    const { card, fields } = makeCard(Flex);
    const rec = pendingReceipt(false);
    rec.items[0].suggested_code = "4006381333931";
    rec.items[2].suggested_code = "4066447319637";
    rec.items[2].product_code = "4006381333931";
    card._bonReceipts = [rec];
    card._drawBonDialog();
    const html = fields.bonbody.innerHTML;
    assert.match(html, new RegExp(`data-bonean="${FP}:0"[^>]*value="4006381333931"`));
    assert.match(html, /Synthetisches Produkt A<\/b><small>[^<]*EAN gemerkt/);
    assert.match(html, new RegExp(`data-bonean="${FP}:2"[^>]*value="4006381333931"`));
    assert.doesNotMatch(html, /Synthetisches Produkt B<\/b><small>[^<]*gemerkt/);
    assert.doesNotMatch(html, /data-act="bonscan"/, "no scan button without app scanner");
  }

  // 13. Scan via the HA app external bus: only while scanning, messages pass through.
  {
    const forwarded = [];
    const win = { customCards: [] };
    win.externalBus = msg => { forwarded.push(msg); };
    const original = win.externalBus;
    const FlexApp = load(UA_IPHONE, win);
    const { card, fields } = makeCard(FlexApp);
    const sent = [];
    card._hass = { auth: { external: { config: { hasBarCodeScanner: 1 }, fireMessage: m => sent.push(m) } } };
    card._bonReceipts = [pendingReceipt(false)];
    card._drawBonDialog();
    assert.match(fields.bonbody.innerHTML, new RegExp(`data-act="bonscan" data-key="${FP}:0"`));
    card._act("bonscan", { key: `${FP}:0` });
    assert.equal(sent[0].type, "bar_code/scan");
    assert.notEqual(win.externalBus, original, "listens only during the scan");
    // Unrelated app command is forwarded untouched.
    win.externalBus({ type: "command", id: 1, command: "navigate", payload: { path: "/x" } });
    assert.equal(forwarded.length, 1);
    // A QR code is rejected, scanner stays open.
    win.externalBus({ type: "command", id: 2, command: "bar_code/scan_result", payload: { rawValue: "https://x", format: "qr_code" } });
    assert.equal(sent[1].type, "bar_code/notify");
    // UPC-A result becomes EAN-13, scanner closes, bus restored, field filled.
    win.externalBus({ type: "command", id: 3, command: "bar_code/scan_result", payload: { rawValue: "036000291452", format: "upc_a" } });
    assert.equal(sent[2].type, "bar_code/close");
    assert.equal(win.externalBus, original, "original bus restored");
    assert.equal(forwarded.length, 3, "every message still reaches Home Assistant");
    assert.match(fields.bonbody.innerHTML, new RegExp(`data-bonean="${FP}:0"[^>]*value="0036000291452"`));
    assert.match(fields.bonbody.innerHTML, /gescannt/);
    // Abort restores the bus too.
    card._act("bonscan", { key: `${FP}:2` });
    win.externalBus({ type: "command", id: 4, command: "bar_code/aborted", payload: { reason: "canceled" } });
    assert.equal(win.externalBus, original);
    // Closing the dialog while scanning restores the bus.
    card._act("bonscan", { key: `${FP}:2` });
    card._act("bonclose", {});
    assert.equal(win.externalBus, original);
  }

  console.log("einkauf-flex bon upload contract tests passed");
}

run().catch(err => { console.error(err); process.exit(1); });
