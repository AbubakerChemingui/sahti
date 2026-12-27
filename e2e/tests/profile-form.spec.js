// The profile form sends bodies the strict request schemas accept (SRS SEC-08, API-11, API-13, API-14).
const { test, expect } = require("@playwright/test");
const { api, register, signedIn } = require("./helpers");

test.use({ viewport: { width: 1200, height: 900 } });

/** After a save the client goes home. Without this wait, a slow server leaves the old form on screen to be filled. */
const homeShows = (page, name) => expect(page.locator(".person", { hasText: name })).toBeVisible();

/** Clicks the form's submit button and returns the API reply it caused. */
async function submit(page, method) {
  const reply = page.waitForResponse((r) => r.url().includes("/api/v1/profiles") && r.request().method() === method);
  await page.click("#submit");
  const response = await reply;
  return { status: response.status(), body: await response.json().catch(() => ({})) };
}

test("own and child profiles are created and edited from the form", async ({ page, context, request }) => {
  const account = await register(request);
  await signedIn(context, account);
  const errors = [];
  page.on("pageerror", (e) => errors.push(String(e)));

  await test.step("own profile: a missing weight is refused in plain words, then the profile is created", async () => {
    await page.goto("/#/profile/new/SELF");
    await page.fill("#fullName", "Amel Trabelsi");
    await page.fill("#dob", "1990-04-02");
    await page.selectOption("#sex", "F");
    await page.selectOption("#pregnancy", "NO");
    await page.selectOption("#breastfeeding", "NO");
    for (const list of ["allergies", "conditions", "medications"]) await page.check(`input[name=${list}None]`);
    const refused = await submit(page, "POST");
    expect(refused.status).toBe(400);
    // §14.2 message and the field's name, both in French; never the server's English detail (US-10)
    await expect(page.locator("#err")).toHaveText("Vérifiez ce champ. (Poids (kg))");
    await page.fill("#weight", "62");
    await page.fill("#height", "165");
    expect((await submit(page, "POST")).status).toBe(201);
    await homeShows(page, "Amel Trabelsi");
  });

  let child;
  await test.step("child profile, with a free-text allergy and an uncertain weight, keeps its types", async () => {
    await page.goto("/#/profile/new/CHILD");
    await page.fill("#fullName", "Yassine Test");
    await page.fill("#dob", "2018-03-14");
    await page.selectOption("#sex", "M");
    await page.fill("#weight", "21.5");
    await page.locator("input[name=sure][value=no]").locator("xpath=..").click();   // the styled label, as a user does
    await page.fill("#allergiesOther", "fruit du jardin");
    for (const list of ["conditions", "medications"]) await page.check(`input[name=${list}None]`);
    const created = await submit(page, "POST");
    expect(created.status).toBe(201);
    child = created.body.profileId;
    const stored = await api(request, "GET", `/profiles/${child}`, null, account.accessToken);
    expect(stored).toMatchObject({ weightKg: 21.5, weightUncertain: true, allergies: [{ freeText: "fruit du jardin" }],
      substanceUse: null });
    await homeShows(page, "Yassine Test");
  });

  await test.step("an edit is saved as version 2", async () => {
    await page.goto(`/#/profile/${child}`);
    await page.fill("#weight", "22");
    const saved = await submit(page, "PUT");
    expect(saved).toEqual({ status: 200, body: { version: 2 } });
  });

  expect(errors).toEqual([]);
});

test("in Arabic, a refused field is named in Arabic and nothing English is shown",
  async ({ page, context, request }) => {
  const account = await register(request, "ar");
  await signedIn(context, account, "ar");
  await page.goto("/#/profile/new/SELF");
  await page.fill("#fullName", "Karim Test");
  await page.fill("#dob", "1985-06-10");
  await page.selectOption("#sex", "M");
  for (const list of ["allergies", "conditions", "medications"]) await page.check(`input[name=${list}None]`);
  expect((await submit(page, "POST")).status).toBe(400);
  await expect(page.locator("#err")).toHaveText("يرجى التحقق من هذا الحقل. (الوزن (كغ))");
  expect(await page.textContent("#err")).not.toMatch(/[A-Za-z]/);
});

test("an illness, an allergy or a medicine is found by any of its names, and typing it is enough",
  async ({ page, context, request }) => {
  const account = await register(request);
  await signedIn(context, account);
  await page.setViewportSize({ width: 390, height: 844 });
  await page.goto("/#/profile/new/SELF");
  await page.fill("#fullName", "Karim Test");
  await page.fill("#dob", "1985-06-10");
  await page.selectOption("#sex", "M");
  await page.fill("#weight", "80");
  const chip = (list, name) => page.locator(`#${list}Chips .chip`, { hasText: name }).locator("input");

  await test.step("a brand is found while it is typed, and tapped", async () => {
    await page.fill("#medicationsOther", "glucoph");
    await page.locator("#medicationsFound .option", { hasText: "Metformine" }).first().click();
    await expect(chip("medications", "Metformine")).toBeChecked();
    await expect(page.locator("#medicationsOther")).toHaveValue("");
  });

  await test.step("two illnesses typed with a comma are both recognised by Enter", async () => {
    await page.check("input[name=conditionsNone]");
    await page.fill("#conditionsOther", "diabète, hta");
    await page.press("#conditionsOther", "Enter");
    await expect(chip("conditions", "Diabète")).toBeChecked();
    await expect(chip("conditions", "Hypertension")).toBeChecked();
    await expect(page.locator("input[name=conditionsNone]")).not.toBeChecked();
  });

  await test.step("a misspelt name left in the field is never saved in silence", async () => {
    await page.fill("#allergiesOther", "penicilinne");
    await page.click("#submit");
    await expect(page.locator("#err")).toContainText("Choisissez une proposition");
    await page.locator("#allergiesFound .option", { hasText: "pénicilline" }).first().click();
    await expect(chip("allergies", "pénicilline")).toBeChecked();
  });

  await test.step("what is not recognised, or not checked by a pharmacist, says so", async () => {
    await page.fill("#conditionsOther", "greffe de rein");
    await page.press("#conditionsOther", "Enter");
    await expect(page.locator("#conditionsNotes")).toContainText("un pharmacien doit encore le vérifier");
    await page.fill("#medicationsOther", "tisane de ma tante");
    await page.click("#medicationsAdd");
    await expect(page.locator("#medicationsNotes")).toContainText("n'est pas reconnu");
  });

  await test.step("the keyboard is enough", async () => {
    await page.fill("#allergiesOther", "arach");
    await expect(page.locator("#allergiesFound .option").first()).toBeVisible();
    await page.press("#allergiesOther", "ArrowDown");
    await expect(page.locator("#allergiesFound .option").first()).toHaveAttribute("aria-selected", "true");
    await page.press("#allergiesOther", "Enter");
    await expect(chip("allergies", "arachide")).toBeChecked();
  });

  const created = await submit(page, "POST");
  expect(created.status).toBe(201);
  const stored = await api(request, "GET", `/profiles/${created.body.profileId}`, null, account.accessToken);
  const codes = (list) => stored[list].map((i) => i.termCode || i.freeText).sort();
  expect(codes("allergies")).toEqual(["ALG_PEANUT", "ALG_PENICILLIN"]);
  expect(codes("conditions")).toEqual(["CND_DIABETES", "CND_HYPERTENSION", "CND_TRANSPLANT"]);
  expect(codes("medications")).toEqual(["MDT_METFORMINE", "tisane de ma tante"]);
  await homeShows(page, "Karim Test");

  await page.goto(`/#/profile/${created.body.profileId}`);   // the saved items are shown again, with their names
  await expect(chip("conditions", "Greffe d'organe")).toBeChecked();
  await expect(chip("medications", "tisane de ma tante")).toBeChecked();
});

for (const [lang, seven, small, baby] of [
  ["fr", "7 ans", "2 ans et 3 mois", "vous orientera vers un médecin"], ["ar", "7 سنوات", "سنتان و3 أشهر", "سيوجهك صحتي إلى الطبيب"]]) {
  test(`the age is written under the date of birth while it is typed (${lang})`, async ({ page, context, request }) => {
    const account = await register(request, lang);
    await signedIn(context, account, lang);
    const born = (months) => { const d = new Date(); d.setDate(1); d.setMonth(d.getMonth() - months); return d.toLocaleDateString("en-CA"); };
    await page.goto("/#/profile/new/CHILD");
    await expect(page.locator("#age")).toBeEmpty();
    await page.fill("#dob", born(7 * 12 + 4));
    await expect(page.locator("#age")).toContainText(seven);
    await page.fill("#dob", born(27));
    await expect(page.locator("#age")).toContainText(small);
    await expect(page.locator("#age")).not.toContainText(baby);
    await page.fill("#dob", born(20));
    await expect(page.locator("#age")).toContainText(baby);
  });
}
