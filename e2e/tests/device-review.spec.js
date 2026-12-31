// Found while going through every screen on phone, tablet and computer sizes (2026-12-26).
const fs = require("fs");
const { test, expect } = require("@playwright/test");
const { ADULT, api, register, signedIn } = require("./helpers");

const AXE = fs.readFileSync(require.resolve("axe-core/axe.min.js"), "utf8");

const CHILD = { ...ADULT, relation: "CHILD", fullName: "Yassine Test", dateOfBirth: `${new Date().getFullYear() - 7}-01-10`, weightKg: 22 };

/* NFR-13 on the screen that is shown: nothing wider than the phone, targets of 48, and 18 for all that must be read. A caption
   (the banner, a tag, a part of the day, a date…) may be smaller, from 14. What is aria-hidden is a drawing. Then axe looks
   for the faults of WCAG 2.2 AA that a program can see: contrast, names for a screen reader, order of the titles. */
const CAPTIONS = ".draft-banner, .tag, .mono, .progress, .slot, .when, .small, small, .leaf .ui, .box3d, .brand";
async function fits(page, name) {
  const found = await page.evaluate((captions) => {
    const seen = (e) => { const r = e.getBoundingClientRect(); return r.width > 2 && getComputedStyle(e).visibility !== "hidden" && !e.closest("[aria-hidden=true], .skip"); };
    const label = (e) => (e.innerText || e.id).trim().slice(0, 24);
    const targets = [...document.querySelectorAll("button, a[href], select, textarea, input:not([type=checkbox]):not([type=radio]), label.chip, label.check")]
      .filter((e) => seen(e) && !e.closest("p, footer")).map((e) => [e, e.getBoundingClientRect()])
      .filter(([, r]) => Math.min(r.width, r.height) < 47.5).map(([e, r]) => `${label(e)} ${Math.round(r.width)} x ${Math.round(r.height)}`);
    const texts = new Set(), walk = document.createTreeWalker(document.body, NodeFilter.SHOW_TEXT);
    while (walk.nextNode()) {
      const e = walk.currentNode.parentElement;
      if (!walk.currentNode.textContent.trim() || !e || e.closest("script, style, noscript, option") || !seen(e)) continue;
      const size = parseFloat(getComputedStyle(e).fontSize);
      if (size < (e.closest(captions) ? 13.9 : 17.9)) texts.add(`${label(e)} ${size}`);
    }
    return { wide: document.documentElement.scrollWidth - document.documentElement.clientWidth, targets, texts: [...texts] };
  }, CAPTIONS);
  expect(found, name).toEqual({ wide: 0, targets: [], texts: [] });
  await page.evaluate(() => Promise.all(document.getAnimations().filter((a) => a.effect.getComputedTiming().endTime !== Infinity)
    .map((a) => a.finished.catch(() => {}))));   // a text that fades in has no contrast yet
  await page.evaluate(AXE);
  const faults = await page.evaluate(async () => (await window.axe.run(document)).violations.map((v) => `${v.id}: ${v.nodes.map((n) => n.target.join(" ")).join(", ")}`));
  expect(faults, name).toEqual([]);
}

for (const lang of ["fr", "ar"]) {
  test(`every screen fits the smallest phone, can be read and can be tapped (${lang})`, async ({ page, context, request }) => {
    test.setTimeout(90_000);
    await page.setViewportSize({ width: 320, height: 568 });
    await context.addInitScript((l) => { if (!sessionStorage.getItem("sahti.lang")) sessionStorage.setItem("sahti.lang", l); }, lang);
    await page.goto("/");
    await expect(page.locator(".hero2 h1")).toBeVisible();
    await fits(page, "landing");
    await page.goto("/#/reset");
    await page.reload();
    await expect(page.locator("#email")).toBeVisible();
    await fits(page, "a forgotten password");

    const account = await register(request, lang);
    const { profileId } = await api(request, "POST", "/profiles", { ...ADULT, fullName: "Marie-Antoinette Ben Abderrahmane-Trabelsi",
      allergies: [{ termCode: "ALG_NSAID" }], allergiesNone: false }, account.accessToken);
    await signedIn(context, account, lang);
    for (const [path, shown] of [["/", ".person"], ["/settings", "#del"], [`/profile/${profileId}`, "#submit"], [`/start/${profileId}`, ".answer"]]) {
      await page.goto("/#" + path);
      await page.reload();
      await expect(page.locator(shown).first()).toBeVisible();
      await fits(page, path);
    }

    // a consultation, from the own words to the result, with a danger notice on the way
    await page.click("#no");
    await page.fill("#txt", lang === "fr" ? "J'ai mal à la gorge et de la fièvre depuis 10 jours" : "عندي ألم في الحلق وحرارة منذ 10 أيام");
    await fits(page, "own words");
    await page.click("#send");
    await expect(page.locator("#ok")).toBeVisible();
    await fits(page, "what was understood");
    await page.click("#ok");
    const seen = new Set();
    for (let shown = ""; shown !== "the result";) {
      shown = await page.waitForFunction(() => {
        const is = (selector) => { const e = document.querySelector(selector); return e && e.getClientRects().length && !e.dataset.done; };
        return (is("#danger-ok") && "the danger notice") || (is(".result-head") && "the result") || (is("#num") && "a number") || (is("#qtext") && "a question");
      }).then((found) => found.jsonValue());
      if (!seen.has(shown)) await fits(page, shown);
      seen.add(shown);
      const swallowing = shown === "a question" && /avalant|البلع/.test(await page.locator("#qtext").innerText());
      await page.evaluate(() => document.querySelectorAll("#danger-ok, #num, #qtext").forEach((e) => { e.dataset.done = "1"; }));   // the next screen is a new one
      if (shown === "the danger notice") {
        await page.click("#danger-ok");
        await page.evaluate(() => document.querySelectorAll("#app [data-done]").forEach((e) => delete e.dataset.done));
      } else if (shown === "a number") { await page.fill("#num", "10"); await page.click("#num-ok"); } else if (shown === "a question") {
        await page.click(`button.answer[data-v=${swallowing ? "YES" : "NO"}]`);
      }
    }
    expect([...seen]).toEqual(expect.arrayContaining(["the danger notice", "a question", "the result"]));
    await expect(page.locator(".dose-label").first()).toBeVisible();
    await page.goto("/#/history/" + profileId);
    await expect(page.locator(".history li")).toHaveCount(1);
    await fits(page, "the history");
  });
}

test("for a child, each question names the child, and a reload keeps the first screen", async ({ page, context, request }) => {
  const account = await register(request);
  const { profileId } = await api(request, "POST", "/profiles", CHILD, account.accessToken);
  await signedIn(context, account);
  await page.goto(`/#/start/${profileId}`);
  await page.fill("#w", "22");
  await page.click("[data-sure=yes]");
  await page.click("#no");
  await expect(page.locator("#txt")).toBeVisible();
  await expect(page.locator(".for-child")).toContainText("Yassine Test");
  await page.reload();
  await expect(page.locator("#txt")).toBeVisible();   // and not the first question
  await page.click("#skip");
  await expect(page.locator("h1#qtext")).toBeVisible();
});

test("a profile is deleted after a second confirmation, with its consultations", async ({ page, context, request }) => {
  const account = await register(request);
  const { profileId } = await api(request, "POST", "/profiles", CHILD, account.accessToken);
  await api(request, "POST", "/consultations", { profileId }, account.accessToken);
  await signedIn(context, account);
  await page.goto(`/#/profile/${profileId}`);
  await page.click("#delete");
  await expect(page.locator("#delete-sure")).toContainText("Yassine Test");
  await page.click("#delete-no");
  await expect(page.locator("#delete-sure")).toBeHidden();
  await page.click("#delete");
  await page.click("#delete-yes");
  await expect(page.locator("#add-child")).toBeVisible();
  await expect(page.locator(".person")).toHaveCount(0);
  expect((await api(request, "GET", "/profiles", undefined, account.accessToken)).items).toEqual([]);
});

test("settings show the consent, and a password can be read while it is typed", async ({ page, context, request }) => {
  const account = await register(request);
  await signedIn(context, account);
  await page.goto("/#/settings");
  await expect(page.locator("#app")).toContainText("Pour le retirer, supprimez votre compte");
  await page.fill("#pw", "wrong-password");
  await page.click("[data-show-pw]");
  await expect(page.locator("#pw")).toHaveAttribute("type", "text");
  await page.click("[data-show-pw]");
  await expect(page.locator("#pw")).toHaveAttribute("type", "password");
  await page.click("#del");
  await expect(page.locator("#err")).not.toBeEmpty();   // a wrong password deletes nothing
  await expect(page.locator("#pw")).toBeVisible();
});

test("the history gives the day as it is written in Tunisia, and the hour", async ({ page, context, request }) => {
  const account = await register(request);
  const { profileId } = await api(request, "POST", "/profiles", ADULT, account.accessToken);
  await api(request, "POST", "/consultations", { profileId }, account.accessToken);
  await signedIn(context, account);
  await page.goto(`/#/history/${profileId}`);
  await expect(page.locator(".history .when").first()).toHaveText(/^\d{2}\/\d{2}\/\d{4} \d{2}:\d{2}/);
});
