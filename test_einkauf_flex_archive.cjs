"use strict";
// Frontend contract checks for the print archive; no HA server or browser required.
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

const ITEMS = [
  { uid: "a", summary: "Milch", description: "2", status: "needs_action" },
  { uid: "b", summary: "Brot", description: "", status: "needs_action" },
  { uid: "c", summary: "Alt", description: "", status: "completed" },
];

function makeCard({ backend = true, failPrint = false, failArchive = false, failRemove = false, archive = [] } = {}) {
  const card = new Flex();
  const state = { archive: JSON.parse(JSON.stringify(archive)), calls: [], toasts: [], archived: [] };
  card.shadowRoot = { getElementById: () => null, querySelectorAll: () => [] };
  card._c = { favorites: "todo.einkauf_favoriten", entity: "todo.wocheneinkauf", print_script: "script.einkaufszettel_drucken" };
  card._priceEntry = "entry1";
  card._busy = new Set();
  card._items = JSON.parse(JSON.stringify(ITEMS));
  card._favs = [{ uid: "f1", summary: "Butter", description: "Milch, Käse & Eier" }];
  card._archive = [];
  card._renderDyn = () => {};
  card._toast = m => state.toasts.push(m);
  card._hass = {
    callWS: async msg => {
      assert.equal(msg.service_data.entry_id, "entry1");
      if (!backend) throw Object.assign(new Error("Service not found"), { code: "not_found" });
      if (msg.service === "list_archive") return { response: { lists: state.archive, count: state.archive.length, max: 10 } };
      if (msg.service === "archive_items") {
        if (failArchive) throw new Error("Speicher voll");
        state.archived.push(msg.service_data.items);
        const l = { id: "id" + state.archived.length, created: "2026-11-12T07:40:00+00:00", items: msg.service_data.items.map(i => i.qty ? i : { name: i.name }) };
        state.archive = [l, ...state.archive].slice(0, 10);
        return { response: { id: l.id, lists: state.archive, count: state.archive.length, dropped: 0 } };
      }
      throw new Error("unexpected " + msg.service);
    },
    callService: async (domain, service, data, target) => {
      state.calls.push([domain, service, data, target && target.entity_id]);
      if (domain === "script" && failPrint) throw new Error("Drucker offline");
      if (service === "remove_item" && failRemove) throw new Error("fail");
      if (domain === "todo" && service === "add_item") card._items.push({ uid: "n" + state.calls.length, summary: data.item, description: data.description || "", status: "needs_action" });
    }
  };
  return { card, state };
}

async function run() {
  // 1. Print archives exactly the open items, then removes them; archive first.
  {
    const { card, state } = makeCard();
    await card._loadArchive();
    assert.equal(card._archAvail, true);
    await card._act("print", {});
    assert.deepEqual(state.calls[0], ["script", "einkaufszettel_drucken", { liste: "todo.wocheneinkauf" }, undefined]);
    assert.deepEqual(state.archived[0], [{ name: "Milch", qty: "2" }, { name: "Brot", qty: "" }]);
    assert.deepEqual(state.calls[1], ["todo", "remove_item", { item: ["a", "b"] }, "todo.wocheneinkauf"]);
    assert.equal(card._archive.length, 1);
    assert.ok(state.toasts.some(t => /2 Artikel ins Archiv/.test(t)));
  }

  // 2. Failed print: nothing archived, nothing removed.
  {
    const { card, state } = makeCard({ failPrint: true });
    await card._loadArchive();
    await card._act("print", {});
    assert.equal(state.archived.length, 0);
    assert.equal(state.calls.filter(c => c[1] === "remove_item").length, 0);
    assert.ok(state.toasts.some(t => /Liste bleibt unverändert/.test(t)));
  }

  // 3. Failed archive save: list stays (no remove_item).
  {
    const { card, state } = makeCard({ failArchive: true });
    await card._loadArchive();
    await card._act("print", {});
    assert.equal(state.calls.filter(c => c[1] === "remove_item").length, 0);
    assert.ok(state.toasts.some(t => /nicht archiviert/.test(t)));
  }

  // 4. Old backend without archive services: prints as before, list untouched.
  {
    const { card, state } = makeCard({ backend: false });
    await card._loadArchive();
    assert.equal(card._archAvail, false);
    await card._act("print", {});
    assert.equal(state.calls.length, 1);
    assert.ok(state.toasts.some(t => t === "Einkaufszettel gedruckt."));
  }

  // 5. Remove fails after archive: archive kept, user informed.
  {
    const { card, state } = makeCard({ failRemove: true });
    await card._loadArchive();
    await card._act("print", {});
    assert.equal(card._archive.length, 1);
    assert.ok(state.toasts.some(t => /konnte nicht geleert/.test(t)));
  }

  // 6. Empty list: no print at all.
  {
    const { card, state } = makeCard();
    card._items = [];
    await card._act("print", {});
    assert.equal(state.calls.length, 0);
  }

  // 7. Restore puts all items of a list back with their quantity.
  {
    const archive = [{ id: "x1", created: "2026-11-10T08:00:00+00:00", items: [{ name: "Eier", qty: "10" }, { name: "Salz" }] }];
    const { card, state } = makeCard({ archive });
    card._items = [];
    await card._loadArchive();
    await card._act("archrestore", { id: "x1" });
    const adds = state.calls.filter(c => c[1] === "add_item").map(c => c[2]);
    assert.deepEqual(adds, [{ item: "Eier", description: "10" }, { item: "Salz" }]);
    await card._act("archrestore", { id: "missing" });
    assert.ok(state.toasts.some(t => /2 Artikel wieder/.test(t)));
  }

  // 8. Bon suggestions include the newest archived list as "on the list".
  {
    const archive = [
      { id: "n", created: "2026-11-12T08:00:00+00:00", items: [{ name: "Milch" }, { name: "Käse" }] },
      { id: "o", created: "2026-11-01T08:00:00+00:00", items: [{ name: "Uralt" }] }];
    const { card } = makeCard({ archive });
    card._items = [];
    await card._loadArchive();
    const b = card._bonNames();
    assert.ok(b.names.includes("Milch") && b.names.includes("Käse") && b.names.includes("Butter"));
    assert.ok(!b.names.includes("Uralt"), "only the newest archived list");
    assert.ok(b.onList.has("milch") && !b.onList.has("butter"));
  }

  // 9. Toggles.
  {
    const { card } = makeCard();
    await card._act("togglearch", {});
    assert.equal(card._archOpen, true);
    await card._act("archlist", { id: "x" });
    assert.equal(card._archList, "x");
    await card._act("archlist", { id: "x" });
    assert.equal(card._archList, null);
  }
  console.log("einkauf-flex archive: OK");
}
run().catch(e => { console.error(e); process.exit(1); });
