import { expect, test } from "@playwright/test";
import { open, reset, send } from "./helpers.js";

test.beforeEach(async ({ page }) => {
  await open(page);
  await reset(page);
});

test("a command shows up at once in another tab and is copied whole", async ({ page, context }) => {
  await context.grantPermissions(["clipboard-read", "clipboard-write"]);
  const other = await context.newPage();
  await open(other);
  const script = "Get-Service |\n  Where-Object Status -eq Running |\n\tSort-Object Name";
  await send(page, script);
  await expect(other.locator(".clip--latest pre")).toHaveText(script);
  await page.locator(".clip--latest .lbtn-face").click();
  expect(await page.evaluate(() => navigator.clipboard.readText())).toBe(script);
});

test("long commands are folded to one line until opened", async ({ page }) => {
  await send(page, "first line\nsecond line\nthird line");
  const latest = page.locator(".clip--latest");
  await expect(latest).toHaveClass(/clip--folded/);
  await latest.locator("pre").click();
  await expect(latest).toHaveClass(/clip--open/);
  await latest.locator(".fold").click();
  await expect(latest).toHaveClass(/clip--folded/);
  await send(page, "short");
  await expect(page.locator(".clip--latest .fold")).toHaveCount(0);
});

test("older commands keep their text clear of the buttons", async ({ page }) => {
  await send(page, "robocopy C:\\Users\\Public\\Documents \\\\serveur\\partage\\sauvegarde /E /Z /R:2 /W:5 /LOG:C:\\temp\\log.txt");
  await send(page, "hostname");
  // The right padding (--actions) is set by a ResizeObserver after render: poll instead of measuring once.
  await expect.poll(() => page.$$eval(".clip", clips => clips.some(clip => {
    const text = clip.querySelector(".one-line").getBoundingClientRect();
    const actions = clip.querySelector(".clip-actions").getBoundingClientRect();
    return text.right > actions.left + 1 && text.bottom > actions.top;
  }))).toBe(false);
});
