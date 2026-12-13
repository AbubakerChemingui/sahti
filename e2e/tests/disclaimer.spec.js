// The disclaimer gate (SRS FR-05, AC-04, API-08; ADR 0007): when a new disclaimer version exists, the app shows it
// before anything else and sends nothing else until it is acknowledged.
const { test, expect } = require("@playwright/test");
const { ADULT, PASSWORD, api, auditEvents, register, signedIn, sql } = require("./helpers");

test.use({ viewport: { width: 412, height: 900 } });

/** An account with a profile that acknowledged an older version than the current one (d-1). */
async function staleAccount(request, language = "fr") {
  const account = await register(request, language);
  await api(request, "POST", "/profiles", ADULT, account.accessToken);
  sql("UPDATE users SET disclaimer_version = 'd-0' WHERE email = ?", [account.email]);
  return account;
}

/** Records the API requests, their statuses and the page errors. */
function watch(page) {
  const seen = { sent: [], statuses: [], errors: [] };
  page.on("request", (r) => {
    const url = new URL(r.url());
    if (url.pathname.startsWith("/api/v1/")) seen.sent.push(`${r.method()} ${url.pathname}`);
  });
  page.on("response", (r) => {
    if (new URL(r.url()).pathname.startsWith("/api/v1/")) seen.statuses.push(r.status());
  });
  page.on("pageerror", (e) => seen.errors.push(String(e)));
  return seen;
}

test("a deep link shows the disclaimer first, sends nothing else, then opens the screen asked for",
  async ({ page, context, request }) => {
    const account = await staleAccount(request);
    await signedIn(context, account);
    const seen = watch(page);

    await page.goto("/#/settings");
    await expect(page.locator("#ack")).toHaveText("J'ai compris.");
    await expect(page.locator("#app")).toContainText("pas un remplacement de votre médecin");
    expect(await page.$$eval("#nav [data-nav]", (els) => els.map((e) => e.dataset.nav))).toEqual(["logout"]);
    expect(seen.sent.every((s) => s === "GET /api/v1/me" || s === "GET /api/v1/health")).toBe(true);
    expect(seen.statuses.every((s) => s < 400)).toBe(true);

    const acknowledged = page.waitForResponse((r) => r.url().endsWith("/api/v1/me/disclaimer-ack"));
    await page.click("#ack");
    const ack = await acknowledged;
    expect(ack.status()).toBe(201);
    expect((await ack.json()).ackId).toMatch(/^[0-9a-f]{32}$/);
    expect(ack.request().postDataJSON()).toEqual({ version: "d-1" });
    await expect(page.locator("#del")).toBeVisible();
    expect(await page.evaluate(() => location.hash)).toBe("#/settings");
    expect(sql("SELECT disclaimer_version FROM users WHERE email = ?", [account.email])[0].disclaimer_version)
      .toBe("d-1");
    expect(auditEvents(account.email, "DISCLAIMER_ACK")).toHaveLength(2);   // at sign-up, then now
    expect(seen.errors).toEqual([]);
  });

test("logging out from the disclaimer opens the login screen and acknowledges nothing",
  async ({ page, context, request }) => {
    const account = await staleAccount(request);
    await signedIn(context, account);
    const seen = watch(page);
    await page.goto("/#/");
    await expect(page.locator("#ack")).toBeVisible();
    await page.click('#nav [data-nav="logout"]');
    await expect(page.locator("#submit")).toBeVisible();
    expect(await page.evaluate(() => location.hash)).toBe("#/login");
    expect(auditEvents(account.email, "DISCLAIMER_ACK")).toHaveLength(1);   // only the one at sign-up
    expect(seen.errors).toEqual([]);
  });

test("logging in with an older version shows the disclaimer first, then home", async ({ page, request }) => {
  const account = await staleAccount(request);
  const seen = watch(page);
  await page.goto("/#/login");
  await page.fill("#email", account.email);
  await page.fill("#pw", PASSWORD);
  await page.click("#submit");
  await page.click("#ack");
  await expect(page.locator(".person")).toContainText("Sami Test");
  expect(await page.evaluate(() => location.hash)).toBe("#/");
  expect(seen.errors).toEqual([]);
});

test("in Arabic the disclaimer is in Arabic, right to left", async ({ page, context, request }) => {
  const account = await staleAccount(request, "ar");
  await signedIn(context, account, "ar");
  const seen = watch(page);
  await page.goto("/#/");
  await expect(page.locator("#ack")).toHaveText("فهمت.");
  await expect(page.locator("#app")).toContainText("ليس بديلًا عن طبيبك");
  expect(await page.getAttribute("html", "dir")).toBe("rtl");
  await page.click("#ack");
  await expect(page.locator(".person")).toContainText("Sami Test");
  expect(seen.errors).toEqual([]);
});

test("a new account goes straight to its profile editor: it acknowledged the current version at sign-up",
  async ({ page }) => {
    const seen = watch(page);
    await page.goto("/#/login");
    await page.click("#to-signup");
    await page.fill("#email", `e2e-new-${Date.now()}@example.tn`);
    await page.fill("#pw", PASSWORD);
    for (const box of ["#adult", "#consent", "#disc"]) await page.check(box);
    await page.click("#submit");
    await expect(page.locator("#fullName")).toBeVisible();
    expect(seen.sent.filter((s) => s.endsWith("/disclaimer-ack"))).toEqual([]);
    expect(seen.errors).toEqual([]);
  });
