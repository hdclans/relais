import AxeBuilder from "@axe-core/playwright";
import { expect } from "@playwright/test";

// Shared with playwright.config.js: the password of the "password" server, the account of the fake provider.
export const PASSWORD = "Réseau du 3ᵉ étage";
export const ACCOUNT = "ana@corp.fr";

const effectsOff = page =>
  page.addInitScript(() => { try { localStorage.setItem("relais-effects", "off"); } catch { /* blocked */ } });

const appShown = page => expect(page.locator("#root textarea, .bin-head").first()).toBeVisible({ timeout: 20_000 });

// A new browser passes the one-time check (about a second), then the app opens.
export async function open(page, path = "/") {
  await effectsOff(page);
  await page.goto(path);
  await appShown(page);
}

// The same with a sign-in mode: the check gives way to the sign-in page.
export const loginPage = page => page.locator("#login");
export async function openLogin(page, path = "/") {
  await effectsOff(page);
  await page.goto(path);
  await expect(loginPage(page)).toBeVisible({ timeout: 20_000 });
}

export async function signIn(page, password = PASSWORD) {
  await page.locator("input[type=password]").fill(password);
  await page.keyboard.press("Enter");
}

export async function openSignedIn(page) {
  await openLogin(page);
  await signIn(page);
  await appShown(page);
}

// WCAG 2.2 A and AA rules that axe checks automatically; serious and critical findings fail.
export async function expectAccessible(page) {
  const { violations } = await new AxeBuilder({ page })
    .withTags(["wcag2a", "wcag2aa", "wcag21a", "wcag21aa", "wcag22aa"])
    .analyze();
  const serious = violations.filter(v => ["serious", "critical"].includes(v.impact));
  expect(serious.map(v => `${v.id}: ${v.nodes.map(n => n.target.join(" ")).join(", ")}`)).toEqual([]);
}

// Nothing wider than the screen. The glass layers follow a resize a moment later: wait for the layout to settle.
export const expectNoOverflow = (page, name) =>
  expect.poll(() => page.evaluate(() => document.documentElement.scrollWidth - document.documentElement.clientWidth),
    { message: `${name} page wider than the screen` }).toBeLessThanOrEqual(0);

// The tool bar: so many tools on one line, inside the screen, clear of the title, none under 24 px.
export async function expectToolBar(page, tools) {
  const { boxes, title, screen } = await page.evaluate(() => {
    const text = document.createRange();
    text.selectNodeContents(document.querySelector("h1"));
    return {
      boxes: [...document.querySelectorAll(".tool")].map(t => t.getBoundingClientRect().toJSON()),
      title: text.getBoundingClientRect().toJSON(),
      screen: document.documentElement.clientWidth,
    };
  });
  expect(boxes).toHaveLength(tools);
  expect(new Set(boxes.map(b => Math.round(b.top))).size).toBe(1);
  expect(Math.min(...boxes.map(b => Math.min(b.width, b.height)))).toBeGreaterThanOrEqual(24);
  const [first, last] = [boxes[0], boxes.at(-1)];
  expect(first.left).toBeGreaterThanOrEqual(0);
  expect(last.right).toBeLessThanOrEqual(screen);
  expect(first.left >= title.right || first.top >= title.bottom, "tool bar over the title").toBe(true);
}

// Sign out sits in the top left corner, before the title and on its line.
export async function expectSignOutFirst(page) {
  const [button, title] = await Promise.all([page.locator(".logout"), page.locator("h1")].map(e => e.boundingBox()));
  expect(button.x).toBeGreaterThanOrEqual(0);
  expect(button.x).toBeLessThan(16);
  expect(button.x + button.width).toBeLessThanOrEqual(title.x);
  expect(Math.abs(button.y + button.height / 2 - title.y - title.height / 2)).toBeLessThan(2);
}

// Empty the shared space and the bin, so every test starts from nothing.
export async function reset(page) {
  await page.evaluate(async () => {
    await fetch("/clear", { method: "POST" });
    const { bin } = await (await fetch("/api")).json();
    for (const entry of bin) await fetch("/purge?deleted=" + encodeURIComponent(entry.id), { method: "POST" });
  });
}

export async function send(page, text) {
  await page.locator("#root textarea").fill(text);
  await page.keyboard.press("Control+Enter");
  await expect(page.locator(".clip--latest pre")).toHaveText(text);
  // The box empties once the server has it: wait, so the next fill is not wiped.
  await expect(page.locator("#root textarea")).toHaveValue("");
}

export async function upload(page, name, content) {
  await page.locator("input[type=file]").setInputFiles({ name, mimeType: "text/plain", buffer: Buffer.from(content) });
  await expect(page.locator(".file-list .file-name", { hasText: name })).toBeVisible();
}

export const historyButton = page => page.locator("button.tool-history");
