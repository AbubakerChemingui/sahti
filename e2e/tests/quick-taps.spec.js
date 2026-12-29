// Two buttons pressed quickly on a slow network: the last one wins. A screen that was still loading used to be drawn
// over the one opened after it, under the wrong address (found on 2026-12-29, when a slower computer ran these tests).
const { test, expect } = require("@playwright/test");
const { ADULT, api, register, signedIn } = require("./helpers");

async function family(request, context, language = "fr") {
  const account = await register(request, language);
  const { profileId } = await api(request, "POST", "/profiles", { ...ADULT, fullName: "Amel Test" }, account.accessToken);
  await signedIn(context, account, language);
  return { account, profileId };
}

/** Holds the replies to `url`. The function it returns lets them go and waits until the page could have drawn them. */
async function hold(page, url, method = "GET") {
  let release;
  const held = new Promise((resolve) => { release = resolve; });
  await page.route(url, async (route) => {
    if (route.request().method() === method) await held;
    await route.continue();
  });
  const asked = page.waitForRequest((r) => url.test(r.url()) && r.method() === method);
  return async () => {
    const late = page.waitForResponse((r) => url.test(r.url()) && r.request().method() === method);
    await asked;
    release();
    await (await late).finished();
    await page.waitForTimeout(400);
  };
}

const press = (page, name) => page.click(`#nav [data-nav="${name}"]`);
const address = (page) => page.evaluate(() => location.hash);
const onSettings = async (page) => {
  await expect(page.locator("#app #change-pw")).toBeVisible();
  expect(await address(page)).toBe("#/settings");
};

test("a screen that was left before it had loaded is not drawn over the next one", async ({ page, context, request }) => {
  await family(request, context);
  await page.goto("/#/");
  const letGo = await hold(page, /\/profiles\/[^/]+\/consultations\?page=1$/);
  await page.click("[data-history]");
  await press(page, "settings");
  await onSettings(page);
  await letGo();
  await onSettings(page);
  await expect(page.locator('#nav [data-nav="settings"]')).toHaveAttribute("aria-current", "page");
});

test("the same with a link: a slow form does not come back over the screen opened after it", async ({ page, context, request }) => {
  const { profileId } = await family(request, context);
  await page.goto("/#/");
  await expect(page.locator(".person")).toBeVisible();
  const letGo = await hold(page, new RegExp(`/profiles/${profileId}$`));
  await page.goto(`/#/profile/${profileId}`);
  await page.goto("/#/settings");
  await onSettings(page);
  await letGo();
  await onSettings(page);
});

test("after a screen that was left, the address and the back button still follow", async ({ page, context, request }) => {
  const { account, profileId } = await family(request, context);
  const { consultationId } = await api(request, "POST", "/consultations", { profileId }, account.accessToken);
  await page.goto("/#/");
  await expect(page.locator(".person")).toBeVisible();
  const letGo = await hold(page, new RegExp(`/consultations/${consultationId}$`));
  await page.goto(`/#/consult/${consultationId}`);
  await press(page, "settings");
  await onSettings(page);
  await letGo();
  await onSettings(page);
  await press(page, "home");
  await expect(page.locator(".person")).toBeVisible();
  expect(await address(page)).toBe("#/");
  await page.goBack();
  await onSettings(page);
  await page.goBack();   // the consultation itself, which can open now
  await expect(page.locator("#txt")).toBeVisible();
});

test("the back button pressed, then another screen before the first has loaded", async ({ page, context, request }) => {
  await family(request, context);
  await page.goto("/#/");
  await expect(page.locator(".person")).toBeVisible();
  await press(page, "settings");
  await onSettings(page);
  const letGo = await hold(page, /\/api\/v1\/profiles$/);
  await page.goBack();
  await press(page, "settings");
  await onSettings(page);
  await letGo();
  await onSettings(page);
});

test("the language changed, then home at once: home stays, in the new language", async ({ page, context, request }) => {
  await family(request, context);
  await page.goto("/#/settings");
  await onSettings(page);
  const letGo = await hold(page, /\/api\/v1\/me$/, "PATCH");
  await page.click("#app [data-lang=ar]");
  await press(page, "home");
  await expect(page.locator(".person")).toBeVisible();
  await letGo();
  await expect(page.locator(".person")).toBeVisible();
  expect(await address(page)).toBe("#/");
  await expect(page.locator("html")).toHaveAttribute("dir", "rtl");
});
