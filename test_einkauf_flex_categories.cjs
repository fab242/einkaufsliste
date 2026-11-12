"use strict";
// Frontend contract checks for the editable favourite categories; no HA server or browser required.
const strict = require("node:assert/strict");
const assert = Object.assign((v, m) => strict.ok(v, m), strict, {
  deepEqual: (a, b, m) => strict.deepEqual(JSON.parse(JSON.stringify(a)), JSON.parse(JSON.stringify(b)), m)
});
const fs = require("node:fs");
const vm = require("node:vm");
const path = require("node:path");

const source = fs.readFileSync(path.join(__dirname,
  "custom_components/einkaufsliste/www/einkauf-flex-card.js"), "utf8");
const elements = new Map();
const sandbox = {
  HTMLElement: class { dispatchEvent() {} },
  CustomEvent: class { constructor(t, o) { this.type = t; this.detail = o && o.detail; } },
  customElements: { get: n => elements.get(n), define: (n, c) => elements.set(n, c) },
  window: { customCards: [] }, console, setTimeout, clearTimeout
};
vm.runInNewContext(source, sandbox, { filename: "einkauf-flex-card.js" });
const Flex = elements.get("einkauf-flex-card");
assert.match(source, /EFC_VERSION = "1\.18\.0"/);

const DEFAULTS = [
  { name: "Obst & Gemüse", icon: "mdi:food-apple-outline" },
  { name: "Backwaren", icon: "mdi:baguette" },
  { name: "Vorrat", icon: "mdi:pasta" },
  { name: "Sonstiges", icon: "mdi:dots-horizontal-circle-outline" }
];

function makeCard({ backend = true, stored = null, favs = [], failUpdate = new Set(), failSave = false } = {}) {
  const card = new Flex();
  const state = { cats: JSON.parse(JSON.stringify(stored || DEFAULTS)), updates: [], saves: [], toasts: [] };
  const inputs = {};
  card.shadowRoot = {
    getElementById: id => inputs[id] || null,
    querySelectorAll: () => []
  };
  card._inputs = inputs;
  card._c = { favorites: "todo.einkauf_favoriten", entity: "todo.wocheneinkauf" };
  card._cfgCats = false;
  card._priceEntry = "entry1";
  card._busy = new Set();
  card._favs = favs.map((f, i) => ({ uid: "u" + i, summary: f[0], description: f[1] }));
  card._edit = true;
  card._renderDyn = () => {};
  card._toast = m => state.toasts.push(m);
  card._hass = {
    callWS: async msg => {
      assert.equal(msg.type, "call_service");
      assert.equal(msg.domain, "einkaufsliste");
      assert.equal(msg.service_data.entry_id, "entry1");
      if (!backend) throw Object.assign(new Error("Service not found"), { code: "not_found" });
      if (msg.service === "list_categories") return { response: { categories: state.cats, count: state.cats.length, custom: !!stored } };
      if (msg.service === "save_categories") {
        if (failSave) throw new Error("Speichern abgelehnt");
        state.saves.push(msg.service_data.categories);
        state.cats = msg.service_data.categories.map(c => ({ icon: "mdi:tag-outline", ...c }));
        return { response: { categories: state.cats, count: state.cats.length } };
      }
      throw new Error("unexpected " + msg.service);
    },
    callService: async (domain, service, data) => {
      assert.equal(domain, "todo"); assert.equal(service, "update_item");
      if (failUpdate.has(data.item)) throw new Error("fail");
      state.updates.push(data);
    }
  };
  return { card, state };
}
const field = (card, id, value) => { card._inputs[id] = { value }; };

async function run() {
  // 1. Without backend services: built-in categories stay, editing hidden.
  {
    const { card } = makeCard({ backend: false });
    card._cats = DEFAULTS.map(c => ({ ...c, aliases: [] }));
    await card._loadCats();
    assert.equal(card._catsEditable, false);
    assert.equal(card._cats.length, 4);
  }

  // 2. Load: stored categories are applied, Sonstiges forced last, alias map built.
  {
    const { card } = makeCard({ stored: [
      { name: "Sonstiges", icon: "mdi:tag-outline" },
      { name: "Käse", icon: "mdi:cheese", aliases: ["Milch, Käse & Eier"] }
    ], favs: [["Gouda", "Milch, Käse & Eier"], ["Zeug", "Unbekannt"], ["Brie", "Käse"]] });
    await card._loadCats();
    assert.equal(card._catsEditable, true);
    assert.deepEqual(card._cats.map(c => c.name), ["Käse", "Sonstiges"]);
    assert.equal(card._catOf(card._favs[0]), "Käse", "alias maps to renamed category");
    assert.equal(card._catOf(card._favs[1]), "Sonstiges", "unknown -> Sonstiges");
    assert.equal(card._catOf(card._favs[2]), "Käse");
  }

  // 3. Dashboard-config categories survive while nothing is stored.
  {
    const { card } = makeCard();
    card._cfgCats = true;
    card._cats = [{ name: "Eigen", icon: "mdi:star-outline", aliases: [] }, { name: "Sonstiges", icon: "mdi:tag-outline", aliases: [] }];
    await card._loadCats();
    assert.deepEqual(card._cats.map(c => c.name), ["Eigen", "Sonstiges"]);
    assert.equal(card._catsEditable, true);
  }

  // 4. Add new category: placed before Sonstiges.
  {
    const { card, state } = makeCard();
    await card._loadCats();
    await card._act("cedadd", {});
    field(card, "cedname", "  Tierbedarf ");
    field(card, "cedicon", "MDI:paw");
    await card._act("cedsave", {});
    assert.deepEqual(state.saves[0].map(c => c.name), ["Obst & Gemüse", "Backwaren", "Vorrat", "Tierbedarf", "Sonstiges"]);
    assert.equal(state.saves[0][3].icon, "mdi:paw");
    assert.equal(card._catEd, null);
  }

  // 5. Rejections: empty, too long, duplicate, reserved, bad icon -> nothing saved.
  {
    const { card, state } = makeCard();
    await card._loadCats();
    const tryNew = async (name, icon) => {
      card._catEd = { orig: null, name: "", icon: "" };
      field(card, "cedname", name); field(card, "cedicon", icon);
      await card._act("cedsave", {});
    };
    await tryNew("", "mdi:paw");
    await tryNew("x".repeat(41), "mdi:paw");
    await tryNew("backwaren", "mdi:paw");
    await tryNew("SONSTIGES", "mdi:paw");
    await tryNew("Neu", "paw");
    assert.equal(state.saves.length, 0);
    assert.equal(state.toasts.length, 5);
  }

  // 6. Rename: favourites move along, old name kept as alias while used.
  {
    const { card, state } = makeCard({ favs: [["Brot", "Backwaren"], ["Apfel", "Obst & Gemüse"]] });
    await card._loadCats();
    card._catEd = { orig: "Backwaren", name: "Backwaren", icon: "mdi:baguette" };
    field(card, "cedname", "Bäckerei"); field(card, "cedicon", "mdi:baguette");
    await card._act("cedsave", {});
    const saved = state.saves[0].find(c => c.name === "Bäckerei");
    assert.deepEqual(saved.aliases, ["Backwaren"]);
    assert.deepEqual(state.updates, [{ item: "u0", description: "Bäckerei" }]);
    assert.equal(card._catOf(card._favs[0]), "Bäckerei", "alias keeps favourite even before todo update");
  }

  // 7. Rename with failing todo update: favourite still resolves via alias, user is told.
  {
    const { card, state } = makeCard({ favs: [["Brot", "Backwaren"]], failUpdate: new Set(["u0"]) });
    await card._loadCats();
    card._catEd = { orig: "Backwaren", name: "Backwaren", icon: "mdi:baguette" };
    field(card, "cedname", "Bäckerei"); field(card, "cedicon", "mdi:baguette");
    await card._act("cedsave", {});
    assert.equal(card._catOf(card._favs[0]), "Bäckerei");
    assert.ok(state.toasts.some(t => /nicht umgestellt/.test(t)));
  }

  // 8. Delete needs confirmation; favourites go to Sonstiges.
  {
    const { card, state } = makeCard({ favs: [["Brot", "Backwaren"], ["Nudeln", "Vorrat"]] });
    await card._loadCats();
    card._catEd = { orig: "Backwaren", name: "Backwaren", icon: "mdi:baguette" };
    await card._act("ceddel", {});
    assert.equal(state.saves.length, 0, "first click only asks");
    assert.equal(card._catEd.confirmDel, true);
    await card._act("ceddel", {});
    assert.deepEqual(state.saves[0].map(c => c.name), ["Obst & Gemüse", "Vorrat", "Sonstiges"]);
    assert.deepEqual(state.updates, [{ item: "u0", description: "Sonstiges" }]);
    assert.equal(card._catEd, null);
  }

  // 9. Sonstiges cannot be deleted or moved.
  {
    const { card, state } = makeCard();
    await card._loadCats();
    card._catEd = { orig: "Sonstiges", name: "Sonstiges", icon: "mdi:tag-outline" };
    await card._act("ceddel", {}); await card._act("ceddel", {});
    await card._act("cedup", {});
    assert.equal(state.saves.length, 0);
  }

  // 10. Reorder: up/down swap, never past Sonstiges.
  {
    const { card, state } = makeCard();
    await card._loadCats();
    card._catEd = { orig: "Backwaren", name: "Backwaren", icon: "mdi:baguette" };
    await card._act("cedup", {});
    assert.deepEqual(state.saves[0].map(c => c.name), ["Backwaren", "Obst & Gemüse", "Vorrat", "Sonstiges"]);
    card._catEd = { orig: "Vorrat", name: "Vorrat", icon: "mdi:pasta" };
    await card._act("ceddown", {});
    assert.equal(state.saves.length, 1, "cannot move below Sonstiges");
  }

  // 11. Backend rejects save: UI state unchanged, toast shown.
  {
    const { card, state } = makeCard({ failSave: true });
    await card._loadCats();
    await card._act("cedadd", {});
    field(card, "cedname", "Neu"); field(card, "cedicon", "mdi:paw");
    await card._act("cedsave", {});
    assert.equal(card._cats.length, 4);
    assert.ok(state.toasts.some(t => /nicht gespeichert/.test(t)));
    assert.notEqual(card._catEd, null, "editor stays open");
  }
  // 12. Tap on a category never opens the editor, also not in edit mode; only "cedopen" does.
  {
    const { card } = makeCard();
    await card._loadCats();
    assert.equal(card._edit, true);
    await card._act("cat", { cat: "Backwaren" });
    assert.equal(card._openCat, "Backwaren");
    assert.equal(card._catEd, null, "tap must not open editor");
    await card._act("cedopen", {});
    assert.deepEqual({ ...card._catEd }, { orig: "Backwaren", name: "Backwaren", icon: "mdi:baguette" });
    await card._act("cat", { cat: "Vorrat" });
    assert.equal(card._openCat, "Vorrat");
    assert.equal(card._catEd, null, "switching category closes editor");
    await card._act("cat", { cat: "Vorrat" });
    assert.equal(card._openCat, null, "second tap collapses");
    await card._act("cedopen", {});
    assert.equal(card._catEd, null, "no open category -> no editor");
    card._edit = false;
    await card._act("cat", { cat: "Vorrat" });
    await card._act("cedopen", {});
    assert.equal(card._catEd, null, "outside edit mode the editor cannot be opened");
    card._edit = true; card._catsEditable = false;
    await card._act("cedopen", {});
    assert.equal(card._catEd, null, "old backend -> no editor");
  }
  console.log("einkauf-flex categories: OK");
}
run().catch(e => { console.error(e); process.exit(1); });
