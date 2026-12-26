// Sign-in in the web client (SRS SEC-01, API-03, API-05; ADR 0006): the access token is renewed without the user
// noticing, and logging out ends the sign-in on the server.
const { test, expect } = require("@playwright/test");
const { ADULT, api, register, signedIn } = require("./helpers");

test("an expired access token is renewed without the user noticing", async ({ page, context, request }) => {
  const account = await register(request);
  await context.addInitScript((refresh) => {
    if (sessionStorage.getItem("sahti.e2e")) return;
    sessionStorage.setItem("sahti.e2e", "1");
    sessionStorage.setItem("sahti.token", "expired.or.bad");
    sessionStorage.setItem("sahti.refresh", refresh);
  }, account.refreshToken);
  const renewed = page.waitForResponse((r) => r.url().endsWith("/api/v1/auth/refresh"));
  await page.goto("/");
  expect((await renewed).status()).toBe(200);
  await expect(page.locator('#nav [data-nav="logout"]')).toBeVisible();
  expect(await page.evaluate(() => location.hash)).not.toBe("#/login");
  const [token, refresh] = await page.evaluate(() => [sessionStorage.getItem("sahti.token"),
    sessionStorage.getItem("sahti.refresh")]);
  expect(token.split(".")).toHaveLength(3);   // a new JWT access token
  expect(refresh).not.toBe(account.refreshToken);   // the refresh token is used up and replaced (rotation)
});

test("a reply that arrives after logging out never shows the profiles again", async ({ page, context, request }) => {
  const account = await register(request);
  await signedIn(context, account);
  await api(request, "POST", "/profiles", { ...ADULT, fullName: "Amel Test" }, account.accessToken);
  let release;
  const held = new Promise((resolve) => { release = resolve; });
  await page.route("**/api/v1/profiles", async (route) => { await held; await route.continue(); });
  await page.goto("/#/");
  await page.click('#nav [data-nav="logout"]');
  await expect(page.locator("#submit")).toBeVisible();
  const late = page.waitForResponse((r) => r.url().endsWith("/api/v1/profiles"));
  release();
  await (await late).finished();
  await page.waitForTimeout(300);   // time for the late reply to be drawn, if it were
  await expect(page.locator("#submit")).toBeVisible();
  await expect(page.locator("body")).not.toContainText("Amel Test");
});

test("logging out sends the refresh token and ends the sign-in on the server", async ({ page, context, request }) => {
  const account = await register(request);
  await signedIn(context, account);
  await page.goto("/#/");
  const loggedOut = page.waitForResponse((r) => r.url().endsWith("/api/v1/auth/logout"));
  await page.click('#nav [data-nav="logout"]');
  const reply = await loggedOut;
  expect(reply.status()).toBe(204);
  expect(reply.request().postDataJSON()).toEqual({ refreshToken: account.refreshToken });
  await expect(page.locator("#submit")).toBeVisible();
  expect(await page.evaluate(() => [sessionStorage.getItem("sahti.token"), sessionStorage.getItem("sahti.refresh")]))
    .toEqual([null, null]);
  const refused = await request.post("/api/v1/auth/refresh", { data: { refreshToken: account.refreshToken } });
  expect(refused.status()).toBe(401);
});

for (const language of ["fr", "ar"]) {
  test(`the logout button is on the screen at every phone and tablet width (${language})`, async ({ page, context, request }) => {
    const account = await register(request, language);
    await signedIn(context, account, language);
    await page.goto("/#/");
    await expect(page.locator('#nav [data-nav="logout"]')).toBeVisible();
    const cutOff = [];
    for (let width = 320; width <= 800; width += 10) {
      await page.setViewportSize({ width, height: 800 });
      const inside = await page.evaluate(() => {
        const box = document.querySelector('#nav [data-nav="logout"]').getBoundingClientRect();
        return box.left >= 0 && box.right <= window.innerWidth;
      });
      if (!inside) cutOff.push(width);
    }
    expect(cutOff).toEqual([]);
  });
}
