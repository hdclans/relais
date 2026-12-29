import { expect, test } from "@playwright/test";
import { open, reset, send } from "./helpers.js";

test("TEAMPASTE_LANG=en: the check and the whole interface are English", async ({ page }) => {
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
  expect(text).toContain("Trash");
  // Plain ASCII: no French left, and no typographic separator either.
  expect(text.match(/[^\t\n -~]/g)).toBeNull();
});
