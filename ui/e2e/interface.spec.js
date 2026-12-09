import { expect, test } from "@playwright/test";
import { open, reset, send } from "./helpers.js";

test.beforeEach(async ({ page }) => {
  await open(page);
  await reset(page);
});

test("Send stays disabled, but focusable, while the box is empty", async ({ page }) => {
  const sendButton = page.locator(".composer-actions .lbtn-face");
  await expect(sendButton).toHaveAttribute("aria-disabled", "true");
  await page.locator("#root textarea").fill("   ");
  await expect(sendButton).toHaveAttribute("aria-disabled", "true");
  await page.locator("#root textarea").fill("whoami");
  await expect(sendButton).not.toHaveAttribute("aria-disabled");
  await page.locator("#root textarea").fill("");
  await sendButton.focus();
  await expect(sendButton).toBeFocused();
});

test("Copy says it copied, then comes back, without changing width", async ({ page, context }) => {
  await context.grantPermissions(["clipboard-read", "clipboard-write"]);
  await send(page, "hostname");
  const copy = page.locator(".clip--latest .lbtn-face");
  const width = (await copy.boundingBox()).width;
  await copy.click();
  await expect(copy).toHaveClass(/is-done/);
  await expect(copy).toHaveAccessibleName("Copié");
  expect((await copy.boundingBox()).width).toBe(width);
  await expect(copy).not.toHaveClass(/is-done/, { timeout: 4_000 });
  await expect(copy).toHaveAccessibleName("Copier");
});

test("the address copies itself and says so", async ({ page, context }) => {
  await context.grantPermissions(["clipboard-read", "clipboard-write"]);
  await page.locator("button.address").click();
  await expect(page.locator(".notice[role=status]")).toBeVisible();
  const host = await page.evaluate(() => location.host);
  expect(await page.evaluate(() => navigator.clipboard.readText())).toBe(host);
});

test("Clear all asks nothing and offers everything back", async ({ page }) => {
  await send(page, "ipconfig /all");
  await send(page, "sfc /scannow");
  let dialogs = 0;
  page.on("dialog", dialog => { dialogs += 1; dialog.dismiss(); });
  await page.locator(".tool.danger").click();
  await expect(page.locator(".clip")).toHaveCount(0);
  const notice = page.locator(".notice[role=status]");
  await expect(notice).toBeVisible();
  await notice.locator("button").click();
  await expect(page.locator(".clip")).toHaveCount(2);
  expect(dialogs).toBe(0);
});
