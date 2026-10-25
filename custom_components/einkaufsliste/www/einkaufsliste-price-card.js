/* Einkaufsliste inline price card: read todo items, show verified sensor prices. */
class EinkaufslistePriceCard extends HTMLElement {
  setConfig(config) {
    if (!config.todo_entity || !config.todo_entity.startsWith("todo.")) throw Error("todo_entity erforderlich");
    this._config = config;
    this._items = [];
    this._loading = false;
    this._lastTodo = 0;
    this._build();
  }
  getCardSize() { return 5; }
  connectedCallback() { if (this._hass) this._refresh(); }
  set hass(hass) {
    this._hass = hass;
    if (!this._config) return;
    if (!this._root) this._build();
    const now = Date.now();
    if (!this._loading && now - this._lastTodo > 60000) this._refresh();
    this._render();
  }
  _build() {
    if (this._root) return;
    this._root = this.attachShadow({mode:"open"});
    this._root.innerHTML = `<style>
      :host{display:block;color:var(--primary-text-color)}
      ha-card{padding:16px;display:block}
      header{display:flex;justify-content:space-between;align-items:center;gap:12px;margin-bottom:12px}
      h2{font-size:20px;font-weight:500;margin:0}
      button,select{background:var(--card-background-color);color:var(--primary-text-color);border:1px solid var(--divider-color);border-radius:8px;padding:8px;cursor:pointer}
      .line{display:flex;align-items:center;gap:12px;border-top:1px solid var(--divider-color);padding:12px 0}
      .line input{width:18px;height:18px;cursor:pointer}
      .label{flex:1;overflow-wrap:anywhere}
      .price{text-align:right;white-space:nowrap}
      small{display:block;color:var(--secondary-text-color);font-size:12px}
      .empty{padding:16px 0;color:var(--secondary-text-color)}
      .note{font-size:12px;color:var(--secondary-text-color);margin-top:8px}
    </style>
    <ha-card><header><h2>Einkaufsliste · Preise</h2><button id="reload" aria-label="Aktualisieren">⟳</button></header>
    <div id="selector"></div><div id="items"></div>
    <div class="note">Preise nur bei bestätigter Quelle · Unbekannt bleibt unbekannt</div></ha-card>`;
    this._root.getElementById("reload").addEventListener("click",()=>this._refresh(true));
  }
  async _refresh(force=false) {
    if (!this._hass || this._loading) return;
    this._loading=true;
    this._lastTodo=Date.now();
    try {
      const response=await this._hass.callWS({
        type:"call_service",domain:"todo",service:"get_items",
        service_data:{entity_id:this._config.todo_entity},
        return_response:true
      });
      const body=response?.response || response;
      this._items=body?.[this._config.todo_entity]?.items || [];
      this._error=null;
    } catch(error) {
      this._error="Einkaufsliste kann nicht gelesen werden";
    } finally {
      this._loading=false;this._render();
    }
  }
  _render() {
    if (!this._root || !this._hass) return;
    const el=this._root.getElementById("items");
    if (!el) return;
    el.replaceChildren();
    if (this._error) {const d=document.createElement("div");d.className="empty";d.textContent=this._error;el.append(d);return;}
    const sensor=this._hass.states[this._config.price_sensor||""] ||
      Object.values(this._hass.states).find(state =>
        state.entity_id.startsWith("sensor.") &&
        state.attributes?.todo_entity===this._config.todo_entity &&
        Array.isArray(state.attributes?.items));
    const priced=sensor?.attributes?.items || [];
    const matched = new Map();
    for(const p of priced) if(!matched.has(p.name))matched.set(p.name,p);
    const todo=this._items.filter(x=>x.status!=="completed");
    if(!todo.length){const e=document.createElement("div");e.className="empty";e.textContent=this._loading?"Lade…":"Keine offenen Produkte";el.append(e);return;}
    for(const item of todo){
      const row=document.createElement("div");row.className="line";
      const check=document.createElement("input");check.type="checkbox";
      check.setAttribute("aria-label",item.summary+" erledigen");
      check.addEventListener("change",async()=>{
        check.disabled=true;
        try {
          await this._hass.callService("todo","update_item",{
            entity_id:this._config.todo_entity,item:item.uid,status:"completed"
          });
          await this._refresh(true);
        } catch(_err){check.checked=false;check.disabled=false;}
      });
      const label=document.createElement("div");label.className="label";label.textContent=item.summary;
      const info=document.createElement("div");info.className="price";
      const p=matched.get(item.summary);
      const val=document.createElement("strong");
      val.textContent=p?.status==="priced" ? Number(p.price_eur).toLocaleString("de-DE",{style:"currency",currency:"EUR"}) : "–";
      const details=document.createElement("small");
      const promo = p?.price_origin==="parsebot_store_promotion";
      const promoDate = /^\d{4}-\d{2}-\d{2}$/.test(p?.valid_to||"")
        ? p.valid_to.slice(8,10)+"."+p.valid_to.slice(5,7)+"."
        : "";
      details.textContent=p?.status==="priced" ? (promo
        ? "Kaufland · Aktion"+(promoDate?" bis "+promoDate:"")+" · Parse.bot"
        : p.price_origin==="crowdsourced_observation" ? p.market+" · gemeldet"
        : p.price_origin==="dm_official_catalogue" ? "dm · online" : p.market) :
        p?.status==="ambiguous" ? "Variante klären" :
        p?.status==="no_price" ? (p?.price_reason==="no_confirmed_source" ? "EAN oder Preisfeed fehlt"
          : p?.price_reason==="no_kaufland_link" ? "Kaufland-Produkt auswählen"
          : "Kein bestätigter Preis") :
        p?.status==="incomparable" ? "Preise nicht vergleichbar" :
        p?.status==="unknown" ? "Produkt nicht erkannt" : "Preis unbekannt";
      info.append(val,details);
      if (promo) {
        const quantity=document.createElement("small");
        quantity.textContent=p.price_unit_label||"";
        info.append(quantity);
      }
      // A suggestion never assigns a price without an explicit selection.
      if (p?.status==="no_price" && p.variant_id
          && Array.isArray(p.kaufland_candidates)
          && p.kaufland_candidates.length && sensor?.attributes?.entry_id) {
        const offerSelect=document.createElement("select");
        offerSelect.setAttribute("aria-label", "Kaufland-Angebot für "+item.summary);
        const first=document.createElement("option");
        first.value="";first.textContent="Kaufland-Angebot wählen";
        offerSelect.append(first);
        for (const offer of p.kaufland_candidates) {
          const option=document.createElement("option");
          option.value=offer.article_no;
          option.textContent=offer.article_name+" · "+
            Number(offer.price_eur).toLocaleString("de-DE",{
              style:"currency",currency:"EUR"
            })+" · "+offer.unit;
          offerSelect.append(option);
        }
        offerSelect.addEventListener("change",async()=>{
          if(!offerSelect.value)return;
          offerSelect.disabled=true;
          try {
            await this._hass.callService("einkaufsliste","link_kaufland_offer",{
              entry_id:sensor.attributes.entry_id,
              variant_id:p.variant_id,article_no:offerSelect.value
            });
            this._lastTodo=0;
            await this._refresh(true);
          } catch(_error) {
            details.textContent="Kaufland-Zuordnung fehlgeschlagen";
            offerSelect.disabled=false;
          }
        });
        info.append(offerSelect);
      }
      if (p?.status==="ambiguous" && Array.isArray(p.candidate_labels) &&
          sensor?.attributes?.entry_id) {
        const selector=document.createElement("select");
        selector.setAttribute("aria-label", "Variante für " + item.summary);
        const prompt=document.createElement("option");
        prompt.value="";prompt.textContent="Variante wählen";selector.append(prompt);
        for (const candidate of p.candidate_labels) {
          const option=document.createElement("option");
          option.value=candidate.id;
          option.textContent=candidate.name;
          selector.append(option);
        }
        selector.addEventListener("change",async()=>{
          if(!selector.value)return;
          selector.disabled=true;
          try {
            await this._hass.callService("einkaufsliste","choose_variant",{
              entry_id:sensor.attributes.entry_id,
              product:item.summary,variant_id:selector.value
            });
            this._lastTodo=0;
            await this._refresh(true);
          } catch (_error) {
            details.textContent="Auswahl konnte nicht gespeichert werden";
            selector.disabled=false;
          }
        });
        info.append(selector);
      }
      row.append(check,label,info);el.append(row);
    }
  }
}
if(!customElements.get("einkaufsliste-price-card"))customElements.define("einkaufsliste-price-card",EinkaufslistePriceCard);
window.customCards=window.customCards||[];
if(!window.customCards.some(c=>c.type==="einkaufsliste-price-card"))
 window.customCards.push({type:"einkaufsliste-price-card",name:"Einkaufsliste mit Einzelpreisen",description:"Produkt und geprüfter Preis nebeneinander"});
