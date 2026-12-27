// What someone writes in their own words, on a phone (I11-Q6, I11-Q8, I11-Q10): an illness counts for the result, a second
// problem is named, and an emergency is recognised however it is written.
const { test, expect } = require("@playwright/test");
const { ADULT, api, register, signedIn } = require("./helpers");

test.use({ viewport: { width: 360, height: 740 } });

async function write(page, context, request, text) {
  const account = await register(request);
  const { profileId } = await api(request, "POST", "/profiles", ADULT, account.accessToken);
  await signedIn(context, account);
  await page.goto(`/#/start/${profileId}`);
  await page.click("#no");
  await page.fill("#txt", text);
  await page.click("#send");
}

/** Confirms what was understood, then answers no to every other question. */
async function finish(page) {
  await page.click("#ok");
  for (let i = 0; i < 45; i++) {
    await expect(page.locator("#qtext, .result-head").first()).toBeVisible();
    if (await page.locator(".result-head").count()) return;
    const question = await page.locator("#qtext").innerText();
    if (await page.locator("#num").count()) { await page.fill("#num", "2"); await page.click("#num-ok"); } else await page.click('[data-v="NO"]');
    await expect(page.locator("#qtext")).not.toHaveText(question, { timeout: 5000 }).catch(() => {});
  }
}

test("an illness in the text withholds its medicines, and a second problem is named", async ({ page, context, request }) => {
  await write(page, context, request, "Je suis diabétique, j'ai mal à la gorge quand j'avale depuis 2 jours et de la diarrhée");
  await finish(page);
  await expect(page.locator(".result-head")).toContainText("Mal de gorge");
  await expect(page.locator(".result-head")).toContainText("Vous avez aussi écrit : Diabète.");
  await expect(page.locator(".result-head")).toContainText("Ce résultat n'explique pas : Selles liquides.");
  await expect(page.locator(".excluded")).toContainText("Ibuprofène");
  expect(await page.evaluate(() => document.documentElement.scrollWidth - innerWidth)).toBeLessThanOrEqual(0);
});

test("a word order that no list holds still asks the danger question, and the notice names the sign", async ({ page, context, request }) => {
  await write(page, context, request, "depuis ce matin mon visage est tout gonflé");
  await expect(page.locator("#qtext")).toContainText("gonflés");
  await page.click('[data-v="YES"]');
  await expect(page.locator(".alert.emergency .signs")).toHaveText("Visage, lèvres ou langue gonflés.");
  await expect(page.locator('.alert.emergency a[href="tel:190"]')).toBeVisible();
});

test("on a phone, « Créer mon compte » goes to the form itself", async ({ page }) => {
  await page.emulateMedia({ reducedMotion: "reduce" });
  await page.goto("/");
  await page.click("#go-join");
  await expect(page.locator("#email")).toBeFocused();
  await expect(page.locator(".join-form .form-title")).toBeInViewport();
  await expect(page.locator("#pw")).toBeInViewport();
});
