// Takes the screenshots of docs/user-guide.md (Android-size viewport, 412 x 900) from a running server.
// Usage: start the app on port 8077 with a throwaway database and high rate limits, then
//   npm i playwright-core && CHROME=/path/to/chrome node scripts/capture_user_guide.js <output folder>
// It signs up a demo account (fake email), runs a sore-throat consultation with own words, one ended by a sign that
// can be fatal, one that continues under an URGENT notice, and an Arabic one. The PNGs were then resized to 75 % and saved as JPEG in
// docs/images/user-guide/. The README shows parts of them, one screen high (618 x 1350): docs/images/readme/result.jpg is
// the top of 08_result, medicines.jpg its part from 1700 pixels down, danger.jpg the top of 11_danger_notice.
const { chromium } = require('playwright-core');
const BASE = process.env.SAHTI_URL || 'http://127.0.0.1:8077';
const OUT = process.argv[2] || 'shots';
const ADULT = { relation: "SELF", fullName: "Amel Trabelsi", dateOfBirth: "1984-04-02", sex: "F", weightKg: 64, smokingStatus: "NEVER",
  alcoholUse: "NONE", pregnancyStatus: "NO", breastfeedingStatus: "NO", allergies: [], allergiesNone: true, conditions: [], conditionsNone: true, medications: [], medicationsNone: true };
async function api(method, path, body, token) {
  const r = await fetch(BASE + '/api/v1' + path, { method, headers: { 'Content-Type': 'application/json', ...(token ? { Authorization: 'Bearer ' + token } : {}) }, body: body ? JSON.stringify(body) : undefined });
  const j = await r.json().catch(() => ({})); if (!r.ok) throw new Error(path + ' ' + r.status + JSON.stringify(j)); return j;
}
(async () => {
  const browser = await chromium.launch({ executablePath: process.env.CHROME || '/usr/bin/google-chrome', args: ['--no-sandbox'] });
  const shot = async (page, name, full = false) => { await page.waitForTimeout(1400); await page.screenshot({ path: `${OUT}/${name}.png`, fullPage: full }); console.log('shot', name); };
  // 1. landing / sign-up, signed out
  let ctx = await browser.newContext({ viewport: { width: 412, height: 900 }, deviceScaleFactor: 2, reducedMotion: 'reduce' });
  let page = await ctx.newPage();
  await page.goto(BASE + '/'); await shot(page, '01_landing');
  await page.evaluate(() => document.getElementById('join')?.scrollIntoView()); await shot(page, '02_signup');
  await page.goto(BASE + '/#/reset'); await page.reload(); await page.fill('#email', 'amel@example.tn'); await page.click('#submit');
  await page.waitForSelector('#code'); await shot(page, '15_forgot_password');
  await ctx.close();
  // signed in
  const account = await api('POST', '/auth/register', { email: `amel-${Date.now()}@example.tn`, password: 'correct-horse-1', language: 'fr', isAdultConfirmed: true, consent: { granted: true, textVersion: 'c-1' }, disclaimerVersion: 'd-1' });
  const profile = await api('POST', '/profiles', ADULT, account.accessToken);
  const mk = async (lang) => {
    const c = await browser.newContext({ viewport: { width: 412, height: 900 }, deviceScaleFactor: 2, reducedMotion: 'reduce' });
    await c.addInitScript(([t, r, l]) => { if (sessionStorage.getItem('x')) return; sessionStorage.setItem('x', '1'); sessionStorage.setItem('sahti.token', t); sessionStorage.setItem('sahti.refresh', r); sessionStorage.setItem('sahti.lang', l); }, [account.accessToken, account.refreshToken, lang]);
    return c;
  };
  ctx = await mk('fr'); page = await ctx.newPage();
  const errors = []; page.on('pageerror', e => errors.push(String(e)));
  await page.goto(BASE + '/#/'); await shot(page, '03_home');
  await page.goto(BASE + `/#/start/${profile.profileId}`); await shot(page, '04_before_start');
  for (let i = 0; i < 4 && !(await page.locator('#txt').count()); i++) {
    await page.getByRole('button', { name: 'Non', exact: true }).first().click(); await page.waitForTimeout(900);
  }
  await page.fill('#txt', "J'ai mal à la gorge et de la fièvre depuis 2 jours, je ne tousse pas");
  await shot(page, '05_own_words');
  await page.click('#send'); await shot(page, '06_confirm_understood', true);
  let days = '2';
  const answerAll = async (prefix, yesWhen, dangerShot) => {
    let n = 0;
    for (let i = 0; i < 30; i++) {
      await page.waitForTimeout(900);
      if (await page.locator('#danger-ok:visible').count()) {
        if (dangerShot) { await shot(page, dangerShot); dangerShot = null; }
        await page.click('#danger-ok'); continue;
      }
      if (await page.locator('#num:visible').count()) { await page.fill('#num', days); await page.click('#num-ok'); continue; }
      if (!(await page.locator('#qtext:visible').count())) break;
      const q = (await page.locator('#qtext').innerText()).trim();
      if (n === 0 && prefix) await shot(page, prefix);
      n++;
      console.log('Q:', q);
      await page.click(yesWhen(q) ? 'button.answer[data-v=YES]' : 'button.answer[data-v=NO]');
    }
  };
  await page.getByRole('button', { name: 'Confirmer' }).click();
  await answerAll('07_question', (q) => /^Avez-vous mal à la gorge|^Avez-vous de la fièvre|^Avez-vous mal en avalant|le nez, la gorge ou la toux/i.test(q), null);
  await shot(page, '08_result', true);
  const resultUrl = page.url();
  await page.goto(BASE + `/#/history/${profile.profileId}`); await shot(page, '09_history');
  await page.goto(BASE + '/#/settings'); await shot(page, '10_settings', true);
  const begin = async () => {
    await page.goto(BASE + `/#/start/${profile.profileId}`); await page.waitForTimeout(1000);
    for (let i = 0; i < 4 && !(await page.locator('#txt').count()); i++) {
      await page.getByRole('button', { name: 'Non', exact: true }).first().click(); await page.waitForTimeout(900);
    }
    await page.click('#skip'); await page.waitForTimeout(900);
  };
  // a sign that can be fatal: the consultation ends there
  await begin();
  await page.click('button.answer[data-v=YES]');   // "Avez-vous du mal à respirer en ce moment ?"
  await shot(page, '11_danger_notice', true);
  await page.click('#ack'); await page.waitForTimeout(900);
  // an URGENT sign (10 days): the consultation goes on under the notice
  await begin(); days = '10';
  await answerAll(null, (q) => /^Avez-vous mal à la tête|bandeau|serre/i.test(q), null);
  await shot(page, '12_result_with_notice', true);
  await ctx.close();
  await api('PATCH', '/me', { language: 'ar' }, account.accessToken);
  ctx = await mk('ar'); page = await ctx.newPage();
  const tok = account.accessToken;
  const c = await api('POST', '/consultations', { profileId: profile.profileId, pregnancyReconfirmed: 'NO' }, tok);
  let step = c.step;
  while (step.type === 'QUESTION') {
    const code = step.question.code;
    const value = code === 'Q_DURATION_DAYS' ? 2 : (['Q_SORE_THROAT', 'Q_FEVER', 'Q_PAIN_SWALLOWING', 'Q_AREA_NOSE_THROAT'].includes(code) ? 'YES' : 'NO');
    const r = await fetch(BASE + `/api/v1/consultations/${c.consultationId}/answers`, { method: 'POST', headers: { 'Content-Type': 'application/json', Authorization: 'Bearer ' + tok, 'Idempotency-Key': crypto.randomUUID() }, body: JSON.stringify({ questionCode: code, value }) });
    step = (await r.json()).step;
  }
  await page.goto(BASE + `/#/result/${c.consultationId}`); await shot(page, '13_result_arabic', true);
  await page.goto(BASE + '/#/'); await shot(page, '14_home_arabic');
  await browser.close();
  console.log('errors', errors);
})();
