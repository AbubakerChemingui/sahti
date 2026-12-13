// Own words (SRS FR-41, FR-42, NFR-17): when the reply to the own-words text is already a result (a part of the
// service failed, so the consultation ended with the failure guidance), the app opens the result screen.
const { test, expect } = require("@playwright/test");
const { ADULT, api, register, signedIn } = require("./helpers");

test.use({ viewport: { width: 412, height: 900 } });

const FAILURE = "Le service n'a pas pu répondre. Par sécurité, consultez un pharmacien ou un médecin.";

test("a result step after own words opens the result screen, with the failure guidance",
  async ({ page, context, request }) => {
  const account = await register(request);
  const profile = await api(request, "POST", "/profiles", ADULT, account.accessToken);
  await signedIn(context, account);
  const errors = [];
  page.on("pageerror", (e) => errors.push(String(e)));

  // The two replies the server gives when its danger-word scan fails (the server itself cannot be made to fail).
  await page.route("**/description", (route) => {
    const cid = new URL(route.request().url()).pathname.split("/")[4];
    return route.fulfill({ status: 200, contentType: "application/json", body: JSON.stringify({
      consultationId: cid, status: "AWAITING_ACK", pendingStep: "NONE", dataStatus: "DRAFT", converted: [],
      step: { type: "RESULT", status: "AWAITING_ACK", pendingStep: "NONE", dangerNotice: null } }) });
  });
  await page.route("**/result", (route) => {
    const cid = new URL(route.request().url()).pathname.split("/")[4];
    return route.fulfill({ status: 200, contentType: "application/json", body: JSON.stringify({
      consultationId: cid, status: "AWAITING_ACK", resultType: "REFERRAL_FAILURE", message: FAILURE,
      remedies: [], medicines: [], dangerNotice: null, disclaimer: "—", dataStatus: "DRAFT",
      startedAt: new Date().toISOString(), completedAt: null, profileName: "Sami Test" }) });
  });

  await page.goto(`/#/start/${profile.profileId}`);
  await page.click("#no");
  await page.fill("#txt", "J'ai du mal à respirer");
  await page.click("#send");
  await expect(page.getByText(FAILURE)).toBeVisible();
  expect(await page.evaluate(() => location.hash)).toMatch(/^#\/result\//);
  expect(errors).toEqual([]);
});
