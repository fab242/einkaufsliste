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
  assert.equal(paging.card._priceResults[1].product_code, "4066447319637");
  assert.equal(paging.card._priceHasMore, false);
  paging.card._drawPriceDialog();
  assert.doesNotMatch(paging.body.innerHTML, /Weitere dm-Sorten suchen/);
  console.log("Einkauf Flex: dm online and receipt contracts passed");
}
run().catch(err => { console.error(err); process.exitCode = 1; });
