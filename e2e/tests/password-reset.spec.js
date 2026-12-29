// A forgotten password (SRS SCR-03, API-04, API-31, ADR 0014), with the message that the server writes to a folder
// when no mailbox is set.
const { test, expect } = require("@playwright/test");
const { ADULT, PASSWORD, api, messagesTo, register, signedIn } = require("./helpers");

test.use({ viewport: { width: 390, height: 844 } });
const NEW = "un-nouveau-secret-7";
const codeOf = (message) => message.match(/\d{4} \d{4}/)[0];
const inView = (page, selector) => page.$eval(selector, (el) => {
  const box = el.getBoundingClientRect(); return box.top >= -20 && box.top < innerHeight; });

test("from the login screen: the email, the code of the message, then the new password works", async ({ page, request }) => {
  const account = await register(request);
  await api(request, "POST", "/profiles", ADULT, account.accessToken);
  await page.goto("/#/login");
  await page.fill("#email", account.email);
  await page.click("#to-reset");
  await expect(page.locator("#email")).toHaveValue(account.email);   // not typed twice
  await page.click("#submit");
  await expect(page.locator(".address")).toHaveText(account.email);
  await expect(page.locator("#f")).toContainText("aucun email n'est envoyé");   // and where the message is
  expect(await page.evaluate(() => location.hash + JSON.stringify({ ...localStorage, ...sessionStorage })))
    .not.toContain(account.email);

  await page.fill("#code", "0000 0000");
  await page.fill("#pw", "motdepasse1");
  await page.click("#submit");
  await expect(page.locator(".field-error")).toHaveText("Ce mot de passe est trop facile à deviner. Choisissez-en un autre.");
  await page.fill("#pw", NEW);
  await page.click("#submit");
  await expect(page.locator("#err")).toHaveText("Code incorrect ou expiré. Vérifiez-le ou demandez-en un autre.");
  await page.fill("#code", codeOf(messagesTo(account.email)[0]));
  await page.click("#submit");
  await expect(page.locator("h1")).toHaveText("Mot de passe changé");

  await page.click("#to-login");
  await expect(page.locator("#pw")).toBeFocused();   // the login form itself, with the email filled in
  await expect(page.locator("#email")).toHaveValue(account.email);
  await page.fill("#pw", PASSWORD);
  await page.click("#submit");
  await expect(page.locator("#err")).toHaveText("Email ou mot de passe incorrect.");
  await page.fill("#pw", NEW);
  await page.click("#submit");
  await expect(page.locator(".person")).toContainText("Sami Test");
  expect(messagesTo(account.email)).toHaveLength(2);
  expect(messagesTo(account.email)[1]).toContain("vient d'être changé");
});

test("an email without an account shows the same screen", async ({ page }) => {
  await page.goto("/#/reset");
  await page.fill("#email", "personne@example.tn");
  await page.click("#submit");
  await expect(page.locator("#f [role=status]")).toContainText("Si un compte existe avec cet email");
  await page.fill("#code", "1234 5678");
  await page.fill("#pw", NEW);
  await page.click("#submit");
  await expect(page.locator("#err")).toHaveText("Code incorrect ou expiré. Vérifiez-le ou demandez-en un autre.");
});

test("in Arabic, the screens, the errors before the sign-in and the message are in Arabic", async ({ page, request }) => {
  const account = await register(request, "ar");
  await page.goto("/#/login");
  await page.click('#nav [data-lang="ar"]');
  await page.fill("#email", account.email);
  await page.fill("#pw", "wrong-password-9");
  await page.click("#submit");
  await expect(page.locator("#err")).toHaveText("البريد الإلكتروني أو كلمة المرور غير صحيحة.");
  await expect(page.locator("#to-reset")).toHaveText("نسيت كلمة المرور؟");
  await page.click("#to-reset");
  await page.click("#submit");
  await expect(page.locator("#f [role=status]")).toContainText("رمز صالح لمدة 15 دقيقة");
  expect(messagesTo(account.email)[0]).toContain("رمز اختيار كلمة مرور جديدة");
  await page.fill("#code", codeOf(messagesTo(account.email)[0]));
  await page.fill("#pw", NEW);
  await page.click("#submit");
  await expect(page.locator("h1")).toHaveText("تم تغيير كلمة المرور");
});

test("the password can be changed from the settings, and the sign-in ends", async ({ page, context, request }) => {
  const account = await register(request);
  await signedIn(context, account);
  await page.goto("/#/settings");
  await page.click("#change-pw");
  await expect(page.locator(".address")).toHaveText(account.email);
  await page.fill("#code", codeOf(messagesTo(account.email)[0]));
  await page.fill("#pw", NEW);
  await page.click("#submit");
  await expect(page.locator("h1")).toHaveText("Mot de passe changé");
  await page.goto("/#/settings");
  await page.reload();
  await expect(page.locator("#go-join")).toBeVisible();   // signed out on this device too
});

test("a link to the other form opens the form, keeps the email, and so does a change of language", async ({ page }) => {
  await page.goto("/");
  await page.fill("#email", "amel@example.tn");
  await page.click("#to-login");
  await expect(page.locator("#to-reset")).toBeVisible();
  expect(await inView(page, "#f")).toBe(true);
  await expect(page.locator("#email")).toHaveValue("amel@example.tn");
  await page.click('#f [data-lang="ar"]');
  await expect(page.locator("#submit")).toHaveText("تسجيل الدخول");
  expect(await inView(page, "#f")).toBe(true);
  await expect(page.locator("#email")).toHaveValue("amel@example.tn");
});

test("a slip in the email is pointed out at sign-up: that mailbox would receive the codes", async ({ page }) => {
  await page.goto("/");
  await page.fill("#email", "amel.t@gmial.com");
  await page.locator("#pw").focus();
  await expect(page.locator("#email-slip")).toContainText("Vouliez-vous dire : amel.t@gmail.com");
  await page.click("#email-slip button");
  await expect(page.locator("#email")).toHaveValue("amel.t@gmail.com");
  await expect(page.locator("#email-slip")).toBeEmpty();
  for (const [typed, meant] of [["a@gmai.com", "a@gmail.com"], ["a@hotmaill.fr", "a@hotmail.fr"], ["a@gmail.con", "a@gmail.com"],
    ["a@gmail.com", ""], ["a@must.tn", ""], ["a@example.tn", ""], ["a", ""]]) {
    expect(await page.evaluate((e) => likelyEmail(e), typed), typed).toBe(meant);   // eslint-disable-line no-undef
  }
});
