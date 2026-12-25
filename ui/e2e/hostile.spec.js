import { test, expect } from "@playwright/test";
import { open, reset } from "./helpers.js";

// Whatever a workstation shares is shown as text on every other page: it never becomes markup or runs.
const HOSTILE = [
  "<script>window.pwned = 1</script>",
  "<img src=x onerror=\"window.pwned = 1\">",
  "<svg onload=\"window.pwned = 1\"><a href=\"javascript:window.pwned=1\">x</a></svg>",
  "</pre></div><iframe srcdoc=\"<script>parent.pwned = 1</script>\"></iframe>",
  "{{lang}} ${window.pwned = 1} \"'><b id=injected>",
];
const FILE = "<img src=x onerror=window.pwned=1>.html";

async function expectHarmless(page) {
  const found = await page.evaluate(() => ({
    ran: "pwned" in window,
    markup: document.querySelectorAll("#root :is(script, iframe, img, #injected, [onerror], [onload], a[href^=javascript])").length,
  }));
  expect(found).toEqual({ ran: false, markup: 0 });
}

test.beforeEach(async ({ page }) => {
  await open(page);
  await reset(page);
});

test("hostile commands and file names stay text, live, reloaded and in the bin", async ({ page, context }) => {
  const other = await context.newPage();
  await open(other);
  await page.evaluate(async ({ commands, file }) => {
    for (const body of commands) await fetch("/clip", { method: "POST", body });
    await fetch(`/up?name=${encodeURIComponent(file)}`, { method: "POST", body: "<script>1</script>" });
  }, { commands: HOSTILE, file: FILE });

  for (const each of [page, other]) {
    for (const text of HOSTILE) await expect(each.locator(".clip pre", { hasText: text })).toHaveCount(1);
    await expect(each.locator(".file-name", { hasText: FILE })).toHaveCount(1);
    await expectHarmless(each);
  }
  await other.reload();
  await expect(other.locator(".clip pre")).toHaveCount(HOSTILE.length);
  await expectHarmless(other);

  await page.evaluate(() => fetch("/clear", { method: "POST" }));
  await open(other, "/#bin");
  await other.reload();
  await expect(other.locator(".bin-entry")).toHaveCount(HOSTILE.length + 1);
  await expectHarmless(other);
});

test("a script that reached the page would still be refused by its policy", async ({ page }) => {
  await page.evaluate(() => {
    const inline = document.createElement("div");
    inline.innerHTML = "<img src=x onerror=\"window.pwned = 1\">";
    document.body.append(inline);
    const remote = document.createElement("script");
    remote.src = "data:text/javascript,window.pwned=1";
    document.body.append(remote);
  });
  await page.waitForTimeout(500);
  expect(await page.evaluate(() => "pwned" in window)).toBe(false);
});
