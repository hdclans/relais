import { expect, test } from "@playwright/test";
import { expectAccessible, expectNoOverflow, expectToolBar, openLogin, reset, signIn } from "./helpers.js";

// TEAMPASTE_LANG=auto: the browser's language, and a switch.
const page = locale => async ({ browser, baseURL }, use) => {
  const context = await browser.newContext({ locale, baseURL });
  await use(await context.newPage());
  await context.close();
};
const it = test.extend({ french: page("fr-FR"), english: page("en-GB"), german: page("de-DE") });
const html = p => p.locator("html");

it("pages follow the browser, French when it asks for neither", async ({ french, english, german }) => {
  await openLogin(french);
  await expect(html(french)).toHaveAttribute("lang", "fr");
  await openLogin(english);
  await expect(html(english)).toHaveAttribute("lang", "en");
  await openLogin(german);
  await expect(html(german)).toHaveAttribute("lang", "fr");
});

it("the switch changes the sign-in page, then the app, and is remembered", async ({ english }) => {
  await openLogin(english);
  await expectAccessible(english);
  await english.getByRole("button", { name: "Français" }).click();
  await expect(html(english)).toHaveAttribute("lang", "fr");
  await signIn(english, "wrong password");
  await expect(english.getByRole("alert")).toHaveText("Mot de passe incorrect");
  await signIn(english);
  await expect(english.locator(".drop-title")).toHaveText("Glisser des fichiers ici");

  await english.locator(".language", { hasText: "English" }).click();
  await expect(html(english)).toHaveAttribute("lang", "en");
  await expect(english.locator(".drop-title")).toHaveText("Drop files here");
  await english.reload();
  await expect(english.locator(".drop-title")).toHaveText("Drop files here");
  await expect(english.locator(".language")).toHaveText("Français");
});

it("the header holds from 320 to 1440 px with the switch and Sign out, offline too", async ({ french }) => {
  await openLogin(french);
  await signIn(french);
  await expect(french.locator(".language")).toBeVisible();
  await reset(french);
  await expectAccessible(french);
  await french.route("**/events", route => route.abort());
  await french.reload();
  await expect(french.locator(".offline")).toBeVisible();
  for (const width of [320, 390, 640, 768, 900, 1024, 1440]) {
    await french.setViewportSize({ width, height: 800 });
    await expectNoOverflow(french, `${width} px`);
    await expectToolBar(french, 4);
    const [title, end, tools] = await Promise.all(["h1", ".header-end", ".tools"].map(s => french.locator(s).boundingBox()));
    const left = Math.min(...await french.locator(".header-end > *").evaluateAll(all => all.map(e => e.getBoundingClientRect().left)));
    expect(left, `${width} px`).toBeGreaterThan(title.x + 100);
    if (Math.abs(end.y - tools.y) < 20) expect(left, `${width} px`).toBeGreaterThan(tools.x + tools.width);
  }
});
