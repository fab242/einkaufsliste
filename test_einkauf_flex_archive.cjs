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
const store = new Map();
const sandbox = {
  HTMLElement: class { dispatchEvent() {} },
  CustomEvent: class { constructor(t, o) { this.type = t; this.detail = o && o.detail; } },
  customElements: { get: n => elements.get(n), define: (n, c) => elements.set(n, c) },
  window: { customCards: [], localStorage: { getItem: k => store.get(k) ?? null, setItem: (k, v) => store.set(k, v) } },
  console, setTimeout, clearTimeout, Date
};
vm.runInNewContext(source, sandbox, { filename: "einkauf-flex-card.js" });
const Flex = elements.get("einkauf-flex-card");
assert.match(source, /EFC_VERSION = "1\.18\.0"/);

const ITEMS = [
  { uid: "a", summary: "Milch", description: "2", status: "needs_action" },
  { uid: "b", summary: "Brot", description: "", status: "needs_action" },
  { uid: "c", summary: "Käse", description: "200 g", status: "needs_action" },
  { uid: "d", summary: "Alt", description: "", status: "completed" },
];

function makeCard({ backend = true, failPrint = false, failArchive = false, failRemove = false, archive = [] } = {}) {
  const card = new Flex();
  const state = { calls: [], ws: [], toasts: [], lists: JSON.parse(JSON.stringify(archive)), dropped: 0 };
  const nodes = {};
  const node = id => (nodes[id] = nodes[id] || { innerHTML: "", textContent: "", hidden: false, dataset: {} });
  card.shadowRoot = { getElementById: id => node(id), querySelectorAll: () => [] };
  card._nodes = nodes;
  card._c = { entity: "todo.wocheneinkauf", favorites: "todo.einkauf_favoriten", print_script: "script.einkaufszettel_drucken" };
  card._priceEntry = "entry1";
  card._busy = new Set();
  card._items = JSON.parse(JSON.stringify(ITEMS));
  card._favs = [];
  card._archive = [];
  card._archOpen = false;
  card._archExp = null;
  card._renderDyn = () => card._renderArchive();
  card._toast = m => state.toasts.push(m);
  card._hass = {
    callWS: async msg => {
      assert.equal(msg.domain, "einkaufsliste");
      assert.equal(msg.service_data.entry_id, "entry1");
      state.ws.push(msg.service);
      if (!backend) throw Object.assign(new Error("Service not found"), { code: "not_found" });
      if (msg.service === "list_archive") return { response: { lists: state.lists, count: state.lists.length, max: 10 } };
      if (msg.service === "archive_list") {
        if (failArchive) throw new Error("Speicher voll");
        for (const it of msg.service_data.items) assert.deepEqual(Object.keys(it).sort(), ["description", "summary"], "no uid/status sent");
        const entry = { id: "id" + (state.lists.length + 1), created: "2026-11-12T08:30:00+01:00", items: msg.service_data.items };
        state.lists = [entry, ...state.lists];
        state.dropped = Math.max(0, state.lists.length - 10);
        state.lists = state.lists.slice(0, 10);
        return { response: { id: entry.id, lists: state.lists, count: state.lists.length, dropped: state.dropped } };
      }
      throw new Error("unexpected " + msg.service);
    },
    callService: async (domain, service, data, target) => {
      state.calls.push({ domain, service, data, target });
      if (domain === "script" && failPrint) throw new Error("Drucker aus");
      if (service === "remove_item" && failRemove) throw new Error("weg");
      if (service === "remove_item") card._items = card._items.filter(i => !data.item.includes(i.uid));
      if (service === "add_item") card._items.push({ uid: "n" + card._items.length, summary: data.item, description: data.description || "", status: "needs_action" });
      if (service === "update_item") { const it = card._items.find(i => i.uid === data.item); Object.assign(it, data.status ? { status: data.status } : {}, "description" in data ? { description: data.description } : {}); }
    }
  };
  return { card, state };
}
const ofService = (state, s) => state.calls.filter(c => c.service === s);

async function run() {
  // 1. Print -> archive -> remove exactly the printed open items (in this order).
  {
    const { card, state } = makeCard();
    await card._loadArchive();
    assert.equal(card._archOk, true);
    await card._act("print", {});
    assert.equal(state.calls[0].domain, "script");
    assert.equal(state.calls[0].service, "einkaufszettel_drucken");
    assert.deepEqual(state.ws, ["list_archive", "archive_list"]);
    assert.deepEqual(state.lists[0].items, [
      { summary: "Milch", description: "2" }, { summary: "Brot", description: "" }, { summary: "Käse", description: "200 g" }]);
    const rm = ofService(state, "remove_item");
    assert.equal(rm.length, 1);
    assert.deepEqual(rm[0].data.item, ["a", "b", "c"], "only open items removed");
    assert.deepEqual(rm[0].target, { entity_id: "todo.wocheneinkauf" });
    assert.deepEqual(card._items.map(i => i.uid), ["d"], "completed item untouched");
    assert.equal(card._archive.length, 1);
    assert.equal(card._archExp, "id1", "new list opens");
    assert.ok(state.toasts.some(t => /ins Archiv verschoben/.test(t)));
  }

  // 2. Print fails -> nothing archived, nothing removed.
  {
    const { card, state } = makeCard({ failPrint: true });
    await card._loadArchive();
    await card._act("print", {});
    assert.deepEqual(state.ws, ["list_archive"]);
    assert.equal(ofService(state, "remove_item").length, 0);
    assert.equal(card._items.length, 4);
    assert.ok(state.toasts.some(t => /Drucken fehlgeschlagen/.test(t)));
  }

  // 3. Archive save fails -> list stays unchanged.
  {
    const { card, state } = makeCard({ failArchive: true });
    await card._loadArchive();
    await card._act("print", {});
    assert.equal(ofService(state, "remove_item").length, 0);
    assert.equal(card._items.length, 4);
    assert.ok(state.toasts.some(t => /Archivieren fehlgeschlagen/.test(t)));
  }

  // 4. Remove fails after archiving -> archive kept, user told.
  {
    const { card, state } = makeCard({ failRemove: true });
    await card._loadArchive();
    await card._act("print", {});
    assert.equal(card._archive.length, 1);
    assert.ok(state.toasts.some(t => /nicht von der Liste entfernt/.test(t)));
  }

  // 5. Old backend without archive services: print as before, nothing removed, no archive shown.
  {
    const { card, state } = makeCard({ backend: false });
    await card._loadArchive();
    assert.equal(card._archOk, false);
    await card._act("print", {});
    assert.equal(ofService(state, "remove_item").length, 0);
    assert.ok(state.toasts.some(t => /wird gedruckt/.test(t)));
    card._renderArchive();
    assert.equal(card._nodes.archhead.innerHTML, "");
  }

  // 6. Empty list: no print at all.
  {
    const { card, state } = makeCard();
    card._items = [];
    await card._act("print", {});
    assert.equal(state.calls.length, 0);
    assert.ok(state.toasts.some(t => /leer/.test(t)));
  }

  // 7. Rendering: collapsed header with count; open shows dates, same-day lists get the time.
  {
    const lists = [
      { id: "aaaaaaaaaaaaaaaa", created: "2026-11-12T18:05:00+01:00", items: [{ summary: "Äpfel", description: "3" }] },
      { id: "bbbbbbbbbbbbbbbb", created: "2026-11-12T08:30:00+01:00", items: [{ summary: "Brot", description: "" }, { summary: "Käse", description: "200 g" }] },
      { id: "cccccccccccccccc", created: "2026-11-05T09:00:00+01:00", items: [{ summary: "<b>X</b>", description: "" }] },
    ];
    const { card } = makeCard({ archive: lists });
    await card._loadArchive();
    card._renderArchive();
    assert.match(card._nodes.archhead.innerHTML, /Archiv \(3\)/);
    assert.equal(card._nodes.arch.innerHTML, "", "collapsed by default");
    await card._act("archtoggle", {});
    assert.equal(store.get("einkauf-flex-archive-open"), "1");
    const html = card._nodes.arch.innerHTML;
    assert.equal((html.match(/class="al"/g) || []).length, 3);
    assert.match(html, /12\.11\.2026 · \d\d:\d\d Uhr/, "same day -> time shown");
    assert.match(html, /05\.11\.2026<\/span>/, "single list that day -> no time");
    assert.doesNotMatch(html, /Wieder auf die Liste/, "lists collapsed");
    await card._act("archexp", { id: "bbbbbbbbbbbbbbbb" });
    const open = card._nodes.arch.innerHTML;
    assert.match(open, /1×<\/span>Brot/);
    assert.match(open, /200 g<\/span>Käse/);
    assert.match(open, /data-act="archrestore" data-id="bbbbbbbbbbbbbbbb"/);
    await card._act("archexp", { id: "cccccccccccccccc" });
    assert.match(card._nodes.arch.innerHTML, /&lt;b&gt;X&lt;\/b&gt;/, "escaped");
    store.clear();
  }

  // 8. Restore: items come back with their quantities; existing open items are not duplicated.
  {
    const lists = [{ id: "aaaaaaaaaaaaaaaa", created: "2026-11-12T08:30:00+01:00",
      items: [{ summary: "Milch", description: "2" }, { summary: "Alt", description: "" }, { summary: "Eier", description: "10" }] }];
    const { card, state } = makeCard({ archive: lists });
    card._items = [{ uid: "m", summary: "milch", description: "", status: "needs_action" },
                   { uid: "d", summary: "Alt", description: "", status: "completed" }];
    await card._loadArchive();
    await card._act("archrestore", { id: "aaaaaaaaaaaaaaaa" });
    assert.equal(ofService(state, "add_item").length, 1, "only Eier is new");
    assert.deepEqual(ofService(state, "add_item")[0].data, { item: "Eier", description: "10" });
    const open = card._items.filter(i => i.status === "needs_action").map(i => [i.summary, i.description]);
    assert.deepEqual(open, [["milch", "2"], ["Alt", ""], ["Eier", "10"]]);
    assert.ok(state.toasts.some(t => /3 Artikel wieder auf der Liste/.test(t)));
    assert.equal(card._archive.length, 1, "archive stays");
  }

  // 9. Bon matching still sees the last printed list after the shopping list was emptied.
  {
    const lists = [{ id: "aaaaaaaaaaaaaaaa", created: "2026-11-12T08:30:00+01:00", items: [{ summary: "Butter", description: "" }] },
                   { id: "bbbbbbbbbbbbbbbb", created: "2026-11-01T08:30:00+01:00", items: [{ summary: "Uralt", description: "" }] }];
    const { card } = makeCard({ archive: lists });
    card._items = [];
    card._favs = [{ uid: "f", summary: "Kaffee", description: "Vorrat" }];
    await card._loadArchive();
    const b = card._bonNames();
    assert.ok(b.names.includes("Butter"));
    assert.ok(!b.names.includes("Uralt"), "only the newest archive list");
    assert.ok(b.onList.has("butter"));
    assert.ok(b.favs.has("kaffee") && !b.onList.has("kaffee"));
  }
  console.log("einkauf-flex archive: OK");
}
run().catch(e => { console.error(e); process.exit(1); });
