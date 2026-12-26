// Found while going through every screen on phone, tablet and computer sizes (2026-12-26).
const { test, expect } = require("@playwright/test");
const { ADULT, api, register, signedIn } = require("./helpers");

const CHILD = { ...ADULT, relation: "CHILD", fullName: "Yassine Test", dateOfBirth: `${new Date().getFullYear() - 7}-01-10`, weightKg: 22 };

for (const lang of ["fr", "ar"]) {
  test(`no screen is wider than the smallest phone, and what is tapped is large enough (${lang})`, async ({ page, context, request }) => {
    await page.setViewportSize({ width: 320, height: 568 });
    const fits = async (name) => {
      const found = await page.evaluate(() => {
        const seen = (e) => { const r = e.getBoundingClientRect(); return r.width && getComputedStyle(e).visibility !== "hidden" && !e.closest("[aria-hidden=true], .skip"); };
        const small = [...document.querySelectorAll("button, a[href], select, label.chip, label.check")].filter((e) => seen(e) && !e.closest("p, footer"))
          .filter((e) => e.getBoundingClientRect().height < 43.5).map((e) => `${e.innerText.trim().slice(0, 20)} ${Math.round(e.getBoundingClientRect().height)}px`);
        return { wide: document.documentElement.scrollWidth - document.documentElement.clientWidth, small };
      });
      expect(found, name).toEqual({ wide: 0, small: [] });
    };
    await context.addInitScript((l) => { if (!sessionStorage.getItem("sahti.lang")) sessionStorage.setItem("sahti.lang", l); }, lang);
    await page.goto("/");
    await expect(page.locator(".hero2 h1")).toBeVisible();
    await fits("landing");

    const account = await register(request, lang);
    const { profileId } = await api(request, "POST", "/profiles", { ...ADULT, fullName: "Marie-Antoinette Ben Abderrahmane-Trabelsi" }, account.accessToken);
    await signedIn(context, account, lang);
    for (const [path, shown] of [["/", ".person"], ["/settings", "#del"], [`/profile/${profileId}`, "#submit"], [`/start/${profileId}`, ".answer"]]) {
      await page.goto("/#" + path);
      await page.reload();
      await expect(page.locator(shown).first()).toBeVisible();
      await fits(path);
    }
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
