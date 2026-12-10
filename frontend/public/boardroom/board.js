"use strict";
const q=id=>document.getElementById(id);
const roleText={
 CEO:"CEO · Was muss die Preismaßnahme am Ergebnis verbessern, damit sie sich gegenüber Abwarten lohnt?",
 CFO:"CFO · Wie viel kostet der Festpreis je 100 Modell-Beitrags­einheiten, und was bleibt nach Kosten übrig?",
 CIO:"CIO · Können wir den Tarif in der Vorbereitungszeit sicher umstellen? Das Planspiel bewertet nicht das technische Freigaberisiko.",
 COO:"COO · Bleibt unser Bestand stabil? Welche zusätzlichen Wechsel müssten wir operativ bewältigen?",
 CSO:"CSO Vertrieb · Hält der Festpreis mehr Geschäft, oder geben wir nur beim Preis nach?"
};
const names={"2011":"AXA","2012":"Allianz"};
let role=null,committed=false,recommendation=null;
function makePlates(group,choose){
 return roleOrder.map(key=>{
  const button=document.createElement("button"),initial=document.createElement("b"),name=document.createElement("span");
  button.type="button";button.dataset.role=key;initial.textContent=key;
  button.append(initial,name);button.addEventListener("click",()=>choose(key));
  group.append(button);return button;
 });
}
const roles=makePlates(q("decision-plates"),key=>{
 role=key;q("role-text").textContent=roleText[role];update();
});
const reviewRoles=makePlates(q("review-plates"),key=>{
 slideIndex=roleOrder.indexOf(key);renderSlide();restoreScreen();
});
function renderRoster(){
 for(const button of [...roles,...reviewRoles]){
  const key=button.dataset.role;
  button.lastChild.textContent=roleLabels[key];
  button.setAttribute("aria-label",key+" · "+roleLabels[key]);
 }
}
const checked=()=>document.querySelector('input[name="strategy"]:checked');
const num=new Intl.NumberFormat("de-DE",{maximumFractionDigits:4});
function currentChoice(){
 const id=q("company").value;
 return{id,rival:id==="2011"?"2012":"2011",strategy:Number(checked()?.value)};
}
function update(){
 if(committed)return;
 const {id}=currentChoice();
 renderRoster(id);
 for(const b of roles)b.setAttribute("aria-pressed",String(b.dataset.role===role));
 const plan=pilot.plan.find(r=>String(r.id)===id);
 q("offer").textContent="Preis "+num.format(Number(plan.price))+" ab "+dateLabel(scenarioClock.effective)+"; einmaliges Budget "+num.format(Number(plan.cost))+" bei Beschluss: "+dateLabel(scenarioClock.decision)+" (Modellwährung).";
 q("commit").disabled=!role||!checked();
 const memo=q("recommendation-summary");
 memo.hidden=!recommendation;
 if(recommendation) memo.textContent="F1-Empfehlung: "+(recommendation.choice==="1"?"Festpreis vorbereiten. ":"Abwarten. ")+reasonText[recommendation.reason]+". Der Vorstand entscheidet separat.";
 q("decision-help").textContent=!role?"Wähle zuerst einen Sitz.":!checked()?"Wähle eine Strategie.":names[id]+" · "+role+" · bereit für den Beschluss.";
}
q("decision").addEventListener("change",update);
q("company").addEventListener("change",()=>{
 recommendation=null;q("office-form").reset();
 for(const x of document.querySelectorAll('input[name="strategy"]'))x.checked=false;
 update();
});
function officeStage(open){
 q("office").hidden=!open;
 q("decision-room").hidden=open;
 q("meeting-agenda").hidden=open;
 restoreScreen();
 q(open?"office-title":"open-office").focus({preventScroll:true});
}
q("open-office").addEventListener("click",()=>{
 const {id,rival}=currentChoice();
 const brief=officeBriefing(id,pilot);
 role="CSO";q("role-text").textContent=roleText[role];update();
 q("office-context").textContent=names[id]+" (Modell) · vor dem Januar-Beschluss";
 q("office-price").textContent="Im letzten Modellstand lag unser Preis bei "+brief.current+" MW. Zur Wahl steht ein Festpreis von "+brief.proposed+" MW ab Juni. Vorbereitung: einmalig "+brief.budget+" MW im Januar.";
 q("office-rival").textContent="Für "+names[rival]+" sind Abwarten und ein eigener Festpreis denkbare Reaktionen. Beides sind Annahmen, keine Informationen über seine Absicht.";
 const d=q("office-figures");d.replaceChildren();
 for(const [label,value] of brief.figures){
  const dt=document.createElement("dt"),dd=document.createElement("dd");
  dt.textContent=label;dd.textContent=value;d.append(dt,dd);
 }
 officeStage(true);
});
q("office-back").addEventListener("click",()=>officeStage(false));
q("office-form").addEventListener("submit",e=>{
 e.preventDefault();
 const form=new FormData(e.target);
 const choice=form.get("recommendation"),reason=form.get("reason");
 if(!["0","1"].includes(choice)||!Object.hasOwn(reasonText,reason))return;
 recommendation={choice,reason};
 officeStage(false);update();
 q("recommendation-summary").focus({preventScroll:true});
});
q("recommendation-summary").tabIndex=-1;
q("meeting-month").textContent="Vorstandssitzung: "+dateLabel(scenarioClock.decision)+".";
q("case-brief").textContent="Der Markteintritt wird für "+dateLabel(scenarioClock.effective)+
 " erwartet." +" Wir können abwarten oder heute einen Festpreis vorbereiten. Vorbereitung: "+
 preparationLabel()+", einsatzbereit: "+dateLabel(scenarioClock.ready)+". Der Preis greift erst beim Eintritt. Die Reaktion des Konkurrenten ist unbekannt.";
q("review-window").textContent="Kfz · "+dateLabel(scenarioClock.first)+" bis "+dateLabel(scenarioClock.last)+" (Planspiel).";
function money(v){return (v>0?"+":v<0?"−":"")+num.format(Math.abs(v)/10000);}
let slides=[],slideIndex=0;
function renderSlide(){
 const item=slides[slideIndex];
 if(!item) return;
 const key=roleOrder[slideIndex];
 q("projection-kicker").textContent=key+" · "+(slideIndex+1)+" von "+slides.length+" · Projektion Januar–Oktober";
 for(const b of reviewRoles)b.setAttribute("aria-pressed",String(b.dataset.role===key));
 q("projection-title").textContent=item.title;
 const container=q("projection-metrics");container.replaceChildren();
 for(const [label,value] of item.metrics){
  const cell=document.createElement("div"), subtitle=document.createElement("small"), figure=document.createElement("strong");
  subtitle.textContent=label;figure.textContent=value;cell.append(subtitle,figure);container.append(cell);
 }
 q("projection-insight").textContent=item.insight;
 renderSeries(item.chart);
 q("slide-prev").disabled=slideIndex===0;q("slide-next").disabled=slideIndex===slides.length-1;
}
function restoreScreen(){window.scrollTo({top:0,left:0,behavior:"instant"});}
function stepSlide(offset){
 const n=slideIndex+offset;
 if(n<0||n>=slides.length)return;
 slideIndex=n;renderSlide();restoreScreen();
 if(q("slide-next").disabled)q("slide-prev").focus({preventScroll:true});
 if(q("slide-prev").disabled)q("slide-next").focus({preventScroll:true});
}
q("slide-prev").addEventListener("click",()=>stepSlide(-1));
q("slide-next").addEventListener("click",()=>stepSlide(1));
q("review-room").addEventListener("keydown",event=>{
 if(event.key==="ArrowLeft"||event.key==="ArrowRight"){
  event.preventDefault();stepSlide(event.key==="ArrowLeft"?-1:1);
 }
});
function setupSlides(get,id,rival,strategy){
 slides=createInsights({get,company:id,rival,choice:strategy,ours:names[id],theirs:names[rival]});
 slideIndex=0;renderSlide();
}
q("decision").addEventListener("submit",e=>{
 e.preventDefault();if(committed||!role||!checked())return;
 const {id,rival,strategy}=currentChoice();
 committed=true;
 q("company").disabled=true;
 document.querySelectorAll('input[name="strategy"]').forEach(x=>x.disabled=true);
 q("commit").disabled=true;
 q("decision-help").textContent="Beschluss erfasst.";
 const run=(mine,theirs)=>runs[id==="2012"?""+mine+theirs:""+theirs+mine];
 const get=(mine,theirs)=>run(mine,theirs).firms;
 q("pilot-details").textContent="Version "+pilot.release+" · Fall "+pilot.caseId+" · Seed "+pilot.seed+". Modell-Digests: Vergleich "+run(strategy,0).hash+" / Referenz "+run(0,0).hash+" (Rivale wartet).";
 const target=q("branches");target.replaceChildren();let deltas=[];
 for(const their of [0,1]){
  const reference=get(0,their),actual=get(strategy,their);
  const own=actual[id].totals,r=reference[id].totals;
  const rv=actual[rival].totals,rr=reference[rival].totals;
  const d=own.profit-r.profit;deltas.push(d);
  const article=document.createElement("article");
  const heading=document.createElement("h3");heading.textContent=names[rival]+(their?" setzt Festpreis":" wartet ab");
  const x=document.createElement("p");x.textContent=names[id]+" · Ergebnis "+money(d)+" · Beiträge "+money(own.premium-r.premium)+" · gebuchtes Budget "+num.format(own.measures/10000);
  const y=document.createElement("p");y.textContent=names[rival]+" · Ergebnis "+money(rv.profit-rr.profit)+" · Beiträge "+money(rv.premium-rr.premium);
  const difference=get(1,their)[id].totals.profit-r.profit;
  const z=document.createElement("p");z.textContent=difference>0?"Beim Ergebnis liegt der getestete Festpreis vorn.":difference<0?"Beim Ergebnis liegt Abwarten vorn.":"Beim Ergebnis liegen beide gleich.";
  article.append(heading,x,y,z);target.append(article);
 }
 const alternative=[0,1].map(t=>get(1,t)[id].totals.profit-get(0,t)[id].totals.profit);
 let advice=alternative.every(d=>d<0)?"Im Modell ist Abwarten beim Ergebnis in beiden getesteten Rivalenvarianten besser.":
 alternative.every(d=>d>0)?"Im Modell ist der Festpreis beim Ergebnis in beiden getesteten Rivalenvarianten besser.":
 "Prüfe beide Rivalenvarianten: Die Entscheidung lässt sich nicht pauschal bewerten.";
 q("summary").textContent=names[id]+(strategy?" bereitet den Festpreis vor. ":" wartet ab. ")+advice;
 setupSlides(run,id,rival,strategy);
 setStage(true);
});
function setStage(showReview){
 q("decision-room").hidden=showReview;
 q("meeting-agenda").hidden=showReview;
 q("review-room").hidden=!showReview;
 q("review").hidden=!showReview;
 // The decision form can be below the fold. Immediately put the same room back in view.
 window.scrollTo({top:0,left:0,behavior:"instant"});
 q(showReview?"review-title":"company").focus({preventScroll:true});
}
q("reset").addEventListener("click",()=>{
 committed=false;recommendation=null;q("office-form").reset();slides=[];slideIndex=0;q("comparison-detail").open=false;q("branches").replaceChildren();q("summary").textContent="";
 q("company").disabled=false;
 document.querySelectorAll('input[name="strategy"]').forEach(x=>{x.disabled=false;x.checked=false;});
 update();setStage(false);
});

renderRoster();update();
