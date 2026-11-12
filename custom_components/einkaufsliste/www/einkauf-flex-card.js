/* Einkauf Flex Card – eine Einkaufsliste mit Favoriten in Kategorien, Neumorph-Stil (Home Flex) */
const EFC_VERSION = "1.18.0";
const esc = (s) => String(s ?? "").replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
const norm = (s) => String(s || "").trim().toLowerCase();

// Kaufland-Bon-Upload (nur iPhone). Client des einzigen PDF-Eingangs
// einkaufsliste.import_receipt_pdf; das Backend prüft alles erneut.
const EFC_BON_MAX_BYTES = 512000;
const efcIsIphone = (ua) => /\b(iPhone|iPod)\b/.test(String(ua || ""));
const efcBytesToB64 = (bytes) => {
  let bin = "";
  for (let i = 0; i < bytes.length; i += 0x8000) bin += String.fromCharCode.apply(null, bytes.subarray(i, i + 0x8000));
  return btoa(bin);
};
const efcValidEan = (code) => {
  if (!/^(?:\d{8}|\d{13})$/.test(String(code || ""))) return false;
  const d = String(code).split("").map(Number);
  const sum = d.slice(0, -1).reduce((s, x, i) => s + x * ((d.length - 2 - i) % 2 === 0 ? 3 : 1), 0);
  return (10 - (sum % 10)) % 10 === d[d.length - 1];
};
// Scanner-Ergebnis -> EAN; UPC-A (12 Ziffern) wird zur gleichwertigen EAN-13.
const efcScanToEan = (raw) => {
  const t = String(raw || "").trim();
  if (efcValidEan(t)) return t;
  if (/^\d{12}$/.test(t) && efcValidEan("0" + t)) return "0" + t;
  return null;
};
const efcDeDate = (iso) => { const m = /^(\d{4})-(\d{2})-(\d{2})$/.exec(String(iso || "")); return m ? `${m[3]}.${m[2]}.${m[1]}` : String(iso || ""); };
const efcEuro = (v) => String(v ?? "").replace(".", ",");
const efcCents = (v) => {
  const t = String(v ?? "").trim().replace(",", ".");
  if (!/^\d{1,4}(?:\.\d{1,2})?$/.test(t)) return null;
  const n = Number(t);
  return n > 0 ? n.toFixed(2) : null;
};

// Archiv gedruckter Listen: Mengenanzeige wie auf dem Bonzettel, Datum lokal.
const efcQtyLabel = (d) => { const t = String(d || "").trim(); return !t ? "1×" : /^\d+$/.test(t) ? `${t}×` : t; };
const efcArchDay = (iso) => String(iso || "").slice(0, 10);
const efcArchDate = (iso) => { const d = new Date(iso); return isNaN(d) ? String(iso || "") : d.toLocaleDateString("de-DE", { weekday: "short", day: "2-digit", month: "2-digit", year: "numeric" }); };
const efcArchTime = (iso) => { const d = new Date(iso); return isNaN(d) ? "" : d.toLocaleTimeString("de-DE", { hour: "2-digit", minute: "2-digit" }) + " Uhr"; };

const EFC_DEFAULT_CATS = [
  { name: "Obst & Gemüse", icon: "mdi:food-apple-outline" },
  { name: "Backwaren", icon: "mdi:baguette" },
  { name: "Milch, Käse & Eier", icon: "mdi:cheese" },
  { name: "Fleisch & Fisch", icon: "mdi:food-drumstick-outline" },
  { name: "Vorrat", icon: "mdi:pasta" },
  { name: "Getränke", icon: "mdi:bottle-soda-outline" },
  { name: "Drogerie & Haushalt", icon: "mdi:spray-bottle" },
  { name: "Sonstiges", icon: "mdi:dots-horizontal-circle-outline" },
];

/* Symbol-Wörterbuch: "Emoji:stichwort,stichwort,…" – Treffer am Wortende (dt. Komposita) gewinnen */
const EFC_ICON_SRC = [
  "🍎:apfel,äpfel", "🍐:birne,birnen", "🍌:banane,bananen", "🍊:orange,orangen,mandarine,mandarinen,clementine,clementinen", "🍋:zitrone,zitronen,limette,limetten",
  "🍇:traube,trauben,weintrauben", "🍓:erdbeere,erdbeeren", "🫐:heidelbeere,heidelbeeren,blaubeere,blaubeeren,beeren,himbeeren", "🍒:kirsche,kirschen", "🍑:pfirsich,pfirsiche,nektarine,nektarinen",
  "🥭:mango,mangos", "🍍:ananas", "🥝:kiwi,kiwis", "🍉:melone,wassermelone", "🥥:kokos,kokosnuss", "🥑:avocado,avocados",
  "🍅:tomate,tomaten,passata,tomatenmark", "🥒:gurke,gurken,zucchini", "🥕:karotte,karotten,möhre,möhren,mohrrübe", "🥔:kartoffel,kartoffeln", "🧅:zwiebel,zwiebeln,lauch,porree,schalotten",
  "🧄:knoblauch", "🫑:paprika", "🌶️:chili,peperoni", "🥦:brokkoli,blumenkohl,kohl,rosenkohl", "🥬:salat,eisberg,rucola,spinat,mangold,feldsalat", "🌽:mais",
  "🍄:pilze,champignons,champignon", "🍆:aubergine,auberginen", "🫛:erbsen,bohnen,kichererbsen,linsen", "🌿:petersilie,basilikum,schnittlauch,kräuter,dill,minze,koriander", "🫚:ingwer",
  "🍞:brot,toast,toastbrot,vollkornbrot,baguette", "🥖:baguette,ciabatta", "🥐:croissant,croissants", "🥨:brezel,brezeln,laugen", "🥯:brötchen,semmel,semmeln,schrippen,bagel",
  "🥛:milch,hafermilch,sojamilch,buttermilch", "🧈:butter,margarine", "🧀:käse,gouda,emmentaler,mozzarella,parmesan,feta,frischkäse,camembert,reibekäse,hüttenkäse", "🥚:ei,eier",
  "🍶:joghurt,jogurt,quark,skyr,sahne,schmand,creme fraiche,kefir", "🍮:pudding,dessert",
  "🥩:fleisch,hackfleisch,hack,steak,schnitzel,rind,schwein,gulasch,braten", "🍗:hähnchen,hühnchen,huhn,chicken,pute,putenbrust,hähnchenbrust", "🥓:speck,bacon,schinken", "🌭:würstchen,wurst,wiener,bratwurst,salami,aufschnitt",
  "🐟:fisch,lachs,thunfisch,forelle,hering,fischstäbchen", "🦐:garnelen,shrimps,krabben",
  "🍝:nudeln,spaghetti,pasta,penne,lasagne,maultaschen", "🍚:reis,risotto,couscous,bulgur,quinoa", "🌾:mehl,haferflocken,grieß,müsli,cornflakes,cerealien", "🥣:müsli,cornflakes,porridge",
  "🧂:salz,pfeffer,gewürz,gewürze,brühe,paprikapulver", "🫒:olive,oliven,öl,olivenöl,sonnenblumenöl,rapsöl", "🍯:honig,marmelade,konfitüre,nutella,aufstrich", "🍬:zucker,süßstoff,bonbons",
  "🥫:dose,konserve,konserven,suppe,soße,sauce,ketchup,senf,mayo,mayonnaise,essig,pesto", "🥜:nüsse,erdnüsse,mandeln,walnüsse,cashew,erdnussbutter",
  "🍫:schokolade,schoko,kakao,riegel", "🍪:kekse,keks,plätzchen,cookies,waffeln", "🍰:kuchen,torte", "🍿:chips,popcorn,flips,salzstangen,knabberzeug,snacks", "🍦:eis,eiscreme",
  "🍕:pizza,tiefkühlpizza", "🍟:pommes,kroketten", "🥟:knödel,klöße,gnocchi",
  "☕:kaffee,espresso,kaffeebohnen,kaffeepads,kapseln", "🍵:tee,früchtetee,grüntee", "🧃:saft,apfelsaft,orangensaft,multivitamin,nektar,schorle", "💧:wasser,mineralwasser,sprudel,stilles wasser",
  "🥤:cola,limo,limonade,fanta,sprite,eistee,energydrink", "🍺:bier,radler,weizen,pils", "🍷:wein,rotwein,weißwein,rosé,sekt,prosecco", "🥃:schnaps,whisky,wodka,rum,gin,likör",
  "🧻:toilettenpapier,klopapier,küchenrolle,küchenpapier,taschentücher,servietten", "🧼:seife,handseife,flüssigseife", "🧴:shampoo,duschgel,spülung,lotion,creme,sonnencreme,deo,deodorant,bodylotion",
  "🪥:zahnpasta,zahncreme,zahnbürste,zahnseide,mundspülung", "🪒:rasierer,rasierklingen,rasierschaum", "🧽:schwamm,schwämme,spülschwamm,spülmittel,spüli", "🧺:waschmittel,weichspüler,waschpulver",
  "🫧:reiniger,putzmittel,allzweckreiniger,glasreiniger,badreiniger,wc-reiniger,entkalker,spültabs,tabs", "🗑️:müllbeutel,müllsäcke,mülltüten", "🧷:pflaster,binden,tampons,windeln,feuchttücher,wattepads,wattestäbchen",
  "💊:tabletten,medikamente,vitamine,ibuprofen,paracetamol", "🔋:batterie,batterien,akku", "💡:glühbirne,lampe,leuchtmittel", "🕯️:kerzen,teelichter", "📜:backpapier,alufolie,frischhaltefolie,gefrierbeutel",
  "🐱:katzenfutter,katzenstreu", "🐶:hundefutter", "🌸:blumen,strauß", "🍼:babynahrung,babymilch,brei",
];
const EFC_ICONS = (() => {
  const m = new Map();
  for (const line of EFC_ICON_SRC) {
    const i = line.indexOf(":");
    const emo = line.slice(0, i);
    for (const k of line.slice(i + 1).split(",")) { const kk = k.trim(); if (kk && !m.has(kk)) m.set(kk, emo); }
  }
  return [...m.entries()].sort((a, b) => b[0].length - a[0].length);
})();
const EFC_CAT_EMOJI = { "Obst & Gemüse": "🥬", "Backwaren": "🍞", "Milch, Käse & Eier": "🧀", "Fleisch & Fisch": "🥩", "Vorrat": "🥫", "Getränke": "🥤", "Drogerie & Haushalt": "🧴", "Sonstiges": "🛒" };
const efcEmojiFor = (name) => {
  const n = String(name || "").trim().toLowerCase();
  if (!n) return null;
  for (const [k, e] of EFC_ICONS) if (n === k) return e;
  for (const [k, e] of EFC_ICONS) if (k.length >= 3 && n.endsWith(k)) return e;
  const words = n.split(/[\s\-\/,]+/);
  for (const [k, e] of EFC_ICONS) if (words.includes(k)) return e;
  for (const [k, e] of EFC_ICONS) if (k.length >= 4 && n.includes(k)) return e;
  return null;
};

/* eigene Symbole: Emoji, mdi:… oder Bild-Link (https://… bzw. /local/…) */
const EFC_SYM_SUGGEST = ["🛒","📜","🧻","🥡","🫙","📦","🧊","🍳","🥄","🍴","🧁","🍩","🥞","🧇","🥗","🥙","🌮","🍔","🍣","🍜","🥘","🫕","🧃","🍾","🧴","🧽","🪣","🧹","🪥","🧦","🎁","🐾"];
const efcIsUpload = (v) => /^\/api\/image\/serve\//.test(String(v || "").trim());
const efcIsImg = (v) => efcSymKind(v) === "img";
const efcIsWord = (v) => { const t = String(v || "").trim(); return t.length >= 2 && /^[\p{L}][\p{L}\p{N}\s\-&.,'’]*$/u.test(t); };
const EFC_ICON_SETS = "fluent-emoji-flat,noto,twemoji,openmoji,flat-color-icons,emojione,fxemoji,streamline-emojis,line-md,mdi";
const efcGetJson = async (url) => {
  const ctl = new AbortController();
  const t = setTimeout(() => ctl.abort(), 12000);
  try {
    const r = await fetch(url, { signal: ctl.signal, referrerPolicy: "no-referrer", credentials: "omit" });
    if (!r.ok) throw new Error(`HTTP ${r.status}`);
    return await r.json();
  } finally { clearTimeout(t); }
};
/* Noto-Emoji-Zeichentabelle (Iconify) – Name <-> Codepoint, einmal pro Seite geladen */
let EFC_NOTO = null;
const efcNoto = () => EFC_NOTO || (EFC_NOTO = efcGetJson("https://api.iconify.design/collection?prefix=noto&chars=true")
  .then((j) => { const c2n = {}; const n2c = {}; for (const [c, n] of Object.entries(j.chars || {})) { const k = efcCp(c); c2n[k] = c2n[k] || n; n2c[n] = n2c[n] || k; } return { c2n, n2c }; })
  .catch(() => { EFC_NOTO = null; return { c2n: {}, n2c: {} }; }));
const efcCp = (c) => String(c).toLowerCase().split(/[-_\s]+/).filter((x) => x && x !== "fe0f").join("_");
const efcEmoCp = (e) => [...String(e || "")].map((ch) => ch.codePointAt(0).toString(16)).filter((x) => x !== "fe0f").join("_");
const efcAnimUrl = (cp) => `https://fonts.gstatic.com/s/e/notoemoji/latest/${cp}/512.webp`;
/* Onlinesuche: animierte Emoji (Google Noto Animated), animierte Linien-Icons (line-md), farbige Symbole (Iconify) */
const efcSearchOnline = async (q) => {
  const noto = await efcNoto();
  const local = efcEmojiFor(q);
  const terms = [q];
  if (local) { const en = noto.c2n[efcEmoCp(local)]; if (en) terms.push(en.replace(/-/g, " ")); }
  const found = await Promise.allSettled(terms.map((t) => efcGetJson(`https://api.iconify.design/search?query=${encodeURIComponent(t)}&limit=96&prefixes=${EFC_ICON_SETS}`)));
  const ids = [];
  for (const f of found) if (f.status === "fulfilled") for (const id of (f.value.icons || [])) if (!ids.includes(id)) ids.push(id);
  const cps = [];
  const addCp = (cp) => { if (cp && !cps.includes(cp)) cps.push(cp); };
  if (local) addCp(efcEmoCp(local));
  for (const id of ids) { const [pre, nm] = id.split(":"); if (/^(noto|fluent-emoji-flat|twemoji|openmoji|emojione|fxemoji)$/.test(pre)) addCp(noto.n2c[nm]); }
  const anim = cps.slice(0, 16).map((cp) => ({ url: efcAnimUrl(cp), title: noto.c2n[cp] || cp }));
  for (const id of ids.filter((x) => x.startsWith("line-md:")).slice(0, 8)) anim.push({ url: `https://api.iconify.design/line-md/${id.slice(8)}.svg?color=%23566c66`, title: id });
  const icons = ids.filter((x) => !x.startsWith("line-md:")).slice(0, 24).map((id) => { const [pre, nm] = id.split(":"); return { url: `https://api.iconify.design/${pre}/${nm}.svg${pre === "mdi" ? "?color=%23566c66" : ""}`, title: id }; });
  return { res: { anim, icons }, err: found.every((f) => f.status === "rejected") && !local };
};
/* optional: Produktfotos (Open Food Facts) und Fotos (Wikimedia Commons) */
const efcSearchPhotos = async (q) => {
  const enc = encodeURIComponent(q);
  const jobs = await Promise.allSettled([
    efcGetJson(`https://world.openfoodfacts.org/cgi/search.pl?search_terms=${enc}&search_simple=1&action=process&json=1&page_size=30&lc=de&fields=product_name,brands,image_front_small_url`)
      .then((j) => (j.products || []).filter((x) => x.image_front_small_url).slice(0, 12).map((x) => ({ url: x.image_front_small_url, title: [x.product_name, x.brands].filter(Boolean).join(" – ") }))),
    efcGetJson(`https://commons.wikimedia.org/w/api.php?action=query&format=json&origin=*&generator=search&gsrnamespace=6&gsrlimit=12&gsrsearch=${encodeURIComponent(q + " filetype:bitmap")}&prop=imageinfo&iiprop=url&iiurlwidth=256`)
      .then((j) => Object.values((j.query && j.query.pages) || {}).sort((a, b) => (a.index || 0) - (b.index || 0))
        .map((pg) => ({ i: pg.imageinfo && pg.imageinfo[0], t: String(pg.title || "").replace(/^Datei:|^File:/, "").replace(/\.[a-z0-9]+$/i, "") }))
        .filter((x) => x.i && x.i.thumburl).map((x) => ({ url: x.i.thumburl, title: x.t }))),
  ]);
  const val = (k) => (jobs[k].status === "fulfilled" ? jobs[k].value : []);
  return { prod: val(0), photo: val(1) };
};
const efcSymKind = (v) => {
  v = String(v || "").trim();
  if (!v) return null;
  if (/^(https?:\/\/|\/)[^\s"'<>]+$/i.test(v)) return "img";
  if (/^mdi:[a-z0-9-]+$/i.test(v)) return "mdi";
  return "txt";
};
const efcSymHtml = (v, cls) => {
  const k = efcSymKind(v);
  if (k === "img") return `<img class="${cls} img" src="${esc(v.trim())}" alt="" referrerpolicy="no-referrer" loading="lazy">`;
  if (k === "mdi") return `<ha-icon class="${cls} mdi" icon="${esc(v.trim().toLowerCase())}"></ha-icon>`;
  return `<span class="${cls}">${esc(String(v).trim().slice(0, 16))}</span>`;
};

/* Kategorien-Editor: Symbolvorschläge (nur mdi:, wie die Kacheln sie darstellen) */
const EFC_CAT_ICONS = ["mdi:food-apple-outline","mdi:carrot","mdi:baguette","mdi:cheese","mdi:egg-outline","mdi:food-drumstick-outline","mdi:fish","mdi:pasta","mdi:bottle-soda-outline","mdi:cup-outline","mdi:candy-outline","mdi:cookie-outline","mdi:snowflake","mdi:spray-bottle","mdi:toilet","mdi:pill","mdi:baby-bottle-outline","mdi:paw","mdi:flower-outline","mdi:silverware-fork-knife","mdi:cart-outline","mdi:home-outline","mdi:star-outline","mdi:tag-outline"];
const EFC_CAT_ICON_RE = /^mdi:[a-z0-9]+(?:-[a-z0-9]+)*$/;
const EFC_FALLBACK_CAT = "Sonstiges";

const EFC_CSS = `
:host{--bg:#e9edf1;--hi:#ffffff;--lo:#c6cbd1;--tx:#3d4d48;--sub:#6f7c78;--ac:#566c66;--warn:#b85c5c;display:block}
ha-card{background:var(--bg)!important;border:none!important;border-radius:24px!important;box-shadow:-6px -6px 12px var(--hi),6px 6px 12px var(--lo)!important;padding:16px;color:var(--tx);box-sizing:border-box}
.raised{background:var(--bg);box-shadow:-4px -4px 8px var(--hi),4px 4px 8px var(--lo)}
.inset{background:var(--bg);box-shadow:inset 3px 3px 7px var(--lo),inset -3px -3px 7px var(--hi)}
.head{display:flex;align-items:center;gap:12px}
.ico{width:44px;height:44px;border-radius:14px;display:grid;place-items:center;color:var(--ac);flex:none}
.ttl{flex:1;min-width:0}.t{font-size:17px;font-weight:700;line-height:1.2}.s{font-size:12.5px;color:var(--sub);margin-top:2px}
button{font:inherit;color:inherit;border:none;cursor:pointer;-webkit-tap-highlight-color:transparent;background:none}
.btn{width:44px;height:44px;border-radius:50%;display:grid;place-items:center;color:var(--ac);flex:none;padding:0;transition:box-shadow .15s,color .15s}
.btn:active,.chip:active,.cat:active{box-shadow:inset 3px 3px 6px var(--lo),inset -3px -3px 6px var(--hi)}
.btn.on{box-shadow:inset 3px 3px 6px var(--lo),inset -3px -3px 6px var(--hi);color:#c9a227}
.add{display:flex;gap:10px;margin:16px 0 4px;align-items:center}
input{flex:1;min-width:0;height:44px;border:none;outline:none;border-radius:22px;padding:0 16px;font:inherit;font-size:15px;color:var(--tx);box-sizing:border-box}
input::placeholder{color:var(--sub)}
.pick{display:flex;flex-wrap:wrap;gap:8px;margin:12px 2px 0;align-items:center}
.pick:empty{display:none}
.pick .lbl{font-size:12px;color:var(--sub);margin-right:2px}
.sec{display:flex;justify-content:space-between;align-items:center;gap:8px;margin:18px 4px 10px;font-size:12px;font-weight:600;letter-spacing:.08em;text-transform:uppercase;color:var(--sub)}
.sec:empty{display:none}
.sech{display:inline-flex;align-items:center;gap:6px;padding:4px 2px;font-size:12px;font-weight:600;letter-spacing:.08em;text-transform:uppercase;color:var(--sub)}
.sech ha-icon{--mdc-icon-size:20px;color:var(--ac);transition:transform .2s}
.sech.closed ha-icon{transform:rotate(-90deg)}
.fs{font-size:11.5px;letter-spacing:.02em;text-transform:none;font-weight:600;color:var(--ac)}
#favwrap[hidden],.link[hidden]{display:none}
.link{font-size:12.5px;font-weight:600;letter-spacing:.02em;text-transform:none;color:var(--ac);padding:4px 6px}
.link ha-icon{--mdc-icon-size:15px;vertical-align:-3px}
.cats{display:grid;grid-template-columns:repeat(auto-fill,minmax(132px,1fr));gap:12px}
.cat{position:relative;display:flex;flex-direction:column;align-items:flex-start;gap:6px;padding:12px;border-radius:18px;text-align:left;min-height:76px;box-sizing:border-box;background:var(--bg);box-shadow:-4px -4px 8px var(--hi),4px 4px 8px var(--lo);transition:box-shadow .15s}
.cat ha-icon{--mdc-icon-size:22px;color:var(--ac)}
.cat .cn{font-size:13.5px;font-weight:600;line-height:1.2}
.cat .cc{font-size:11.5px;color:var(--sub)}
.cat.open{box-shadow:inset 3px 3px 6px var(--lo),inset -3px -3px 6px var(--hi)}
.badge{position:absolute;top:10px;right:10px;min-width:20px;height:20px;padding:0 6px;border-radius:10px;background:var(--ac);color:#fff;font-size:11.5px;font-weight:700;display:grid;place-items:center;box-sizing:border-box}
.panel{margin-top:14px;border-radius:20px;padding:12px}
.panel:empty{display:none}
.ph{display:flex;align-items:center;gap:8px;margin:0 2px 12px;font-size:13px;font-weight:700;color:var(--ac)}
.ph ha-icon{--mdc-icon-size:20px}
.ph .sp{flex:1}
.chips{display:flex;flex-wrap:wrap;gap:10px}
.chip{height:38px;padding:0 14px;border-radius:19px;display:inline-flex;align-items:center;gap:6px;font-size:14px;font-weight:600;color:var(--tx);background:var(--bg);box-shadow:-4px -4px 8px var(--hi),4px 4px 8px var(--lo);transition:box-shadow .15s,color .15s}
.chip ha-icon{--mdc-icon-size:18px;color:var(--ac)}
.chip.sel{box-shadow:inset 3px 3px 6px var(--lo),inset -3px -3px 6px var(--hi);color:var(--ac)}
.chip.del ha-icon{color:var(--warn)}
.chip.sm{height:32px;padding:0 12px;font-size:12.5px;border-radius:16px}
.list{border-radius:20px;padding:4px 6px}
.list:empty{display:none}
.grp{font-size:11.5px;font-weight:700;letter-spacing:.06em;text-transform:uppercase;color:var(--sub);padding:12px 8px 2px;display:flex;align-items:center;gap:6px}
.grp ha-icon{--mdc-icon-size:16px;color:var(--ac)}
.row{display:flex;align-items:center;gap:12px;width:100%;text-align:left;padding:10px 8px;min-height:46px;box-sizing:border-box}
.row + .row{border-top:1px solid rgba(166,178,192,.3)}
.box{width:22px;height:22px;border-radius:50%;flex:none;display:grid;place-items:center;box-shadow:inset 2px 2px 4px var(--lo),inset -2px -2px 4px var(--hi);color:transparent}
.box ha-icon{--mdc-icon-size:15px}
.row:active .box{color:var(--ac)}
.done .box{background:var(--ac);box-shadow:none;color:#fff}
.nm{flex:1;min-width:0;font-size:15px;overflow-wrap:anywhere}
.ds{display:block;font-size:12px;color:var(--sub);margin-top:1px}
.done .nm{text-decoration:line-through;color:var(--sub)}
.item{display:flex;align-items:center;gap:8px;padding:4px 4px 4px 0;min-height:50px;box-sizing:border-box}
.item + .item{border-top:1px solid rgba(166,178,192,.3)}
.item .row{flex:1;min-width:0;padding:8px}
.qty{display:flex;align-items:center;gap:4px;flex:none}
.qb{width:32px;height:32px;border-radius:50%;display:grid;place-items:center;color:var(--ac);background:var(--bg);box-shadow:-3px -3px 6px var(--hi),3px 3px 6px var(--lo);padding:0}
.qb ha-icon{--mdc-icon-size:18px}
.qb:active{box-shadow:inset 2px 2px 4px var(--lo),inset -2px -2px 4px var(--hi)}
.qv{min-width:34px;height:32px;padding:0 8px;border-radius:16px;display:grid;place-items:center;font-size:14px;font-weight:700;color:var(--tx);box-shadow:inset 2px 2px 5px var(--lo),inset -2px -2px 5px var(--hi);box-sizing:border-box;white-space:nowrap}
.qin{width:92px;height:32px;border-radius:16px;padding:0 10px;font-size:14px;box-shadow:inset 2px 2px 5px var(--lo),inset -2px -2px 5px var(--hi)}
.emo{font-size:17px;line-height:1;flex:none;font-family:"Apple Color Emoji","Segoe UI Emoji","Noto Color Emoji",sans-serif}
.emo.big{font-size:22px;width:28px;text-align:center}
.chip .emo{margin-left:-2px}
.done .emo{opacity:.5}
.emo.img{width:20px;height:20px;object-fit:cover;border-radius:6px;display:block}
.emo.big.img{width:26px;height:26px;margin:0 1px}
.emo.mdi{--mdc-icon-size:20px;color:var(--ac);display:block}
.emo.big.mdi{--mdc-icon-size:26px;width:28px}
.item .rb{flex:none;width:auto;padding:8px 2px 8px 8px}
.symb{flex:none;width:38px;height:38px;border-radius:12px;display:grid;place-items:center;padding:0;transition:box-shadow .15s}
.symb:active{box-shadow:inset 2px 2px 5px var(--lo),inset -2px -2px 5px var(--hi)}
.item .row.nmb{padding-left:2px}
.cg{display:inline-flex;align-items:center;gap:6px}
.cg .qb ha-icon{color:var(--warn)}
.chip .pen{--mdc-icon-size:15px;color:var(--sub)}
.symrow{display:flex;align-items:center;gap:12px;margin:2px 2px 12px}
.symprev{width:52px;height:52px;border-radius:16px;display:grid;place-items:center;flex:none}
.symprev .emo{font-size:28px}.symprev .emo.img{width:36px;height:36px}.symprev .emo.mdi{--mdc-icon-size:32px}
.sugg{display:flex;flex-wrap:wrap;gap:8px;margin:4px 0 12px}
.sugg .chip{width:40px;height:40px;padding:0;justify-content:center;font-size:20px}
.symact{display:flex;flex-wrap:wrap;gap:10px;justify-content:flex-end}
.symact .chip[disabled]{opacity:.6;cursor:default}
#symres:empty{display:none}
.srh{font-size:11.5px;font-weight:700;letter-spacing:.06em;text-transform:uppercase;color:var(--sub);margin:2px 2px 8px}
.srh.msg{text-transform:none;letter-spacing:0;font-weight:500;font-size:12.5px;line-height:1.4}
.srg{display:grid;grid-template-columns:repeat(auto-fill,minmax(58px,1fr));gap:10px;margin:0 0 14px}
.sri{aspect-ratio:1;border-radius:14px;padding:6px;display:grid;place-items:center;background:var(--bg);box-shadow:-3px -3px 6px var(--hi),3px 3px 6px var(--lo);transition:box-shadow .15s}
.sri img{width:100%;height:100%;object-fit:contain;border-radius:8px;display:block}
.sri.sel{box-shadow:inset 3px 3px 6px var(--lo),inset -3px -3px 6px var(--hi),0 0 0 2px var(--ac)}
.sri[hidden],.srg[hidden],.srh[hidden]{display:none}
.symrow .btn{width:40px;height:40px}
.cat.addcat{background:transparent;box-shadow:none;border:1.5px dashed var(--sub);color:var(--sub)}
.cat.addcat ha-icon{color:var(--sub)}
.cat.addcat:active{box-shadow:inset 3px 3px 6px var(--lo),inset -3px -3px 6px var(--hi)}
#cated:empty{display:none}
.cedico{display:flex;flex-wrap:wrap;gap:8px;margin:4px 0 12px}
.cedico .chip{width:40px;height:40px;padding:0;justify-content:center}
.cedico .chip.sel ha-icon{color:var(--ac)}
.cedname{flex:1}
.symact .chip.danger{color:var(--warn)}
.symact .chip.danger ha-icon{color:var(--warn)}
.symact .chip[disabled]{opacity:.45;cursor:default}
.srtog{display:flex;justify-content:center;margin:0 0 14px}
.hint{font-size:12px;color:var(--sub);margin:0 2px 12px;line-height:1.4}
.empty{padding:16px 10px;text-align:center;color:var(--sub);font-size:14px}
.err{color:var(--warn);font-size:12px;margin-top:10px}.err:empty{display:none}
.arch{border-radius:20px;padding:4px 6px}
.arch:empty{display:none}
.al + .al{border-top:1px solid rgba(166,178,192,.3)}
.alh{display:flex;align-items:center;gap:10px;width:100%;text-align:left;padding:10px 8px;min-height:46px;box-sizing:border-box}
.alh ha-icon{--mdc-icon-size:20px;color:var(--ac);flex:none;transition:transform .2s}
.alh.closed ha-icon{transform:rotate(-90deg)}
.alh .ad{flex:1;min-width:0;font-size:14.5px;font-weight:600}
.alh .ac{font-size:12px;color:var(--sub);flex:none}
.ali{padding:0 8px 4px 38px;font-size:14px;line-height:1.7;color:var(--tx)}
.ali .aq{display:inline-block;min-width:34px;color:var(--sub);font-weight:600}
.alact{display:flex;justify-content:flex-end;padding:4px 8px 12px}
`;

const EFC_PRICE_CSS = "\n.prbtn{display:inline-flex;align-items:center;gap:4px;border:0;background:var(--bg);color:var(--sub);border-radius:10px;padding:6px;cursor:pointer}\n.prbtn ha-icon{--mdc-icon-size:19px}.prbtn span{font-size:12px;font-weight:700}\n.prshade{position:fixed;inset:0;z-index:10000;background:rgba(0,0,0,.6);display:flex;align-items:center;justify-content:center;padding:15px}\n.prshade[hidden]{display:none}.prdialog{width:min(540px,100%);max-height:90vh;overflow:auto;background:var(--bg);color:var(--text);padding:20px;border-radius:20px}\n.prdialog h3{margin:0 0 14px}.prfields{display:flex;gap:8px;margin-bottom:10px}\n.prfields select,.prfields input{flex:1;min-width:0;padding:10px;border-radius:10px;color:var(--text);background:var(--bg);border:1px solid var(--sub)}\n.prfields button,.prfoot button{border:1px solid var(--sub);border-radius:10px;padding:10px;color:var(--text);background:var(--bg);cursor:pointer}\n.prline{display:flex;gap:10px;justify-content:space-between;width:100%;text-align:left;padding:12px;margin-bottom:6px;background:var(--bg);border:1px solid var(--sub);border-radius:12px;color:var(--text);cursor:pointer}\n.prline b{font-size:14px}.prline small{display:block;color:var(--sub);font-size:12px}\n.prline strong{white-space:nowrap}.prhelp{font-size:12px;color:var(--sub);line-height:1.5}.prfoot{display:flex;gap:8px;justify-content:flex-end;margin:12px 0}\n" + ".prtabs{display:flex;gap:7px;margin:10px 0}.prtab{flex:1;padding:10px;border:1px solid var(--sub);border-radius:10px;background:var(--bg);color:var(--text);cursor:pointer}.prtab.active{font-weight:700;outline:2px solid var(--ac)}.prline strong{font-size:13px;text-align:right;max-width:135px;white-space:normal}"+".prpackage{border-top:1px solid var(--sub);margin-top:14px;padding-top:12px}.prpackage h4{margin:0 0 8px}.prpackage label{display:block;margin:8px 0}.prpackage .prfields{margin-top:8px}.prpackage .prfields input,.prpackage .prfields select{width:100%}.prpackrow{border-top:1px solid var(--sub);padding:7px 0}.prpackrow button{float:right;background:var(--bg);border:1px solid var(--sub);border-radius:8px;color:var(--text);padding:6px;cursor:pointer}.prpackerror{color:var(--warn)}";
const EFC_BON_CSS = ".bonbtn{position:relative}.bonbadge{position:absolute;top:-3px;right:-3px;min-width:18px;height:18px;padding:0 4px;border-radius:9px;background:var(--warn);color:#fff;font-size:11px;font-weight:700;line-height:18px;text-align:center;box-sizing:border-box}.bonbadge[hidden]{display:none}" +
  ".bonitem{border-top:1px solid var(--sub);padding:8px 0}.bonitem small{display:block;color:var(--sub);font-size:12px;margin-top:2px}.bonitem .prfields{margin:6px 0 0}.bonitem input{font-size:16px}.bonitem input[data-bonprice]{flex:0 0 96px}.bonitem input[readonly]{opacity:.7}.bonmuted{opacity:.55}.bonpick{justify-content:flex-start}.bonpick .prtab{flex:none}" +
  ".bonok{color:var(--ac)!important}.bonsave{font-weight:700;outline:2px solid var(--ac)}.bonextra{margin-top:10px}.bonextra summary{cursor:pointer;padding:8px 0;font-weight:700}.bonitem select{font-size:15px}.prpackage h4 small{font-weight:400;color:var(--sub)}" +
  ".bonscan{flex:none;width:44px;border:1px solid var(--sub);border-radius:10px;background:var(--bg);color:var(--ac);display:grid;place-items:center;padding:0}.bonscan ha-icon{--mdc-icon-size:22px}";

class EinkaufFlexCard extends HTMLElement {
  setConfig(config) {
    this._c = Object.assign({
      entity: "todo.wocheneinkauf",
      favorites: "todo.einkauf_favoriten",
      symbols: "todo.einkauf_symbole",
      title: "Einkaufsliste",
      print_script: "script.einkaufszettel_drucken",
      categories: EFC_DEFAULT_CATS,
    }, config || {});
    this._cats = (this._c.categories || EFC_DEFAULT_CATS).map((c) => (typeof c === "string" ? { name: c, icon: "mdi:tag-outline" } : c));
    if (!this._cats.some((c) => c.name === "Sonstiges")) this._cats.push({ name: "Sonstiges", icon: "mdi:dots-horizontal-circle-outline" });
    this._cfgCats = Array.isArray(config?.categories);
    this._catAliases = new Map();
    this._catsLoaded = false;
    this._catsLoading = false;
    this._catsEditable = false;
    this._catEd = null;
    this._archive = this._archive || [];
    this._archLoaded = false;
    this._archLoading = false;
    this._archOk = false;
    this._archOpen = false;
    this._archExp = null;
    try { this._archOpen = window.localStorage.getItem("einkauf-flex-archive-open") === "1"; } catch (e) { /* ignore */ }
    this._items = this._items || [];
    this._priceRows = new Map();
    this._priceName = null;
    this._priceMarket = "kaufland";
    this._priceResults = [];
    this._priceTab = "catalog";
    this._pricePage = 1;
    this._priceHasMore = false;
    this._priceAutoRefinedCount = 0;
    this._priceRequestId = 0;
    this._priceQuery = "";
    this._priceError = "";
    this._priceLoading = false;
    this._pricePackageOpen = false;
    this._pricePackageData = null;
    this._pricePackageError = "";
    this._pricePackageNotice = "";
    this._pricePackageLoading = false;
    this._pricePackageBusy = false;
    this._priceSensorId = null;
    this._priceFingerprint = null;
    this._bonEnabled = efcIsIphone(typeof navigator !== "undefined" ? navigator.userAgent : "");
    this._bonOpen = false;
    this._bonBusy = false;
    this._bonError = "";
    this._bonNotice = "";
    this._bonStamp = null;
    this._bonReceipts = this._bonReceipts || [];
    this._bonDrafts = this._bonDrafts || new Map();
    this._bonDraftLoads = this._bonDraftLoads || new Map();
    this._bonScanKey = null;
    this._favs = this._favs || [];
    this._syms = this._syms || [];
    this._symFor = null;
    this._edit = false;
    this._showDone = false;
    this._favMode = false;
    this._openCat = null;
    this._newCat = null;
    this._favCollapsed = false;
    this._photos = false;
    try { this._photos = window.localStorage.getItem("einkauf-flex-sym-photos") === "1"; } catch (e) { /* ignore */ }
    try { this._favCollapsed = window.localStorage.getItem("einkauf-flex-favs-collapsed") === "1"; } catch (e) { /* ignore */ }
    this._busy = new Set();
    if (this.shadowRoot) { this._unsub(); this._build(); this._subscribe(); }
  }

  set hass(hass) {
    this._hass = hass;
    const sensor = hass.states[this._c?.price_sensor || ""] ||
      Object.values(hass.states).find(x => x.entity_id.startsWith("sensor.") &&
        x.attributes?.todo_entity === this._c?.entity &&
        Array.isArray(x.attributes?.items));
    if (sensor && (this._priceFingerprint !== sensor.last_updated ||
                   this._priceSensorId !== sensor.entity_id)) {
      this._priceFingerprint = sensor.last_updated;
      this._priceSensorId = sensor.entity_id;
      this._priceEntry = sensor.attributes?.entry_id;
      this._priceRows = new Map((sensor.attributes?.items || [])
        .map(x => [norm(x.name), x]));
      if (this._built) this._renderDyn();
    }
    if (this._priceEntry && !this._catsLoaded && !this._catsLoading) this._loadCats();
    if (this._priceEntry && !this._archLoaded && !this._archLoading) this._loadArchive();
    if (this._bonEnabled) {
      const pend = Object.values(hass.states).find(x => x.entity_id.startsWith("sensor.") &&
        Array.isArray(x.attributes?.pending_receipts) &&
        (!this._priceEntry || x.attributes?.entry_id === this._priceEntry));
      const stamp = pend ? pend.entity_id + "|" + pend.last_updated : "";
      if (stamp !== this._bonStamp) {
        this._bonStamp = stamp;
        this._bonReceipts = pend?.attributes?.pending_receipts || [];
        this._bonEntry = pend?.attributes?.entry_id;
        this._updateBonBadge();
        if (this._bonOpen && !this._bonBusy) this._drawBonDialog();
      }
    }
    if (!this.shadowRoot || !this._built) this._build();
    if (!this._subs) this._subscribe();
  }

  connectedCallback() { if (this._hass && !this._subs) this._subscribe(); }
  disconnectedCallback() { this._unsub(); if (this._bonBusWrapper) this._releaseBonScan(); }
  getCardSize() { return 10; }
  getGridOptions() { return { columns: "full", rows: "auto" }; }
  static getStubConfig() { return { entity: "todo.wocheneinkauf", favorites: "todo.einkauf_favoriten", symbols: "todo.einkauf_symbole" }; }

  _subscribe() {
    if (this._subs || !this._hass || !this._c) return;
    this._subs = [];
    const subs = this._subs;
    const conn = this._hass.connection;
    const sub = (entityId, key) => conn.subscribeMessage((msg) => {
      this[key] = (msg && msg.items) || [];
      this._error = "";
      this._renderDyn();
    }, { type: "todo/item/subscribe", entity_id: entityId }).then((unsub) => {
      if (this._subs === subs) subs.push(unsub); else unsub();
    }).catch((err) => {
      this._error = `${entityId}: ${(err && (err.message || err.code)) || err}`;
      this._renderDyn();
    });
    sub(this._c.entity, "_items");
    sub(this._c.favorites, "_favs");
    if (this._c.symbols) sub(this._c.symbols, "_syms");
  }

  _unsub() {
    (this._subs || []).forEach((u) => { try { u(); } catch (e) { /* ignore */ } });
    this._subs = null;
  }

  _build() {
    if (!this.shadowRoot) this.attachShadow({ mode: "open" });
    const root = this.shadowRoot;
    root.innerHTML = `<style>${EFC_CSS}${EFC_PRICE_CSS}${EFC_BON_CSS}</style>
      <ha-card>
        <div class="head">
          <div class="ico raised"><ha-icon icon="mdi:cart-outline"></ha-icon></div>
          <div class="ttl"><div class="t">${esc(this._c.title)}</div><div class="s" id="count">…</div></div>
          ${this._bonButtonHtml()}
          <button class="btn raised" data-act="print" title="Einkaufszettel drucken" aria-label="Drucken"><ha-icon icon="mdi:printer-outline"></ha-icon></button>
        </div>
        <form class="add" id="form">
          <input id="inp" class="inset" placeholder="Artikel hinzufügen, z. B. 3 Milch" autocomplete="off" enterkeyhint="done" aria-label="Artikel">
          <button type="button" class="btn raised" id="star" data-act="star" title="Zusätzlich als Favorit speichern" aria-label="Als Favorit"><ha-icon icon="mdi:star-outline"></ha-icon></button>
          <button type="submit" class="btn raised" title="Hinzufügen" aria-label="Hinzufügen"><ha-icon icon="mdi:plus"></ha-icon></button>
        </form>
        <div class="pick" id="pick"></div>
        <div class="panel inset" id="symed"></div>
        <input type="file" id="symfile" accept="image/*" hidden>
        ${this._bonEnabled ? '<input type="file" id="bonfile" accept="application/pdf,.pdf" hidden>' : ""}
        <div class="sec"><button class="sech" data-act="togglefav" aria-label="Favoriten ein- oder ausklappen"><ha-icon id="favchev" icon="mdi:chevron-down"></ha-icon><span>Favoriten</span><span class="fs" id="favsum"></span></button><button class="link" data-act="edit" id="editbtn">Bearbeiten</button></div>
        <div id="favwrap">
          <div class="cats" id="cats"></div>
          <div class="panel inset" id="cated"></div>
          <div class="panel inset" id="panel"></div>
        </div>
        <div class="sec"><span>Einkaufen</span></div>
        <div class="list inset" id="list"></div>
        <div class="sec" id="donehead"></div>
        <div class="list inset" id="done"></div>
        <div class="sec" id="archhead"></div>
        <div class="arch inset" id="arch"></div>
        <div class="err" id="err"></div>
      </ha-card>
      <div id="prshade" class="prshade" hidden><div class="prdialog" role="dialog" aria-modal="true" aria-label="Produkt und Markt auswählen"><div id="prbody"></div></div></div>
      ${this._bonEnabled ? '<div id="bonshade" class="prshade" hidden><div class="prdialog" role="dialog" aria-modal="true" aria-label="Kaufland-Bon importieren"><div id="bonbody"></div></div></div>' : ""}`;
    root.getElementById("form").addEventListener("submit", (ev) => { ev.preventDefault(); this._addTyped(); });
    const bonFile = root.getElementById("bonfile");
    if (bonFile) bonFile.addEventListener("change", (ev) => {
      const f = ev.target.files && ev.target.files[0];
      ev.target.value = "";
      if (f) this._uploadBon(f);
    });
    root.getElementById("symfile").addEventListener("change", (ev) => {
      const f = ev.target.files && ev.target.files[0];
      const name = this._upFor;
      ev.target.value = "";
      if (f && name) this._uploadSym(name, f);
    });
    root.addEventListener("input", (ev) => {
      if (ev.target && (ev.target.id === "cedname" || ev.target.id === "cedicon")) { this._cedPreview(); return; }
      if (ev.target && ev.target.id === "symin") {
        const val = ev.target.value;
        clearTimeout(this._srT);
        if (efcIsWord(val)) {
          if (val.trim().length >= 3) this._srT = setTimeout(() => this._search(val), 700);
          return;
        }
        if (val.trim()) this._setPick(null);
        this._updPrev(val);
      }
    });
    root.addEventListener("error", (ev) => {
      const b = ev.target && ev.target.closest && ev.target.closest(".sri");
      if (!b) return;
      b.hidden = true;
      const g = b.parentElement;
      if (g && ![...g.children].some((x) => !x.hidden)) { g.hidden = true; const h = g.previousElementSibling; if (h && h.classList.contains("srh")) h.hidden = true; }
    }, true);
    root.addEventListener("keydown", (ev) => {
      if (ev.target && (ev.target.id === "cedname" || ev.target.id === "cedicon")) {
        if (ev.key === "Enter") { ev.preventDefault(); this._act("cedsave", {}); }
        else if (ev.key === "Escape") { this._catEd = null; this._renderDyn(); }
        return;
      }
      if (ev.target && ev.target.id === "symin") {
        if (ev.key === "Enter") {
          ev.preventDefault();
          if (efcIsWord(ev.target.value) && !this._pick) { clearTimeout(this._srT); this._search(ev.target.value, true); }
          else this._act("symsave", {});
        }
        else if (ev.key === "Escape") { this._symFor = null; this._renderDyn(); }
        return;
      }
      if (ev.target && ev.target.id === "qin") {
        if (ev.key === "Enter") { ev.preventDefault(); this._act("qsave", { uid: ev.target.dataset.uid }); }
        else if (ev.key === "Escape") { this._editQty = null; this._renderDyn(); }
      }
    });
    root.addEventListener("input", ev => {
      const el = ev.target;
      if (el?.dataset && (el.dataset.bonean || el.dataset.bonprice || el.dataset.bonextra)) this._onBonField(el, false);
    });
    root.addEventListener("change", ev => {
      const el = ev.target;
      if (el?.dataset && (el.dataset.bonline || el.dataset.bonean || el.dataset.bonprice || el.dataset.bonextra)) {
        this._onBonField(el, true);
        return;
      }
      if (ev.target?.id === "prmarket") {
        this._changePriceMarket(ev.target.value);
      }
    });
    root.addEventListener("keydown", ev => {
      if (ev.target?.id === "prquery" && ev.key === "Enter") {
        ev.preventDefault(); this._lookupPrice();
      }
      if (ev.key === "Escape" && this._priceName) this._closePrice();
      if (ev.key === "Escape" && this._bonOpen) this._closeBon();
    });
    root.addEventListener("click", (ev) => {
      if (ev.target?.id === "prshade") { this._closePrice(); return; }
      if (ev.target?.id === "bonshade") { this._closeBon(); return; }
      const el = ev.target.closest("[data-act]");
      if (el && root.contains(el)) this._act(el.dataset.act, el.dataset);
    });
    this._built = true;
    this._renderDyn();
    this._updateBonBadge();
  }

  _bonButtonHtml() {
    if (!this._bonEnabled) return "";
    return '<button class="btn raised bonbtn" data-act="bonopen" title="Kaufland-Bon (PDF) importieren" aria-label="Kaufland-Bon importieren">' +
      '<ha-icon icon="mdi:file-upload-outline"></ha-icon><span class="bonbadge" id="bonbadge" hidden></span></button>';
  }
  _updateBonBadge() {
    const badge = this.shadowRoot?.getElementById("bonbadge");
    if (!badge) return;
    const n = (this._bonReceipts || []).length;
    badge.textContent = n ? String(n) : "";
    badge.hidden = !n;
  }
  _openBon() {
    this._bonOpen = true;
    this._bonError = "";
    this._bonNotice = "";
    const shade = this.shadowRoot.getElementById("bonshade");
    if (shade) shade.hidden = false;
    this._drawBonDialog();
    return undefined;
  }
  _closeBon() {
    this._bonOpen = false;
    this._releaseBonScan();
    const shade = this.shadowRoot?.getElementById("bonshade");
    if (shade) shade.hidden = true;
  }
  _pickBon() {
    // Synchron im Klick auslösen, sonst blockiert iOS die Dateiauswahl.
    if (this._bonBusy) return;
    const input = this.shadowRoot.getElementById("bonfile");
    if (input) input.click();
  }
  // ---- Einfacher Bon-Ablauf (1.16.0): "Was hast du gekauft?" ----
  // Namen, zu denen Bon-Zeilen vorgeschlagen werden: offene + erledigte
  // Einträge und Favoriten. Nur Namen, keine Mengen oder Kategorien.
  _bonNames() {
    const seen = new Set(), list = [], fav = new Set();
    const add = (name, isFav) => {
      const n = String(name || "").trim();
      if (!n || n.length > 160) return;
      const k = norm(n);
      if (isFav) fav.add(k);
      if (seen.has(k)) return;
      seen.add(k); list.push(n);
    };
    // Nach dem Drucken stehen die Artikel im Archiv: die zuletzt gedruckte Liste zählt wie die Einkaufsliste.
    const printed = ((this._archive || [])[0]?.items || []).map(i => i?.summary);
    for (const i of this._items || []) add(i?.summary, false);
    for (const n of printed) add(n, false);
    for (const f of this._favs || []) add(f?.summary, true);
    const onList = new Set((this._items || []).map(i => norm(i?.summary)));
    for (const n of printed) onList.add(norm(n));
    return { names: list.slice(0, 300), favs: fav, onList };
  }
  _ensureBonDrafts() {
    const live = new Set();
    for (const r of this._bonReceipts || []) {
      const fp = String(r?.bon_fingerprint || "");
      if (!fp) continue;
      live.add(fp);
      if (!this._bonDrafts.has(fp)) this._bonDraftLoads.set(fp, this._loadBonDraft(r));
    }
    for (const fp of [...this._bonDrafts.keys()]) if (!live.has(fp)) { this._bonDrafts.delete(fp); this._bonDraftLoads.delete(fp); }
  }
  async _bonDraftsReady() {
    this._ensureBonDrafts();
    await Promise.all([...this._bonDraftLoads.values()]);
    this._drawBonDialog();
  }
  async _loadBonDraft(rec) {
    const fp = String(rec?.bon_fingerprint || "");
    const entry = this._bonEntry || this._priceEntry;
    const draft = { loading: true, error: "", rows: [], extras: new Map(), showExtras: false, seq: 0 };
    this._bonDrafts.set(fp, draft);
    const { names, favs, onList } = this._bonNames();
    let assignments = names.map(name => ({ name, index: null, source: null, product_code: null }));
    try {
      if (!entry) throw new Error("Einkaufsliste-Integration nicht gefunden.");
      const res = await this._hass.callWS({
        type: "call_service", domain: "einkaufsliste", service: "receipt_suggestions",
        service_data: { entry_id: entry, fingerprint: fp, names }, return_response: true,
      });
      assignments = (res?.response || res)?.assignments || assignments;
    } catch (err) {
      draft.error = "Vorschläge nicht verfügbar – bitte selbst zuordnen. (" +
        String((err && (err.message || err.code)) || err) + ")";
    }
    const items = Array.isArray(rec?.items) ? rec.items : [];
    draft.rows = assignments
      .filter(a => onList.has(norm(a.name)) || a.index != null)
      .map(a => ({
        name: a.name, fav: favs.has(norm(a.name)) && !onList.has(norm(a.name)),
        index: a.index, source: a.source,
        ean: a.product_code || "", eanSource: a.ean_source || "",
        price: a.index != null ? efcEuro(items[a.index]?.unit_eur) : "",
      }))
      .sort((x, y) => (x.index == null) - (y.index == null));
    draft.loading = false;
    if (this._bonOpen) this._drawBonDialog();
  }
  _bonLabel(it) {
    const qty = String(it?.quantity || "1");
    return String(it?.name || "") + " · " + (qty !== "1" ? efcEuro(qty) + " × " : "") + efcEuro(it?.unit_eur) + " €";
  }
  _bonRowFields(fp, key, it, row, manual, scanAvailable, busy) {
    const label = String(row.name || it?.name || "");
    const eanNote = !row.ean ? "" : row.eanSource === "scan" ? "gescannt" :
      row.eanSource === "remembered" ? "gemerkt" : row.eanSource === "item" ? "vom Eintrag" :
      row.eanSource === "bon" ? "vom Bon" : "";
    return '<div class="prfields bonean">' +
      '<input data-bonean="' + esc(key) + '" aria-label="EAN für ' + esc(label) + '" inputmode="numeric" maxlength="13" autocomplete="off" ' +
      'placeholder="EAN (optional)" value="' + esc(row.ean) + '">' +
      (scanAvailable ? '<button type="button" class="bonscan" data-act="bonscan" data-key="' + esc(key) +
        '" aria-label="Strichcode für ' + esc(label) + ' scannen"' + busy + '><ha-icon icon="mdi:barcode-scan"></ha-icon></button>' : '') +
      '<input data-bonprice="' + esc(key) + '" aria-label="Preis für ' + esc(label) + '" inputmode="decimal" ' +
      (manual ? 'placeholder="max. ' + esc(efcEuro(it?.unit_eur)) + ' €"' : 'readonly') + ' value="' + esc(row.price) + '"></div>' +
      (eanNote ? '<small class="bonok">EAN ✓ ' + esc(eanNote) + '</small>' : '');
  }
  _drawBonDialog() {
    const body = this.shadowRoot?.getElementById("bonbody");
    if (!body) return;
    this._ensureBonDrafts();
    const busy = this._bonBusy ? " disabled" : "";
    const scanAvailable = this._bonScanAvailable();
    const receipts = this._bonReceipts || [];
    const parts = ['<h3>🧾 Kassenbon</h3>'];
    if (!receipts.length) parts.push('<p class="prhelp">Kaufland-Bon als PDF wählen (aus Dateien oder iCloud Drive). ' +
      'Danach zeigt dir die Karte, welche Bon-Zeile zu welchem Eintrag gehört – du prüfst nur noch und speicherst.</p>');
    parts.push('<div class="prfoot bonpick"><button type="button" class="prtab" data-act="bonpick"' + busy + '>' +
      (this._bonBusy ? "Bitte warten…" : receipts.length ? "Weiteren Bon wählen" : "PDF wählen") + '</button></div>');
    if (this._bonError) parts.push('<p class="prhelp prpackerror" role="alert">' + esc(this._bonError) + '</p>');
    if (this._bonNotice) parts.push('<p class="prhelp" role="status">' + esc(this._bonNotice) + '</p>');
    for (const r of receipts) {
      const fp = String(r?.bon_fingerprint || "");
      const items = Array.isArray(r?.items) ? r.items : [];
      const manual = !!r?.manual_price_required;
      const draft = this._bonDrafts.get(fp);
      parts.push('<section class="prpackage"><h4>Was hast du gekauft? <small>Bon vom ' + esc(efcDeDate(r?.bon_date)) + '</small></h4>');
      if (!draft || draft.loading) { parts.push('<p class="prhelp">Ordne Bon-Zeilen zu…</p></section>'); continue; }
      if (draft.error) parts.push('<p class="prhelp prpackerror">' + esc(draft.error) + '</p>');
      if (manual) parts.push('<p class="prhelp">Auf dem Bon sind Rabatte. Der Preis ist vorausgefüllt – bei rabattierten Artikeln bitte den bezahlten Preis eintragen.</p>');
      if (scanAvailable) parts.push('<div class="prfoot bonpick"><button type="button" class="prtab" data-act="bonseries" data-fp="' + esc(fp) + '"' + busy +
        '><ha-icon icon="mdi:barcode-scan"></ha-icon> Alles nacheinander scannen</button></div>');
      const eligible = items.map((it, i) => [it, i]).filter(([it]) => it?.eligible);
      const used = new Set(draft.rows.filter(x => x.index != null).map(x => x.index));
      const found = draft.rows.filter(x => x.index != null).length;
      parts.push('<p class="prhelp">' + found + ' von ' + draft.rows.length + ' Einträgen auf dem Bon gefunden. Bitte kurz prüfen.</p>');
      draft.rows.forEach((row, n) => {
        const key = fp + ":r" + n;
        const it = row.index != null ? items[row.index] : null;
        const opts = '<option value="">– nicht gekauft –</option>' + eligible.map(([e, i]) =>
          '<option value="' + i + '"' + (i === row.index ? ' selected' : '') + '>' + esc(this._bonLabel(e)) +
          (i !== row.index && used.has(i) ? ' (schon vergeben)' : '') + '</option>').join("");
        const tag = row.index == null ? "" : row.source === "remembered" ? "gemerkt" : row.source === "ean" ? "über EAN" :
          row.source === "scan" ? "gescannt" : row.source === "manual" ? "" : "Vorschlag – prüfen";
        parts.push('<div class="bonitem' + (row.index == null ? ' bonmuted' : '') + '"><b>' + esc(row.name) + (row.fav ? ' ☆' : '') + '</b>' +
          (tag ? '<small>' + esc(tag) + '</small>' : '') +
          '<div class="prfields"><select data-bonline="' + esc(key) + '" aria-label="Bon-Zeile für ' + esc(row.name) + '">' + opts + '</select></div>' +
          (it ? this._bonRowFields(fp, key, it, row, manual, scanAvailable, busy) : '') + '</div>');
      });
      const rest = eligible.filter(([, i]) => !used.has(i));
      if (rest.length) {
        parts.push('<details class="bonextra"' + (draft.showExtras ? ' open' : '') + ' data-fp="' + esc(fp) + '"><summary>Weitere Bon-Positionen (' + rest.length +
          ')</summary><p class="prhelp">Optional: Namen eintragen, dann wird der Preis für diesen Namen gemerkt (z. B. „Butter“).</p>');
        for (const [it, i] of rest) {
          const key = fp + ":x" + i;
          const ex = draft.extras.get(i) || { name: "", ean: "", eanSource: "", price: efcEuro(it?.unit_eur) };
          parts.push('<div class="bonitem"><b>' + esc(this._bonLabel(it)) + '</b><div class="prfields">' +
            '<input data-bonextra="' + esc(key) + '" aria-label="Name für ' + esc(it?.name) + '" list="bonnames" autocomplete="off" placeholder="Name (leer = nicht speichern)" value="' + esc(ex.name) + '"></div>' +
            (ex.name ? this._bonRowFields(fp, key, it, ex, manual, scanAvailable, busy) : '') + '</div>');
        }
        parts.push('</details>');
      }
      parts.push('<div class="prfoot"><button type="button" data-act="bondiscard" data-fp="' + esc(fp) + '"' + busy + '>Bon verwerfen</button>' +
        '<button type="button" class="bonsave" data-act="bonconfirm" data-fp="' + esc(fp) + '"' + busy + '>Preise speichern</button></div></section>');
    }
    parts.push('<datalist id="bonnames">' + (this._favs || []).map(f => '<option value="' + esc(f?.summary) + '"></option>').join("") + '</datalist>');
    parts.push('<div class="prfoot"><button type="button" data-act="bonclose">Schließen</button></div>');
    body.innerHTML = parts.join("");
  }
  // key = "<fp>:r<n>" (Eintrag) oder "<fp>:x<index>" (weitere Position)
  _bonTarget(key) {
    const m = /^([0-9a-f]{64}):([rx])(\d+)$/.exec(String(key || ""));
    if (!m) return null;
    const draft = this._bonDrafts.get(m[1]);
    if (!draft) return null;
    const rec = (this._bonReceipts || []).find(r => r?.bon_fingerprint === m[1]);
    const items = Array.isArray(rec?.items) ? rec.items : [];
    if (m[2] === "r") {
      const row = draft.rows[Number(m[3])];
      return row ? { draft, row, items, fp: m[1] } : null;
    }
    const index = Number(m[3]);
    if (!items[index]?.eligible) return null;
    if (!draft.extras.has(index)) draft.extras.set(index, { name: "", ean: "", eanSource: "", price: efcEuro(items[index].unit_eur), index });
    return { draft, row: draft.extras.get(index), items, fp: m[1] };
  }
  _onBonField(el, rerender) {
    const ds = el.dataset;
    if (ds.bonline) {
      if (!rerender) return;
      const t = this._bonTarget(ds.bonline);
      if (!t) return;
      const v = el.value === "" ? null : Number(el.value);
      // Eine Bon-Zeile gehört genau einem Eintrag: anderswo freigeben.
      if (v != null) for (const other of t.draft.rows) if (other !== t.row && other.index === v) { other.index = null; other.source = null; }
      t.row.index = v;
      t.row.source = "manual";
      t.row.price = v != null ? efcEuro(t.items[v]?.unit_eur) : "";
      // EANs vom Bon/aus gemerkter Bon-Zeile gehören zur alten Zeile; Scan/Eintrag bleiben.
      if (["bon", "remembered"].includes(t.row.eanSource)) { t.row.ean = ""; t.row.eanSource = ""; }
      this._drawBonDialog();
    } else if (ds.bonean) {
      const t = this._bonTarget(ds.bonean);
      if (t) { t.row.ean = String(el.value || "").replace(/\s+/g, ""); t.row.eanSource = ""; }
    } else if (ds.bonprice) {
      const t = this._bonTarget(ds.bonprice);
      if (t) t.row.price = String(el.value || "").trim();
    } else if (ds.bonextra) {
      const t = this._bonTarget(ds.bonextra);
      if (!t) return;
      const had = !!t.row.name;
      t.row.name = String(el.value || "").trim();
      if (rerender && had !== !!t.row.name) { t.draft.showExtras = true; this._drawBonDialog(); }
    }
  }
  async _uploadBon(file) {
    if (this._bonBusy) return;
    const entry = this._bonEntry || this._priceEntry;
    this._bonError = "";
    this._bonNotice = "";
    if (!entry) this._bonError = "Einkaufsliste-Integration nicht gefunden.";
    else if (!file || !(file.size > 0)) this._bonError = "Die Datei ist leer.";
    else if (file.size > EFC_BON_MAX_BYTES) this._bonError = "PDF ist zu groß (max. 500 KB). Nur Text-PDFs vom Kaufland-Bon werden unterstützt.";
    if (this._bonError) { this._drawBonDialog(); return; }
    this._bonBusy = true;
    this._drawBonDialog();
    try {
      const bytes = new Uint8Array(await file.arrayBuffer());
      if (String.fromCharCode.apply(null, bytes.subarray(0, 5)) !== "%PDF-") throw new Error("Keine PDF-Datei.");
      const res = await this._hass.callWS({
        type: "call_service", domain: "einkaufsliste", service: "import_receipt_pdf",
        service_data: { entry_id: entry, pdf_base64: efcBytesToB64(bytes) }, return_response: true,
      });
      const data = res?.response || res || {};
      this._bonNotice = "Bon vom " + efcDeDate(data.bon_date) + " gelesen (" + (data.item_count ?? 0) + " Positionen).";
    } catch (err) {
      this._bonError = String((err && (err.message || err.code)) || err || "Bon konnte nicht gelesen werden.");
    } finally {
      this._bonBusy = false;
      this._drawBonDialog();
    }
  }
  _bonAssignment(row, it, manual, label) {
    const code = String(row.ean || "").replace(/\s+/g, "");
    if (code && !efcValidEan(code)) throw new Error(`EAN bei „${label}“ ist ungültig (8 oder 13 Ziffern mit Prüfziffer).`);
    let price = String(it?.unit_eur ?? "");
    if (manual) {
      price = efcCents(row.price);
      if (!price || Math.round(Number(price) * 100) > Math.round(Number(it.unit_eur) * 100))
        throw new Error(`Preis bei „${label}“ prüfen (höchstens ${efcEuro(it.unit_eur)} €).`);
    }
    return { product_code: code, price_eur: price };
  }
  async _confirmBon(fp) {
    if (this._bonBusy) return;
    const entry = this._bonEntry || this._priceEntry;
    const rec = (this._bonReceipts || []).find(r => r?.bon_fingerprint === fp);
    const draft = this._bonDrafts.get(fp);
    if (!rec || !entry || !draft || draft.loading) return;
    const items = Array.isArray(rec.items) ? rec.items : [];
    const manual = !!rec.manual_price_required;
    const out = [], usedIdx = new Set(), usedName = new Set();
    this._bonError = "";
    this._bonNotice = "";
    try {
      const add = (row, index) => {
        const it = items[index];
        const name = String(row.name || "").trim();
        if (!it?.eligible || !name) return;
        if (usedIdx.has(index)) throw new Error(`„${it.name}“ ist mehreren Einträgen zugeordnet.`);
        if (usedName.has(norm(name))) throw new Error(`„${name}“ ist doppelt vergeben.`);
        usedIdx.add(index); usedName.add(norm(name));
        out.push({ index, name, ...this._bonAssignment(row, it, manual, name) });
      };
      for (const row of draft.rows) if (row.index != null) add(row, row.index);
      for (const [index, ex] of draft.extras) if (ex.name) add(ex, index);
      if (!out.length) throw new Error("Noch keine Bon-Zeile zugeordnet. Bei „nicht gekauft“ bitte eine Zeile wählen – oder den Bon verwerfen.");
    } catch (err) {
      this._bonError = String(err?.message || err);
      this._drawBonDialog();
      return;
    }
    this._bonBusy = true;
    this._drawBonDialog();
    try {
      const res = await this._hass.callWS({
        type: "call_service", domain: "einkaufsliste", service: "save_receipt_items",
        service_data: { entry_id: entry, fingerprint: fp, assignments_json: JSON.stringify(out) },
        return_response: true,
      });
      const data = res?.response || res || {};
      this._bonReceipts = (this._bonReceipts || []).filter(r => r?.bon_fingerprint !== fp);
      this._bonDrafts.delete(fp);
      this._bonNotice = (data.saved ?? out.length) + " Preise gespeichert – sie stehen jetzt bei den Einträgen.";
      this._updateBonBadge();
      this._toast(this._bonNotice);
    } catch (err) {
      this._bonError = String((err && (err.message || err.code)) || err || "Speichern fehlgeschlagen.");
    } finally {
      this._bonBusy = false;
      this._drawBonDialog();
    }
  }
  async _discardBon(fp) {
    const entry = this._bonEntry || this._priceEntry;
    if (this._bonBusy || !fp || !entry) return;
    this._bonBusy = true;
    this._bonError = "";
    this._bonNotice = "";
    this._drawBonDialog();
    try {
      await this._hass.callService("einkaufsliste", "clear_receipt_pending", { entry_id: entry, fingerprint: fp });
      this._bonReceipts = (this._bonReceipts || []).filter(r => r?.bon_fingerprint !== fp);
      this._bonDrafts.delete(fp);
      this._bonNotice = "Bon verworfen. Er kann erneut hochgeladen werden.";
      this._updateBonBadge();
    } catch (err) {
      this._bonError = String((err && (err.message || err.code)) || err || "Verwerfen fehlgeschlagen.");
    } finally {
      this._bonBusy = false;
      this._drawBonDialog();
    }
  }
  // Barcode-Scanner der Home-Assistant-App (External Bus: bar_code/scan).
  _bonScanAvailable() {
    const ext = this._hass?.auth?.external;
    return !!(ext && ext.config?.hasBarCodeScanner && typeof window !== "undefined" &&
      typeof window.externalBus === "function");
  }
  _scanBon(key, series) {
    const ext = this._hass?.auth?.external;
    if (this._bonBusy || !key || !this._bonScanAvailable()) return;
    this._bonScanKey = key;
    this._bonSeries = series ? key : null;
    this._bonSeriesQueue = Promise.resolve();
    // Antworten der App laufen über window.externalBus. Nur während dieses Scans
    // mithören und jede Nachricht unverändert an Home Assistant weiterreichen.
    if (window.externalBus !== this._bonBusWrapper) {
      const orig = window.externalBus;
      this._bonBusOrig = orig;
      this._bonBusWrapper = (msg) => {
        try { this._onBonScanMessage(msg); } catch (err) { /* nie den App-Kanal blockieren */ }
        return orig(msg);
      };
      window.externalBus = this._bonBusWrapper;
    }
    ext.fireMessage({ type: "bar_code/scan", payload: series
      ? { title: "Alles nacheinander scannen", description: "Ein Produkt nach dem anderen – zum Beenden schließen" }
      : { title: "EAN scannen", description: "Strichcode des Artikels ins Bild halten" } });
  }
  _releaseBonScan() {
    this._bonScanKey = null;
    this._bonSeries = null;
    if (typeof window !== "undefined" && window.externalBus === this._bonBusWrapper && this._bonBusOrig)
      window.externalBus = this._bonBusOrig;
    this._bonBusWrapper = null;
    this._bonBusOrig = null;
  }
  _onBonScanMessage(msg) {
    if (!this._bonScanKey || msg?.type !== "command") return;
    const ext = this._hass?.auth?.external;
    if (msg.command === "bar_code/aborted") { this._releaseBonScan(); this._drawBonDialog(); return; }
    if (msg.command !== "bar_code/scan_result") return;
    const ean = efcScanToEan(msg.payload?.rawValue);
    if (!ean) {
      ext?.fireMessage({ type: "bar_code/notify", payload: { message: "Kein EAN-Strichcode erkannt – bitte erneut scannen." } });
      return;
    }
    if (this._bonSeries) {
      const fp = this._bonSeries;
      this._bonSeriesQueue = this._bonSeriesQueue.then(() => this._applySeriesScan(fp, ean, ext));
      return;
    }
    const key = this._bonScanKey;
    ext?.fireMessage({ type: "bar_code/close" });
    this._releaseBonScan();
    const t = this._bonTarget(key);
    if (t) { t.row.ean = ean; t.row.eanSource = "scan"; }
    this._drawBonDialog();
  }
  async _applySeriesScan(fp, ean, ext) {
    const notify = (message) => ext?.fireMessage({ type: "bar_code/notify", payload: { message } });
    const entry = this._bonEntry || this._priceEntry;
    const draft = this._bonDrafts.get(fp);
    const rec = (this._bonReceipts || []).find(r => r?.bon_fingerprint === fp);
    if (!draft || !rec || !entry) return;
    const items = Array.isArray(rec.items) ? rec.items : [];
    let hit;
    try {
      const res = await this._hass.callWS({
        type: "call_service", domain: "einkaufsliste", service: "receipt_match_scan",
        service_data: { entry_id: entry, fingerprint: fp, ean, names: this._bonNames().names }, return_response: true,
      });
      hit = res?.response || res || {};
    } catch (err) { notify("Zuordnung gerade nicht möglich – bitte später am Eintrag scannen."); return; }
    const index = hit.index != null ? Number(hit.index) : null;
    let row = hit.name ? draft.rows.find(x => norm(x.name) === norm(hit.name)) : null;
    if (!row && hit.name) { row = { name: hit.name, fav: true, index: null, source: null, ean: "", eanSource: "", price: "" }; draft.rows.push(row); }
    if (row && index == null && row.index == null) {
      notify("„" + row.name + "“ nicht auf dem Bon gefunden – EAN gemerkt, Zeile bitte wählen.");
      row.ean = ean; row.eanSource = "scan";
    } else if (row) {
      if (index != null && row.index !== index) {
        for (const other of draft.rows) if (other !== row && other.index === index) { other.index = null; other.source = null; }
        row.index = index; row.price = efcEuro(items[index]?.unit_eur);
      }
      row.source = row.source || "scan";
      row.ean = ean; row.eanSource = "scan";
      const it = items[row.index];
      notify("✓ " + row.name + (it ? " · " + efcEuro(it.unit_eur) + " €" : ""));
    } else if (index != null) {
      const t = this._bonTarget(fp + ":x" + index);
      if (t) { t.row.ean = ean; t.row.eanSource = "scan"; t.draft.showExtras = true; }
      notify("✓ " + (items[index]?.name || "Bon-Zeile") + " – bitte unten einen Namen eintragen.");
    } else {
      notify((hit.product_name ? "„" + hit.product_name + "“" : "Produkt") + " nicht auf diesem Bon gefunden.");
    }
    this._drawBonDialog();
  }

  async _openPrice(name) {
    this._priceRequestId++;
    this._priceName = name;
    this._priceMarket = this._priceRows.get(norm(name))?.selected_market || "kaufland";
    this._priceTab = this._priceMarket === "dm" ? "offers" : "catalog";
    this._pricePage = 1;
    this._priceHasMore = false;
    this._priceMoreCount = 0;
    this._priceAutoRefinedCount = 0;
    this._priceQuery = name;
    this._priceResults = [];
    this._priceError = "";
    this._priceLoading = false;
    this._pricePackageOpen = false;
    this._pricePackageData = null;
    this._pricePackageError = "";
    this._pricePackageNotice = "";
    this._pricePackageLoading = false;
    this._pricePackageBusy = false;
    this.shadowRoot.getElementById("prshade").hidden = false;
    this._drawPriceDialog();
    await this._lookupPrice();
  }
  _closePrice() {
    this._priceRequestId++;
    this._priceName = null;
    this.shadowRoot.getElementById("prshade").hidden = true;
  }
  _changePriceMarket(market) {
    this._priceMarket = market;
    // dm users usually want the official dm Online catalogue, not OFF.
    if (market === "dm") this._priceTab = "offers";
    return this._lookupPrice();
  }
  _selectPriceTab(source) {
    if (!["catalog","offers"].includes(source) || source === this._priceTab) return;
    this._priceTab = source;
    this._pricePage = 1;
    this._priceHasMore = false;
    this._priceMoreCount = 0;
    this._priceAutoRefinedCount = 0;
    this._priceResults = [];
    this._priceError = "";
    this._lookupPrice();
  }
  _drawKauflandPackages(current) {
    if (this._priceMarket !== "kaufland") return "";
    if (!this._pricePackageOpen) {
      return '<section class="prpackage"><button type="button" class="prtab" data-act="prpackopen">'+
        'Kaufland: EAN und Packung bestätigen / verwalten</button>'+
        '<p class="prhelp">Nur ausdrücklich am Produkt geprüfte EAN-/Packungsvarianten werden für zukünftige Bonimporte vorgemerkt. Kein automatischer Bonabruf.</p></section>';
    }
    const data = this._pricePackageData;
    const variants = (data?.variants || []).map(p =>
      '<option value="'+esc(p.variant_id)+'">'+esc(p.name)+'</option>').join("");
    const confirmed = (data?.confirmed || []).map(p => {
      const name = data.variants.find(v => v.variant_id === p.variant_id)?.name ||
        p.variant_id;
      return '<div class="prpackrow"><button type="button" data-act="prpackrevoke" data-code="'+
        esc(p.product_code)+'">Widerrufen</button><b>'+esc(name)+'</b><br>'+
        esc(p.product_code)+' · '+esc(p.pack_quantity)+' '+esc(p.pack_unit)+'</div>';
    }).join("");
    const input = data && !this._pricePackageBusy
      ? '<p class="prhelp">Packungsgröße vom Produkt ablesen, nicht aus Produktnamen ableiten.</p>'+
        '<div class="prfields"><input id="prpackean" aria-label="EAN am Produkt" inputmode="numeric" maxlength="13" '+
        'placeholder="EAN-8 oder EAN-13" value="'+esc(current?.selected_product_code || '')+'"></div>'+
        '<div class="prfields"><select id="prpackvariant" aria-label="Bestätigte Produktvariante">'+
        '<option value="">Variante auswählen</option>'+variants+'</select></div>'+
        '<div class="prfields"><input id="prpackquantity" aria-label="Packungsmenge als ganze Zahl" '+
        'inputmode="numeric" placeholder="Packungsmenge, z. B. 500">'+
        '<select id="prpackunit" aria-label="Packungseinheit">'+
        '<option value="g">g</option><option value="ml">ml</option>'+
        '<option value="Stück">Stück</option></select></div>'+
        '<label class="prhelp"><input id="prpackconfirmed" type="checkbox"> '+
        'Ich habe EAN, Produktvariante und Packungsgröße am Produkt selbst geprüft.</label>'+
        '<button type="button" class="prtab" data-act="prpacksave">Packung ausdrücklich bestätigen</button>'
      : "";
    return '<section class="prpackage"><h4>Kaufland: bestätigte Packungen</h4>'+
      (this._pricePackageLoading ? '<p class="prhelp">Gespeicherte Packungen werden geladen…</p>' : '')+
      (this._pricePackageError ? '<p class="prhelp prpackerror" role="alert">'+esc(this._pricePackageError)+'</p>' : '')+
      (this._pricePackageNotice ? '<p class="prhelp" role="status">'+esc(this._pricePackageNotice)+'</p>' : '')+
      input+(confirmed ? '<p class="prhelp"><b>Bereits bestätigte Packungen</b></p>'+confirmed : '')+
      '</section>';
  }
  async _loadKauflandPackages() {
    if (!this._priceName || !this._priceEntry) return;
    const name = this._priceName;
    this._pricePackageOpen = true;
    this._pricePackageLoading = true;
    this._pricePackageError = "";
    this._drawPriceDialog();
    try {
      const response = await this._hass.callWS({
        type:"call_service",domain:"einkaufsliste",service:"list_kaufland_packages",
        service_data:{entry_id:this._priceEntry},return_response:true
      });
      if (name !== this._priceName) return;
      const data = response?.response || response;
      if (!Array.isArray(data?.variants) || !Array.isArray(data?.confirmed)) {
        throw Error("Ungültige Packungsdaten");
      }
      this._pricePackageData = data;
    } catch (err) {
      if (name === this._priceName)
        this._pricePackageError = "Bestätigte Packungen konnten nicht geladen werden.";
    } finally {
      if (name === this._priceName) {
        this._pricePackageLoading = false;
        this._drawPriceDialog();
      }
    }
  }
  async _saveKauflandPackage() {
    if (!this._priceName || !this._priceEntry || !this._pricePackageData ||
        this._pricePackageBusy) return;
    const root = this.shadowRoot;
    const code = (root.getElementById("prpackean")?.value || "").trim();
    const variant_id = root.getElementById("prpackvariant")?.value || "";
    const quantityRaw = (root.getElementById("prpackquantity")?.value || "").trim();
    const pack_unit = root.getElementById("prpackunit")?.value || "";
    const confirmed = root.getElementById("prpackconfirmed")?.checked === true;
    const pack_quantity = Number(quantityRaw);
    // Client check is convenience only; the HA service revalidates everything.
    const digits = code.split("").map(Number);
    const checksum = digits.length === 8 || digits.length === 13 ?
      (10 - digits.slice(0,-1).reduce((sum,d,i) =>
        sum + d * (((digits.length - 2 - i) % 2 === 0) ? 3 : 1),0) % 10) % 10 : -1;
    if (!/^(?:\d{8}|\d{13})$/.test(code) || checksum !== digits[digits.length-1] ||
        !this._pricePackageData.variants.some(x => x.variant_id === variant_id) ||
        !/^[1-9]\d{0,6}$/.test(quantityRaw) || pack_quantity > 1000000 ||
        !["g","ml","Stück"].includes(pack_unit) || !confirmed) {
      this._pricePackageError = "EAN, Variante, ganze Packungsmenge und ausdrückliche Bestätigung prüfen.";
      this._drawPriceDialog();
      return;
    }
    this._pricePackageBusy = true;
    this._pricePackageError = "";
    try {
      await this._hass.callService("einkaufsliste","confirm_kaufland_package",{
        entry_id:this._priceEntry,product_code:code,variant_id,pack_quantity,
        pack_unit,confirmed:true
      });
      this._pricePackageNotice = "EAN und Packungsgröße lokal bestätigt.";
      await this._loadKauflandPackages();
    } catch (err) {
      this._pricePackageError = "Packung konnte nicht bestätigt werden. Bestehende Bestätigung ggf. zuerst widerrufen.";
    } finally {
      this._pricePackageBusy = false;
      this._drawPriceDialog();
    }
  }
  async _revokeKauflandPackage(code) {
    if (!this._priceName || !this._priceEntry || this._pricePackageBusy ||
        !this._pricePackageData?.confirmed?.some(x => x.product_code === code)) return;
    this._pricePackageBusy = true;
    this._pricePackageError = "";
    try {
      await this._hass.callService("einkaufsliste","revoke_kaufland_package",{
        entry_id:this._priceEntry,product_code:code
      });
      this._pricePackageNotice = "Bestätigung widerrufen. Historische Preise bleiben bestehen.";
      await this._loadKauflandPackages();
    } catch (err) {
      this._pricePackageError = "Packungsbestätigung konnte nicht widerrufen werden.";
    } finally {
      this._pricePackageBusy = false;
      this._drawPriceDialog();
    }
  }
  _drawPriceDialog() {
    if (!this._priceName) return;
    const body = this.shadowRoot.getElementById("prbody");
    const markets = [["kaufland","Kaufland"],["dm","dm"],
                     ["aldi","Aldi"],["nahkauf","nahkauf"]];
    const options = markets.map(p =>
      '<option value="'+p[0]+'"'+(this._priceMarket===p[0]?' selected':'')+
      '>'+esc(p[1])+'</option>').join("");
    const current = this._priceRows.get(norm(this._priceName));
    const tabs = [["catalog","Alle Produkte"],["offers",this._priceMarket === "dm" ? "dm Online" : "Angebote"]].map(
      ([k,label]) => '<button type="button" class="prtab'+
      (k === this._priceTab?' active':'')+
      '" data-act="prtab" data-source="'+k+'">'+label+'</button>').join("");
    const products = this._priceResults.map(p => {
      const isCatalog = !!p.product_code;
      const descriptor = isCatalog
        ? [p.brand, p.quantity, p.source_label, "EAN: "+p.product_code].filter(Boolean).join(" · ")
        : [p.unit, "Aktion gültig bis "+p.valid_to].filter(Boolean).join(" · ");
      const price = p.price_eur != null && Number.isFinite(Number(p.price_eur))
        ? Number(p.price_eur).toLocaleString("de-DE",{
            style:"currency",currency:"EUR"
          }) : "Preis nicht verfügbar";
      const code = isCatalog ? p.product_code : p.article_no;
      return '<button type="button" class="prline" data-act="pricechoose" '+
        'data-kind="'+(isCatalog?'catalog':'offer')+'" data-code="'+esc(code)+
        '"><span><b>'+esc(p.article_name)+'</b><small>'+esc(descriptor)+
        '</small></span><strong>'+esc(price)+'</strong></button>';
    }).join("");
    const disclaimer = this._priceTab === "catalog"
      ? "Open Food Facts ist ein unabhängiger Community-Katalog ohne Regalpreise. Für bestätigte EANs können historische, nach Datum und Händler gekennzeichnete Open-Prices-Normalpreise oder eigene Bonpreise erscheinen."
      : this._priceMarket === "dm"
        ? "Offizielle dm-Onlinepreise: keine Bestätigung eines aktuellen Filialregalpreises oder lokalen Warenbestands. Nur eine exakt bestätigte EAN wird übernommen. Zusätzliche Sorten sind eine begrenzte Sucherweiterung, keine vollständige dm-Katalogpaginierung."
        : "Kaufland-Angebote via Parse.bot sind Filialaktionen, keine garantierten Kassenpreise. Nur bestätigte, gültige Angebote zeigen Preise.";
    const empty = this._priceTab === "catalog"
      ? "Keine passenden Katalogartikel gefunden. Anderen Suchbegriff oder Marke eingeben. Es gibt keine Vollständigkeitsgarantie."
      : this._priceMarket === "dm"
        ? "Keine dm-Onlineprodukte mit bestätigter EAN und Preis gefunden."
        : "Keine passenden aktuellen Angebote. Anderen Suchbegriff eingeben oder zum Produktkatalog wechseln.";
    const dmMore = !this._priceLoading && !this._priceError &&
      this._priceTab === "offers" && this._priceMarket === "dm" &&
      this._priceHasMore;
    const dmInitialNotice = !this._priceLoading && !this._priceError &&
      this._priceTab === "offers" && this._priceMarket === "dm" &&
      this._priceAutoRefinedCount > 0
      ? '<p class="prhelp" role="status">'+
        this._priceAutoRefinedCount+
        ' zusätzliche dm-Sorte(n) bereits bei der Suche gefunden und oben angezeigt.'+
        '</p>'
      : "";
    const dmMoreNotice = !this._priceLoading && !this._priceError &&
      this._priceTab === "offers" && this._priceMarket === "dm" &&
      this._pricePage > 1
      ? '<p class="prhelp" role="status">'+
        (this._priceMoreCount
          ? this._priceMoreCount+' zusätzliche dm-Sorte(n) gefunden und oben angezeigt.'
          : 'Auf dieser Suchseite keine weiteren passenden dm-Sorten gefunden.')+
        '</p>'
      : "";
    const today = new Date();
    const dateStr = [today.getFullYear(), String(today.getMonth()+1).padStart(2,"0"),
      String(today.getDate()).padStart(2,"0")].join("-");
    const receiptForm = current?.selected_product_code && current.selected_market === this._priceMarket
      ? '<p class="prhelp"><b>Eigenen Bonpreis speichern (historisch)</b> · Nur bezahlten Preis je Packung eintragen; der Preis gilt nicht als heutiger Regalpreis.</p>'+
        '<div class="prfields"><input id="prreceiptprice" aria-label="Bezahlter Bonpreis in Euro" inputmode="decimal" placeholder="Preis € z. B. 1,49">'+
        '<input id="prreceiptdate" aria-label="Bon-Kaufdatum" type="date" max="'+dateStr+'" value="'+dateStr+'"></div>'+
        '<div class="prfields"><label class="prhelp"><input id="prreceiptdiscount" type="checkbox"> Rabattierter Bonpreis</label>'+
        '<button type="button" data-act="prreceipt">Bonpreis speichern</button></div>'
      : "";
    body.innerHTML = '<h3>Produkt auswählen: '+esc(this._priceName)+'</h3>'+
      '<div class="prfields"><select id="prmarket" aria-label="Bevorzugter Markt">'+
      options+'</select></div>'+
      '<div class="prtabs" role="group" aria-label="Produktquelle">'+tabs+'</div>'+
      '<div class="prfields"><input id="prquery" aria-label="Produkt suchen" '+
      'placeholder="Kategorie, Produkt oder Marke" value="'+esc(this._priceQuery)+
      '"><button type="button" data-act="pricesearch">Suchen</button></div>'+
      (dmMore
        ? '<div class="prfoot"><button type="button" data-act="prmore">Weitere dm-Sorten suchen</button></div>'+
          '<p class="prhelp">Weitere dm-Sorten können auf Wunsch ergänzt werden.</p>'
        : '')+
      dmInitialNotice+
      dmMoreNotice+
      (current?.selected_market?'<p class="prhelp">Gemerkte Auswahl: '+
        esc(current.selected_article_name || current.selected_market)+
        (current.selected_quantity_label?' · '+esc(current.selected_quantity_label):'')+
        ' · '+esc(current.selected_market)+'</p>':'')+
      (current?.price_reason === "selected_article_changed"
        ? '<p class="prhelp">Gespeicherte Artikel- oder Packungsdaten nicht mehr bestätigt. Bitte das Produkt erneut auswählen.</p>'
        : '')+
      (this._priceLoading?'<p class="prhelp">Suche läuft…</p>':
       this._priceError?'<p class="prhelp">'+esc(this._priceError)+'</p>':
       products||'<p class="prhelp">'+empty+'</p>')+
      (!this._priceLoading && !this._priceError &&
       this._priceTab === "catalog" && this._priceHasMore
       ? '<div class="prfoot"><button type="button" data-act="prmore">Weitere Produkte laden</button></div>' : '')+
      receiptForm+
      this._drawKauflandPackages(current)+
      '<div class="prfoot"><button type="button" data-act="priceclose">Schließen</button>'+
      (current?.selected_market
        ? '<button type="button" data-act="priceclear">Auswahl zurücksetzen</button>'
        : '')+
      '<button type="button" data-act="priceempty">Nur Markt merken</button></div>'+
      '<p class="prhelp">'+disclaimer+' · Daten: Open Food Facts / Open Prices (ODbL) bzw. Parse.bot.</p>';
  }
  async _lookupPrice(more = false) {
    if (!this._priceName || (more && (this._priceLoading || !this._priceHasMore))) return;
    const field = this.shadowRoot.getElementById("prquery");
    if (field) this._priceQuery = field.value.trim();
    const item = this._priceName, market = this._priceMarket, tab = this._priceTab;
    const query = this._priceQuery;
    const page = more ? this._pricePage + 1 : 1;
    const requestId = ++this._priceRequestId;
    if (!more) {
      this._priceResults = [];
      this._priceHasMore = false;
      this._pricePage = 1;
      this._priceMoreCount = 0;
      this._priceAutoRefinedCount = 0;
    }
    this._priceLoading = true; this._priceError = ""; this._drawPriceDialog();
    try {
      if (!this._priceEntry) throw Error("Preissensor nicht eingerichtet");
      const res = await this._hass.callWS({
        type:"call_service",domain:"einkaufsliste",service:"search_products",
        service_data:{entry_id:this._priceEntry,query,market,source:tab,page},
        return_response:true
      });
      if (requestId !== this._priceRequestId || item !== this._priceName ||
          market !== this._priceMarket || tab !== this._priceTab) return;
      const data = res?.response || res;
      const incoming = Array.isArray(data?.products) ? data.products : [];
      if (more) {
        const seen = new Set(this._priceResults.map(p => p.product_code || p.article_no));
        const additions = [];
        for (const product of incoming) {
          const code = product.product_code || product.article_no;
          if (seen.has(code)) continue;
          seen.add(code);
          additions.push(product);
        }
        // New dm varieties are visible at the beginning of the result list.
        this._priceResults = additions.concat(this._priceResults);
        this._priceMoreCount = additions.length;
      } else {
        this._priceResults = incoming;
        this._priceMoreCount = 0;
        this._priceAutoRefinedCount = Number.isInteger(data?.auto_refined_count)
          ? Math.max(0, Math.min(15, data.auto_refined_count)) : 0;
      }
      this._priceHasMore = !!data?.has_more;
      this._pricePage = page;
      if (!data?.available) this._priceError = tab === "offers"
        ? (market === "dm" ? "dm Online-Suche derzeit nicht erreichbar." :
           "Für diesen Markt sind aktuell keine bestätigten Aktionsangebote angebunden.")
        : "Produktkatalog derzeit nicht verfügbar.";
    } catch (err) {
      if (requestId === this._priceRequestId) {
        this._priceResults = [];
        this._priceError = "Produktsuche nicht erreichbar; bitte später erneut suchen.";
      }
    } finally {
      if (requestId === this._priceRequestId && item === this._priceName) {
        this._priceLoading = false; this._drawPriceDialog();
      }
    }
  }
  async _savePrice(code, kind) {
    if (!this._priceName || !this._priceEntry) return;
    const data = {
      entry_id:this._priceEntry,product:this._priceName,
      market:this._priceMarket
    };
    if (kind === "catalog") data.product_code = code;
    else data.article_no = code;
    try {
      await this._hass.callService("einkaufsliste","choose_product",data);
      this._closePrice(); this._toast("Markt und Produkt gespeichert");
    } catch (err) {
      this._priceError = "Auswahl konnte nicht gespeichert werden";
      this._drawPriceDialog();
    }
  }

  async _recordReceiptPrice() {
    if (!this._priceName || !this._priceEntry) return;
    const selected = this._priceRows.get(norm(this._priceName));
    if (!selected?.selected_product_code || selected.selected_market !== this._priceMarket) {
      this._priceError = "Bitte zunächst eine exakte EAN und den Markt bestätigen.";
      this._drawPriceDialog();
      return;
    }
    const root = this.shadowRoot;
    const raw = (root.getElementById("prreceiptprice")?.value || "").trim();
    const amount = raw.replace(",", ".");
    const purchased_on = root.getElementById("prreceiptdate")?.value || "";
    if (!/^\d{1,5}(?:\.\d{1,2})?$/.test(amount) ||
        Number(amount) <= 0 || Number(amount) > 10000 ||
        !/^\d{4}-\d{2}-\d{2}$/.test(purchased_on)) {
      this._priceError = "Preis oder Kaufdatum ungültig.";
      this._drawPriceDialog();
      return;
    }
    const discounted = !!root.getElementById("prreceiptdiscount")?.checked;
    try {
      await this._hass.callService("einkaufsliste", "record_receipt_price", {
        entry_id: this._priceEntry, product_code: selected.selected_product_code,
        market: this._priceMarket, price_eur: amount, purchased_on, discounted
      });
      this._closePrice();
      this._toast("Historischer Bonpreis lokal gespeichert");
    } catch (error) {
      this._priceError = "Bonpreis konnte nicht gespeichert werden (Preis, Datum und EAN prüfen).";
      this._drawPriceDialog();
    }
  }

  async _clearPrice() {
    if (!this._priceName || !this._priceEntry) return;
    const name = this._priceName;
    try {
      await this._hass.callService("einkaufsliste", "clear_product_choice", {
        entry_id: this._priceEntry, product: name
      });
      this._priceRows.delete(norm(name));
      this._closePrice();
      this._renderDyn();
      this._toast("Gespeicherte Produktauswahl zurückgesetzt");
    } catch (err) {
      this._priceError = "Auswahl konnte nicht zurückgesetzt werden";
      this._drawPriceDialog();
    }
  }

  _openItems() { return this._items.filter((i) => i.status === "needs_action"); }
  _doneItems() { return this._items.filter((i) => i.status === "completed"); }

  _catOf(fav) {
    const d = String(fav.description || "").trim();
    if (this._cats.some((c) => c.name === d)) return d;
    // frühere Namen umbenannter Kategorien bleiben der neuen Kategorie zugeordnet
    return (this._catAliases && this._catAliases.get(d)) || EFC_FALLBACK_CAT;
  }

  _applyCats(rows) {
    const list = (Array.isArray(rows) ? rows : []).filter((r) => r && typeof r.name === "string" && r.name.trim())
      .map((r) => ({
        name: r.name.trim(),
        icon: EFC_CAT_ICON_RE.test(String(r.icon || "")) ? r.icon : "mdi:tag-outline",
        aliases: Array.isArray(r.aliases) ? r.aliases.filter((a) => typeof a === "string" && a) : [],
      }));
    if (!list.some((c) => c.name === EFC_FALLBACK_CAT)) list.push({ name: EFC_FALLBACK_CAT, icon: "mdi:dots-horizontal-circle-outline", aliases: [] });
    // „Sonstiges“ steht immer zuletzt
    list.sort((a, b) => (a.name === EFC_FALLBACK_CAT) - (b.name === EFC_FALLBACK_CAT));
    this._cats = list;
    this._catAliases = new Map();
    for (const c of list) for (const a of c.aliases) if (!list.some((x) => x.name === a)) this._catAliases.set(a, c.name);
    if (this._openCat && !list.some((c) => c.name === this._openCat)) this._openCat = null;
  }

  async _loadCats() {
    this._catsLoading = true;
    try {
      const res = await this._hass.callWS({
        type: "call_service", domain: "einkaufsliste", service: "list_categories",
        service_data: { entry_id: this._priceEntry }, return_response: true,
      });
      const data = res?.response || res;
      if (!Array.isArray(data?.categories)) throw Error("Ungültige Kategorien");
      // Eigene Karten-Konfiguration bleibt, bis zum ersten Speichern nichts im Backend liegt.
      if (data.custom || !this._cfgCats) this._applyCats(data.categories);
      this._catsEditable = true;
    } catch (err) {
      this._catsEditable = false;   // ältere Integration ohne Kategorien-Dienste
    } finally {
      this._catsLoading = false;
      this._catsLoaded = true;
      if (this.shadowRoot && this.shadowRoot.getElementById("count")) this._renderDyn();
    }
  }

  /* ---- Archiv gedruckter Einkaufslisten ---- */
  async _loadArchive() {
    this._archLoading = true;
    try {
      const res = await this._hass.callWS({
        type: "call_service", domain: "einkaufsliste", service: "list_archive",
        service_data: { entry_id: this._priceEntry }, return_response: true,
      });
      const data = res?.response || res;
      if (!Array.isArray(data?.lists)) throw Error("Ungültiges Archiv");
      this._archive = data.lists;
      this._archOk = true;
    } catch (err) {
      this._archOk = false;   // ältere Integration ohne Archiv-Dienste
    } finally {
      this._archLoading = false;
      this._archLoaded = true;
      if (this.shadowRoot && this.shadowRoot.getElementById("count")) this._renderDyn();
    }
  }

  _renderArchive() {
    const root = this.shadowRoot;
    const head = root.getElementById("archhead"), box = root.getElementById("arch");
    if (!head || !box) return;
    const lists = this._archOk ? (this._archive || []) : [];
    if (!lists.length) { head.innerHTML = ""; box.innerHTML = ""; return; }
    head.innerHTML = `<button class="sech${this._archOpen ? "" : " closed"}" data-act="archtoggle" aria-label="Archiv ein- oder ausklappen"><ha-icon icon="mdi:chevron-down"></ha-icon><span>Archiv (${lists.length})</span></button>`;
    if (!this._archOpen) { box.innerHTML = ""; return; }
    const perDay = new Map();
    for (const l of lists) perDay.set(efcArchDay(l.created), (perDay.get(efcArchDay(l.created)) || 0) + 1);
    box.innerHTML = lists.map((l) => {
      const open = this._archExp === l.id;
      const label = efcArchDate(l.created) + (perDay.get(efcArchDay(l.created)) > 1 ? ` · ${efcArchTime(l.created)}` : "");
      const n = (l.items || []).length;
      const body = open
        ? `<div class="ali">${l.items.map((i) => `<div><span class="aq">${esc(efcQtyLabel(i.description))}</span>${esc(i.summary)}</div>`).join("")}</div>`
          + `<div class="alact"><button class="chip sm" data-act="archrestore" data-id="${esc(l.id)}"><ha-icon icon="mdi:playlist-plus"></ha-icon>Wieder auf die Liste</button></div>`
        : "";
      return `<div class="al"><button class="alh${open ? "" : " closed"}" data-act="archexp" data-id="${esc(l.id)}"><ha-icon icon="mdi:chevron-down"></ha-icon><span class="ad">${esc(label)}</span><span class="ac">${n} Artikel</span></button>${body}</div>`;
    }).join("");
  }

  /* Druckt; erst nach erfolgreichem Druck archivieren, erst nach erfolgreichem Archivieren entfernen. */
  async _printAndArchive() {
    const items = this._openItems()
      .map((i) => ({ uid: i.uid, summary: String(i.summary || "").trim(), description: String(i.description || "").trim() }))
      .filter((i) => i.summary);
    const [domain, name] = String(this._c.print_script).split(".");
    try {
      await this._call(domain, name, { liste: this._c.entity });
    } catch (err) {
      this._toast("Drucken fehlgeschlagen – ist der Bondrucker eingerichtet?");
      return;
    }
    if (!this._archOk || !this._priceEntry || !items.length) { this._toast("Einkaufszettel wird gedruckt."); return; }
    let data;
    try {
      const res = await this._hass.callWS({
        type: "call_service", domain: "einkaufsliste", service: "archive_list",
        service_data: { entry_id: this._priceEntry, items: items.map(({ summary, description }) => ({ summary, description })) },
        return_response: true,
      });
      data = res?.response || res;
      if (!Array.isArray(data?.lists)) throw Error("Ungültige Antwort");
    } catch (err) {
      this._toast("Gedruckt – Archivieren fehlgeschlagen, die Liste bleibt unverändert.");
      return;
    }
    this._archive = data.lists;
    this._archExp = data.id || null;
    this._renderDyn();
    try {
      await this._call("todo", "remove_item", { item: items.map((i) => i.uid) }, this._c.entity);
      this._toast(data.dropped ? "Gedruckt und ins Archiv verschoben – älteste Liste gelöscht." : "Gedruckt und ins Archiv verschoben.");
    } catch (err) {
      this._toast("Gedruckt und archiviert – Artikel konnten nicht von der Liste entfernt werden.");
    }
  }

  _catIcon(name) {
    const c = this._cats.find((x) => x.name === name);
    return (c && c.icon) || "mdi:tag-outline";
  }

  _itemCat(item) {
    const f = this._favs.find((x) => norm(x.summary) === norm(item.summary));
    return f ? this._catOf(f) : "Sonstiges";
  }

  _renderDyn() {
    const root = this.shadowRoot;
    if (!root || !this._built) return;
    const open = this._openItems();
    const done = this._doneItems();
    const openNames = new Set(open.map((i) => norm(i.summary)));

    root.getElementById("count").textContent = open.length ? `${open.length} Artikel offen` : "Alles erledigt";

    // Favoriten nach Kategorie
    const byCat = new Map(this._cats.map((c) => [c.name, []]));
    for (const f of this._favs) byCat.get(this._catOf(f)).push(f);
    for (const list of byCat.values()) list.sort((a, b) => String(a.summary).localeCompare(String(b.summary), "de"));

    root.getElementById("editbtn").textContent = this._edit ? "Fertig" : "Bearbeiten";
    const favSel = this._favs.filter((f) => openNames.has(norm(f.summary))).length;
    root.querySelector(".sech").classList.toggle("closed", this._favCollapsed);
    root.getElementById("favwrap").hidden = this._favCollapsed;
    root.getElementById("editbtn").hidden = this._favCollapsed;
    root.getElementById("favsum").textContent = this._favCollapsed
      ? (favSel ? `${favSel} auf der Liste` : "")
      : "";
    root.getElementById("cats").innerHTML = this._cats.map((c) => {
      const favs = byCat.get(c.name);
      const sel = favs.filter((f) => openNames.has(norm(f.summary))).length;
      return `<button class="cat${this._openCat === c.name ? " open" : ""}" data-act="cat" data-cat="${esc(c.name)}">
        ${sel ? `<span class="badge">${sel}</span>` : ""}
        <ha-icon icon="${esc(c.icon)}"></ha-icon><span class="cn">${esc(c.name)}</span><span class="cc">${favs.length} Favorit${favs.length === 1 ? "" : "en"}</span></button>`;
    }).join("") + (this._edit && this._catsEditable
      ? `<button class="cat addcat" data-act="cedadd"><ha-icon icon="mdi:plus"></ha-icon><span class="cn">Kategorie</span><span class="cc">hinzufügen</span></button>` : "");

    const panel = root.getElementById("panel");
    if (this._openCat && byCat.has(this._openCat)) {
      const favs = byCat.get(this._openCat);
      const chips = favs.length
        ? favs.map((f) => {
            if (this._edit) return `<span class="cg"><button class="chip" data-act="sym" data-name="${esc(f.summary)}" title="Symbol ändern">${this._sym(f.summary, this._catOf(f), "emo")}${esc(f.summary)}<ha-icon class="pen" icon="mdi:pencil-outline"></ha-icon></button><button class="qb" data-act="delfav" data-uid="${esc(f.uid)}" aria-label="Favorit löschen" title="Favorit löschen"><ha-icon icon="mdi:close"></ha-icon></button></span>`;
            const sel = openNames.has(norm(f.summary));
            return `<button class="chip${sel ? " sel" : ""}" data-act="fav" data-name="${esc(f.summary)}"><ha-icon icon="${sel ? "mdi:check" : "mdi:plus"}"></ha-icon>${this._sym(f.summary, this._catOf(f), "emo")}${esc(f.summary)}</button>`;
          }).join("")
        : `<div class="empty">Noch keine Favoriten hier – Artikel eintippen, Stern antippen und diese Kategorie wählen.</div>`;
      panel.innerHTML = `<div class="ph"><ha-icon icon="${esc(this._catIcon(this._openCat))}"></ha-icon><span>${esc(this._openCat)}</span><span class="sp"></span>${this._edit && this._catsEditable ? `<button class="link" data-act="cedopen"><ha-icon icon="mdi:pencil-outline"></ha-icon> Kategorie bearbeiten</button>` : ""}<button class="link" data-act="closecat">Schließen</button></div><div class="chips">${chips}</div>`;
    } else {
      panel.innerHTML = "";
    }

    // Kategorie-Auswahl für neuen Favoriten
    const pick = root.getElementById("pick");
    if (this._favMode) {
      const cur = this._newCat || this._openCat || "Sonstiges";
      pick.innerHTML = `<span class="lbl">Kategorie:</span>` + this._cats.map((c) =>
        `<button type="button" class="chip sm${c.name === cur ? " sel" : ""}" data-act="newcat" data-cat="${esc(c.name)}">${esc(c.name)}</button>`).join("");
    } else {
      pick.innerHTML = "";
    }

    // Offene Artikel, gruppiert nach Kategorie
    const list = root.getElementById("list");
    const prevIn = root.getElementById("qin");
    const keep = prevIn ? { v: prevIn.value, f: root.activeElement === prevIn } : null;
    if (this._editQty && !open.some((i) => i.uid === this._editQty)) this._editQty = null;
    if (open.length) {
      const groups = new Map(this._cats.map((c) => [c.name, []]));
      for (const i of open) groups.get(this._itemCat(i)).push(i);
      const multi = [...groups.values()].filter((g) => g.length).length > 1;
      list.innerHTML = [...groups.entries()].filter(([, g]) => g.length).map(([name, g]) =>
        (multi ? `<div class="grp"><ha-icon icon="${esc(this._catIcon(name))}"></ha-icon>${esc(name)}</div>` : "") +
        g.map((i) => this._itemRow(i)).join("")
      ).join("");
    } else {
      list.innerHTML = `<div class="empty">Nichts auf der Liste – öffne oben eine Kategorie und tippe auf einen Favoriten.</div>`;
    }
    const newIn = root.getElementById("qin");
    if (newIn && keep) { newIn.value = keep.v; if (keep.f) newIn.focus(); }

    root.getElementById("donehead").innerHTML = done.length
      ? `<span>Erledigt (${done.length})</span><span><button class="link" data-act="toggledone">${this._showDone ? "Ausblenden" : "Anzeigen"}</button><button class="link" data-act="cleardone">Leeren</button></span>`
      : "";
    root.getElementById("done").innerHTML = done.length && this._showDone
      ? done.map((i) => `<button class="row done" data-act="undo" data-uid="${esc(i.uid)}"><span class="box"><ha-icon icon="mdi:check"></ha-icon></span>${this._sym(i.summary, this._itemCat(i), "emo big")}<span class="nm">${esc(i.summary)}</span></button>`).join("")
      : "";

    this._renderArchive();

    const star = root.getElementById("star");
    star.classList.toggle("on", this._favMode);
    star.querySelector("ha-icon").setAttribute("icon", this._favMode ? "mdi:star" : "mdi:star-outline");
    root.getElementById("err").textContent = this._error || "";
    this._renderSymEd();
    this._renderCatEd();
  }

  /* ---- Kategorien-Editor (Bearbeiten-Modus) ---- */
  _catFavCount(name) { return this._favs.filter((f) => this._catOf(f) === name).length; }

  _cedSync() {
    const root = this.shadowRoot, ed = this._catEd;
    if (!root || !ed) return;
    const n = root.getElementById("cedname"), i = root.getElementById("cedicon");
    if (n) ed.name = n.value;
    if (i) ed.icon = i.value;
  }

  _cedPreview() {
    const root = this.shadowRoot;
    const p = root && root.getElementById("cedprev");
    const i = root && root.getElementById("cedicon");
    if (!p || !i) return;
    const v = i.value.trim().toLowerCase();
    const ok = EFC_CAT_ICON_RE.test(v);
    p.querySelector("ha-icon").setAttribute("icon", ok ? v : "mdi:tag-outline");
    root.querySelectorAll(".cedico .chip").forEach((b) => b.classList.toggle("sel", b.dataset.v === v));
  }

  _renderCatEd() {
    const box = this.shadowRoot.getElementById("cated");
    if (!box) return;
    const ed = this._edit && this._catEd ? this._catEd : null;
    if (!ed) {
      if (this._edit && this._catsLoaded && !this._catsEditable && !this._favCollapsed) {
        const key = "hint";
        if (box.dataset.key !== key) {
          box.dataset.key = key;
          box.innerHTML = `<div class="hint">Kategorien lassen sich bearbeiten, sobald die Integration ab Version 0.11.0 in Home Assistant installiert ist.</div>`;
        }
        return;
      }
      box.dataset.key = ""; box.innerHTML = ""; return;
    }
    const key = `${ed.orig}|${ed.confirmDel ? 1 : 0}`;
    if (box.dataset.key === key && box.innerHTML) return;   // Eingabe nicht überschreiben
    box.dataset.key = key;
    const isNew = ed.orig == null;
    const fixed = ed.orig === EFC_FALLBACK_CAT;
    const idx = this._cats.findIndex((c) => c.name === ed.orig);
    const movable = !isNew && !fixed;
    const last = this._cats.length - 2;   // letzte verschiebbare Position (vor „Sonstiges“)
    const n = isNew ? 0 : this._catFavCount(ed.orig);
    const cur = String(ed.icon || "").trim().toLowerCase();
    box.innerHTML = `<div class="ph"><ha-icon icon="mdi:tag-edit-outline"></ha-icon><span>${isNew ? "Neue Kategorie" : "Kategorie bearbeiten"}</span><span class="sp"></span><button class="link" data-act="cedclose">Schließen</button></div>
      <div class="symrow"><div class="symprev raised" id="cedprev"><ha-icon icon="${esc(EFC_CAT_ICON_RE.test(cur) ? cur : "mdi:tag-outline")}"></ha-icon></div>
        <input id="cedname" class="inset cedname" maxlength="40" value="${esc(ed.name || "")}" placeholder="Name der Kategorie" autocomplete="off" enterkeyhint="done" aria-label="Kategoriename"${fixed ? " disabled" : ""}></div>
      <div class="symrow"><input id="cedicon" class="inset" value="${esc(ed.icon || "")}" placeholder="Symbol, z. B. mdi:cheese" autocomplete="off" autocapitalize="off" spellcheck="false" aria-label="Symbol (mdi:…)"></div>
      <div class="cedico">${EFC_CAT_ICONS.map((i) => `<button class="chip${i === cur ? " sel" : ""}" data-act="cedicon" data-v="${i}" title="${i}"><ha-icon icon="${i}"></ha-icon></button>`).join("")}</div>
      <div class="hint">${fixed ? "„Sonstiges“ fängt alle Favoriten ohne Kategorie auf und lässt sich nicht umbenennen, verschieben oder löschen. " : ""}${isNew ? "" : "Beim Umbenennen wandern die Favoriten dieser Kategorie mit. "}Symbole: alle <b>mdi:</b>-Namen von pictogrammers.com/library/mdi.</div>
      <div class="symact">
        ${movable ? `<button class="chip sm" data-act="cedup"${idx <= 0 ? " disabled" : ""} aria-label="Nach oben"><ha-icon icon="mdi:arrow-up"></ha-icon></button><button class="chip sm" data-act="ceddown"${idx >= last ? " disabled" : ""} aria-label="Nach unten"><ha-icon icon="mdi:arrow-down"></ha-icon></button>` : ""}
        ${movable ? `<button class="chip sm danger" data-act="ceddel"><ha-icon icon="mdi:delete-outline"></ha-icon>${ed.confirmDel ? `Wirklich löschen${n ? ` (${n} → Sonstiges)` : ""}` : "Löschen"}</button>` : ""}
        <button class="chip sm sel" data-act="cedsave"><ha-icon icon="mdi:check"></ha-icon>Speichern</button>
      </div>`;
  }

  _cedFields() {
    const root = this.shadowRoot;
    const name = (root.getElementById("cedname")?.value || "").replace(/\s+/g, " ").trim();
    const icon = (root.getElementById("cedicon")?.value || "").trim().toLowerCase() || "mdi:tag-outline";
    return { name, icon };
  }

  /* Speichert die Liste im Backend; Favoriten behalten ihren Namen, bis sie ggf. umgestellt werden. */
  async _saveCats(list, info = {}) {
    if (!this._priceEntry || !this._catsEditable) return false;
    const used = new Set(this._favs.map((f) => String(f.description || "").trim()));
    const payload = list.map((c) => {
      let al = [...(c.aliases || [])];
      if (info.renamed && info.renamed.to === c.name) al.push(info.renamed.from);
      al = [...new Set(al)].filter((a) => a !== c.name && used.has(a));
      return al.length ? { name: c.name, icon: c.icon, aliases: al } : { name: c.name, icon: c.icon };
    });
    // Favoriten, die mitwandern müssen – mit dem Stand VOR der Änderung berechnet
    let moves = [];
    if (info.renamed) moves = this._favs.filter((f) => this._catOf(f) === info.renamed.from && String(f.description || "").trim() !== info.renamed.to)
      .map((f) => [f, info.renamed.to]);
    else if (info.removed) moves = this._favs.filter((f) => this._catOf(f) === info.removed && String(f.description || "").trim() !== EFC_FALLBACK_CAT)
      .map((f) => [f, EFC_FALLBACK_CAT]);
    try {
      const res = await this._hass.callWS({
        type: "call_service", domain: "einkaufsliste", service: "save_categories",
        service_data: { entry_id: this._priceEntry, categories: payload }, return_response: true,
      });
      const data = res?.response || res;
      if (!Array.isArray(data?.categories)) throw Error("Ungültige Antwort");
      this._applyCats(data.categories);
    } catch (err) {
      this._toast(`Kategorien nicht gespeichert: ${(err && (err.message || err.code)) || err}`);
      return false;
    }
    this._renderDyn();
    let failed = 0;
    for (const [fav, target] of moves) {
      let ok = false;
      for (let attempt = 0; attempt < 2 && !ok; attempt++) {
        try { await this._call("todo", "update_item", { item: fav.uid, description: target }, this._c.favorites); ok = true; } catch (e) { /* erneut versuchen */ }
      }
      if (!ok) failed++;
    }
    if (failed) this._toast(`${failed} Favorit${failed === 1 ? "" : "en"} konnte${failed === 1 ? "" : "n"} nicht umgestellt werden – ${failed === 1 ? "er bleibt" : "sie bleiben"} trotzdem in der richtigen Kategorie.`);
    return true;
  }

  _qtyOf(item) {
    const d = String(item.description || "").trim();
    if (d === "") return { n: 1, text: null };
    if (/^\d+$/.test(d)) return { n: parseInt(d, 10), text: null };
    return { n: null, text: d };
  }

  _itemRow(i) {
    const uid = esc(i.uid);
    const q = this._qtyOf(i);
    let ctl;
    if (this._editQty === i.uid) {
      ctl = `<input class="qin inset" id="qin" data-uid="${uid}" value="${esc(i.description || "")}" placeholder="z. B. 500 g" enterkeyhint="done" aria-label="Menge"><button class="qb" data-act="qsave" data-uid="${uid}" aria-label="Menge speichern"><ha-icon icon="mdi:check"></ha-icon></button>`;
    } else if (q.text !== null) {
      ctl = `<button class="qv" data-act="qedit" data-uid="${uid}" title="Menge ändern">${esc(q.text)}</button>`;
    } else {
      ctl = `<button class="qb" data-act="qminus" data-uid="${uid}" aria-label="Weniger"><ha-icon icon="mdi:minus"></ha-icon></button>`
        + `<button class="qv" data-act="qedit" data-uid="${uid}" title="Menge frei eingeben">${q.n}</button>`
        + `<button class="qb" data-act="qplus" data-uid="${uid}" aria-label="Mehr"><ha-icon icon="mdi:plus"></ha-icon></button>`;
    }
    const pr = this._priceRows?.get(norm(i.summary));
    const value = pr?.status === "priced"
      ? (["crowdsourced_observation", "open_prices_regular_historical",
          "personal_receipt_history"].includes(pr.price_origin) ? "≈ " : "") +
        Number(pr.price_eur).toLocaleString("de-DE", {style:"currency", currency:"EUR"})
      : pr?.selected_market || "";
    const prButton = '<button class="prbtn" data-act="priceopen" data-name="'+
      esc(i.summary)+'" title="'+esc(pr?.price_warning || "Produkt und Markt wählen")+'" aria-label="Produkt und Markt für '+
      esc(i.summary)+' auswählen"><ha-icon icon="mdi:tag-outline"></ha-icon>'+
      (value?'<span>'+esc(value)+'</span>':'')+'</button>';
    return `<div class="item"><button class="row rb" data-act="check" data-uid="${uid}" aria-label="Abhaken"><span class="box"><ha-icon icon="mdi:check"></ha-icon></span></button><button class="symb" data-act="sym" data-name="${esc(i.summary)}" title="Symbol ändern" aria-label="Symbol ändern">${this._sym(i.summary, this._itemCat(i), "emo big")}</button><button class="row nmb" data-act="check" data-uid="${uid}"><span class="nm">${esc(i.summary)}</span></button>${prButton}<span class="qty">${ctl}</span></div>`;
  }

  _emoji(name, cat) {
    return efcEmojiFor(name) || EFC_CAT_EMOJI[cat] || "🛒";
  }

  _customSym(name) {
    const s = this._syms.find((x) => norm(x.summary) === norm(name));
    return s && String(s.description || "").trim() ? { uid: s.uid, v: String(s.description).trim() } : null;
  }

  _defEmoji(name) {
    const f = this._favs.find((x) => norm(x.summary) === norm(name));
    return this._emoji(name, f ? this._catOf(f) : "Sonstiges");
  }

  _sym(name, cat, cls) {
    const c = this._customSym(name);
    return efcSymHtml(c ? c.v : this._emoji(name, cat), cls);
  }

  _renderSymEd() {
    const box = this.shadowRoot.getElementById("symed");
    if (!this._symFor) { box.innerHTML = ""; return; }
    if (box.dataset.for === this._symFor && box.innerHTML) return;   // offen lassen, Eingabe nicht überschreiben
    box.dataset.for = this._symFor;
    const name = this._symFor;
    const cur = this._customSym(name);
    const missing = !this._c.symbols || !this._hass || !this._hass.states[this._c.symbols];
    box.innerHTML = `<div class="ph"><ha-icon icon="mdi:emoticon-outline"></ha-icon><span>Symbol für „${esc(name)}“</span><span class="sp"></span><button class="link" data-act="symclose">Schließen</button></div>
      <div class="symrow"><div class="symprev raised" id="symprev">${efcSymHtml(this._pick || (cur ? cur.v : this._defEmoji(name)), "emo")}</div>
        <input id="symin" class="inset" value="${esc(cur && !efcIsImg(cur.v) ? cur.v : "")}" placeholder="${cur && efcIsImg(cur.v) ? "Eigenes Bild – Suchbegriff oder Emoji" : "Suchbegriff, Emoji oder mdi:…"}" autocomplete="off" enterkeyhint="search" aria-label="Symbol oder Suchbegriff">
        <button class="btn raised" data-act="symsearch" title="Online suchen" aria-label="Online suchen"><ha-icon icon="mdi:magnify"></ha-icon></button></div>
      <div id="symres"></div>
      <div class="hint">Schlagwort eintippen – passende animierte und farbige Icons aus dem Internet erscheinen oben, antippen und <b>Speichern</b>. Alternativ ein Emoji, ein Home-Assistant-Symbol wie <b>mdi:paper-roll</b>, ein Bild-Link oder <b>Bild hochladen</b>. Gilt auf allen Geräten.${missing ? ` <b style="color:var(--warn)">Liste ${esc(this._c.symbols || "symbols")} fehlt.</b>` : ""}</div>
      <div class="sugg">${EFC_SYM_SUGGEST.map((e) => `<button class="chip" data-act="symq" data-v="${e}">${e}</button>`).join("")}</div>
      <div class="symact"><button class="chip sm" data-act="symupload"${this._uploading ? " disabled" : ""}><ha-icon icon="mdi:image-plus-outline"></ha-icon>${this._uploading ? "Lädt hoch …" : "Bild hochladen"}</button>${cur ? `<button class="chip sm" data-act="symreset"><ha-icon icon="mdi:backup-restore"></ha-icon>Standard</button>` : ""}<button class="chip sm sel" data-act="symsave"><ha-icon icon="mdi:check"></ha-icon>Speichern</button></div>`;
    this._renderSearch();
  }

  _updPrev(val) {
    const p = this.shadowRoot && this.shadowRoot.getElementById("symprev");
    if (!p || !this._symFor) return;
    const c = this._customSym(this._symFor);
    const keepImg = c && efcIsImg(c.v) ? c.v : null;
    const v = this._pick || (val && !efcIsWord(val) ? val : "") || (c ? (keepImg || c.v) : "") || this._defEmoji(this._symFor);
    p.innerHTML = efcSymHtml(v, "emo");
  }

  _setPick(url) {
    this._pick = url || null;
    const root = this.shadowRoot;
    if (!root) return;
    root.querySelectorAll(".sri").forEach((b) => b.classList.toggle("sel", !!url && b.dataset.v === url));
    const inp = root.getElementById("symin");
    this._updPrev(inp ? inp.value : "");
  }

  async _search(q, force) {
    q = String(q || "").trim();
    if (q.length < 2 || !this._symFor) return;
    if (!force && this._sr && this._sr.q.toLowerCase() === q.toLowerCase()) return;
    const seq = (this._srSeq = (this._srSeq || 0) + 1);
    this._sr = { q, loading: true, res: {} };
    this._renderSearch();
    let out;
    try { out = await efcSearchOnline(q); } catch (e) { out = { res: {}, err: true }; }
    if (seq !== this._srSeq || !this._symFor) return;
    this._sr = { q, loading: false, res: out.res, err: out.err };
    this._renderSearch();
    if (this._photos) this._loadPhotos();
  }

  async _loadPhotos() {
    const s = this._sr;
    if (!s || s.loading || s.photosLoading || s.res.prod) return;
    const seq = this._srSeq;
    s.photosLoading = true; this._renderSearch();
    let out;
    try { out = await efcSearchPhotos(s.q); } catch (e) { out = { prod: [], photo: [] }; }
    if (seq !== this._srSeq || this._sr !== s) return;
    s.photosLoading = false; s.res.prod = out.prod; s.res.photo = out.photo;
    this._renderSearch();
  }

  _renderSearch() {
    const box = this.shadowRoot && this.shadowRoot.getElementById("symres");
    if (!box) return;
    const s = this._sr;
    if (!s) { box.innerHTML = ""; return; }
    if (s.loading) { box.innerHTML = `<div class="srh msg">Suche nach „${esc(s.q)}“ …</div>`; return; }
    const sec = (label, arr) => (arr && arr.length
      ? `<div class="srh">${label}</div><div class="srg">${arr.map((r) => `<button class="sri${this._pick === r.url ? " sel" : ""}" data-act="sympick" data-v="${esc(r.url)}" title="${esc(r.title || "")}"><img src="${esc(r.url)}" alt="" loading="lazy" referrerpolicy="no-referrer"></button>`).join("")}</div>`
      : "");
    let html = sec("Animiert", s.res.anim) + sec("Symbole", s.res.icons);
    if (!html) html = `<div class="srh msg">${s.err ? "Die Onlinesuche ist gerade nicht erreichbar." : `Keine Symbole für „${esc(s.q)}“ – anderes Schlagwort versuchen (auch auf Englisch).`}</div>`;
    if (this._photos) {
      html += s.photosLoading ? `<div class="srh msg">Fotos werden gesucht …</div>` : (sec("Produkte", s.res.prod) + sec("Fotos", s.res.photo));
      if (s.res.prod && !s.photosLoading && !(s.res.prod.length || s.res.photo.length)) html += `<div class="srh msg">Keine Fotos gefunden.</div>`;
    }
    html += `<div class="srtog"><button class="chip sm${this._photos ? " sel" : ""}" data-act="symphotos"><ha-icon icon="mdi:image-multiple-outline"></ha-icon>${this._photos ? "Fotos ausblenden" : "Auch Fotos & Produkte zeigen"}</button></div>`;
    box.innerHTML = html;
  }

  async _uploadSym(name, file) {
    if (!/^image\//.test(file.type || "")) { this._toast("Bitte eine Bilddatei wählen."); return; }
    if (file.size > 10 * 1024 * 1024) { this._toast("Das Bild ist zu groß (max. 10 MB)."); return; }
    this._uploading = true; this._rerenderSymEd();
    try {
      const fd = new FormData();
      fd.append("file", file, file.name || "symbol.jpg");
      const res = await this._hass.fetchWithAuth("/api/image/upload", { method: "POST", body: fd });
      if (!res.ok) throw new Error(res.status === 401 || res.status === 403 ? "keine Berechtigung" : `HTTP ${res.status}`);
      const j = await res.json();
      if (!j || !j.id) throw new Error("keine Bild-ID erhalten");
      const url = `/api/image/serve/${j.id}/256x256`;
      this._uploading = false;
      if (this._symFor === name) this._symFor = null;
      this._renderDyn();
      await this._saveSym(name, url);
      this._toast(`Bild für „${name}“ gespeichert.`);
    } catch (err) {
      this._uploading = false; this._rerenderSymEd();
      this._toast(`Hochladen fehlgeschlagen: ${(err && err.message) || err}`);
    }
  }

  _rerenderSymEd() {
    const box = this.shadowRoot && this.shadowRoot.getElementById("symed");
    if (!box) return;
    const inp = this.shadowRoot.getElementById("symin");
    const keep = inp ? inp.value : null;
    box.dataset.for = "";
    this._renderSymEd();
    const n = this.shadowRoot.getElementById("symin");
    if (n && keep) { n.value = keep; n.dispatchEvent(new Event("input", { bubbles: true })); }
  }

  async _dropUpload(v) {
    const m = String(v || "").match(/^\/api\/image\/serve\/([A-Za-z0-9]+)\//);
    if (!m) return;
    if (this._syms.some((x) => String(x.description || "").includes(`/api/image/serve/${m[1]}/`))) return;
    try { await this._hass.callWS({ type: "image/delete", image_id: m[1] }); } catch (e) { /* ignore */ }
  }

  _saveSym(name, v) {
    const cur = this._customSym(name);
    const ent = this._c.symbols;
    return this._guard(`sym:${norm(name)}`, async () => {
      const any = this._syms.find((x) => norm(x.summary) === norm(name));
      const old = any ? String(any.description || "").trim() : "";
      if (!v) {
        if (any) await this._call("todo", "remove_item", { item: [any.uid] }, ent);
        if (old) { this._syms = this._syms.filter((x) => x !== any); await this._dropUpload(old); }
        return;
      }
      if (any) await this._call("todo", "update_item", { item: any.uid, description: v }, ent);
      else await this._call("todo", "add_item", { item: name.trim(), description: v }, ent);
      if (old && old !== v) { this._syms = this._syms.map((x) => (x === any ? { ...x, description: v } : x)); await this._dropUpload(old); }
      if (!cur) this._toast(`Symbol für „${name}“ gespeichert.`);
    });
  }

  _setQty(uid, desc) {
    return this._guard(`qty:${uid}`, () => this._call("todo", "update_item", { item: uid, description: desc }, this._c.entity));
  }

  _toast(message) {
    this.dispatchEvent(new CustomEvent("hass-notification", { detail: { message }, bubbles: true, composed: true }));
  }

  async _call(domain, service, data, entityId) {
    return this._hass.callService(domain, service, data, entityId ? { entity_id: entityId } : undefined);
  }

  async _guard(key, fn) {
    if (this._busy.has(key)) return;
    this._busy.add(key);
    try { await fn(); } catch (err) {
      this._toast(`Fehler: ${(err && (err.message || err.code)) || err}`);
    } finally { this._busy.delete(key); }
  }

  async _addName(name, qty) {
    const n = norm(name);
    if (!n) return;
    const desc = qty && qty !== "1" ? qty : "";
    const open = this._openItems().find((i) => norm(i.summary) === n);
    if (open) {
      if (qty) await this._call("todo", "update_item", { item: open.uid, description: desc }, this._c.entity);
      return;
    }
    const old = this._doneItems().find((i) => norm(i.summary) === n);
    if (old) await this._call("todo", "update_item", { item: old.uid, status: "needs_action", description: desc }, this._c.entity);
    else await this._call("todo", "add_item", desc ? { item: name.trim(), description: desc } : { item: name.trim() }, this._c.entity);
  }

  _addTyped() {
    const inp = this.shadowRoot.getElementById("inp");
    let name = inp.value.trim();
    if (!name) return;
    let qty = null;
    const m = name.match(/^(\d+)\s*x?\s+(.+)$/i) || name.match(/^(\d+)x(\S.*)$/i);
    if (m) { qty = m[1]; name = m[2].trim(); }
    inp.value = "";
    const asFav = this._favMode;
    const cat = this._newCat || this._openCat || "Sonstiges";
    this._guard(`add:${norm(name)}`, async () => {
      await this._addName(name, qty);
      if (asFav) {
        const existing = this._favs.find((f) => norm(f.summary) === norm(name));
        if (existing) {
          if (this._catOf(existing) !== cat) await this._call("todo", "update_item", { item: existing.uid, description: cat }, this._c.favorites);
        } else {
          await this._call("todo", "add_item", { item: name, description: cat }, this._c.favorites);
        }
        this._toast(`„${name}“ als Favorit unter ${cat} gespeichert.`);
      }
    });
    if (asFav) { this._favMode = false; this._newCat = null; this._openCat = cat; this._renderDyn(); }
  }

  _act(act, d) {
    switch (act) {
      case "priceopen": return this._openPrice(d.name);
      case "priceclose": return this._closePrice();
      case "pricesearch": return this._lookupPrice();
      case "prmore": return this._lookupPrice(true);
      case "prtab": return this._selectPriceTab(d.source);
      case "pricechoose": return this._savePrice(d.code, d.kind);
      case "priceclear": return this._clearPrice();
      case "prreceipt": return this._recordReceiptPrice();
      case "prpackopen": return this._loadKauflandPackages();
      case "prpacksave": return this._saveKauflandPackage();
      case "prpackrevoke": return this._revokeKauflandPackage(d.code);
      case "priceempty": return this._savePrice("");
      case "bonopen": return this._openBon();
      case "bonclose": return this._closeBon();
      case "bonpick": return this._pickBon();
      case "bonconfirm": return this._confirmBon(d.fp);
      case "bondiscard": return this._discardBon(d.fp);
      case "bonscan": return this._scanBon(d.key);
      case "bonseries": return this._scanBon(d.fp, true);
      case "cat":
        // Tippen auf eine Kategorie klappt nur ihre Favoriten auf/zu – der Editor öffnet nur über „Kategorie bearbeiten“.
        this._catEd = null;
        this._openCat = this._openCat === d.cat ? null : d.cat; return this._renderDyn();
      case "cedopen": {
        if (!(this._edit && this._catsEditable) || !this._openCat) return undefined;
        const c = this._cats.find((x) => x.name === this._openCat);
        this._catEd = { orig: this._openCat, name: this._openCat, icon: c ? c.icon : "" };
        return this._renderDyn();
      }
      case "cedadd":
        this._catEd = { orig: null, name: "", icon: "mdi:tag-outline" };
        this._renderDyn();
        { const el = this.shadowRoot.getElementById("cedname"); if (el) el.focus(); }
        return undefined;
      case "cedclose":
        this._catEd = null; return this._renderDyn();
      case "cedicon": {
        const el = this.shadowRoot.getElementById("cedicon");
        if (el) { el.value = d.v; this._cedPreview(); }
        return undefined;
      }
      case "cedsave":
        return this._guard("cats", async () => {
          const ed = this._catEd;
          if (!ed) return;
          const { name, icon } = this._cedFields();
          if (!name) return this._toast("Bitte einen Namen eingeben.");
          if (name.length > 40) return this._toast("Der Name darf höchstens 40 Zeichen haben.");
          if (!EFC_CAT_ICON_RE.test(icon)) return this._toast("Das Symbol muss ein mdi:-Name sein, z. B. mdi:cheese.");
          if (ed.orig !== EFC_FALLBACK_CAT && norm(name) === norm(EFC_FALLBACK_CAT)) return this._toast("„Sonstiges“ ist reserviert.");
          if (this._cats.some((c) => c.name !== ed.orig && norm(c.name) === norm(name))) return this._toast(`Die Kategorie „${name}“ gibt es schon.`);
          const rest = this._cats.filter((c) => c.name !== EFC_FALLBACK_CAT);
          const fallback = this._cats.find((c) => c.name === EFC_FALLBACK_CAT);
          let list, info = {};
          if (ed.orig == null) list = [...rest, { name, icon, aliases: [] }, fallback];
          else {
            list = this._cats.map((c) => (c.name === ed.orig ? { ...c, name, icon } : c));
            if (ed.orig !== name && ed.orig !== EFC_FALLBACK_CAT) info = { renamed: { from: ed.orig, to: name } };
          }
          if (await this._saveCats(list, info)) {
            if (this._openCat === ed.orig || ed.orig == null) this._openCat = name;
            this._catEd = null;
            this._renderDyn();
          }
        });
      case "ceddel": {
        const ed = this._catEd;
        if (!ed || ed.orig == null || ed.orig === EFC_FALLBACK_CAT) return undefined;
        if (!ed.confirmDel) {
          this._cedSync(); ed.confirmDel = true; return this._renderDyn();
        }
        return this._guard("cats", async () => {
          const list = this._cats.filter((c) => c.name !== ed.orig);
          if (await this._saveCats(list, { removed: ed.orig })) {
            if (this._openCat === ed.orig) this._openCat = null;
            this._catEd = null;
            this._renderDyn();
          }
        });
      }
      case "cedup":
      case "ceddown":
        return this._guard("cats", async () => {
          const ed = this._catEd;
          if (!ed || ed.orig == null || ed.orig === EFC_FALLBACK_CAT) return;
          const i = this._cats.findIndex((c) => c.name === ed.orig);
          const j = act === "cedup" ? i - 1 : i + 1;
          if (i < 0 || j < 0 || j >= this._cats.length - 1) return;
          this._cedSync();
          const list = [...this._cats];
          [list[i], list[j]] = [list[j], list[i]];
          if (await this._saveCats(list)) { this._catEd.confirmDel = false; this._renderDyn(); }
        });
      case "qplus":
      case "qminus": {
        const it = this._items.find((x) => x.uid === d.uid);
        if (!it) return undefined;
        const q = this._qtyOf(it);
        const n = (q.n || 1) + (act === "qplus" ? 1 : -1);
        if (n < 1) return undefined;
        return this._setQty(d.uid, n === 1 ? "" : String(n));
      }
      case "qedit":
        this._editQty = d.uid; this._renderDyn();
        { const el = this.shadowRoot.getElementById("qin"); if (el) { el.focus(); el.select(); } }
        return undefined;
      case "qsave": {
        const el = this.shadowRoot.getElementById("qin");
        const val = el ? el.value.trim().replace(/^(\d+)\s*x$/i, "$1") : "";
        this._editQty = null; this._renderDyn();
        return this._setQty(d.uid, val === "1" ? "" : val);
      }
      case "sym":
        clearTimeout(this._srT); this._pick = null; this._sr = null; this._srSeq = (this._srSeq || 0) + 1;
        this._symFor = d.name; this.shadowRoot.getElementById("symed").dataset.for = ""; this._renderDyn();
        this._search(d.name);
        { const el = this.shadowRoot.getElementById("symed"); if (el && el.scrollIntoView) el.scrollIntoView({ block: "nearest", behavior: "smooth" }); }
        return undefined;
      case "symq": {
        const el = this.shadowRoot.getElementById("symin");
        if (el) { el.value = d.v; el.dispatchEvent(new Event("input", { bubbles: true })); }
        return undefined;
      }
      case "symphotos":
        this._photos = !this._photos;
        try { window.localStorage.setItem("einkauf-flex-sym-photos", this._photos ? "1" : "0"); } catch (e) { /* ignore */ }
        this._renderSearch();
        if (this._photos) this._loadPhotos();
        return undefined;
      case "sympick":
        return this._setPick(d.v);
      case "symsearch": {
        const el = this.shadowRoot.getElementById("symin");
        const v = el ? el.value.trim() : "";
        clearTimeout(this._srT);
        return this._search(efcIsWord(v) ? v : this._symFor, true);
      }
      case "symsave": {
        const el = this.shadowRoot.getElementById("symin");
        const name = this._symFor;
        const v = el ? el.value.trim() : "";
        if (!name) return undefined;
        if (this._pick) { const pk = this._pick; this._pick = null; this._symFor = null; this._renderDyn(); return this._saveSym(name, pk); }
        if (efcIsWord(v)) { clearTimeout(this._srT); this._search(v); return this._toast("Bitte ein Bild aus den Treffern antippen."); }
        { const c = this._customSym(name); if (!v && c && efcIsImg(c.v)) { this._symFor = null; return this._renderDyn(); } }
        if (/^[a-z]+:/i.test(v) && !/^(https?:|mdi:)/i.test(v)) return this._toast("Nur Emoji, mdi:… oder https://-Links sind erlaubt.");
        this._symFor = null; this._renderDyn();
        return this._saveSym(name, v);
      }
      case "symreset": {
        const name = this._symFor; this._symFor = null; this._renderDyn();
        return this._saveSym(name, "");
      }
      case "symupload": {
        if (this._uploading) return undefined;
        this._upFor = this._symFor;
        const fi = this.shadowRoot.getElementById("symfile");
        if (fi) fi.click();
        return undefined;
      }
      case "symclose":
        this._symFor = null; return this._renderDyn();
      case "togglefav":
        this._favCollapsed = !this._favCollapsed;
        if (this._favCollapsed) { this._edit = false; this._catEd = null; }
        try { window.localStorage.setItem("einkauf-flex-favs-collapsed", this._favCollapsed ? "1" : "0"); } catch (e) { /* ignore */ }
        return this._renderDyn();
      case "closecat":
        this._openCat = null; this._catEd = null; return this._renderDyn();
      case "newcat":
        this._newCat = d.cat; this._renderDyn();
        return this.shadowRoot.getElementById("inp").focus();
      case "fav":
        return this._guard(`fav:${norm(d.name)}`, async () => {
          const onList = this._openItems().find((i) => norm(i.summary) === norm(d.name));
          if (onList) await this._call("todo", "remove_item", { item: [onList.uid] }, this._c.entity);
          else await this._addName(d.name);
        });
      case "delfav":
        return this._guard(`delfav:${d.uid}`, () => this._call("todo", "remove_item", { item: [d.uid] }, this._c.favorites));
      case "check":
        return this._guard(`item:${d.uid}`, () => this._call("todo", "update_item", { item: d.uid, status: "completed" }, this._c.entity));
      case "undo":
        return this._guard(`item:${d.uid}`, () => this._call("todo", "update_item", { item: d.uid, status: "needs_action" }, this._c.entity));
      case "cleardone":
        return this._guard("cleardone", () => this._call("todo", "remove_completed_items", {}, this._c.entity));
      case "toggledone":
        this._showDone = !this._showDone; return this._renderDyn();
      case "edit":
        this._edit = !this._edit; this._catEd = null; return this._renderDyn();
      case "star":
        this._favMode = !this._favMode; if (!this._favMode) this._newCat = null; this._renderDyn();
        return this.shadowRoot.getElementById("inp").focus();
      case "print":
        if (!this._openItems().length) return this._toast("Die Liste ist leer.");
        return this._guard("print", () => this._printAndArchive());
      case "archtoggle":
        this._archOpen = !this._archOpen;
        try { window.localStorage.setItem("einkauf-flex-archive-open", this._archOpen ? "1" : "0"); } catch (e) { /* ignore */ }
        return this._renderDyn();
      case "archexp":
        this._archExp = this._archExp === d.id ? null : d.id; return this._renderDyn();
      case "archrestore":
        return this._guard("archrestore", async () => {
          const l = (this._archive || []).find((x) => x.id === d.id);
          if (!l) return;
          for (const it of l.items || []) await this._addName(it.summary, it.description || null);
          this._toast(`${(l.items || []).length} Artikel wieder auf der Liste.`);
        });
      default:
        return undefined;
    }
  }
}

if (!customElements.get("einkauf-flex-card")) customElements.define("einkauf-flex-card", EinkaufFlexCard);
window.customCards = window.customCards || [];
if (!window.customCards.some((c) => c.type === "einkauf-flex-card")) {
  window.customCards.push({ type: "einkauf-flex-card", name: "Einkauf Flex", description: `Eine Einkaufsliste mit Favoriten in Kategorien (v${EFC_VERSION})` });
}
