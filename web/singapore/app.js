/* Local private research viewer. All analysis values come from the saved pilot. */
"use strict";
const $ = (id) => document.getElementById(id);
const EMPTY = {type:"FeatureCollection",features:[]};
const number = (v, digits=0) => v == null ? "NoData" : Number(v).toLocaleString("en-US",{minimumFractionDigits:digits,maximumFractionDigits:digits});
const escapeHTML = (v) => String(v ?? "").replace(/[&<>"']/g, c => ({"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;","'":"&#39;"}[c]));
const state = {rp:1000,mode:"gust",layers:new Set(["hazard","grid","points","buildings","boundary","basemap"])};
let context, map, cells, pointData=EMPTY, footprints=EMPTY, selected=null, selectedData=null;
let baseLayerIds=[], footprintRequest=null, requestSequence=0, toastTimer, moveTimer;
const initialHash = new URLSearchParams(location.hash.slice(1));
if ([50,100,250,500,1000].includes(Number(initialHash.get("rp")))) state.rp=Number(initialHash.get("rp"));
if (initialHash.get("mode")==="screen") state.mode="screen";
if (initialHash.has("layers")) state.layers = new Set(initialHash.get("layers").split(",").filter(x=>["hazard","grid","points","buildings","boundary","basemap"].includes(x)));
if (innerWidth<=760) $("atlas").classList.add("panel-hidden");
$("panel-button").setAttribute("aria-expanded",String(!$("atlas").classList.contains("panel-hidden")));

async function getJSON(url, options={}) {
  const r=await fetch(url,options);
  if (!r.ok) throw new Error(`${r.status}: ${(await r.text()).slice(0,180)}`);
  return r.json();
}
function toast(message) {
  $("toast").textContent=message;$("toast").hidden=false;
  clearTimeout(toastTimer);toastTimer=setTimeout(()=>$("toast").hidden=true,3500);
}
function showStatus(message,error=false) {
  $("load-status").textContent=message;$("load-status").classList.toggle("error",error);
}
function writeHash() {
  if (!map) return;
  const c=map.getCenter();
  const p=new URLSearchParams({view:`${c.lat.toFixed(5)},${c.lng.toFixed(5)},${map.getZoom().toFixed(2)}`,rp:String(state.rp),mode:state.mode,layers:[...state.layers].join(",")});
  history.replaceState(null,"",`#${p}`);
  $("coordinates").textContent=`${c.lat.toFixed(4)}° N, ${c.lng.toFixed(4)}° E · z${map.getZoom().toFixed(1)}`;
}
function pointValueExpression() {
  const e=["match",["get","cell"]];
  context.cells.features.forEach(f=>e.push(f.properties.cell,f.properties[`v${state.rp}`]??-1));
  return [...e,-1];
}
function colour(value) {
  if (state.mode==="screen") return ["case",["<",value,0],"#aab2a8",[">=",value,80],"#b9563b","#759c84"];
  return ["case",["<",value,0],"#aab2a8",["interpolate",["linear"],value,0,"#d1e6d6",20,"#a9cdb5",40,"#dda85d",60,"#d87f4d",80,"#bd4c39",120,"#802f2a"]];
}
function updateSummary() {
  const s=context.summary.return_period_results.find(s=>s.return_period_years===state.rp);
  const n=context.summary.mapped_buildings;
  $("period-tag").textContent=`RP ${state.rp}`;
  $("gust-range").textContent=`${number(s.gust_min_kmh,2)}–${number(s.gust_max_kmh,2)}`;
  $("building-count").textContent=number(n);$("coverage").textContent=`${number(100*s.valid_buildings/n,1)}%`;
  $("below-count").textContent=number(s.valid_buildings-s.at_or_above_80_kmh_buildings);
  $("exposed-count").textContent=number(s.at_or_above_80_kmh_buildings);
  $("unknown-count").textContent=number(s.unknown_buildings);
  $("compact-summary").textContent=`${number(n)} buildings · ${number(s.gust_min_kmh,2)}–${number(s.gust_max_kmh,2)} km/h · ${number(s.unknown_buildings)} unknown`;
  $("inventory-status").textContent=`${number(n)} mapped buildings · 5 native cells · GAR15 / Overture 2026-10-21.0`;
  document.querySelectorAll("[data-rp]").forEach(b=>b.setAttribute("aria-pressed",String(Number(b.dataset.rp)===state.rp)));
  document.querySelectorAll("[data-mode]").forEach(b=>b.setAttribute("aria-pressed",String(b.dataset.mode===state.mode)));
  $("curve").innerHTML=context.summary.return_period_results.map(r=>`<button class="curve-row" data-return-level="${r.return_period_years}" aria-pressed="${r.return_period_years===state.rp}" aria-label="${r.return_period_years}-year return period, mean ${number(r.gust_mean_kmh,2)} kilometres per hour"><span class="curve-label">${r.return_period_years} yr</span><span class="curve-track"><span class="curve-range" style="left:${100*r.gust_min_kmh/80}%;width:${100*(r.gust_max_kmh-r.gust_min_kmh)/80}%"></span><span class="curve-dot" style="left:${100*r.gust_mean_kmh/80}%"></span></span><span class="curve-value">${number(r.gust_mean_kmh,2)}</span></button>`).join("")+"<div class='curve-axis'><span>0</span><span>40</span><span>80</span></div>";
  $("curve").querySelectorAll("button").forEach(b=>b.addEventListener("click",()=>setPeriod(Number(b.dataset.returnLevel))));
  updateLegend();
}
function updateLegend() {
  const fieldVisible=state.layers.has("hazard")||state.layers.has("points")||state.layers.has("buildings");
  $("legend").innerHTML=state.mode==="gust" ? `<div class="legend-title">${number(state.rp)}-year cyclone gust · km/h</div><div class="gradient"></div><div class="gradient-labels"><span>0</span><span>20</span><span>40</span><span>60</span><span>≥80</span></div>` : `<div class="legend-title">${number(state.rp)}-year gust intensity screen</div><div class="legend-bins"><span><i style="background:#759c84"></i>&lt;80 km/h</span><span><i style="background:#b9563b"></i>≥80 km/h</span></div>`;
  $("legend").innerHTML+=`<div class="legend-key"><i class="hatch"></i>NoData / unknown retained</div><div class="legend-bottom">${fieldVisible?"3-second gust at 10 m · native ~30 km grid.<br>Exposure screening; no damage probability estimated.":"Wind and building layers are hidden."}</div>`;
}
function setPeriod(rp) {
  state.rp=rp;updateSummary();updatePaint();renderSelection();writeHash();
}
function updatePaint() {
  if (!map?.getLayer("wind-fill")) return;
  const native=["coalesce",["get",`v${state.rp}`],-1];
  map.setPaintProperty("wind-fill","fill-color",colour(native));
  map.setFilter("wind-unknown",["<",native,0]);
  map.setPaintProperty("building-points","circle-color",colour(pointValueExpression()));
  map.setPaintProperty("building-footprints","fill-color",colour(pointValueExpression()));
}
function syncLayers() {
  if (!map?.getLayer("wind-fill")) return;
  const groups={hazard:["wind-fill","wind-unknown"],grid:["wind-lines"],points:["building-points"],buildings:["building-footprints","footprint-lines"],boundary:["study-outline"]};
  Object.entries(groups).forEach(([k,ids])=>ids.forEach(id=>map.setLayoutProperty(id,"visibility",state.layers.has(k)?"visible":"none")));
  baseLayerIds.forEach(id=>{if(map.getLayer(id))map.setLayoutProperty(id,"visibility",state.layers.has("basemap")?"visible":"none");});
  map.setPaintProperty("study-land","fill-opacity",state.layers.has("basemap")?0:1);
  updateLegend();
}
function installLayers() {
  if (map.getSource("wind")) return;
  baseLayerIds=map.getStyle().layers.map(l=>l.id).filter(id=>id!=="local-background");
  map.addSource("study",{type:"geojson",data:context.boundary});
  map.addLayer({id:"study-land",type:"fill",source:"study",paint:{"fill-color":"#f1f3e8","fill-opacity":0}});
  map.addSource("wind",{type:"geojson",data:context.cells});
  map.addLayer({id:"wind-fill",type:"fill",source:"wind",paint:{"fill-color":colour(["coalesce",["get",`v${state.rp}`],-1]),"fill-opacity":0.25}});
  const width=8, pixels=new Uint8Array(width*width*4);
  for(let y=0;y<width;y++)for(let x=0;x<width;x++){const i=(y*width+x)*4;pixels[i]=110;pixels[i+1]=119;pixels[i+2]=109;pixels[i+3]=(x+y)%8<2?150:0;}
  map.addImage("unknown-hatch",{width,height:width,data:pixels});
  map.addLayer({id:"wind-unknown",type:"fill",source:"wind",filter:["<",["coalesce",["get",`v${state.rp}`],-1],0],paint:{"fill-pattern":"unknown-hatch","fill-opacity":0.65}});
  map.addLayer({id:"wind-lines",type:"line",source:"wind",paint:{"line-color":"#9b865e","line-width":1,"line-opacity":0.65,"line-dasharray":[4,3]}});
  map.addLayer({id:"study-outline",type:"line",source:"study",paint:{"line-color":"#47694e","line-width":1.2,"line-opacity":0.8}});
  map.addSource("footprints",{type:"geojson",data:footprints,tolerance:0,buffer:64});
  map.addLayer({id:"building-footprints",type:"fill",source:"footprints",minzoom:13,paint:{"fill-color":colour(pointValueExpression()),"fill-opacity":0.65}});
  map.addLayer({id:"footprint-lines",type:"line",source:"footprints",minzoom:13,paint:{"line-color":"#5a6b54","line-width":["interpolate",["linear"],["zoom"],13,0.2,17,0.8],"line-opacity":0.55}});
  map.addSource("points",{type:"geojson",data:pointData,tolerance:0,buffer:32,maxzoom:18});
  map.addLayer({id:"building-points",type:"circle",source:"points",paint:{"circle-color":colour(pointValueExpression()),"circle-radius":["interpolate",["linear"],["zoom"],9,0.65,11,0.95,13,1.6,16,3.5],"circle-opacity":0.9,"circle-stroke-color":"#ffffff","circle-stroke-width":["interpolate",["linear"],["zoom"],12,0,16,0.5]}});
  map.addSource("selection",{type:"geojson",data:EMPTY});
  map.addLayer({id:"selection-fill",type:"fill",source:"selection",paint:{"fill-color":"#2e664f","fill-opacity":0.08}});
  map.addLayer({id:"selection-line",type:"line",source:"selection",paint:{"line-color":"#254c3c","line-width":2.4}});
  map.addLayer({id:"selection-point",type:"circle",source:"selection",filter:["==",["geometry-type"],"Point"],paint:{"circle-radius":7,"circle-color":"#f9f9f1","circle-stroke-color":"#315e48","circle-stroke-width":2}});
  syncLayers();updateFootprints();
}
async function updateFootprints() {
  if (!map?.getSource("footprints")) return;
  footprintRequest?.abort();
  const sequence=++requestSequence;
  if (!state.layers.has("buildings") || map.getZoom()<13) {
    footprints=EMPTY;map.getSource("footprints").setData(EMPTY);
    $("footprint-status").textContent=state.layers.has("buildings")?"Zoom 13+ to inspect original building footprints.":"Building footprint layer hidden.";
    return;
  }
  footprintRequest=new AbortController();
  const b=map.getBounds(), bounds=[b.getWest(),b.getSouth(),b.getEast(),b.getNorth()];
  $("footprint-status").textContent="Loading original footprints in this view…";
  try {
    const data=await getJSON(`/api/footprints?bbox=${bounds.join(",")}`,{signal:footprintRequest.signal});
    if(sequence!==requestSequence)return;
    footprints=data;map.getSource("footprints").setData(data);
    $("footprint-status").textContent=data.limited?`${number(data.matched)} footprints in view. Zoom in to display all; no sample shown.`:`${number(data.features.length)} original footprints in this view · no sampling`;
  } catch(e) {
    if(e.name!=="AbortError") {
      footprints=EMPTY;map.getSource("footprints").setData(EMPTY);
      $("footprint-status").textContent=`Footprints unavailable: ${e.message}`;
    }
  }
}
function periodTable(values) {
  return `<table class="record-table"><thead><tr><th>Return period</th><th>km/h gust</th><th>m/s gust</th></tr></thead><tbody>${context.periods.map(rp=>`<tr class="${rp===state.rp?"active":""}"><td>${rp} yr</td><td>${number(values[rp],5)}</td><td>${number(values[rp]==null?null:values[rp]/3.6,5)}</td></tr>`).join("")}</tbody></table>`;
}
function renderSelection() {
  if (!selected || !selectedData) return;
  const isBuilding=selected.kind==="building", d=selectedData;
  const props=isBuilding?cells.get(`r${d.record[`rp${state.rp}_source_row`]}c${d.record[`rp${state.rp}_source_col`]}`).properties:d.properties;
  const values=Object.fromEntries(context.periods.map(rp=>[rp,isBuilding?d.record[`rp${rp}_gust_kmh`]:props[`v${rp}`]]));
  const gust=values[state.rp], screening=gust==null?"NoData / unknown":gust>=80?"At or above 80 km/h":"Below 80 km/h";
  $("inspector-title").textContent=isBuilding?"Selected building":"Selected native cell";
  $("clear-button").hidden=false;$("export-button").hidden=false;
  $("inspector-body").innerHTML=`<span class="record-kind">${isBuilding?"OVERTURE BUILDING":"GAR15 ORIGINAL CELL"}</span><div class="record-id">${escapeHTML(isBuilding?d.record.id:props.cell)}</div>${isBuilding&&d.attributes.names?.primary?`<div>${escapeHTML(d.attributes.names.primary)}</div>`:""}<div class="record-wind">${number(gust,5)} <small>${gust==null?"":"km/h"}</small></div><div>${number(state.rp)}-year return level · ${screening}</div><div class="record-grid"><div><strong>${props.cell}</strong><span>Original source cell</span></div><div><strong>${number(props.buildings)}</strong><span>Selected points in cell</span></div>${isBuilding?`<div><strong>${number(d.record.boundary_clipped_footprint_m2,1)} m²</strong><span>Boundary-clipped footprint</span></div><div><strong>${d.record.latitude.toFixed(6)}, ${d.record.longitude.toFixed(6)}</strong><span>Representative latitude, longitude</span></div>`:""}</div>${periodTable(values)}<div class="scope-note">${isBuilding?"This building's representative point reads the original cell. Detailed geometry adds no wind-field resolution.":"Point count covers the selected Singapore stock only. The full original wind cell extends beyond the study boundary."}</div>`;
  const f=isBuilding?{type:"Feature",properties:{},geometry:d.geometry}:d;
  const features=[f];
  if(isBuilding)features.push({type:"Feature",properties:{},geometry:{type:"Point",coordinates:[d.record.longitude,d.record.latitude]}});
  map?.getSource("selection")?.setData({type:"FeatureCollection",features});
}
function openPanel() {
  $("atlas").classList.remove("panel-hidden","presentation");$("panel-button").setAttribute("aria-expanded","true");$("present-button").setAttribute("aria-pressed","false");map?.resize();
}
async function inspectFeature(event) {
  const enabled=["building-points","building-footprints","wind-fill"].filter(id=>map.getLayer(id)&&map.getLayoutProperty(id,"visibility")!=="none");
  const features=map.queryRenderedFeatures(event.point,{layers:enabled});
  const b=features.find(f=>f.layer.id!=="wind-fill"), cell=features.find(f=>f.layer.id==="wind-fill");
  if(!b&&!cell)return;
  if(b) {
    const index=Number(b.properties.i);selected={kind:"building",index};selectedData=null;
    try {
      const d=await getJSON(`/api/building/${index}`);
      if(selected?.kind!=="building"||selected.index!==index)return;
      selectedData=d;
    } catch(e) {toast(`Cannot inspect building: ${e.message}`);return;}
  } else {selected={kind:"cell",cell:cell.properties.cell};selectedData=cells.get(cell.properties.cell);}
  openPanel();renderSelection();
  $("inspector").scrollIntoView({block:"nearest",behavior:"smooth"});
}
function clearSelection() {
  selected=selectedData=null;map?.getSource("selection")?.setData(EMPTY);
  $("inspector-title").textContent="Inspect the source";$("inspector-body").textContent="Click a building point, footprint or native wind cell to inspect its original values.";
  $("clear-button").hidden=$("export-button").hidden=true;
}
function resetView() {
  if(!context||!map)return;
  const [w,s,e,n]=context.bounds, panel=!$("atlas").classList.contains("panel-hidden")&&innerWidth>760;
  map.setPadding({top:0,bottom:0,left:0,right:0});
  map.fitBounds([[w,s],[e,n]],{padding:{top:205,bottom:160,left:panel?370:40,right:55},retainPadding:false,duration:800,maxZoom:12});
  $("sidebar").scrollTo({top:0,behavior:"smooth"});
  $("place-select").value="";
}
function downloadBlob(blob, filename) {
  const a=document.createElement("a"), url=URL.createObjectURL(blob);a.href=url;a.download=filename;a.click();setTimeout(()=>URL.revokeObjectURL(url),1000);
}
document.querySelectorAll("[data-rp]").forEach(b=>b.addEventListener("click",()=>context&&setPeriod(Number(b.dataset.rp))));
document.querySelectorAll("[data-mode]").forEach(b=>b.addEventListener("click",()=>{state.mode=b.dataset.mode;if(context){updateSummary();updatePaint();writeHash();}}));
for(const layer of ["hazard","grid","points","buildings","boundary","basemap"]) {
  const input=$(`layer-${layer}`);input.checked=state.layers.has(layer);
  input.addEventListener("change",()=>{input.checked?state.layers.add(layer):state.layers.delete(layer);if(context){syncLayers();updateFootprints();writeHash();}});
}
$("panel-button").addEventListener("click",()=>{$("atlas").classList.toggle("panel-hidden");$("panel-button").setAttribute("aria-expanded",String(!$("atlas").classList.contains("panel-hidden")));map?.resize();});
$("present-button").addEventListener("click",()=>{const active=$("atlas").classList.toggle("presentation");$("present-button").setAttribute("aria-pressed",String(active));$("present-button").textContent=active?"Exit present":"Present";map?.resize();});
$("home-button").addEventListener("click",resetView);
$("place-select").addEventListener("change",e=>{
  const places={cbd:[103.8535,1.2893],tuas:[103.653,1.31],changi:[103.989,1.355],woodlands:[103.786,1.438],jurong:[103.744,1.333]};
  const center=places[e.target.value];if(!center||!map)return;
  map.setPadding({top:0,bottom:0,left:0,right:0});
  map.flyTo({center,zoom:14.7,padding:{left:innerWidth>760&&!$("atlas").classList.contains("panel-hidden")?334:0,top:0,right:0,bottom:0},retainPadding:false,duration:1000});
  if(innerWidth<=760){$("atlas").classList.add("panel-hidden");$("panel-button").setAttribute("aria-expanded","false");}
});
$("share-button").addEventListener("click",async()=>{writeHash();try{await navigator.clipboard.writeText(location.href);toast("Current map view copied.");}catch{toast("Copy the current browser URL to share this local view.");}});
for(const id of ["methods-button","rp-info"])$(id).addEventListener("click",()=>$("methods-dialog").showModal());
$("close-methods").addEventListener("click",()=>$("methods-dialog").close());
$("clear-button").addEventListener("click",clearSelection);
$("export-button").addEventListener("click",()=>{if(!selectedData)return;downloadBlob(new Blob([JSON.stringify({selected:selectedData,display_return_period:state.rp,wind_units:"km/h; 3-second gust at 10m",country_class_transfer:false,assignment_sha256:context.verification.assignment_sha256},null,2)],{type:"application/json"}),`singapore-cyclone-${selected.kind==="building"?selectedData.record.id:selected.cell}.json`);});
$("save-button").addEventListener("click",async()=>{
  if(!map||!context)return;
  try {
    map.triggerRepaint();await new Promise(resolve=>map.once("render",resolve));
    const source=map.getCanvas(), c=document.createElement("canvas");c.width=source.width;c.height=source.height+110;
    const g=c.getContext("2d");g.fillStyle="#fbfdf6";g.fillRect(0,0,c.width,c.height);g.drawImage(source,0,0);
    const s=context.summary.return_period_results.find(r=>r.return_period_years===state.rp);
    g.fillStyle="#2b4838";g.font="22px sans-serif";g.fillText(`Singapore | ${state.rp}-year tropical cyclone gust exposure`,22,source.height+33);
    g.font="13px sans-serif";g.fillText(`${number(s.gust_min_kmh,2)}–${number(s.gust_max_kmh,2)} km/h at ${number(context.summary.mapped_buildings)} selected building points; unknown ${number(s.unknown_buildings)}.`,22,source.height+59);
    g.font="11px sans-serif";g.fillStyle="#75856b";g.fillText("3-second gust at 10 m · native ~30 km grid · selected 2016 boundary · research screening, no damage probability",22,source.height+79);
    g.fillText("© UNDRR GAR15 / HDX · © Overture · geoBoundaries · © OpenStreetMap / OpenFreeMap / OpenMapTiles",22,source.height+98);
    c.toBlob(blob=>blob?downloadBlob(blob,`singapore-cyclone-rp${state.rp}.png`):toast("Map export unavailable."),"image/png");
  } catch(e){toast(`Map export unavailable: ${e.message}`);}
});
document.addEventListener("keydown",e=>{if(e.key==="Escape"&&$("atlas").classList.contains("presentation"))$("present-button").click();});

async function start() {
  context=await getJSON("/api/context");cells=new Map(context.cells.features.map(f=>[f.properties.cell,f]));updateSummary();
  const fallback={version:8,sources:{},layers:[{id:"local-background",type:"background",paint:{"background-color":"#dee7e1"}}]};
  let style=fallback;
  try {
    const online=await getJSON("https://tiles.openfreemap.org/styles/positron",{signal:AbortSignal.timeout(6000)});
    // Avoid contextual basemap building geometry masquerading as selected Overture.
    online.layers=online.layers.filter(l=>l["source-layer"]!=="building");
    style=online;
  } catch {toast("Street basemap offline. Frozen hazard and building layers remain available.");state.layers.delete("basemap");$("layer-basemap").checked=false;}
  let center=[103.841,1.347], zoom=11;
  const view=(initialHash.get("view")??"").split(",").map(Number);
  const validView=view.length===3&&view.every(Number.isFinite)&&view[0]>=0.6&&view[0]<=2.0&&view[1]>=103&&view[1]<=105&&view[2]>=8&&view[2]<=19;
  if(validView){center=[view[1],view[0]];zoom=view[2];}
  map=new maplibregl.Map({container:"map",style,center,zoom,minZoom:8,maxZoom:19,maxBounds:[[103.2,0.9],[104.5,1.85]],renderWorldCopies:false,attributionControl:false,preserveDrawingBuffer:true});
  map.addControl(new maplibregl.NavigationControl({showCompass:false}),"top-right");
  map.addControl(new maplibregl.ScaleControl({maxWidth:100,unit:"metric"}),"bottom-left");
  map.addControl(new maplibregl.AttributionControl({compact:true,customAttribution:'© UNDRR GAR15 / HDX · <a href="https://docs.overturemaps.org/attribution/" target="_blank">© Overture</a> · geoBoundaries'}),"bottom-right");
  map.on("load",()=>{installLayers();if(!validView)resetView();writeHash();});
  map.on("moveend",()=>{writeHash();clearTimeout(moveTimer);moveTimer=setTimeout(updateFootprints,140);});
  map.on("click",inspectFeature);
  map.on("mousemove",e=>{if(!map.getLayer("building-points"))return;const hits=map.queryRenderedFeatures(e.point,{layers:["building-points","building-footprints"]});map.getCanvas().style.cursor=hits.length?"pointer":"";});
  let baseErrorShown=false;
  map.on("error",e=>{if(e.error?.message&&!baseErrorShown){baseErrorShown=true;toast("Some basemap resources are unavailable. Local research layers remain independent.");}});
  showStatus("Loading all 232,804 building points…");
  pointData=await getJSON("/api/points");
  if(pointData.features.length!==context.summary.mapped_buildings)throw new Error("Point inventory does not reconcile with the saved pilot.");
  if(map.getSource("points"))map.getSource("points").setData(pointData);
  showStatus(`${number(pointData.features.length)} points · all loaded · no sampling. Click a building or grid cell.`);
}
start().catch(e=>{showStatus(`Map unavailable: ${e.message}`,true);console.error(e);});
