import { expect } from "@playwright/test";

// A new browser passes the one-time check (about a second), then the app opens.
export async function open(page, path = "/") {
  await page.addInitScript(() => { try { localStorage.setItem("relais-effects", "off"); } catch { /* blocked */ } });
  await page.goto(path);
  await expect(page.locator("#root textarea, .bin-head").first()).toBeVisible({ timeout: 20_000 });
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
