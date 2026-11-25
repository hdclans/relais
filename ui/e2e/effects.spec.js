import { expect, test } from "@playwright/test";
import { open } from "./helpers.js";

test("the animated background is downloaded only once effects are on", async ({ page }) => {
  const vendor = [];
  page.on("request", request => { if (request.url().includes("/static/vendor/")) vendor.push(request.url()); });
  await open(page);
  const toggle = page.locator("button.tool[aria-pressed]");
  await expect(toggle).toHaveAttribute("aria-pressed", "false");
  await expect(page.locator("html")).toHaveClass(/lite/);
  expect(vendor).toEqual([]);

  await toggle.click();
  await expect(toggle).toHaveAttribute("aria-pressed", "true");
  await expect.poll(() => vendor.map(url => url.split("/").pop())).toEqual(["three.min.js", "vanta.rings.min.js"]);
  await toggle.click();
  await expect(toggle).toHaveAttribute("aria-pressed", "false");
  await expect(page.locator("html")).toHaveClass(/lite/);
});
