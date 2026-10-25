"use strict";
// Dependency-free Node smoke tests of the forked Home Assistant shopping card.
// Fake the HA host only; the actual card source is executed unchanged.
const assert = require("node:assert/strict");
const fs = require("node:fs");
const vm = require("node:vm");

const registered = new Map();
const windowMock = {customCards: [], localStorage: {getItem: () => null}};
const context = {
  HTMLElement: class {},
  window: windowMock,
  customElements: {
    get: (name) => registered.get(name),
    define: (name, klass) => registered.set(name, klass)
  },
  setTimeout, clearTimeout, AbortController, URL, console
};
const source = fs.readFileSync(
  "custom_components/einkaufsliste/www/einkauf-flex-price-card.js", "utf8");
vm.runInNewContext(source, context, {filename: "einkauf-flex-price-card.js"});
const Card = registered.get("einkauf-flex-price-card");
assert.equal(typeof Card, "function");
assert.equal(registered.has("einkauf-flex-card"), false,
  "The legacy shopping component must remain untouched");

const card = new Card();
card._qtyOf = () => ({n: 1, text: null});
card._sym = () => "🥚";
card._itemCat = () => "Sonstiges";
card._priceRowsByName = new Map();
const item = {uid: "one", summary: "Eier", description: "", status: "needs_action"};

let line = card._itemRow(item);
assert.match(line, /data-act="prlaunch"/);
assert.match(line, /Produkt wählen/);
assert.match(line, /data-act="qplus"/);
assert.match(line, /data-act="check"/);

card._priceRowsByName.set("eier", {
  status: "priced", market: "kaufland", selected_market: "kaufland",
  price_eur: "3.39", article_name: "Eier"
});
line = card._itemRow(item);
assert.match(line, /Kaufland/);
assert.match(line, /3,39/);

card._priceRowsByName.set("eier", {
  status: "no_price", selected_market: "dm", price_reason: "market_provider_not_configured"
});
line = card._itemRow(item);
assert.match(line, /dm/);
assert.match(line, /Preis unbekannt/);

(async () => {
  const requests = [];
  const entries = [];
  const sensor = {
    entity_id: "sensor.einkaufsliste_preisubersicht",
    attributes: {
      todo_entity: "todo.wocheneinkauf",
      entry_id: "TEST_ENTRY",
      items: []
    }
  };
  card._hass = {
    states: {[sensor.entity_id]: sensor},
    callWS: async (arg) => {
      requests.push(arg);
      return {response: {status: "available", offers: [{
        article_no: "01192993", article_name: "Frische Eier",
        price_eur: "3.39", valid_to: "2026-10-31"
      }]}};
    },
    callService: async (domain, action, data) => {
      entries.push({domain, action, data});
    }
  };
  card._c = {entity: "todo.wocheneinkauf", price_sensor: sensor.entity_id};
  card._priceDialogItem = item;
  card._priceMarket = "kaufland";
  card._priceQuery = "Eier";
  card._priceReq = 0;
  card.shadowRoot = {getElementById: (id) =>
    id === "pr-query" ? {value: "Eier"} : null};
  card._renderPriceDialog = () => {};
  card._toast = () => {};

  await card._searchPriceOffers();
  assert.equal(requests.length, 1);
  assert.equal(requests[0].service, "search_product_offers");
  assert.equal(requests[0].return_response, true);
  assert.equal(requests[0].service_data.market, "kaufland");
  assert.equal(requests[0].service_data.query, "Eier");
  assert.equal(card._priceRows.length, 1);
  assert.equal(card._priceRows[0].article_no, "01192993");

  await card._savePriceChoice("01192993");
  assert.equal(entries[0].action, "set_product_choice");
  assert.equal(entries[0].data.product, "Eier");
  assert.equal(entries[0].data.market, "kaufland");
  assert.equal(entries[0].data.article_no, "01192993");

  card._priceDialogItem = item;
  await card._clearPriceChoice();
  assert.equal(entries[1].action, "clear_product_choice");
  assert.equal(entries[1].data.product, "Eier");
  console.log("PASS: card identity, row controls, price labels, cached search and persistent choice actions");
})().catch((error) => { console.error(error); process.exitCode = 1; });
