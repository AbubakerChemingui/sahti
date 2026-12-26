// The page may run only its own scripts (Content-Security-Policy). A rule that is too strict would break a screen in
// silence, so the main screens are opened and nothing may be refused.
const { test, expect } = require("@playwright/test");
const { ADULT, api, register, signedIn } = require("./helpers");

test("no screen loads or runs anything the page policy refuses", async ({ page, context, request }) => {
  const refused = [];
  page.on("console", (m) => { if (/Content Security Policy/i.test(m.text())) refused.push(m.text()); });
  page.on("pageerror", (e) => refused.push(String(e)));

  await page.goto("/");   // the landing page: animations, inline styles, the late stylesheet
  await expect(page.locator(".hero2 h1")).toBeVisible();
  await expect.poll(() => page.evaluate(() => [...document.styleSheets].some((s) => (s.href || "").includes("/static/styles")))).toBe(true);
  await page.mouse.wheel(0, 3000);
  await page.waitForTimeout(500);

  const account = await register(request);
  await api(request, "POST", "/profiles", ADULT, account.accessToken);
  await signedIn(context, account);
  await page.goto("/#/");
  await page.reload();
  await expect(page.locator(".person")).toBeVisible();
  await page.goto("/#/profile/new/CHILD");
  await expect(page.locator("#fullName")).toBeVisible();
  expect(refused).toEqual([]);

  const injected = await page.evaluate(() => {   // code added to the page by a trick does not run
    document.getElementById("app").insertAdjacentHTML("beforeend", '<img src="data:," onerror="window.hacked = 1">');
    return new Promise((done) => setTimeout(() => done(window.hacked || 0), 300));
  });
  expect(injected).toBe(0);
});
