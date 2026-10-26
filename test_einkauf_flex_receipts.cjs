"use strict";
// Contract tests for dm Online search and manual local receipt price entry.
const assert = require("node:assert/strict");
const fs = require("node:fs");
const vm = require("node:vm");
const path = require("node:path");
const source = fs.readFileSync(path.join(__dirname,
  "custom_components/einkaufsliste/www/einkauf-flex-card.js"), "utf8");
const elements = new Map();
vm.runInNewContext(source, {
  HTMLElement: class {},
  customElements: {
    get: name => elements.get(name),
    define: (name, ctor) => elements.set(name, ctor)
  },
  window: { customCards: [] },
  console, setTimeout, clearTimeout,
}, { filename: "einkauf-flex-card.js" });

function setup() {
  const Flex = elements.get("einkauf-flex-card");
  const card = new Flex();
  const body = { innerHTML: "" }, shade = { hidden: false };
  const fields = {
    prbody: body, prshade: shade,
    prreceiptprice: { value: "1,49" },
    prreceiptdate: { value: "2026-10-25" },
    prreceiptdiscount: { checked: false },
  };
  card.shadowRoot = { getElementById: id => fields[id] || null };
  card._priceName = "Wasser";
  card._priceMarket = "dm";
  card._priceEntry = "dummy-entry";
  card._priceTab = "offers";
  card._priceResults = [];
  card._priceQuery = "Wasser";
  card._priceRows = new Map([["wasser", {
    selected_market: "dm", selected_product_code: "4006381333931",
    selected_article_name: "dm Wasser",
  }]]);
  card._priceHasMore = false;
  card._priceError = "";
  card._priceLoading = false;
  card._priceRequestId = 0;
  card._toast = () => {};
  return { card, fields, body, shade };
}

async function run() {
  const { card, body, shade, fields } = setup();
  card._drawPriceDialog();
  assert.match(body.innerHTML, /dm Online/);
  assert.match(body.innerHTML, /Bonpreis speichern/);
  assert.match(body.innerHTML, /keine Bestätigung eines aktuellen Filialregalpreises/);
  const calls = [];
  card._hass = { callService: async (...args) => { calls.push(args); } };
  await card._act("prreceipt", {});
  assert.equal(calls.length, 1);
  assert.equal(calls[0][0], "einkaufsliste");
  assert.equal(calls[0][1], "record_receipt_price");
  assert.equal(calls[0][2].product_code, "4006381333931");
  assert.equal(calls[0][2].price_eur, "1.49");
  assert.equal(calls[0][2].purchased_on, "2026-10-25");
  assert.equal(shade.hidden, true);

  const invalid = setup();
  invalid.fields.prreceiptprice.value = "1.999";
  let writes = 0;
  invalid.card._hass = { callService: async () => { writes++; } };
  await invalid.card._recordReceiptPrice();
  assert.equal(writes, 0);
  assert.match(invalid.body.innerHTML, /Preis oder Kaufdatum ungültig/);

  const noCode = setup();
  noCode.card._priceRows.get("wasser").selected_product_code = "";
  noCode.card._drawPriceDialog();
  assert.doesNotMatch(noCode.body.innerHTML, /Bonpreis speichern/);
  assert.match(source, /open_prices_regular_historical/);
  assert.match(source, /personal_receipt_history/);
  // dm extended search pages are reachable without changing other tabs.
  const paging = setup();
  paging.card._priceQuery = "Proteinriegel";
  paging.card._priceHasMore = true;
  paging.card._pricePage = 1;
  paging.card._priceResults = [{
    product_code: "4058172969386", article_name: "Proteinriegel 50%",
    brand: "Sportness", price_eur: "0.85"
  }];
  paging.card._drawPriceDialog();
  assert.match(paging.body.innerHTML, /Weitere dm-Sorten suchen/);
  assert.ok(paging.body.innerHTML.indexOf("Weitere dm-Sorten suchen") <
            paging.body.innerHTML.indexOf("Proteinriegel 50%"),
            "additional-search button must be visible above the results");
  const dmRequests = [];
  paging.card._hass = { callWS: async msg => {
    dmRequests.push(msg);
    return { response: { products: [
      { product_code: "4058172969386", article_name: "Duplikat" },
      { product_code: "4066447319637", article_name: "Proteinriegel 60%" },
    ], available: true, has_more: false } };
  } };
  await paging.card._lookupPrice(true);
  assert.equal(dmRequests.length, 1);
  assert.equal(dmRequests[0].service_data.page, 2);
  assert.equal(paging.card._pricePage, 2);
  assert.equal(paging.card._priceResults.length, 2);
  assert.equal(paging.card._priceResults[0].product_code, "4066447319637",
    "newly discovered varieties appear at the top of the result list");
  assert.equal(paging.card._priceHasMore, false);
  paging.card._drawPriceDialog();
  assert.doesNotMatch(paging.body.innerHTML, /Weitere dm-Sorten suchen/);
  assert.match(paging.body.innerHTML, /1 zusätzliche dm-Sorte/);
  assert.match(paging.body.innerHTML, /role="status"/);

  // A stored dm choice opens directly at dm Online rather than OFF.
  const opened = setup(), openWs = [];
  opened.card._priceTab = "catalog";
  opened.card._hass = { callWS: async msg => {
    openWs.push(msg);
    return { response: { products: [], available: true, has_more: true } };
  } };
  await opened.card._openPrice("Wasser");
  assert.equal(opened.card._priceMarket, "dm");
  assert.equal(opened.card._priceTab, "offers");
  assert.equal(openWs[0].service_data.source, "offers");
  assert.equal(openWs[0].service_data.market, "dm");
  assert.match(opened.body.innerHTML, /Weitere dm-Sorten suchen/);

  // Manually changing the market to dm also selects its online tab and
  // resets pagination. The other markets' initial catalog tab is unchanged.
  const switched = setup(), switchedWs = [];
  switched.card._priceMarket = "kaufland";
  switched.card._priceTab = "catalog";
  switched.card._pricePage = 3;
  switched.card._priceHasMore = true;
  switched.card._hass = { callWS: async msg => {
    switchedWs.push(msg);
    return { response: { products: [], available: true, has_more: true } };
  } };
  await switched.card._changePriceMarket("dm");
  assert.equal(switched.card._priceTab, "offers");
  assert.equal(switched.card._pricePage, 1);
  assert.equal(switchedWs.length, 1);
  assert.equal(switchedWs[0].service_data.market, "dm");
  assert.equal(switchedWs[0].service_data.source, "offers");

  const defaultMarket = setup(), defaultWs = [];
  defaultMarket.card._priceRows.get("wasser").selected_market = "kaufland";
  defaultMarket.card._hass = { callWS: async msg => {
    defaultWs.push(msg);
    return { response: { products: [], available: true, has_more: false } };
  } };
  await defaultMarket.card._openPrice("Wasser");
  assert.equal(defaultMarket.card._priceTab, "catalog");
  assert.equal(defaultWs[0].service_data.source, "catalog");
  // One manual search now shows the automatically discovered protein bar on
  // page 1. The metadata is explicit; no price is selected or saved.
  const auto = setup(), autoRequests = [];
  auto.card._priceName = "Proteinrigel";
  auto.card._priceQuery = "Proteinrigel";
  auto.card._priceResults = [];
  auto.card._hass = { callWS: async msg => {
    autoRequests.push(msg);
    return { response: msg.service_data.page === 1 ? {
      products: [
        { product_code: "4066447319637",
          article_name: "Proteinriegel 60% Caramel Toffee Crisp, 45 g",
          brand: "Sportness", price_eur: "0.95" },
        { product_code: "4058172969386",
          article_name: "Proteinriegel 50% White Chocolate",
          brand: "Sportness", price_eur: "0.85" },
      ], available: true, has_more: true, auto_refined_count: 1,
    } : {
      products: [
        { product_code: "4066447319637",
          article_name: "Already shown", brand: "Sportness", price_eur: "0.95" },
        { product_code: "4006381333931",
          article_name: "Proteinriegel Cookie", brand: "Sportness", price_eur: "0.95" },
      ], available: true, has_more: false, auto_refined_count: 0,
    } };
  } };
  await auto.card._lookupPrice();
  assert.equal(autoRequests.length, 1);
  assert.equal(autoRequests[0].service_data.query, "Proteinrigel");
  assert.equal(autoRequests[0].service_data.page, 1);
  assert.equal(autoRequests[0].service_data.market, "dm");
  assert.equal(autoRequests[0].service_data.source, "offers");
  assert.equal(auto.card._priceAutoRefinedCount, 1);
  assert.equal(auto.card._priceResults[0].product_code, "4066447319637");
  assert.match(auto.body.innerHTML, /1 zusätzliche dm-Sorte\(n\) bereits bei der Suche gefunden/);
  assert.ok(auto.body.innerHTML.indexOf("Caramel Toffee Crisp") <
            auto.body.innerHTML.indexOf("White Chocolate"));
  assert.match(auto.body.innerHTML, /Weitere dm-Sorten suchen/);
  await auto.card._lookupPrice(true);
  assert.equal(autoRequests.length, 2);
  assert.equal(autoRequests[1].service_data.page, 2);
  assert.equal(auto.card._priceResults.length, 3,
    "later pages must not repeat the initial enriched target");
  assert.equal(auto.card._priceResults[0].article_name, "Proteinriegel Cookie");
  assert.equal(auto.card._priceAutoRefinedCount, 1);
  assert.match(auto.body.innerHTML, /1 zusätzliche dm-Sorte\(n\) bereits bei der Suche gefunden/);

  // Non-dm catalog responses have no automatic enrichment metadata.
  const withoutMetadata = setup();
  withoutMetadata.card._priceMarket = "kaufland";
  withoutMetadata.card._priceTab = "catalog";
  withoutMetadata.card._hass = { callWS: async () =>
    ({ response: { products: [], available: true, has_more: false } }) };
  await withoutMetadata.card._lookupPrice();
  assert.equal(withoutMetadata.card._priceAutoRefinedCount, 0);
  assert.doesNotMatch(withoutMetadata.body.innerHTML,
    /zusätzliche dm-Sorte\(n\) bereits/);
  // Local PDF preview must not persist a receipt, infer EANs or hide consent.
  const receiptPdf = setup();
  receiptPdf.fields.receiptbody = { innerHTML: "" };
  receiptPdf.fields.receiptshade = { hidden: true };
  receiptPdf.card._receiptPdf = {
    token: "private-temporary-token", purchased_on: "2026-10-26",
    total_eur: "1.49", unallocated_discount_eur: "0.00",
    requires_price_review: false, skipped_lines: 0,
    products: [{
      name: 'Testmilch <img src=x onerror=alert(1)>',
      quantity: 1, line_total_eur: "1.49", price_eur: "1.49",
    }],
  };
  receiptPdf.card._receiptPdfLoading = false;
  receiptPdf.card._receiptPdfError = "";
  receiptPdf.card._drawKauflandReceipt();
  assert.equal(receiptPdf.fields.receiptshade.hidden, false);
  assert.match(receiptPdf.fields.receiptbody.innerHTML, /Kaufland-Bon lokal importieren/);
  assert.match(receiptPdf.fields.receiptbody.innerHTML, /EAN-8 oder EAN-13/);
  assert.match(receiptPdf.fields.receiptbody.innerHTML, /verbindlich importieren/);
  assert.doesNotMatch(receiptPdf.fields.receiptbody.innerHTML, /<img/);
  assert.match(receiptPdf.fields.receiptbody.innerHTML, /&lt;img/);
  assert.doesNotMatch(receiptPdf.fields.receiptbody.innerHTML, /private-temporary-token/);
  assert.doesNotMatch(receiptPdf.fields.receiptbody.innerHTML, /4006381333931/);
  receiptPdf.card._receiptPdf.requires_price_review = true;
  receiptPdf.card._receiptPdf.unallocated_discount_eur = "0.20";
  receiptPdf.card._receiptPdf.products[0].price_eur = "";
  receiptPdf.card._drawKauflandReceipt();
  assert.match(receiptPdf.fields.receiptbody.innerHTML, /tatsächlich bezahlten Stückpreis/);
  const ws = [];
  receiptPdf.card.shadowRoot.querySelectorAll = () => [
    { value: "4006381333931", dataset: { index: "0" } },
  ];
  receiptPdf.card.shadowRoot.querySelector = () => ({ value: "1.29" });
  receiptPdf.card._hass = { callWS: async msg => {
    ws.push(msg);
    return { response: { imported: 1 } };
  } };
  await receiptPdf.card._confirmKauflandReceipt();
  assert.equal(ws.length, 1);
  assert.equal(ws[0].service, "confirm_kaufland_receipt_pdf");
  assert.equal(ws[0].return_response, true);
  assert.deepEqual(JSON.parse(ws[0].service_data.selections_json),
    [{ index: 0, product_code: "4006381333931", price_eur: "1.29" }]);
  assert.equal(receiptPdf.fields.receiptshade.hidden, true);
  assert.equal(receiptPdf.card._receiptPdf, null);
  console.log("Einkauf Flex: dm, private PDF preview and receipt contracts passed");
}
run().catch(err => { console.error(err); process.exitCode = 1; });
