import { expect, test } from "@playwright/test";

test("CSO/F1: consult, recommend, decide separately and review all five departments", async ({page}) => {
  await page.goto("/");
  await page.getByRole("link",{name:"Vorstandssaal öffnen"}).click();
  await expect(page).toHaveURL(/\/boardroom\/$/);
  await page.getByLabel("Mein Modellversicherer").selectOption("2012");
  await page.locator("#decision-plates [data-role=CFO]").click();
  await page.getByRole("button",{name:"Zum CSO-Büro · F1"}).click();
  await expect(page.getByRole("heading",{name:"CSO-Büro: Kfz-Produkt und Vertrieb"})).toBeFocused();
  await expect(page.locator("#office-context")).toContainText("Allianz (Modell)");
  await expect(page.locator("#office-figures")).toContainText("Kfz-Bestand");
  await expect(page.locator("#office-rival")).toContainText("AXA");
  await expect(page.locator("#review-room")).toBeHidden();
  await expect(page.locator("#projection-title")).toHaveText("");
  await page.getByLabel("Meine Empfehlung").selectOption("0");
  await page.getByLabel("Mein Hauptargument").selectOption("margin");
  await page.getByRole("button",{name:"Empfehlung mit nach oben nehmen"}).click();
  await expect(page.locator("#decision-plates [data-role=CFO]")).toHaveAttribute("aria-pressed","true");
  await expect(page.locator("#recommendation-summary")).toContainText("Abwarten. Marge und Budget schützen.");
  await expect(page.getByRole("button",{name:"Beschluss fassen"})).toBeDisabled();
  await page.getByRole("radio",{name:/Festpreis vorbereiten/}).check();
  await page.getByRole("button",{name:"Beschluss fassen"}).click();
  await expect(page.locator("#review-title")).toBeFocused();
  await expect(page.locator("#summary")).toContainText("Allianz bereitet den Festpreis vor");
  const order=["CEO","CFO","CIO","COO","CSO"];
  for (const [index,role] of order.entries()) {
    await expect(page.locator("#projection-kicker")).toContainText(role+" · "+(index+1)+" von 5");
    await expect(page.locator("#projection-graph polyline")).toHaveCount(2);
    if(index<4) await page.getByRole("button",{name:"Nächste Analyse"}).click();
  }
  await page.locator("#review-plates [data-role=CFO]").click();
  await expect(page.locator("#projection-kicker")).toContainText("CFO · 2 von 5");
  await expect.poll(()=>page.evaluate(()=>window.scrollY)).toBe(0);
  await expect(page.locator("#projection-insight")).toContainText("Betriebskosten");
  await page.getByRole("button",{name:"Neuer Beschluss"}).click();
  await expect(page.getByLabel("Mein Modellversicherer")).toHaveValue("2012");
  await expect(page.locator("#recommendation-summary")).toBeHidden();
});

test("narrow viewport: CSO office remains readable and retains selected AXA without a recommendation",async({page})=>{
  await page.setViewportSize({width:390,height:844});
  await page.goto("/boardroom/");
  await page.getByRole("button",{name:"Zum CSO-Büro · F1"}).click();
  await expect(page.locator("#office-context")).toContainText("AXA (Modell)");
  await expect(page.locator("#office-price")).toContainText("2,7 MW");
  expect(await page.evaluate(()=>document.documentElement.scrollWidth)).toBeLessThanOrEqual(390);
  await page.getByRole("button",{name:"Ohne Empfehlung zurück"}).click();
  await expect(page.locator("#recommendation-summary")).toBeHidden();
  await expect(page.getByLabel("Mein Modellversicherer")).toHaveValue("2011");
  await expect(page.locator("#decision-plates [aria-pressed=true]")).toHaveCount(0);
});

test("F1 consultation neither changes a pending vote nor assigns a missing board seat", async ({page}) => {
  await page.goto("/boardroom/");
  await page.getByRole("radio",{name:/Festpreis vorbereiten/}).check();
  await page.getByRole("button",{name:"Zum CSO-Büro · F1"}).click();
  await page.getByLabel("Meine Empfehlung").selectOption("0");
  await page.getByLabel("Mein Hauptargument").selectOption("rival");
  await page.getByRole("button",{name:"Empfehlung mit nach oben nehmen"}).click();
  await expect(page.locator("#recommendation-summary")).toContainText("Abwarten");
  await expect(page.getByRole("radio",{name:/Festpreis vorbereiten/})).toBeChecked();
  await expect(page.getByRole("button",{name:"Beschluss fassen"})).toBeDisabled();
  await expect(page.locator("#decision-plates [aria-pressed=true]")).toHaveCount(0);

  await page.locator("#decision-plates [data-role=CIO]").click();
  await page.getByRole("button",{name:"Zum CSO-Büro · F1"}).click();
  await page.getByRole("button",{name:"Ohne Empfehlung zurück"}).click();
  await expect(page.locator("#decision-plates [data-role=CIO]")).toHaveAttribute("aria-pressed","true");
  await expect(page.getByRole("radio",{name:/Festpreis vorbereiten/})).toBeChecked();
  await expect(page.locator("#recommendation-summary")).toContainText("Abwarten");
});
