// A weight typed the way people write it here: « 18,5 », 18.5 or ١٨٫٥ (whole app checked again, 2026-12-27).
// The keys are pressed one by one: `fill` hides the fault, because it does not go through the keyboard. A number
// field of the browser turned « 18,5 » into 185 in a Chrome set to English, and dropped Arabic digits.
const { test, expect } = require("@playwright/test");
const { ADULT, api, register, signedIn } = require("./helpers");

const CHILD = { ...ADULT, relation: "CHILD", fullName: "Yassine Test", dateOfBirth: `${new Date().getFullYear() - 5}-01-10`, weightKg: 17 };

async function childOf({ context, request }, language = "fr") {
  const account = await register(request, language);
  const { profileId } = await api(request, "POST", "/profiles", CHILD, account.accessToken);
  await signedIn(context, account, language);
  return { account, profileId };
}

async function type(page, field, text) {
  await page.fill(field, "");
  await page.click(field);
  await page.keyboard.type(text);
}

for (const typed of ["18,5", "18.5", "١٨٫٥", " 18,5 "]) {
  test(`a weight typed "${typed}" is saved as 18.5 kg`, async ({ page, context, request }) => {
    const { account, profileId } = await childOf({ context, request });
    await page.goto(`/#/profile/${profileId}`);
    await type(page, "#weight", typed);
    await page.click("#submit");
    await expect(page.locator(".person")).toBeVisible();
    expect((await api(request, "GET", `/profiles/${profileId}`, null, account.accessToken)).weightKg).toBe(18.5);
    await page.goto(`/#/profile/${profileId}`);
    await expect(page.locator("#weight")).toHaveValue("18,5");   // shown as it is written here
  });
}

for (const typed of ["18,5,2", "dix-huit", "-18", "1e2"]) {
  test(`a weight typed "${typed}" is not guessed: the field says what is accepted`, async ({ page, context, request }) => {
    const { account, profileId } = await childOf({ context, request });
    await page.goto(`/#/profile/${profileId}`);
    await type(page, "#weight", typed);
    await page.click("#submit");
    await expect(page.locator("#weight")).toHaveAttribute("aria-invalid", "true");
    await expect(page.locator(".field-error")).toHaveText("Entre 8 et 150 kg.");
    expect((await api(request, "GET", `/profiles/${profileId}`, null, account.accessToken)).weightKg).toBe(17);
  });
}

test("a height that is not a number is refused, not left out in silence", async ({ page, context, request }) => {
  const { profileId } = await childOf({ context, request });
  await page.goto(`/#/profile/${profileId}`);
  await type(page, "#height", "1m10");
  await page.click("#submit");
  await expect(page.locator("#height")).toHaveAttribute("aria-invalid", "true");
});

test("the weight asked again before a consultation takes a comma, and is never skipped in silence", async ({ page, context, request }) => {
  const { profileId } = await childOf({ context, request });
  await page.goto(`/#/start/${profileId}`);
  await type(page, "#w", "abc");
  await page.click("[data-sure=yes]");
  await expect(page.locator("#w")).toBeVisible();   // the old weight would have chosen the dose
  await expect(page.locator("#app")).toContainText("Entre 8 et 150 kg.");
  await type(page, "#w", "19,5");
  await page.click("[data-sure=yes]");
  const sent = page.waitForRequest((r) => r.url().endsWith("/consultations") && r.method() === "POST");
  await page.click("#no");
  expect((await sent).postDataJSON().weightKg).toBe(19.5);
});

test("the number of days can be typed with Arabic digits, and words are not taken for a number", async ({ page, context, request }) => {
  const { account, profileId } = await childOf({ context, request }, "ar");
  const { consultationId } = await api(request, "POST", "/consultations", { profileId }, account.accessToken);
  await page.goto(`/#/consult/${consultationId}`);
  await page.click("#skip");
  await expect(page.locator("#qtext")).toBeVisible();
  while (!(await page.locator("#num").count())) {
    const text = await page.locator("#qtext").innerText();
    await page.click("[data-v=NO]");
    await expect(page.locator("#qtext")).not.toHaveText(text);
  }
  await type(page, "#num", "يومان");
  await page.click("#num-ok");
  await expect(page.locator("#err")).toHaveText("اكتب رقمًا، مثلًا 3.");
  await type(page, "#num", "٣");
  const sent = page.waitForRequest((r) => r.url().endsWith("/answers"));
  await page.click("#num-ok");
  expect((await sent).postDataJSON().value).toBe(3);
});
