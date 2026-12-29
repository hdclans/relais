import { expect, test } from "@playwright/test";
import { expectAccessible, open, reset, upload } from "./helpers.js";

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
  await row.locator(".primary").click();
  await expect.poll(() => page.evaluate(() => navigator.clipboard.readText())).toBe("Réseau : 10.0.0.1\n\tCâble à changer");
});

// A real 40 x 30 picture, as a screenshot tool leaves it in the clipboard, with or without text next to it.
const paste = (page, { on = "body", name = "image.png", text } = {}) => page.evaluate(async args => {
  const canvas = Object.assign(document.createElement("canvas"), { width: 40, height: 30 });
  canvas.getContext("2d").fillRect(0, 0, 40, 30);
  const blob = await new Promise(resolve => canvas.toBlob(resolve, "image/png"));
  const data = new DataTransfer();
  data.items.add(new File([blob], args.name, { type: "image/png" }));
  if (args.text) data.setData("text/plain", args.text);
  const event = new ClipboardEvent("paste", { clipboardData: data, bubbles: true, cancelable: true });
  document.querySelector(args.on).dispatchEvent(event);
  return event.defaultPrevented;
}, { on, name, text });

const loadedWidth = image => image.evaluate(img => (img.complete ? img.naturalWidth : 0));

test("a screenshot pasted in the text field is shared, with a preview on every page", async ({ page, context }) => {
  const other = await context.newPage();
  await open(other);
  await paste(page, { on: "#root textarea" });
  for (const each of [page, other]) {
    await expect(each.locator(".file-list .file-name").first()).toHaveText(/^image \d{4}-\d\d-\d\d \d\d-\d\d-\d\d\.png$/);
    await expect.poll(() => loadedWidth(each.locator(".preview img"))).toBe(40);
  }
  await expect(page.locator("#root textarea")).toHaveValue("");
});

test("a preview opens at full size, closes with Escape and the picture is copied", async ({ page, context }) => {
  await context.grantPermissions(["clipboard-read", "clipboard-write"]);
  await paste(page, { name: "capture.png" });
  const row = page.locator(".file-list li", { hasText: "capture.png" });
  await row.locator(".preview").click();
  const viewer = row.locator("dialog.viewer");
  await expect(viewer).toBeVisible();
  await expect.poll(() => loadedWidth(viewer.locator("img"))).toBe(40);
  await expectAccessible(page);
  await page.keyboard.press("Escape");
  await expect(viewer).toBeHidden();
  await row.locator(".file-actions .primary").click();
  await expect.poll(() => page.evaluate(async () => (await navigator.clipboard.read())[0].types)).toEqual(["image/png"]);
});

test("text copied with its picture stays text, unless pasted over the files", async ({ page }) => {
  await page.locator("h1").hover();
  expect(await paste(page, { on: "#root textarea", text: "A1\tB1" })).toBe(false);
  expect(await paste(page, { text: "A1\tB1" })).toBe(false);
  await page.locator(".files-zone").hover();
  expect(await paste(page, { name: "cells.png", text: "A1\tB1" })).toBe(true);
  await expect(page.locator(".file-list .file-name")).toHaveText(["cells.png"]);
});

test("a file that is not the picture its name says has no preview", async ({ page }) => {
  await upload(page, "faux.png", "<script>window.pwned = 1</script>");
  await expect(page.locator(".preview")).toHaveCount(0);
  await expect(page.locator(".file-list li")).toHaveCount(1);
});

test("nothing is shared by a paste in the trash", async ({ page }) => {
  await page.goto("/#bin");
  await expect(page.locator(".bin-head")).toBeVisible();
  expect(await paste(page)).toBe(false);
});
