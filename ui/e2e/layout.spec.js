import AxeBuilder from "@axe-core/playwright";
import { expect, test } from "@playwright/test";
import { historyButton, open, reset, send, upload } from "./helpers.js";

test.beforeEach(async ({ page }) => {
  await open(page);
  await reset(page);
  await send(page, "Get-ADUser -Filter * -SearchBase \"OU=Postes,DC=entreprise,DC=lan\" | Select Name, LastLogonDate");
  await send(page, "sfc /scannow");
  await upload(page, "rapport-intervention-poste-42.txt", "x");
  await page.locator(".clip--latest button[title]").last().click();
});

for (const width of [320, 390, 768, 1024, 1440]) {
  test(`no horizontal scroll and a one-line tool bar at ${width} px`, async ({ page }) => {
    await page.setViewportSize({ width, height: 900 });
    for (const view of ["main", "history"]) {
      if (view === "history") await historyButton(page).click();
      // The glass layers follow a resize a moment later: wait for the layout to settle.
      await expect.poll(() => page.evaluate(() => document.documentElement.scrollWidth - document.documentElement.clientWidth),
        { message: `${view} page wider than the screen` }).toBeLessThanOrEqual(0);
      if (view === "main") {
        const tops = await page.$$eval(".tool", tools => tools.map(t => Math.round(t.getBoundingClientRect().top)));
        expect(new Set(tops).size).toBe(1);
      }
    }
  });
}

// WCAG 2.2 A and AA rules that axe checks automatically; serious and critical findings fail.
for (const view of ["main", "history"]) {
  test(`no serious accessibility issue on the ${view} page`, async ({ page }) => {
    if (view === "history") await historyButton(page).click();
    const { violations } = await new AxeBuilder({ page })
      .withTags(["wcag2a", "wcag2aa", "wcag21a", "wcag21aa", "wcag22aa"])
      .analyze();
    const serious = violations.filter(v => ["serious", "critical"].includes(v.impact));
    expect(serious.map(v => `${v.id}: ${v.nodes.map(n => n.target.join(" ")).join(", ")}`)).toEqual([]);
  });
}
