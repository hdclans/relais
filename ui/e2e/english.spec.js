import { expect, test } from "@playwright/test";
import { open, reset, send } from "./helpers.js";

test("RELAIS_LANG=en: the check and the whole interface are English", async ({ page }) => {
  await page.route("**/static/verify.js", route => route.abort());
  await page.goto("/");
  await expect(page.locator("#status")).toHaveText("Browser check");
  await page.unroute("**/static/verify.js");

  await open(page);
  await reset(page);
  await send(page, "ipconfig /all");
  await page.locator(".clip--latest button[title]").last().click();
  await expect(page.locator("html")).toHaveAttribute("lang", "en");
  const text = await page.evaluate(() => document.body.innerText + " " +
    [...document.querySelectorAll("[title], [placeholder], [aria-label]")]
      .map(e => [e.title, e.placeholder, e.getAttribute("aria-label")].join(" ")).join(" "));
  expect(text).toContain("History");
  // Only ASCII, plus the separators the interface uses in both languages.
  expect(text.match(/[^\t\n -~·…✕]/g)).toBeNull();
});
