"use strict";
const actualGroups={"2011":"AXA SA sitzt in Paris","2012":"Allianz SE sitzt in München"};
const compactNumber=new Intl.NumberFormat("de-DE",{maximumFractionDigits:2});
const percentNumber=new Intl.NumberFormat("de-DE",{maximumFractionDigits:1});
function signValue(v){return (v>0?"+":v<0?"−":"")+compactNumber.format(Math.abs(v)/10000);}
function share(actor,record){
 const v=record.marketPremium;
 return v>0?100*record.firms[actor].totals.premium/v:null;
}
function shareSentence(actor,record,company){
 const v=share(actor,record);
 return v===null?company+" hat keinen berechenbaren Beitragsanteil.":company+" hält in der Referenz "+percentNumber.format(v)+" % der Kfz-Beiträge im Modellmarkt.";
}
function difference(a,b){return a.map((v,i)=>v-b[i]);}
function createInsights({company,rival,choice,ours,theirs,get}){
 const ref0=get(0,0),ref1=get(0,1),c0=get(choice,0),c1=get(choice,1),p0=get(1,0),p1=get(1,1);
 const metric=(record,id,key)=>record.firms[id].totals[key];
 const swing=(last,first,id,key)=>metric(last,id,key)-metric(first,id,key);
 const column=(record,id,i)=>record.series[id].map(r=>r[i]);
 const e0=swing(p0,ref0,company,"profit"), e1=swing(p1,ref1,company,"profit");
 const rr0=swing(c0,ref0,rival,"profit"), rr1=swing(c1,ref1,rival,"profit");
 const ownDiff=swing(c0,ref0,company,"profit");
 const pc=swing(c0,ref0,company,"premium"), kc=swing(c0,ref0,company,"operating"), claims=swing(c0,ref0,company,"insurance");
 const measure=metric(c0,company,"measures"), refPremium=metric(ref0,company,"premium");
 const percent=n=>refPremium>0?percentNumber.format(100*n/refPremium)+" %":"n. b.";
 const unsigned=n=>compactNumber.format(n/10000);
 const best=v=>v===0?"Gleichstand":v>0?"Festpreis":"Abwarten";
 const cmp=(title,i)=>({title,lines:[[choice?"Unser Festpreis":"Unser Beschluss: Abwarten",column(c0,company,i)],["Referenz: Wir warten ab",column(ref0,company,i)]]});
 const recurring=r=>difference(column(r,company,1),column(r,company,3));
 const recurringDelta=kc-measure;
 const contribChange=share(company,c0)===null||share(company,ref0)===null?null:share(company,c0)-share(company,ref0);
 const shareDelta=contribChange===null?"n. b.":(contribChange>0?"+":"")+compactNumber.format(contribChange)+" Pp.";
 const rivalPlan=theirs+" wartet ab";
 const currentCase=choice?"Der Festpreis ":"Abwarten ";
 const verdict=best(e0)===best(e1)?(e0===0?"Beide Optionen sind beim Ergebnis gleich.":best(e0)+" erzielt bei beiden Rivalenreaktionen das höhere Ergebnis."):"Welche Option vorn liegt, hängt von "+theirs+"s Reaktion ab.";
 return [
  {title:"Gesamtwirkung für "+ours,metrics:[
   ["Eigenes Ergebnis",unsigned(metric(c0,company,"profit"))],
   ["Δ Ergebnis · "+rivalPlan,signValue(ownDiff)],
   ["Δ Ergebnis "+theirs+" · wartet",signValue(rr0)],
   ["Δ Ergebnis "+theirs+" · Festpreis",signValue(rr1)]],
   insight:shareSentence(company,ref0,ours)+" "+verdict,
   chart:cmp("Eigenes Ergebnis je Monat · Rivale wartet",2)},
  {title:"Was kostet die Entscheidung?",metrics:[
   ["Δ Kfz-Beiträge",signValue(pc)],
   ["Δ Betriebskosten",signValue(kc)],
   ["Darin: Maßnahmenbudget",unsigned(measure)],
   ["Δ Ergebnis / Referenzbeiträge",percent(ownDiff)]],
   insight:(measure>0?"Das Budget entspricht "+percent(measure)+" der eigenen Referenzbeiträge und steckt bereits in den Betriebskosten. ":"Abwarten bindet kein Maßnahmenbudget. ")+actualGroups[company]+"; der Konzernsitz ist kein Modellparameter.",
   chart:cmp("Betriebskosten je Monat · "+rivalPlan,1)},
  {title:"Tarifbereitstellung und Schalttermin",metrics:[
   ["Vorbereitung ab",choice?dateLabel(scenarioClock.decision):"—"],
   ["Bereit im Modell",choice?dateLabel(scenarioClock.ready):"—"],
   ["Tarif wirksam",choice?dateLabel(scenarioClock.effective):"—"],
   ["Gebuchtes Maßnahmenbudget",unsigned(measure)]],
   insight:(choice?"Der neue Tarif für "+ours+" ist im Planspiel vor dem Eintritt bereit. ":"Für "+ours+" ist keine Tarifumstellung vorgesehen. ")+"IT-Kosten, Testaufwand und technische Freigaberisiken sind nicht separat modelliert.",
   chart:{...cmp("Maßnahmenbudget je Monat · "+rivalPlan,3),eventLabel:"Juni · Tariftermin"}},
  {title:"Betriebliche Folgen",metrics:[
   ["Bestand vor Eintritt (Modelleinheiten)",unsigned(c0.firms[company].snapshot.quantity)],
   ["Δ Betriebskosten ohne Budget",signValue(recurringDelta)],
   ["Δ Schadenaufwand",signValue(claims)]],
   insight:currentCase+(recurringDelta===0?"ändert die Betriebskosten ohne Budget nicht. ":recurringDelta>0?"erhöht die Betriebskosten auch ohne Budget. ":"senkt die Betriebskosten ohne Budget. ")+"Personalbedarf und Bearbeitungszeit lassen sich daraus nicht ableiten.",
   chart:{title:"Betriebskosten ohne Maßnahmenbudget · "+rivalPlan,lines:[
    ["Unser Beschluss",recurring(c0)],["Wir warten ab",recurring(ref0)]]}},
  {title:"Vertrieb und Wettbewerb",metrics:[
   ["Δ Kfz-Beiträge · "+rivalPlan,signValue(pc)],
   ["Δ eigener Beitragsanteil",shareDelta],
   ["Festpreis: Δ Ergebnis · Rivale wartet",signValue(e0)],
   ["Festpreis: Δ Ergebnis · Rivale setzt",signValue(e1)]],
   insight:shareSentence(company,ref0,ours)+" "+verdict+" Rivalenreaktionen sind Annahmen.",
   chart:{title:"Festpreis statt Abwarten: eigener Ergebnisunterschied je Monat",lines:[
    [theirs+" wartet ab",difference(column(p0,company,2),column(ref0,company,2))],
    [theirs+" setzt Festpreis",difference(column(p1,company,2),column(ref1,company,2))]]}}
 ];
}
function renderSeries(chart){
 const title=document.getElementById("projection-chart-title");
 title.textContent=chart.title+" · Modellwährung";
 const host=document.getElementById("projection-graph"),legend=document.getElementById("projection-chart-key");
 host.replaceChildren();legend.replaceChildren();
 const svgNS="http://www.w3.org/2000/svg";
 const make=(key,attrs,value)=>{
  const e=document.createElementNS(svgNS,key);
  Object.entries(attrs).forEach(([k,v])=>e.setAttribute(k,String(v)));
  if(value!==undefined)e.textContent=value;
  return e;
 };
 const W=600,H=115,x0=40,x1=586,y0=15,y1=90;
 const values=chart.lines.flatMap(([,a])=>a).map(v=>v/10000);
 let lo=Math.min(0,...values),hi=Math.max(0,...values);
 if(lo===hi){lo=-1;hi=1;}
 const x=i=>x0+(x1-x0)*i/(chart.lines[0][1].length-1);
 const y=n=>y1-(y1-y0)*(n-lo)/(hi-lo);
 const svg=make("svg",{viewBox:"0 0 "+W+" "+H,role:"img","aria-label":chart.title+"; "+chart.lines.map(([name,arr])=>name+": "+arr.map(v=>compactNumber.format(v/10000)).join(", ")).join(". ")});
 const maxAbs=Math.max(Math.abs(lo),Math.abs(hi));
 const axis=new Intl.NumberFormat("de-DE",{maximumFractionDigits:maxAbs<0.1?4:maxAbs<1?3:1});
 for(const v of [...new Set([lo,0,hi])].sort((a,b)=>a-b).filter((v,i,a)=>v===0||!(a.includes(0)&&Math.abs(y(v)-y(0))<13))){
  const yy=y(v);
  svg.append(make("line",{x1:x0,y1:yy,x2:x1,y2:yy,class:"chart-grid"}),make("text",{x:x0-6,y:yy+4,"text-anchor":"end",class:"chart-label"},axis.format(v)));
 }
 const entryIndex=scenarioClock.effective-scenarioClock.first;
 svg.append(make("line",{x1:x(entryIndex),x2:x(entryIndex),y1:y0,y2:y1,class:"chart-event"}));
 for(const i of [0,entryIndex,chart.lines[0][1].length-1]){
  const label=i===entryIndex?(chart.eventLabel||"Juni · Eintritt"):dateLabel(scenarioClock.first+i);
  svg.append(make("text",{x:x(i),y:109,"text-anchor":i===0?"start":i===chart.lines[0][1].length-1?"end":"middle",class:"chart-label"},label));
 }
 chart.lines.forEach(([name,arr],i)=>{
  const key=i?"series-b":"series-a";
  const coords=arr.map((v,n)=>[x(n),y(v/10000)]);
  svg.append(make("polyline",{points:coords.map(c=>c.join(",")).join(" "),class:key}));
  if(i===0)for(const [cx,cy] of coords)svg.append(make("circle",{cx,cy,r:2.6,class:"series-dot"}));
  const tag=document.createElement("span");tag.className=key;tag.textContent=name;legend.append(tag);
 });
 host.append(svg);
}
