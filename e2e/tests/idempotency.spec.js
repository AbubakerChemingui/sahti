// The web client's Idempotency-Key and retries (SRS API-18, API-27 – API-29, §14.3; ADR 0006).
const { test, expect } = require("@playwright/test");
const { ADULT, UUID4, api, register, signedIn } = require("./helpers");

test.use({ viewport: { width: 412, height: 900 } });

/** Answers the question on screen ("no", or 2 for a number) and waits for the next question. */
async function answerCurrent(page) {
  const question = await page.textContent("#qtext");
  const reply = page.waitForResponse((r) => r.url().endsWith("/answers") && r.request().method() === "POST"
    && r.status() === 200);
  if (await page.$("#num")) {
    await page.fill("#num", "2");
    await page.click("#num-ok");
  } else {
    await page.click('[data-v="NO"]');
  }
  await reply;
  await page.waitForFunction((before) => {
    const now = document.querySelector("#qtext");
    return !now || now.textContent !== before;
  }, question);
}

test("answers, confirmations and undo carry a key, a lost reply is sent again with it, nothing else is retried",
  async ({ page, context, request }) => {
    const account = await register(request);
    const profile = await api(request, "POST", "/profiles", ADULT, account.accessToken);
    await signedIn(context, account);
    const sent = [];
    page.on("request", (r) => {
      const url = new URL(r.url());
      if (url.pathname.startsWith("/api/v1/")) {
        sent.push({ method: r.method(), path: url.pathname, key: r.headers()["idempotency-key"] || null });
      }
    });
    const errors = [];
    page.on("pageerror", (e) => errors.push(String(e)));
    let cid;
    const answers = async () => (await api(request, "GET", `/consultations/${cid}`, null, account.accessToken)).answers
      .length;

    await test.step("own words: the confirmation carries a key, the own-words request does not", async () => {
      await page.goto(`/#/start/${profile.profileId}`);
      await page.click("#no");
      await page.fill("#txt", "J'ai le nez qui coule, j'éternue et je tousse depuis 2 jours");
      await page.click("#send");
      await page.waitForSelector(".converted");
      await page.click("#ok");
      await page.waitForSelector("#qtext");
      cid = (await page.evaluate(() => location.hash)).split("/").pop();
      const confirmation = sent.find((s) => s.path.endsWith("/description/confirmations"));
      expect(confirmation.key).toMatch(UUID4);
      expect(sent.find((s) => s.path.endsWith("/description")).key).toBeNull();
    });

    let stored;
    await test.step("an answer carries a key and is stored once", async () => {
      stored = await answers();
      await answerCurrent(page);
      expect(sent.filter((s) => s.path.endsWith("/answers")).pop().key).toMatch(UUID4);
      expect(await answers()).toBe(stored + 1);
    });

    await test.step("undo carries a key and removes exactly one answer", async () => {
      const undone = page.waitForResponse((r) => r.url().endsWith("/answers/undo") && r.status() === 200);
      await page.click("#undo");
      await undone;
      expect(sent.filter((s) => s.path.endsWith("/answers/undo")).pop().key).toMatch(UUID4);
      expect(await answers()).toBe(stored);
    });

    await test.step("a lost reply: sent again after 1 s with the same key, and applied once", async () => {
      // The server applies the answer, but the browser never gets the reply.
      let lost = false;
      await page.route("**/answers", async (route) => {
        if (route.request().method() !== "POST" || lost) return route.continue();
        lost = true;
        await route.fetch();
        return route.abort("failed");
      });
      const before = sent.length;
      const start = Date.now();
      await answerCurrent(page);
      const attempts = sent.slice(before).filter((s) => s.path.endsWith("/answers"));
      expect(attempts).toHaveLength(2);
      expect(attempts[0].key).toMatch(UUID4);
      expect(attempts[1].key).toBe(attempts[0].key);
      expect(Date.now() - start).toBeGreaterThanOrEqual(1000);
      expect(await answers()).toBe(stored + 1);
      await expect(page.locator("#err")).toHaveText("");
      await page.unroute("**/answers");
    });

    await test.step("a request without a key is sent once, and the user is told the connection was lost",
      async () => {
        await page.route("**/api/v1/consultations",
          (route) => (route.request().method() === "POST" ? route.abort("failed") : route.continue()));
        const before = sent.length;
        await page.goto(`/#/start/${profile.profileId}`);
        await page.click("#no");
        await expect(page.locator("p.error")).toContainText("Connexion perdue");
        await page.waitForTimeout(1500);   // longer than the first retry delay: no second attempt may follow
        const starts = sent.slice(before).filter((s) => s.method === "POST" && s.path === "/api/v1/consultations");
        expect(starts).toHaveLength(1);
        await page.unroute("**/api/v1/consultations");
      });

    await test.step("a GET is retried after a 503, and the screen loads", async () => {
      let failed = false;
      await page.route("**/api/v1/profiles", (route) => {
        if (route.request().method() !== "GET" || failed) return route.continue();
        failed = true;
        return route.fulfill({ status: 503, contentType: "application/json",
          body: JSON.stringify({ error: { code: "E-DATA-002", message: "x", traceId: "t" } }) });
      });
      const before = sent.length;
      await page.goto("/#/");
      await expect(page.getByText("Sami Test")).toBeVisible({ timeout: 8000 });
      const gets = sent.slice(before).filter((s) => s.method === "GET" && s.path === "/api/v1/profiles");
      expect(gets).toHaveLength(2);
    });

    expect(errors).toEqual([]);
  });
