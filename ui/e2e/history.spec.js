import { expect, test } from "@playwright/test";
import { historyButton, open, reset, send, upload } from "./helpers.js";

test.beforeEach(async ({ page }) => {
  await open(page);
  await reset(page);
});

test("deleted items wait in History: restore, edit then restore, delete for good", async ({ page }) => {
  await send(page, "ping 10.0.0.1");
  await send(page, "hostname");
  await upload(page, "old.log", "x");
  await page.locator(".clip--latest button[title]").last().click();
  await page.locator(".file-list li button[title]").click();
  await expect(historyButton(page).locator(".badge")).toHaveText("2");
  await expect(page.locator(".notice")).toHaveCount(0);

  await historyButton(page).click();
  await expect(page).toHaveURL(/#bin$/);
  await page.locator(".bin-file .lbtn-face").click();
  await expect(page.locator(".bin-file")).toHaveCount(0);

  const entry = page.locator(".bin-entry", { hasText: "hostname" });
  // The button wrapper: its face drifts a little towards the pointer (magnet effect).
  const restore = entry.locator(".lbtn");
  const before = await restore.boundingBox();
  await entry.locator("button.icon").click();
  const after = await restore.boundingBox();
  // Restore keeps its place (sub-pixel rounding aside) when the text turns into a field.
  expect(Math.abs(after.x + after.width - before.x - before.width)).toBeLessThanOrEqual(0.5);
  // An emptied field cannot be restored.
  await page.locator(".bin-entry.editing textarea").fill("  ");
  await expect(page.locator(".bin-entry.editing .lbtn-face")).toHaveAttribute("aria-disabled", "true");
  await page.keyboard.press("Control+Enter");
  await expect(page.locator(".bin-entry.editing")).toHaveCount(1);
  await page.locator(".bin-entry.editing textarea").fill("hostname /fqdn");
  await expect(page.locator(".bin-entry.editing .lbtn-face")).not.toHaveAttribute("aria-disabled");
  await page.keyboard.press("Control+Enter");
  await expect(page.locator(".bin-entry")).toHaveCount(0);

  await page.locator(".back").click();
  await expect(page.locator(".clip--latest pre")).toHaveText("hostname /fqdn");
  await expect(page.locator(".file-list .file-name", { hasText: "old.log" })).toBeVisible();

  await page.locator(".clip--latest button[title]").last().click();
  await historyButton(page).click();
  await page.locator(".bin-entry button[title]").last().click();
  await expect(page.locator(".bin-entry")).toHaveCount(0);
  await page.goBack();
  await expect(historyButton(page).locator(".badge")).toHaveCount(0);
});

test("Clear all moves everything to History, Restore all brings it back", async ({ page }) => {
  await send(page, "ipconfig /all");
  await upload(page, "a.txt", "a");
  page.once("dialog", dialog => dialog.accept());
  await page.locator(".tool.danger").click();
  await expect(page.locator(".clip--latest")).toHaveCount(0);
  await historyButton(page).click();
  await page.locator(".restore-all").click();
  await expect(page.locator(".bin-entry")).toHaveCount(0);
  await page.locator(".back").click();
  await expect(page.locator(".clip--latest pre")).toHaveText("ipconfig /all");
  await expect(page.locator(".file-list li")).toHaveCount(1);
});
