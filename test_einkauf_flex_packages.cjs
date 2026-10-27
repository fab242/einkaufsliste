"use strict";
// Frontend contract: explicit package confirmation/revocation with no real HA.
const assert = require("node:assert/strict");
const fs = require("node:fs");
const vm = require("node:vm");
const path = require("node:path");
const source = fs.readFileSync(path.join(__dirname,
  "custom_components/einkaufsliste/www/einkauf-flex-card.js"), "utf8");
const elements = new Map();
vm.runInNewContext(source, {
  HTMLElement: class {},
  customElements: {get: n => elements.get(n),define: (n, cls) => elements.set(n,cls)},
  window:{customCards:[]},console,setTimeout,clearTimeout
}, {filename:"einkauf-flex-card.js"});

const EAN = "4066447319637";
function makeCard() {
  const C = elements.get("einkauf-flex-card");
  const card = new C();
  const body = {innerHTML:""},shade = {hidden:false};
  const fields = {
    prbody:body,prshade:shade,
    prpackean:{value:EAN},prpackvariant:{value:"coffee.ground"},
    prpackquantity:{value:"500"},prpackunit:{value:"g"},
    prpackconfirmed:{checked:false},
  };
  card.shadowRoot = {getElementById: id => fields[id] || null};
  card._priceName = "Kaffee";
  card._priceMarket = "kaufland";
  card._priceEntry = "only-test-entry";
  card._priceTab = "catalog";
  card._priceResults = [];
  card._priceQuery = "Kaffee";
  card._priceHasMore = false;
  card._priceError = "";
  card._priceLoading = false;
  card._priceRows = new Map([["kaffee",{selected_market:"kaufland",
      selected_product_code:EAN,selected_article_name:"Kaffee 500g"}]]);
  card._pricePackageData = null;
  card._pricePackageOpen = false;
  card._pricePackageLoading = false;
  card._pricePackageError = "";
  card._pricePackageNotice = "";
  card._pricePackageBusy = false;
  card._toast = () => {};
  return {card,body,shade,fields};
}

async function run() {
  const fixture = makeCard();
  const {card,body,fields} = fixture;
  card._drawPriceDialog();
  assert.match(body.innerHTML,/prpackopen/);
  assert.doesNotMatch(body.innerHTML,/prpacksave/);
  const requests=[];
  const variants=[{variant_id:"coffee.ground",name:"Gemahlener Kaffee"},
    {variant_id:"coffee.beans",name:"Kaffeebohnen"}];
  let confirmed=[];
  card._hass={
    callWS:async message=>{
      requests.push(message);
      if(message.service==="list_kaufland_packages")
        return {response:{variants,confirmed}};
      throw Error("unexpected read");
    },
    callService:async (domain,service,args)=>{
      requests.push({domain,service,args});
      if(service==="confirm_kaufland_package") {
        confirmed=[{product_code:args.product_code,variant_id:args.variant_id,
          pack_quantity:args.pack_quantity,pack_unit:args.pack_unit}];
      } else if(service==="revoke_kaufland_package") {
        confirmed=[];
      } else throw Error("unexpected write");
    }
  };
  await card._act("prpackopen",{});
  assert.equal(requests[0].service,"list_kaufland_packages");
  assert.equal(requests[0].service_data.entry_id,"only-test-entry");
  assert.match(body.innerHTML,/Packungsmenge/);
  assert.match(body.innerHTML,/prpackconfirmed/);
  const before=requests.length;
  await card._act("prpacksave",{});
  assert.equal(requests.length,before,"not checking checkbox must not write");
  assert.match(body.innerHTML,/ausdrückliche Bestätigung/);

  // Simulate user checking the replacement form after local validation feedback.
  fields.prpackconfirmed.checked=true;
  await card._act("prpacksave",{});
  const saved=requests.find(x=>x.service==="confirm_kaufland_package");
  assert.ok(saved);
  assert.equal(saved.args.entry_id,"only-test-entry");
  assert.equal(saved.args.product_code,EAN);
  assert.equal(saved.args.variant_id,"coffee.ground");
  assert.equal(saved.args.pack_quantity,500);
  assert.equal(saved.args.pack_unit,"g");
  assert.equal(saved.args.confirmed,true);
  assert.match(body.innerHTML,/prpackrevoke/);
  assert.match(body.innerHTML,/Gemahlener Kaffee/);

  await card._act("prpackrevoke",{code:EAN});
  const revoked=requests.find(x=>x.service==="revoke_kaufland_package");
  assert.equal(revoked.args.product_code,EAN);
  assert.doesNotMatch(body.innerHTML,/data-act="prpackrevoke"/);

  const bad = makeCard();
  let writes=0;
  bad.card._pricePackageData={variants,confirmed:[]};
  bad.card._pricePackageOpen=true;
  bad.card._hass={callService:async()=>{writes++;}};
  bad.fields.prpackconfirmed.checked=true;
  bad.fields.prpackean.value="4066447319638";
  await bad.card._act("prpacksave",{});
  assert.equal(writes,0,"wrong EAN check digit rejected");
  assert.match(bad.body.innerHTML,/EAN, Variante/);
  bad.fields.prpackean.value=EAN;
  bad.fields.prpackquantity.value="500.5";
  await bad.card._act("prpacksave",{});
  assert.equal(writes,0,"fractional pack rejected");

  const dm = makeCard();
  dm.card._priceMarket="dm";
  dm.card._drawPriceDialog();
  assert.doesNotMatch(dm.body.innerHTML,/prpackopen/);
  assert.match(source,/case "pricechoose": return this\._savePrice/);
  assert.match(source,/case "prreceipt": return this\._recordReceiptPrice/);
  console.log("Einkauf Flex: package confirmation, consent and revoke passed");
}
run().catch(e=>{console.error(e);process.exitCode=1;});
