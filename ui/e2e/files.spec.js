import { expect, test } from "@playwright/test";
import { open, reset, upload } from "./helpers.js";

test.beforeEach(async ({ page }) => {
  await open(page);
  await reset(page);
});

test("a file uploads, downloads and is copied when it is text", async ({ page, context }) => {
  await context.grantPermissions(["clipboard-read", "clipboard-write"]);
  await upload(page, "notes.txt", "Réseau : 10.0.0.1\n\tCâble à changer");
  const row = page.locator(".file-list li", { hasText: "notes.txt" });
  const download = page.waitForEvent("download");
  await row.locator("a").click();
  expect((await download).suggestedFilename()).toBe("notes.txt");
  await row.locator(".lbtn-face").click();
  await expect.poll(() => page.evaluate(() => navigator.clipboard.readText())).toBe("Réseau : 10.0.0.1\n\tCâble à changer");
});

test("Ctrl+V over the files column shares the clipboard files", async ({ page }) => {
  await page.locator(".files-zone").hover();
  await page.evaluate(() => {
    const data = new DataTransfer();
    data.items.add(new File(["x"], "capture.png", { type: "image/png" }));
    document.body.dispatchEvent(new ClipboardEvent("paste", { clipboardData: data, bubbles: true, cancelable: true }));
  });
  await expect(page.locator(".file-list .file-name", { hasText: "capture.png" })).toBeVisible();
});
