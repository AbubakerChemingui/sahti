// What goes wrong in real use: no network, two tabs, a wrong value, the keyboard, large text (review of 2026-12-26).
const { test, expect } = require("@playwright/test");
const { ADULT, api, register, signedIn } = require("./helpers");

const CHILD = { ...ADULT, relation: "CHILD", fullName: "Yassine Test", dateOfBirth: `${new Date().getFullYear() - 7}-01-10`, weightKg: 22 };

/** A new account with one child, and its consultation open on the first question. */
async function firstQuestion({ page, context, request }) {
  const account = await register(request);
  const { profileId } = await api(request, "POST", "/profiles", CHILD, account.accessToken);
  const { consultationId } = await api(request, "POST", "/consultations", { profileId }, account.accessToken);
  await signedIn(context, account);
  await page.goto(`/#/consult/${consultationId}`);
  await page.click("#skip");
  await expect(page.locator("#qtext")).toBeVisible();
  return { account, consultationId };
}

/** Answers "no" until the number of days is asked. */
async function untilNumber(page) {
  while (!(await page.locator("#num").count())) {
    const text = await page.locator("#qtext").innerText();
    await page.click("[data-v=NO]");
    await expect(page.locator("#qtext")).not.toHaveText(text);
  }
}

test("without a network, the screen says at once that it tries again, and the answer goes out later", async ({ page, context, request }) => {
  await firstQuestion({ page, context, request });
  const text = await page.locator("#qtext").innerText();
  await context.setOffline(true);
  await page.click("[data-v=NO]");
  await expect(page.locator("#net")).toContainText("nouvel essai", { timeout: 1000 });
  await context.setOffline(false);
  await expect(page.locator("#qtext")).not.toHaveText(text, { timeout: 10_000 });
  await expect(page.locator("#net")).toBeHidden();
});

test("a question already answered in another tab moves on instead of refusing the answer", async ({ page, context, request }) => {
  const { consultationId } = await firstQuestion({ page, context, request });
  const other = await context.newPage();
  await other.goto(`/#/consult/${consultationId}`);
  await other.click("#skip");
  await expect(other.locator("#qtext")).toBeVisible();
  const text = await page.locator("#qtext").innerText();
  await page.click("[data-v=NO]");
  await expect(page.locator("#qtext")).not.toHaveText(text);
  await other.click("[data-v=YES]");
  await expect(other.locator("#qtext")).toHaveText(await page.locator("#qtext").innerText());
});

test("the danger window keeps the keyboard, and the Enter key sends a number", async ({ page, context, request }) => {
  await firstQuestion({ page, context, request });
  await untilNumber(page);
  await page.fill("#num", "10");
  await page.press("#num", "Enter");
  await expect(page.locator("#danger-ok")).toBeFocused();
  for (let i = 0; i < 4; i++) {
    await page.keyboard.press("Tab");
    expect(await page.evaluate(() => { const a = document.activeElement; return a === document.body || Boolean(a.closest("#modal")); })).toBe(true);
  }
  await page.click("#danger-ok");
  await expect(page.locator("#modal")).toBeHidden();
  await expect(page.locator("#danger-banner")).toBeVisible();   // the notice itself stays (FR-18)
  expect(await page.evaluate(() => document.getElementById("app").inert)).toBe(false);
});

test("a refused value is explained under its field, and the field gets the focus", async ({ page, context, request }) => {
  const account = await register(request);
  await signedIn(context, account);
  await page.goto("/#/profile/new/SELF");
  await page.fill("#fullName", "Karim Test");
  await page.fill("#dob", "1985-06-10");
  await page.selectOption("#sex", "M");
  await page.fill("#weight", "5");
  for (const list of ["allergies", "conditions", "medications"]) await page.check(`input[name=${list}None]`);
  await page.click("#submit");
  await expect(page.locator("#weight")).toBeFocused();
  await expect(page.locator("#weight")).toHaveAttribute("aria-invalid", "true");
  await expect(page.locator(".field-error")).toHaveText("Entre 30 et 300 kg.");
  await page.fill("#weight", "80");
  await expect(page.locator(".field-error")).toHaveCount(0);
  await page.click("#submit");
  await expect(page.locator(".person")).toBeVisible();
});

test("a child's weight out of range before starting is asked again", async ({ page, context, request }) => {
  const account = await register(request);
  const { profileId } = await api(request, "POST", "/profiles", CHILD, account.accessToken);
  await signedIn(context, account);
  await page.goto(`/#/start/${profileId}`);
  await page.fill("#w", "500");
  await page.click("[data-sure=yes]");
  await page.click("#no");
  await expect(page.locator("#app")).toContainText("Entre 8 et 150 kg.");
  await page.fill("#w", "22");
  await page.click("[data-sure=yes]");
  await expect(page.locator("#txt")).toBeVisible();
});

test("a very long word and very large text stay on the screen", async ({ page, context, request }) => {
  const account = await register(request);
  await signedIn(context, account);
  await page.setViewportSize({ width: 390, height: 844 });
  await page.goto("/#/profile/new/CHILD");
  await page.fill("#medicationsOther", "x".repeat(100));
  await page.press("#medicationsOther", "Enter");
  const chip = await page.locator(".chip.unknown").boundingBox();
  expect(chip.x + chip.width).toBeLessThanOrEqual(390);
  await page.addStyleTag({ content: "html { font-size: 200% !important } body { font-size: 34px !important }" });
  expect(await page.evaluate(() => document.documentElement.scrollWidth)).toBe(390);
  expect((await page.locator(".skip").boundingBox()).y + (await page.locator(".skip").boundingBox()).height).toBeLessThanOrEqual(0);
});
