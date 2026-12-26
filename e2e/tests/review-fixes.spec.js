// The bugs of the full review of 2026-12-26, as the user met them (I10-Q1 – I10-Q6).
const { test, expect } = require("@playwright/test");
const { ADULT, api, register, signedIn, sql } = require("./helpers");

const WOMAN = { ...ADULT, fullName: "Amel Test", sex: "F", weightKg: 62, pregnancyStatus: "NO", breastfeedingStatus: "NO" };
const birthday = (years, months = 0) => {
  const d = new Date();
  d.setDate(1);
  d.setMonth(d.getMonth() - years * 12 - months);
  return `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, "0")}-01`;
};

/** A signed-in user with one profile, on the home screen. */
async function atHome({ page, context, request }, body = ADULT, language = "fr") {
  const account = await register(request, language);
  await signedIn(context, account, language);
  const profile = await api(request, "POST", "/profiles", body, account.accessToken);
  await page.goto("/");
  await expect(page.locator(".person")).toBeVisible();
  return { token: account.accessToken, id: profile.profileId };
}

/** From Home to the own-words screen of a man's consultation: one check, "no new medicine". */
async function begin(page) {
  await page.click("[data-start]");
  await page.click("#no");
  await expect(page.locator("#txt")).toBeVisible();
}

test("a list left blank is refused with what to do, and 'none' excludes the items", async ({ page, context, request }) => {
  const { id } = await atHome({ page, context, request });
  await page.goto("/#/profile/new/CHILD");
  await page.fill("#fullName", "Yassine Test");
  await page.fill("#dob", "2018-03-14");
  await page.selectOption("#sex", "M");
  await page.fill("#weight", "21.5");
  let posts = 0;
  page.on("request", (r) => { if (r.method() === "POST" && r.url().endsWith("/profiles")) posts++; });
  await page.click("#submit");
  await expect(page.locator("#err")).toHaveText(
    "Pour chaque liste, choisissez au moins un élément ou cochez « Aucun(e) » : Allergies, Maladies connues, Médicaments pris actuellement");
  expect(posts).toBe(0);
  await page.check("input[name=allergiesNone]");
  await page.locator("input[name=allergies]").first().check({ force: true });
  await expect(page.locator("input[name=allergiesNone]")).not.toBeChecked();
  await page.check("input[name=allergiesNone]");
  await expect(page.locator("input[name=allergies]").first()).not.toBeChecked();
  for (const list of ["conditions", "medications"]) await page.check(`input[name=${list}None]`);
  await page.click("#submit");
  await expect(page.locator(".person", { hasText: "Yassine Test" })).toBeVisible();
  expect(id).toBeTruthy();
});

test("an outdated form cannot erase an allergy added on another device", async ({ page, context, request }) => {
  const { token, id } = await atHome({ page, context, request });
  await page.click("[data-edit]");
  await page.fill("#weight", "80");
  await api(request, "PUT", `/profiles/${id}`,
    { ...ADULT, allergies: [{ termCode: "ALG_NSAID" }], allergiesNone: false, version: 1 }, token);
  await page.click("#submit");
  await expect(page.locator("#err")).toHaveText("Ce profil a été modifié entre-temps. Rouvrez-le, puis recommencez.");
  expect((await api(request, "GET", `/profiles/${id}`, undefined, token)).allergies).toMatchObject([{ termCode: "ALG_NSAID" }]);
});

test("a girl who has turned 18 completes her profile before a consultation", async ({ page, context, request }) => {
  const { token, id } = await atHome({ page, context, request },
    { ...ADULT, relation: "CHILD", fullName: "Lina Test", sex: "F", dateOfBirth: birthday(11), weightKg: 50 });
  // Seven years pass: the server says what is missing, as it does for a stored profile (test_review_fixes.py).
  await page.route("**/api/v1/profiles", async (route) => {
    const reply = await route.fetch(), body = await reply.json();
    body.items[0].missingAnswers = ["pregnancyStatus", "breastfeedingStatus"];
    await route.fulfill({ response: reply, json: body });
  });
  await page.goto("/#/settings");
  await page.click("[data-nav=home]");
  await page.click("[data-start]");
  await expect(page.locator(".note")).toHaveText("Avant de continuer, complétez ce profil : Enceinte ?, Allaitement ?");
  await expect(page.locator("#fullName")).toHaveValue("Lina Test");
  expect((await api(request, "GET", `/profiles/${id}/consultations`, undefined, token)).total).toBe(0);
});

test("a woman of 55 years and 6 months can fill in and save her profile", async ({ page, context, request }) => {
  await atHome({ page, context, request }, { ...WOMAN, dateOfBirth: birthday(55, 6) });
  await page.click("[data-edit]");
  await expect(page.locator("#pregnancy")).toBeVisible();
  await page.fill("#weight", "64");
  await page.click("#submit");
  await expect(page.locator(".person")).toBeVisible();
});

test("an unfinished consultation is resumed from Home and never doubled", async ({ page, context, request }) => {
  const { token, id } = await atHome({ page, context, request });
  await expect(page.locator("[data-start]")).toHaveText("Je me sens malade");
  await begin(page);
  await page.click("#skip");
  await page.click("[data-v=NO]");
  await expect(page.locator("#num")).toBeVisible();   // question 2: for how many days
  const question = await page.textContent("#qtext");
  await page.click("[data-nav=home]");
  await expect(page.locator("[data-start]")).toHaveText("Reprendre");
  await expect(page.locator(".person")).toContainText("Une consultation n'est pas terminée.");
  await page.click("[data-start]");
  await page.click("#no");
  await expect(page.locator("#qtext")).toHaveText(question);
  await page.click("[data-nav=home]");
  await page.click("[data-history]");
  await expect(page.locator(".history li")).toHaveCount(1);
  await expect(page.locator(".history li .what b")).toHaveText("En cours");
  await page.click("[data-resume]");
  await page.click("#no");
  await expect(page.locator("#qtext")).toHaveText(question);
  expect((await api(request, "GET", `/profiles/${id}/consultations`, undefined, token)).total).toBe(1);
});

test("the history shows every consultation, 20 at a time", async ({ page, context, request }) => {
  const { token, id } = await atHome({ page, context, request });
  for (let i = 0; i < 21; i++) {
    await api(request, "POST", "/consultations", { profileId: id }, token);
    sql("UPDATE consultations SET status = 'ABANDONED', expiry_notified = 1 WHERE profile_id = ?", [id]);
  }
  await page.click("[data-history]");
  await expect(page.locator(".history li")).toHaveCount(20);
  await expect(page.locator(".history")).not.toContainText("rtnull");
  await page.click("#more");
  await expect(page.locator(".history li")).toHaveCount(21);
  await expect(page.locator("#more")).toBeHidden();
});

test("a lost reply to own words does not block the consultation", async ({ page, context, request }) => {
  await atHome({ page, context, request });
  await begin(page);
  let lost = 0;
  await page.route("**/description", async (route) => {
    if (lost++) return route.continue();
    await route.fetch();          // the server gets the text and answers …
    return route.abort("failed"); // … and the answer never arrives
  });
  await page.fill("#txt", "J'ai mal à la gorge");
  await page.click("#send");
  await expect(page.locator(".converted")).toContainText("Mal de gorge : oui");
});

test("a consultation that expired on an open screen goes home and says so", async ({ page, context, request }) => {
  const { id } = await atHome({ page, context, request });
  await begin(page);
  await page.click("#skip");
  await expect(page.locator("[data-v=NO]")).toBeVisible();
  sql("UPDATE consultations SET started_at = '2020-01-01T00:00:00+00:00' WHERE profile_id = ?", [id]);
  await page.click("[data-v=NO]");
  await expect(page.locator(".note").first()).toContainText("n'a pas été terminée en 24 heures");
});

test("opening the app offline keeps the sign-in and offers to try again", async ({ page, context, request }) => {
  test.setTimeout(60_000);
  await atHome({ page, context, request });
  await page.route("**/api/v1/**", (route) => route.abort("failed"));
  await page.reload();
  await expect(page.locator("h1")).toHaveText("Pas de connexion", { timeout: 15_000 });
  await page.unroute("**/api/v1/**");
  await page.click("#retry");
  await expect(page.locator(".person")).toBeVisible();
});

test("the questions follow a language changed during a consultation", async ({ page, context, request }) => {
  await atHome({ page, context, request });
  await begin(page);
  await page.click("#skip");
  await expect(page.locator("#qtext")).toHaveText("Avez-vous du mal à respirer en ce moment ?");
  await page.click("[data-nav=settings]");
  await page.click(".panel [data-lang=ar]");
  await expect(page.locator("html")).toHaveAttribute("dir", "rtl");
  await page.click("[data-nav=home]");
  await expect(page.locator("[data-start]")).toHaveText("متابعة");
  await page.click("[data-start]");
  await page.click("#no");
  await page.click("#skip");   // nothing was answered yet, so the own-words screen comes back first
  await expect(page.locator("#qtext")).toBeVisible();
  await expect(page.locator("#qtext")).not.toHaveText(/[A-Za-z]/);
});

test("a sign that can be fatal ends the consultation: 190 / 198, nothing to take", async ({ page, context, request }) => {
  await atHome({ page, context, request });
  await begin(page);
  await page.fill("#txt", "j'ai mal à la gorge et je vomis du sang");
  await page.click("#send");
  await expect(page.locator("#qtext")).toContainText("vomi du sang");
  await page.click("button.answer[data-v=YES]");
  await expect(page.locator(".illness")).toHaveText("Urgence : appelez les secours");
  await expect(page.locator("#app a[href='tel:190']").first()).toBeVisible();
  await expect(page.locator("#app a[href='tel:198']").first()).toBeVisible();
  await expect(page.locator("#qtext, .remedy, .section-title, .reveal")).toHaveCount(0);
  await page.reload();
  await expect(page.locator(".illness")).toHaveText("Urgence : appelez les secours");
  await page.click("#ack");
  await expect(page.locator("[data-start]")).toHaveText("Je me sens malade");
});
