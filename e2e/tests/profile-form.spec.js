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
    await page.fill("#allergiesOther", "fraises");
    for (const list of ["conditions", "medications"]) await page.check(`input[name=${list}None]`);
    const created = await submit(page, "POST");
    expect(created.status).toBe(201);
    child = created.body.profileId;
    const stored = await api(request, "GET", `/profiles/${child}`, null, account.accessToken);
    expect(stored).toMatchObject({ weightKg: 21.5, weightUncertain: true, allergies: [{ freeText: "fraises" }],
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
