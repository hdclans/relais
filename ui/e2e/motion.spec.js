import { expect, test } from "@playwright/test";
import { historyButton, open, reset, send } from "./helpers.js";

const LONG = "Get-ChildItem -Recurse C:\\Logs |\n  Where-Object { $_.Length -gt 10MB } |\n  Sort-Object Length -Descending";

// Animations still to run (a 1 ms one, as under Reduce Motion, does not count).
const moving = page => page.evaluate(() => document.getAnimations().filter(a => {
  const t = a.effect?.getComputedTiming();
  return a.playState === "running" && t && (t.delay || 0) + (t.activeDuration || 0) > 2;
}).length);

test.beforeEach(async ({ page }) => {
  await open(page);
  await reset(page);
});

test("a deleted command folds away and the rows below rise, while the deletion itself is immediate", async ({ page }) => {
  await send(page, "ipconfig /all");
  await send(page, "sfc /scannow");
  await send(page, "hostname");
  const history = page.locator(".col-commands .panel").nth(2);
  const below = history.locator(".clip", { hasText: "ipconfig /all" });
  await expect.poll(() => moving(page)).toBe(0);
  const start = (await below.boundingBox()).y;
  await history.locator(".clip", { hasText: "sfc /scannow" }).locator("button[title]").last().click();
  // The server has it at once: the bin counts it while the row is still leaving.
  await expect(historyButton(page).locator(".badge")).toHaveText("1");
  const ghost = page.locator(".row[data-phase=leave]");
  await expect(ghost).toHaveCount(1);
  await expect(ghost).toHaveAttribute("aria-hidden", "true");
  expect(await ghost.evaluate(el => el.inert)).toBe(true);
  const tops = [];
  for (let i = 0; i < 10; i++) {
    tops.push((await below.boundingBox()).y);
    await page.waitForTimeout(50);
  }
  await expect(ghost).toHaveCount(0);
  const end = (await below.boundingBox()).y;
  expect(end).toBeLessThan(start - 20);
  // It rose through positions in between, never in one jump, and never went back down.
  expect(tops.some(y => y < start - 2 && y > end + 2)).toBe(true);
  tops.forEach((y, i) => { if (i) expect(y).toBeLessThanOrEqual(tops[i - 1] + 0.5); });
});

test("restored commands unfold back in their place", async ({ page }) => {
  await send(page, "ipconfig /all");
  await send(page, "sfc /scannow");
  await page.locator(".tool.danger").click();
  await expect(page.locator(".clip")).toHaveCount(0);
  await page.locator(".notice[role=status] button").click();
  await expect(page.locator(".row[data-phase=enter]")).not.toHaveCount(0);
  await expect(page.locator(".clip--latest pre")).toHaveText("sfc /scannow");
  await expect(page.locator(".row[data-phase=enter]")).toHaveCount(0);
});

test("Swap slides the two columns to their new places", async ({ page }) => {
  const commands = page.locator(".col-commands");
  const files = page.locator(".col-files");
  await expect.poll(() => moving(page)).toBe(0);
  const before = (await commands.boundingBox()).x;
  await page.locator(".tool").first().click();
  // The layout changes at once and a transform brings each column from where it was (FLIP).
  expect(await page.evaluate(() => [...document.querySelectorAll(".columns > section")].map(s => s.getAnimations().length)))
    .toEqual([1, 1]);
  await page.waitForTimeout(120);
  const during = (await commands.boundingBox()).x;
  await expect.poll(() => moving(page)).toBe(0);
  const after = (await commands.boundingBox()).x;
  expect(after).toBeGreaterThan((await files.boundingBox()).x);
  expect(during).toBeGreaterThan(before + 1);
  expect(during).toBeLessThan(after - 1);
  await page.locator(".tool").first().click();
  await expect.poll(() => moving(page)).toBe(0);
});

test("folding animates the height of a long command", async ({ page }) => {
  await send(page, LONG);
  await expect.poll(() => moving(page)).toBe(0);
  const text = page.locator(".clip--latest pre > span");
  const folded = (await text.boundingBox()).height;
  await page.locator(".clip--latest .fold").click();
  await page.waitForTimeout(80);
  const during = (await text.boundingBox()).height;
  await expect.poll(() => moving(page)).toBe(0);
  const open = (await text.boundingBox()).height;
  expect(during).toBeGreaterThan(folded + 1);
  expect(during).toBeLessThan(open - 1);
  await page.locator(".clip--latest .fold").click();
  await expect(page.locator(".clip--latest")).toHaveClass(/clip--folded/);
  expect((await text.boundingBox()).height).toBeCloseTo(folded, 0);
});

test.describe("with Reduce Motion", () => {
  test.use({ reducedMotion: "reduce" });

  test("nothing moves: rows leave at once, columns swap in place, pages change without a transition", async ({ page }) => {
    await send(page, "ipconfig /all");
    await send(page, LONG);
    await send(page, "hostname");
    await page.locator(".col-commands .panel").nth(2).locator(".clip", { hasText: "ipconfig" }).locator("button[title]").last().click();
    expect(await moving(page)).toBe(0);
    await expect(page.locator(".row[data-phase=leave]")).toHaveCount(0, { timeout: 300 });

    await page.locator(".col-commands .fold").first().click();
    expect(await moving(page)).toBe(0);

    await page.locator(".tool").first().click();
    expect(await moving(page)).toBe(0);
    expect(await page.evaluate(() => [...document.querySelectorAll(".columns > section")].map(s => s.getAnimations().length)))
      .toEqual([0, 0]);

    await historyButton(page).click();
    expect(await page.evaluate(() => document.documentElement.dataset.transition ?? null)).toBeNull();
    expect(await moving(page)).toBe(0);
    await page.locator(".back").click();
    await page.locator(".tool").first().click();
  });
});
