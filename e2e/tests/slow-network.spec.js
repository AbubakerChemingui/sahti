// TC-PERF-01, 02, 03 and 06 (SRS §16.8) on one consultation: what a person waits for on a slow phone network, and the
// data that it takes. The full measure, 30 consultations, is scripts/perf/slow_network.js.
const { test, expect } = require("@playwright/test");
const { ADULT, api, register, signedIn } = require("./helpers");

// NFR-01: 1 Mbit/s down, 300 kbit/s up, 300 ms of latency.
const NETWORK_3G = { offline: false, latency: 300, downloadThroughput: 1e6 / 8, uploadThroughput: 300e3 / 8 };

test("on a 3G network each question comes within 3 seconds and the result within 5, for less than 500 KB", async ({ page, context, request }) => {
  test.setTimeout(90_000);
  const account = await register(request);
  const { profileId } = await api(request, "POST", "/profiles", ADULT, account.accessToken);
  await signedIn(context, account);
  await page.goto("/#/start/" + profileId);
  await page.waitForLoadState("networkidle");

  const phone = await context.newCDPSession(page);
  await phone.send("Network.enable");
  await phone.send("Network.emulateNetworkConditions", NETWORK_3G);
  let received = 0;
  phone.on("Network.loadingFinished", (e) => { received += e.encodedDataLength; });

  await page.click("#no");
  await page.fill("#txt", "J'ai le nez qui coule, j'éternue et je tousse depuis 2 jours");
  let from = Date.now();
  await page.click("#send");
  await page.waitForSelector(".converted");
  expect(Date.now() - from, "own words → what was understood (NFR-02b)").toBeLessThan(5000);
  await page.click("#ok");
  await page.waitForSelector("#qtext");

  const waits = [];
  for (let next = "question"; next === "question";) {
    const text = (await page.locator("#qtext").innerText()).trim();
    const number = await page.locator("#num").count();
    if (number) await page.fill("#num", "2");
    from = Date.now();
    await page.click(number ? "#num-ok" : "button.answer[data-v=NO]");
    next = await page.waitForFunction((before) => {
      const question = document.querySelector("#qtext");
      if (question && question.innerText.trim() !== before) return "question";
      return document.querySelector(".result-head") ? "result" : false;
    }, text).then((shown) => shown.jsonValue());
    waits.push({ next, ms: Date.now() - from });
  }
  const last = waits.pop();
  expect(waits.length, "questions asked").toBeGreaterThan(2);
  expect(Math.min(...waits.map((w) => w.ms)), "the slow network is really applied").toBeGreaterThan(300);
  expect(Math.max(...waits.map((w) => w.ms)), "answer → next question (NFR-01)").toBeLessThan(3000);
  expect(last.ms, "last answer → result (NFR-02)").toBeLessThan(5000);
  await page.waitForLoadState("networkidle");
  expect(received / 1024, "KB received for one consultation (NFR-03)").toBeGreaterThan(1);
  expect(received / 1024, "KB received for one consultation (NFR-03)").toBeLessThan(500);
});
