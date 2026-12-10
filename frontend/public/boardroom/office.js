"use strict";

const reasonText={
 margin:"Marge und Budget schützen",
 retention:"Bestand gegen den Markteintritt verteidigen",
 rival:"Reaktion des Konkurrenten abwarten"
};
const officeFigure=new Intl.NumberFormat("de-DE",{maximumFractionDigits:2});
function officeBriefing(selectedId,source){
 const snapshot=source.briefing[selectedId];
 const plan=source.plan.find(entry=>String(entry.id)===selectedId);
 if(!snapshot||!plan||snapshot.period>=scenarioClock.decision)throw new Error("Unzulässiger Datenstand vor dem Beschluss");
 const fmt=v=>officeFigure.format(v/10000);
 return {
  figures:[["Kfz-Bestand (Modellrisiken)",fmt(snapshot.quantity)],
           ["Kfz-Beiträge der letzten Modellperiode",fmt(snapshot.premiums)+" MW"],
           ["Anteil der Modell-Kfz-Beiträge",snapshot.marketPremiums>0?officeFigure.format(100*snapshot.premiums/snapshot.marketPremiums)+" %":"nicht berechenbar"]],
  current:fmt(snapshot.currentPrice), proposed:officeFigure.format(Number(plan.price)),
  budget:officeFigure.format(Number(plan.cost))
 };
}
