import { expect, test } from "@playwright/test";
import { expectAccessible, expectNoOverflow, expectToolBar, historyButton, open, reset, send, upload } from "./helpers.js";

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
      await expectNoOverflow(page, view);
      // Four tools: without a sign-in mode there is nothing to sign out of.
      if (view === "main") await expectToolBar(page, 4);
    }
  });
}

for (const view of ["main", "history"]) {
  test(`no serious accessibility issue on the ${view} page`, async ({ page }) => {
    if (view === "history") await historyButton(page).click();
    await expectAccessible(page);
  });
}

test("without a sign-in mode, no Sign out button and no sign-in page", async ({ page }) => {
  await expect(page.locator("html")).toHaveAttribute("data-auth", "none");
  await expect(page.locator(".tool-logout")).toHaveCount(0);
  await expect(page.locator(".tools")).toHaveAttribute("class", "tools");
  expect((await page.request.get("/auth/login", { maxRedirects: 0 })).status()).toBe(404);
});
