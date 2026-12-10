import { expect, test } from "@playwright/test";
import { historyButton, open, reset, send } from "./helpers.js";

const LONG = "Get-ChildItem -Recurse C:\\Logs |\n  Where-Object { $_.Length -gt 10MB } |\n  Sort-Object Length -Descending";

// Motion still to run: animations that move or resize something. Colour and opacity fades
// (hover states, the Copy feedback) are not motion, and a 1 ms one, as under Reduce Motion, does not count.
const moving = page => page.evaluate(() => document.getAnimations().filter(a => {
  const t = a.effect?.getComputedTiming();
  if (a.playState !== "running" || !t || (t.delay || 0) + (t.activeDuration || 0) <= 2) return false;
  const props = a.transitionProperty ? [a.transitionProperty] : a.effect.getKeyframes().flatMap(Object.keys);
  return props.some(p => /^(transform|translate|scale|rotate|height|width|top|left|right|bottom|grid-template-rows)$/.test(p));
}).length);

// Records, frame by frame in the page, a box value of the first element matching selector
// (and containing text, if given) while action runs and for ms after it.
async function track(page, [selector, text = ""], side, action, ms = 700) {
  await page.evaluate(([sel, txt, key, time]) => {
    window.track = new Promise(done => {
      const values = [];
      const end = performance.now() + time;
      const step = () => {
        const el = [...document.querySelectorAll(sel)].find(e => e.textContent.includes(txt));
        if (el) values.push(el.getBoundingClientRect()[key]);
        if (performance.now() < end) requestAnimationFrame(step); else done(values);
      };
      requestAnimationFrame(step);
    });
  }, [selector, text, side, ms]);
  await action();
  return page.evaluate(() => window.track);
}

// True when values went from first to last through at least one value in between.
const gradual = values => {
  const [a, b] = [values[0], values.at(-1)];
  return Math.abs(b - a) > 10 && values.some(v => Math.min(a, b) + 1 < v && v < Math.max(a, b) - 1);
};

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
  const ghost = page.locator(".row[data-phase=leave]");
  const tops = await track(page, [".clip:not(.clip--latest)", "ipconfig /all"], "top", async () => {
    await history.locator(".clip", { hasText: "sfc /scannow" }).locator("button[title]").last().click();
    // The server has it at once: the bin counts it while the row is still leaving.
    await expect(historyButton(page).locator(".badge")).toHaveText("1");
    await expect(ghost).toHaveCount(1);
    await expect(ghost).toHaveAttribute("aria-hidden", "true");
    expect(await ghost.evaluate(el => el.inert)).toBe(true);
    // It folds its height away over time (grid-template-rows 1fr to 0fr), so the rows below rise.
    await expect.poll(() => ghost.evaluate(el => el.getAnimations().some(a =>
      a.transitionProperty === "grid-template-rows" && a.effect.getComputedTiming().activeDuration > 100))).toBe(true);
  }, 1200);
  await expect(ghost).toHaveCount(0);
  await expect(below).toBeVisible();
  // The row below rose, and never went back down on the way.
  expect(tops[0] - tops.at(-1)).toBeGreaterThan(20);
  // The spring may settle a hair past its end; it never moves back down by more.
  tops.forEach((y, i) => { if (i) expect(y).toBeLessThanOrEqual(tops[i - 1] + 1.5); });
});

test("restored commands unfold back in their place", async ({ page }) => {
  await send(page, "ipconfig /all");
  await send(page, "sfc /scannow");
  page.once("dialog", dialog => dialog.accept());
  await page.locator(".tool.danger").click();
  await expect(page.locator(".clip")).toHaveCount(0);
  // Restored from another page: they come back through the live update.
  await page.evaluate(() => fetch("/undo", { method: "POST" }));
  await expect(page.locator(".row[data-phase=enter]")).not.toHaveCount(0);
  await expect(page.locator(".clip--latest pre")).toHaveText("sfc /scannow");
  await expect(page.locator(".row[data-phase=enter]")).toHaveCount(0);
});

test("Swap slides the two columns to their new places", async ({ page }) => {
  const commands = page.locator(".col-commands");
  const files = page.locator(".col-files");
  await expect.poll(() => moving(page)).toBe(0);
  const xs = await track(page, [".col-commands"], "x", async () => {
    await page.locator(".tool").first().click();
    // The layout changes at once and a transform brings each column from where it was (FLIP).
    expect(await page.evaluate(() => [...document.querySelectorAll(".columns > section")].map(s => s.getAnimations().length)))
      .toEqual([1, 1]);
  });
  await expect.poll(() => moving(page)).toBe(0);
  expect((await commands.boundingBox()).x).toBeGreaterThan((await files.boundingBox()).x);
  expect(gradual(xs)).toBe(true);
  await page.locator(".tool").first().click();
  await expect.poll(() => moving(page)).toBe(0);
});

test("folding animates the height of a long command", async ({ page }) => {
  await send(page, LONG);
  await expect.poll(() => moving(page)).toBe(0);
  const text = page.locator(".clip--latest pre > span");
  const folded = (await text.boundingBox()).height;
  const heights = await track(page, [".clip--latest pre > span"], "height", () => page.locator(".clip--latest .fold").click());
  await expect.poll(() => moving(page)).toBe(0);
  expect((await text.boundingBox()).height).toBeGreaterThan(folded + 20);
  // It opened through heights in between, not in one jump.
  expect(gradual(heights)).toBe(true);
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
    expect(await moving(page), await page.evaluate(() => document.getAnimations().map(a => (a.transitionProperty || a.animationName || "js") + " " + a.effect.target?.className).join(", "))).toBe(0);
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
