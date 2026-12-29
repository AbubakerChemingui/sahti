// The result screen shows everything the server decided: dose, moments, spacing, follow-up, prescription message, what is
// not offered and why, disclaimer (FR-20, FR-21, FR-28, FR-29, FR-30, FR-33, FR-43, FR-45, FR-05). On 2026-12-27 these
// parts were hidden one at a time and no test noticed.
const crypto = require("crypto");
const { test, expect } = require("@playwright/test");
const { ADULT, api, register, signedIn } = require("./helpers");

const THROAT = ["Q_AREA_NOSE_THROAT", "Q_SORE_THROAT", "Q_PAIN_SWALLOWING", "Q_FEVER"];

/** A whole consultation through the API: yes to `yes`, 2 days, no to the rest. Returns its result, as the server gives it. */
async function consult(request, token, profileId, yes) {
  const started = await api(request, "POST", "/consultations", { profileId }, token);
  let step = started.step;
  while (step.type === "QUESTION") {
    const { code, answerType } = step.question;
    const value = answerType === "NUMBER" ? 2 : yes.includes(code) ? "YES" : "NO";
    const reply = await request.post(`/api/v1/consultations/${started.consultationId}/answers`, {
      data: { questionCode: code, value },
      headers: { Authorization: "Bearer " + token, "Idempotency-Key": crypto.randomUUID() },
    });
    step = (await reply.json()).step;
  }
  return api(request, "GET", `/consultations/${started.consultationId}/result`, undefined, token);
}

const plain = (t) => t.replace(/\s+/g, " ");   // the client writes « eau tiède ; » with a no-break space, as French asks
const text = (locator) => locator.innerText().then(plain);

for (const language of ["fr", "ar"]) {
  test(`the result screen shows all that the server decided (${language})`, async ({ page, context, request }) => {
    const account = await register(request, language);
    const { profileId } = await api(request, "POST", "/profiles", {
      ...ADULT, conditions: [{ termCode: "CND_HYPERTENSION" }], conditionsNone: false }, account.accessToken);
    const result = await consult(request, account.accessToken, profileId, THROAT);
    expect(result.medicines.map((m) => m.code)).toEqual(["MED_PARA_500"]);
    expect(result.exclusions.length).toBeGreaterThan(0);
    expect(result.prescriptionMessage).toBeTruthy();

    await signedIn(context, account, language);
    await page.goto(`/#/result/${result.consultationId}`);
    await expect(page.locator("h1.illness")).toHaveText(result.illness.label);
    const head = await text(page.locator(".result-head"));
    expect(head).toContain(String(result.confidence));
    for (const reason of result.reasons) expect(head).toContain(reason);
    await expect(page.locator("#app .alert.urgent")).toContainText(result.prescriptionMessage);

    const [medicine] = result.medicines;
    const label = await text(page.locator(".dose-label"));
    for (const part of [medicine.label, medicine.dose, medicine.schedule, medicine.limits]) expect(label).toContain(part);
    await expect(page.locator(".dose-label .amount")).toHaveText(medicine.dose);

    const remedies = (await page.locator(".remedy").allInnerTexts()).map(plain);
    expect(remedies.length).toBe(result.remedies.length);
    result.remedies.forEach((r, i) => { expect(remedies[i]).toContain(r.label); expect(remedies[i]).toContain(r.instructions); });
    const excluded = await text(page.locator(".excluded"));
    for (const x of result.exclusions) { expect(excluded).toContain(x.label); expect(excluded).toContain(x.reason); }

    // Remedies first (FR-45), then medicines, then what is not offered, then the follow-up, then the disclaimer.
    const tops = await page.evaluate(() => [".remedy", ".dose-label", ".excluded", ".disclaimer"]
      .map((s) => document.querySelector(s).getBoundingClientRect().top + scrollY));
    expect(tops).toEqual([...tops].sort((a, b) => a - b));
    await expect(page.getByText(result.followUp, { exact: true })).toBeVisible();
    await expect(page.locator(".disclaimer")).toContainText(result.disclaimer);
    await expect(page.locator(".disclaimer")).toContainText(`${result.dataVersion} (${result.dataStatus})`);
  });
}

test("without a safe medicine the screen says to ask a pharmacist, and keeps the remedies", async ({ page, context, request }) => {
  const account = await register(request);
  const { profileId } = await api(request, "POST", "/profiles", {
    ...ADULT, conditions: [{ freeText: "maladie inconnue" }], conditionsNone: false }, account.accessToken);
  const result = await consult(request, account.accessToken, profileId, THROAT);
  expect(result.medicines).toEqual([]);
  await signedIn(context, account);
  await page.goto(`/#/result/${result.consultationId}`);
  await expect(page.locator(".reveal .note.info")).toContainText("Demandez conseil à un pharmacien");
  await expect(page.locator(".remedy")).toHaveCount(result.remedies.length);
  await expect(page.locator(".dose-label")).toHaveCount(0);
  await expect(page.locator("#app")).toContainText("maladie inconnue");   // which item is not known
});
