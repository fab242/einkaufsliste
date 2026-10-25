"use strict";
// Frontend contract checks; no Home Assistant server or browser required.
const assert = require("node:assert/strict");
const fs = require("node:fs");
const vm = require("node:vm");
const path = require("node:path");

const source = fs.readFileSync(path.join(__dirname,
  "custom_components/einkaufsliste/www/einkauf-flex-card.js"), "utf8");
const elements = new Map();
const sandbox = {
  HTMLElement: class {},
  customElements: {
    get: name => elements.get(name),
    define: (name, ctor) => elements.set(name, ctor)
  },
  window: { customCards: [] },
  console, setTimeout, clearTimeout
};
vm.runInNewContext(source, sandbox, { filename: "einkauf-flex-card.js" });
const Flex = elements.get("einkauf-flex-card");
assert.equal(typeof Flex, "function", "existing card component must remain");

function makeCard() {
  const card = new Flex();
  const body = { innerHTML: "" };
  const shade = { hidden: false };
  card.shadowRoot = {
    getElementById: id => (id === "prbody" ? body :
      id === "prshade" ? shade : null)
  };
  card._priceRows = new Map([["eier", {
    selected_market: "kaufland",
    selected_article_name: "10 Stück Eier",
    selected_article_no: "01192993"
  }]]);
  card._priceName = "Eier";
  card._priceMarket = "kaufland";
  card._priceEntry = "test-config-entry";
  card._priceTab = "catalog";
  card._priceResults = [];
  card._priceQuery = "Eier";
  card._priceLoading = false;
  card._priceError = "";
  card._priceHasMore = false;
  card._priceRequestId = 0;
  card._renderDyn = () => {};
  card._toast = () => {};
  return { card, body, shade };
}

async function run() {
  const success = makeCard();
  success.card._drawPriceDialog();
  assert.match(success.body.innerHTML, /data-act="priceclear"/);
  assert.match(success.body.innerHTML, /Auswahl zurücksetzen/);
  assert.match(success.body.innerHTML, /Alle Produkte/);
  assert.match(success.body.innerHTML, /Angebote/);

  const calls = [];
  success.card._hass = {
    callService: async (domain, service, data) => {
      calls.push({ domain, service, data });
    }
  };
  await success.card._act("priceclear", {});
  assert.equal(calls.length, 1);
  assert.equal(calls[0].domain, "einkaufsliste");
  assert.equal(calls[0].service, "clear_product_choice");
  assert.equal(calls[0].data.product, "Eier");
  assert.equal(calls[0].data.entry_id, "test-config-entry");
  assert.equal(success.card._priceRows.has("eier"), false);
  assert.equal(success.shade.hidden, true);

  // The button appears only if there is a saved choice.
  const empty = makeCard();
  empty.card._priceRows.clear();
  empty.card._drawPriceDialog();
  assert.doesNotMatch(empty.body.innerHTML, /data-act="priceclear"/);

  // A failed service call must not pretend the choice was removed.
  const failed = makeCard();
  failed.card._hass = {
    callService: async () => { throw new Error("Service rejected"); }
  };
  await failed.card._act("priceclear", {});
  assert.equal(failed.card._priceRows.has("eier"), true);
  assert.equal(failed.shade.hidden, false);
  assert.match(failed.body.innerHTML, /konnte nicht zurückgesetzt werden/);

  // Existing explicit selection handlers must remain available.
  assert.match(source, /case "pricechoose": return this\._savePrice/);
  assert.match(source, /case "prtab": return this\._selectPriceTab/);
  console.log("Einkauf Flex: reset and existing picker contracts passed");
}

run().catch(error => { console.error(error); process.exitCode = 1; });
