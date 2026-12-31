// NFR-17, SRS §14.3: an answer that could not be sent was checked by nobody, and it may be "I cannot breathe". The message
// then gives the emergency numbers, whether the network is lost or the server fails.
const { test, expect } = require("@playwright/test");
const { ADULT, api, register, signedIn } = require("./helpers");

const FAILURES = [
  ["fr", "the network is lost", (route) => route.abort("failed"), "Connexion perdue", "Si c'est urgent"],
  ["ar", "the server fails", (route) => route.fulfill({ status: 500, contentType: "application/json",
    body: JSON.stringify({ error: { code: "E-SYS-001", message: "خطأ تقني. حاول مرة أخرى.", traceId: "t" } }) }), "خطأ تقني", "إذا كانت الحالة مستعجلة"],
];

for (const [language, what, fail, message, urgent] of FAILURES) {
  test(`${what}: 190 and 198 are shown with the error, and the answer can be sent again (${language})`, async ({ page, context, request }) => {
    test.setTimeout(60_000);
    const account = await register(request, language);
    const { profileId } = await api(request, "POST", "/profiles", ADULT, account.accessToken);
    await signedIn(context, account, language);
    await page.goto("/#/start/" + profileId);
    await page.click("#no");
    await page.click("#skip");
    await page.waitForSelector("#qtext");
    await expect(page.locator("#err a")).toHaveCount(0);

    await page.route("**/answers", fail);
    await page.click("button.answer[data-v=YES]");
    await expect(page.locator("#err")).toContainText(message, { timeout: 20_000 });
    await expect(page.locator("#err")).toContainText(urgent);
    for (const number of ["190", "198"]) {
      const link = page.locator(`#err a[href="tel:${number}"]`);
      await expect(link).toHaveText(number);
      const box = await link.boundingBox();
      expect(Math.min(box.width, box.height), "large enough for a finger (NFR-13)").toBeGreaterThanOrEqual(44);
    }
    await page.unroute("**/answers");
    await page.click("button.answer[data-v=YES]");   // the same answer, applied once: the danger notice comes
    await expect(page.locator("#danger-ok, .result-head").first()).toBeVisible();
    await expect(page.locator('#danger-banner a[href="tel:190"]')).toHaveCount(1);
  });
}
