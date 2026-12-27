// TC-PERF-01, 02, 03 and 06 (SRS §16.8): what one person waits for, and the data it takes, on the 3G profile of
// NFR-01: 1 Mbit/s down, 300 kbit/s up, 300 ms of latency. Chrome applies the profile to a real server on this machine.
//
//   1. start the app on a throwaway database, with SAHTI_CONSULTATIONS_PER_HOUR=1000
//   2. cd e2e && npm ci && cd ..
//      NODE_PATH=e2e/node_modules CHROME=/path/to/chrome node scripts/perf/slow_network.js [consultations]
//
// Each wait runs from the tap to the moment when the next screen is shown.
const { chromium } = require("@playwright/test");
const crypto = require("crypto");
const fs = require("fs");

const BASE = process.env.SAHTI_URL || "http://127.0.0.1:8001";
const RUNS = Number(process.argv[2] || 20);
const PROFILE = { offline: false, latency: 300, downloadThroughput: 1e6 / 8, uploadThroughput: 300e3 / 8 };
const ADULT = { relation: "SELF", fullName: "Perf Test", dateOfBirth: "1984-04-02", sex: "F", weightKg: 64, smokingStatus: "NEVER",
  alcoholUse: "NONE", pregnancyStatus: "NO", breastfeedingStatus: "NO", allergies: [], allergiesNone: true, conditions: [],
  conditionsNone: true, medications: [], medicationsNone: true };
// The words, and the questions answered "yes": five illnesses, so that several paths are walked.
const PEOPLE = [
  ["J'ai mal à la gorge et de la fièvre depuis 2 jours, je ne tousse pas", /gorge|fièvre|avalant/i],
  ["J'ai le nez qui coule, j'éternue et je tousse depuis 2 jours", /nez|éternu|toux|toussez/i],
  ["J'ai la diarrhée depuis hier et des crampes au ventre", /ventre|diarrhée|selles|crampes/i],
  ["J'ai mal à la tête comme un bandeau", /tête|bandeau/i],
  ["J'ai des brûlures d'estomac après les repas", /digestion|brûlure|repas/i],
];

const pct = (values, p) => { const v = [...values].sort((a, b) => a - b); return v[Math.min(v.length - 1, Math.round((p / 100) * (v.length - 1)))]; };
const line = (name, v, unit, limit) => ({ measure: name, n: v.length, p50: Math.round(pct(v, 50)), p95: Math.round(pct(v, 95)), max: Math.round(Math.max(...v)), unit, limit });

async function api(method, path, body, token) {
  const reply = await fetch(BASE + "/api/v1" + path, { method, headers: { "Content-Type": "application/json", ...(token ? { Authorization: "Bearer " + token } : {}) }, body: JSON.stringify(body) });
  if (!reply.ok) throw new Error(`${path} ${reply.status}`);
  return reply.json();
}

(async () => {
  const browser = await chromium.launch({ executablePath: process.env.CHROME || undefined, args: ["--no-sandbox"] });
  const waits = { "Own words → what was understood": [], "Answer → next question": [], "Last answer → result": [], "First opening of the app": [] };
  const bytes = [], questions = [];
  for (let run = 0; run < RUNS; run++) {
    const account = await api("POST", "/auth/register", { email: crypto.randomUUID() + "@example.tn", password: "correct-horse-1", language: "fr",
      isAdultConfirmed: true, consent: { granted: true, textVersion: "c-1" }, disclaimerVersion: "d-1" });
    const profile = await api("POST", "/profiles", ADULT, account.accessToken);
    const context = await browser.newContext({ viewport: { width: 390, height: 844 }, reducedMotion: "reduce" });
    const page = await context.newPage();
    const cdp = await context.newCDPSession(page);
    await cdp.send("Network.enable");
    await cdp.send("Network.emulateNetworkConditions", PROFILE);
    let used = 0;
    cdp.on("Network.loadingFinished", (e) => { used += e.encodedDataLength; });   // headers and compressed body
    page.on("request", (r) => { used += r.url().length + (r.postData() || "").length + 500; });   // sent: about 500 bytes of headers

    let start = Date.now();
    await page.goto(BASE + "/", { waitUntil: "commit" });
    await page.waitForFunction(() => document.querySelector("#email") && document.querySelector("#nav-other"), null, { polling: "raf", timeout: 60000 });
    waits["First opening of the app"].push(Date.now() - start);
    await page.waitForLoadState("load");
    await page.evaluate(([token, refresh]) => { sessionStorage.setItem("sahti.token", token); sessionStorage.setItem("sahti.refresh", refresh); }, [account.accessToken, account.refreshToken]);
    await page.goto(BASE + "/#/start/" + profile.profileId); await page.reload();

    const wait = async (list, act, ready, arg) => {
      const from = Date.now();
      await act();
      await page.waitForFunction(ready, arg, { polling: "raf", timeout: 60000 });
      list.push(Date.now() - from);
    };
    await page.waitForSelector("button");
    used = 0;   // NFR-03: from the start of the consultation to its result, without the first opening
    const [words, yes] = PEOPLE[run % PEOPLE.length];
    for (let i = 0; i < 6 && !(await page.locator("#txt").count()); i++) {
      await page.getByRole("button", { name: "Non", exact: true }).first().click();
      await page.waitForTimeout(700);
    }
    await page.waitForSelector("#txt");
    await page.fill("#txt", words);
    await wait(waits["Own words → what was understood"], () => page.click("#send"), () => document.querySelector(".converted, #qtext"));
    if (await page.locator(".converted").count()) { await page.click("#ok"); await page.waitForSelector("#qtext"); }
    let asked = 0;
    for (; asked < 60 && await page.locator("#qtext").count(); asked++) {
      const text = (await page.locator("#qtext").innerText()).trim();
      const number = await page.locator("#num").count();
      if (number) await page.fill("#num", "2");
      const act = () => page.click(number ? "#num-ok" : `button.answer[data-v=${yes.test(text) ? "YES" : "NO"}]`);
      const from = Date.now();
      await act();
      const next = await page.waitForFunction((before) => {
        if (!document.querySelector("#modal").hidden) return "notice";   // a danger sign: its notice comes first
        const q = document.querySelector("#qtext");
        if (q && q.innerText.trim() !== before) return "question";
        return document.querySelector(".result-head, #ack, .remedy") ? "result" : false;
      }, text, { polling: "raf", timeout: 60000 }).then((h) => h.jsonValue());
      waits[next === "result" ? "Last answer → result" : "Answer → next question"].push(Date.now() - from);
      if (next === "notice") {
        await page.click("#danger-ok");
        await page.waitForFunction((before) => document.querySelector("#qtext")?.innerText.trim() !== before, text, { timeout: 60000 });
      }
    }
    await page.waitForLoadState("networkidle").catch(() => {});
    bytes.push(used / 1024); questions.push(asked);
    await context.close();
    process.stderr.write(`${run + 1}/${RUNS} `);
  }
  await browser.close();
  const table = [
    line("Answer → next question", waits["Answer → next question"], "ms", "NFR-01: 3,000 at p95"),
    line("Last answer → result", waits["Last answer → result"], "ms", "NFR-02: 5,000 at p95"),
    line("Own words → what was understood", waits["Own words → what was understood"], "ms", "NFR-02b: 5,000 at p95"),
    line("Data of one consultation", bytes, "KB", "NFR-03: 500"),
    line("Questions in one consultation", questions, "", "—"),
    line("First opening of the app", waits["First opening of the app"], "ms", "not limited"),
  ];
  console.log(); console.table(table);
  if (process.env.OUT) fs.writeFileSync(process.env.OUT, JSON.stringify(table, null, 2));
})().catch((e) => { console.error(e); process.exit(1); });
