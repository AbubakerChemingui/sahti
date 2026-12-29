// NFR-14: no French is left on the Arabic screens, on the page or in what a screen reader says (2026-12-27).
const { test, expect } = require("@playwright/test");
const { ADULT, api, register, signedIn } = require("./helpers");

const CHILD = { ...ADULT, relation: "CHILD", fullName: "ياسين", dateOfBirth: `${new Date().getFullYear() - 5}-01-10`, weightKg: 17 };
// The name of the app, the other language in the language switch, the name of a medicine and an address as examples.
const ALLOWED = /^(sahti|français|doliprane|nom|exemple\.com)$/i;

/** The Latin words that can be seen or heard on the screen, except the account's own email. */
const latin = (page) => page.evaluate(() => {
  const words = (text) => [...text.matchAll(/[A-Za-zÀ-ÿ][A-Za-zÀ-ÿ.]+/g)].map((m) => m[0]);
  const heard = [...document.querySelectorAll("[aria-label]")].flatMap((e) => words(e.getAttribute("aria-label")));
  return [...new Set([...words(document.body.innerText.replace(/\S+@\S+/g, "")), ...heard])];
}).then((found) => found.filter((w) => !ALLOWED.test(w)));

test("the Arabic screens before the result hold no French word", async ({ page, context, request }) => {
  const account = await register(request, "ar");
  const { profileId } = await api(request, "POST", "/profiles", CHILD, account.accessToken);
  await signedIn(context, account, "ar");
  for (const [route, ready] of [["/home", ".person"], ["/profile/new/SELF", "#f"], [`/profile/${profileId}`, "#delete"],
    ["/settings", "[data-lang]"], [`/history/${profileId}`, "h1"], [`/start/${profileId}`, "#w"]]) {
    await page.goto("/#" + route);
    await expect(page.locator(`#app ${ready}`).first()).toBeVisible();
    expect(await latin(page), route).toEqual([]);
  }
  await page.click("[data-sure=yes]");
  await page.click("#no");
  await expect(page.locator("#txt")).toBeVisible();
  expect(await latin(page), "own words").toEqual([]);
  await page.click("#skip");
  await expect(page.locator("#qtext")).toBeVisible();
  while (!(await page.locator("#num").count())) {
    expect(await latin(page), "a question").toEqual([]);
    const text = await page.locator("#qtext").innerText();
    await page.click("[data-v=NO]");
    await expect(page.locator("#qtext")).not.toHaveText(text);
  }
  expect(await latin(page), "the number of days").toEqual([]);
});
