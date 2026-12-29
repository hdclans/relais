import { expect, test } from "@playwright/test";
import {
  ACCOUNT, expectAccessible, expectNoOverflow, expectSignOutInCorner, expectToolBar, loginPage, open, openLogin, openSignedIn, reset, send, signIn,
} from "./helpers.js";

const error = page => page.getByRole("alert");
const field = page => page.locator("input[type=password]");
const submit = page => page.locator("#login [type=submit]");
const signOut = page => page.locator(".logout");
const provider = page => page.getByRole("link", { name: /localhost/ });

test.describe("password mode", () => {
  test("a wrong password is refused, the right one opens TeamPaste and the session outlives a reload", async ({ page }) => {
    await openLogin(page);
    await expect(page.getByLabel("Mot de passe", { exact: true })).toBeFocused();
    await expect(submit(page)).toHaveText("Se connecter");
    await expect(page.getByRole("link")).toHaveCount(0);

    await signIn(page, "not the password");
    await expect(error(page)).toHaveText("Mot de passe incorrect");
    await expect(field(page)).toBeFocused();
    await expect(field(page)).toHaveValue("");
    await expect(field(page)).toHaveAttribute("aria-invalid", "true");

    await signIn(page);
    await expect(signOut(page)).toHaveAccessibleName("Se déconnecter");
    await reset(page);
    await send(page, "hostname");

    await page.reload();
    await expect(page.locator(".clip--latest pre")).toHaveText("hostname");
    await expect(page).toHaveURL("/");
  });

  test("the password shows on request and hides again before it is sent", async ({ page }) => {
    await openLogin(page);
    const input = page.getByLabel("Mot de passe", { exact: true });
    const show = page.getByRole("button", { name: "Afficher le mot de passe" });
    await input.fill("not the password");
    await show.click();
    await expect(input).toHaveAttribute("type", "text");
    await expect(input).toBeFocused();
    await expect(show).toHaveAttribute("aria-pressed", "true");
    await page.keyboard.press("Enter");
    await expect(error(page)).toHaveText("Mot de passe incorrect");
    await expect(input).toHaveAttribute("type", "password");
    await expect(show).toHaveAttribute("aria-pressed", "false");
  });

  test("the lights of the picture move only with a graphics card", async ({ page }) => {
    const scene = page.locator("#scene");
    await page.route("**/static/shared.js", route => route.fulfill({ body: "window.teampasteSwitchLanguage = () => {}; window.teampasteSoftwareRendering = () => true;" }));
    await openLogin(page);
    await expect(submit(page)).toBeEnabled();
    await expect(scene).toHaveAttribute("src", "/static/login.svg");

    await page.unroute("**/static/shared.js");
    await page.route("**/static/shared.js", route => route.fulfill({ body: "window.teampasteSwitchLanguage = () => {}; window.teampasteSoftwareRendering = () => false;" }));
    await page.reload();
    await expect(scene).toHaveAttribute("src", "/static/login.svg#live");
    const before = await scene.screenshot();
    await expect.poll(async () => before.equals(await scene.screenshot())).toBe(false);
  });

  for (const reducedMotion of ["no-preference", "reduce"]) {
    test(`shooting stars, prefers-reduced-motion: ${reducedMotion}`, async ({ page }) => {
      await page.emulateMedia({ reducedMotion });
      await page.addInitScript(() => { Math.random = () => 0; });  // the first one after 1.5 s
      await openLogin(page);
      const flying = () => page.evaluate(() => document.getElementById("meteor").getAnimations().length);
      if (reducedMotion === "reduce") {
        await page.waitForTimeout(2200);
        expect(await flying()).toBe(0);
      } else await expect.poll(flying, { intervals: [100] }).toBe(1);
    });
  }

  test("a rate limit and a lost server are explained, and the button works again", async ({ page }) => {
    await openLogin(page);
    await page.route("**/auth/password", route => route.fulfill({ status: 429, body: "Trop de demandes\n" }));
    await signIn(page);
    await expect(error(page)).toHaveText("Trop de demandes");
    await expect(submit(page)).toBeEnabled();
    await page.unroute("**/auth/password");
    await page.route("**/auth/password", route => route.abort());
    await signIn(page);
    await expect(error(page)).toHaveText("TeamPaste ne répond pas. Réessayer dans un instant.");
    await page.unroute("**/auth/password");
    await signIn(page);
    await expect(signOut(page)).toBeVisible();
  });

  test("without login.js the password goes nowhere", async ({ page }) => {
    await page.route("**/static/login.js", route => route.abort());
    await openLogin(page);
    const sent = [];
    page.on("request", request => sent.push(request.url()));
    await signIn(page);
    await submit(page).click({ force: true });
    await expect(page).toHaveURL("/");
    await expect(field(page)).not.toHaveValue("");
    expect(sent).toEqual([]);
  });

  test("signing out in one tab sends the other to the sign-in page", async ({ page, context }) => {
    await openSignedIn(page);
    const other = await context.newPage();
    await open(other);
    await signOut(page).click();
    await expect(loginPage(page)).toBeVisible();
    // Its live stream ends at once, the next one is refused (401), then the page reloads.
    await expect(loginPage(other)).toBeVisible({ timeout: 15_000 });
    await expect(submit(other)).toBeEnabled();
  });

  test("a sign-out that fails says so and keeps the page", async ({ page }) => {
    await openSignedIn(page);
    await page.route("**/auth/logout", route => route.abort());
    await signOut(page).click();
    await expect(page.locator(".notice")).toContainText("Déconnexion impossible");
    await expect(signOut(page)).toBeVisible();
  });

  test("no serious accessibility issue on the sign-in page and with the Sign out button", async ({ page }) => {
    await openLogin(page);
    await expectAccessible(page);
    await signIn(page, "not the password");
    await expect(error(page)).not.toBeEmpty();
    await expectAccessible(page);
    await signIn(page);
    await expect(signOut(page)).toBeVisible();
    await expectAccessible(page);
  });

  for (const width of [320, 390, 768, 1024, 1440]) {
    test(`sign-in page and header hold at ${width} px`, async ({ page }) => {
      await page.setViewportSize({ width, height: 900 });
      await openLogin(page);
      await expectNoOverflow(page, "sign-in");
      await signIn(page);
      await expect(signOut(page)).toBeVisible();
      await reset(page);
      // Something in the trash, so its button carries a count.
      await send(page, "hostname");
      await page.locator(".clip--latest button[title]").last().click();
      await expect(page.locator(".tool-bin .badge")).toHaveText("1");
      await expectNoOverflow(page, "main");
      await expectToolBar(page, 4);
      await expectSignOutInCorner(page);
    });
  }
});

test.describe("oidc mode", () => {
  test("signing in through the provider opens TeamPaste with the account on the Sign out button", async ({ page }) => {
    await openLogin(page);
    await expect(field(page)).toBeHidden();
    await expect(provider(page)).toHaveText(/^Sign in with localhost/);
    // English only: the same characters as english.spec.js.
    expect((await loginPage(page).innerText()).match(/[^\t\n -~]/g)).toBeNull();
    await expectAccessible(page);

    await provider(page).click();
    await expect(signOut(page)).toHaveAttribute("title", `Sign out (${ACCOUNT})`);
    await expect(page).toHaveURL("/");
    await expectAccessible(page);
    await page.reload();
    await expect(signOut(page)).toBeVisible();

    await signOut(page).click();
    await expect(provider(page)).toBeVisible();
  });

  test("the button carries the logo of the provider", async ({ page }) => {
    await openLogin(page);
    const logo = () => provider(page).evaluate(async link => {
      const image = new Image();
      image.src = getComputedStyle(link, "::before").backgroundImage.slice(5, -2);
      await image.decode();
      return image.src;
    });
    for (const brand of ["other", "microsoft", "google"]) {
      await provider(page).evaluate((link, name) => { link.dataset.brand = name; }, brand);
      expect(await logo()).toContain(`/static/providers/${brand}.svg`);
      await expectAccessible(page);
    }
  });

  test("a callback that is not ours is refused and its code leaves the address", async ({ page }) => {
    await openLogin(page);
    await page.goto("/auth/callback?code=abc&state=def");
    await expect(error(page)).toHaveText("The sign-in did not go through. Try again.");
    await expect(page).toHaveURL("/");
    await expectAccessible(page);
    await provider(page).click();
    await expect(signOut(page)).toBeVisible();
  });

  test.describe("with an account that is not allowed", () => {
    test.use({ baseURL: "http://localhost:8794" });

    test("the refusal names the account, and the page keeps no code in its address", async ({ page }) => {
      await openLogin(page);
      await provider(page).click();
      await expect(error(page)).toHaveText(`Le compte ${ACCOUNT} n'a pas accès à TeamPaste.`);
      await expect(page).toHaveURL("/");
      await expect(provider(page)).toHaveText(/^Se connecter avec localhost/);
      await expectAccessible(page);
      expect((await page.request.get("/api")).status()).toBe(401);
    });
  });
});
