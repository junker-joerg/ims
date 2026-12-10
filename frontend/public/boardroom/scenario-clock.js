"use strict";
// Only the narrated clock. It deliberately does not convert the engine's process hours.
const scenarioClock = Object.freeze({
  id:"google_motor_entry", version:"board-clock.1",
  unit:"month", referenceYear:1, anchorPeriod:16, anchorMonth:1,
  decision:16, ready:20, effective:21, first:16, last:25,
  mapping:"fictional_presentation_only"
});
const modelMonths=["Januar","Februar","März","April","Mai","Juni","Juli","August","September","Oktober","November","Dezember"];
const unitMonths={month:1,quarter:3,year:12};
function scenarioDate(period, c=scenarioClock) {
  const scale=Object.prototype.hasOwnProperty.call(unitMonths,c.unit)?unitMonths[c.unit]:0;
  if(!scale||!Number.isInteger(period)||!Number.isInteger(c.anchorPeriod)||!Number.isInteger(c.referenceYear)||!Number.isInteger(c.anchorMonth)||c.anchorMonth<1||c.anchorMonth>12||((c.anchorMonth-1)%scale!==0))throw new Error("Ungültiges Zeitprofil");
  const absolute=(c.referenceYear-1)*12+c.anchorMonth-1+(period-c.anchorPeriod)*scale;
  const month=((absolute%12)+12)%12, year=Math.floor(absolute/12)+1;
  return {year,label:c.unit==="month"?modelMonths[month]:c.unit==="quarter"?"Q"+(Math.floor(month/3)+1):"Jahr "+year};
}
function dateLabel(period,c=scenarioClock){
 const d=scenarioDate(period,c);
 return c.unit==="year"||d.year===c.referenceYear?d.label:d.label+" (Jahr "+d.year+")";
}
function preparationLabel(c=scenarioClock){
 const n=c.ready-c.decision;
 if(!Number.isInteger(n)||n<0||c.effective<c.ready)throw new Error("Inkonsistente Termine");
 const words={month:["Monat","Monate"],quarter:["Quartal","Quartale"],year:["Jahr","Jahre"]};
 if(!Object.prototype.hasOwnProperty.call(words,c.unit))throw new Error("Unbekannte Zeiteinheit");
 return n+" "+words[c.unit][n===1?0:1];
}
