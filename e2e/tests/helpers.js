// Helpers shared by the browser tests (e2e/README.md).
const crypto = require("crypto");
const fs = require("fs");
const path = require("path");
const { execFileSync } = require("child_process");

const PASSWORD = "correct-horse-1";
const UUID4 = /^[0-9a-f]{8}-[0-9a-f]{4}-4[0-9a-f]{3}-[89ab][0-9a-f]{3}-[0-9a-f]{12}$/;
const ADULT = {
  relation: "SELF", fullName: "Sami Test", dateOfBirth: "1980-03-02", sex: "M", weightKg: 78, smokingStatus: "NEVER",
  alcoholUse: "NONE", allergies: [], allergiesNone: true, conditions: [], conditionsNone: true, medications: [],
  medicationsNone: true,
};

/** A call to the API through Playwright's request context. Throws on an error status, with the reply. */
async function api(request, method, path, body, token) {
  const response = await request.fetch("/api/v1" + path, {
    method, data: body, headers: token ? { Authorization: "Bearer " + token } : {},
  });
  const json = await response.json().catch(() => ({}));
  if (!response.ok()) throw new Error(`${method} ${path} → ${response.status()} ${JSON.stringify(json)}`);
  return json;
}

/** A new account (API-01), with consent and the current disclaimer. */
async function register(request, language = "fr") {
  const email = `e2e-${crypto.randomUUID()}@example.tn`;
  const reply = await api(request, "POST", "/auth/register", {
    email, password: PASSWORD, language, isAdultConfirmed: true,
    consent: { granted: true, textVersion: "c-1" }, disclaimerVersion: "d-1",
  });
  return { email, ...reply };
}

/** Pages of this context start signed in as `account`, the way the client keeps a sign-in (once per tab). */
async function signedIn(context, account, language = "fr") {
  await context.addInitScript(([token, refresh, lang]) => {
    if (sessionStorage.getItem("sahti.e2e")) return;
    sessionStorage.setItem("sahti.e2e", "1");
    sessionStorage.setItem("sahti.token", token);
    sessionStorage.setItem("sahti.refresh", refresh);
    sessionStorage.setItem("sahti.lang", lang);
  }, [account.accessToken, account.refreshToken, language]);
}

/** One SQL statement on the test server's database (the tests' own throwaway accounts only). */
function sql(statement, params = []) {
  const script = [
    "import json, sqlite3, sys",
    "con = sqlite3.connect(sys.argv[1]); con.row_factory = sqlite3.Row",
    "rows = [dict(r) for r in con.execute(sys.argv[2], json.loads(sys.argv[3]))]",
    "con.commit(); print(json.dumps(rows))",
  ].join("\n");
  const out = execFileSync(process.env.SAHTI_E2E_PYTHON, ["-I", "-c", script, process.env.SAHTI_E2E_DB, statement,
    JSON.stringify(params)]);
  return JSON.parse(out.toString());
}

/** The audit events of one account: actorHash is the HMAC of its id with its own audit key (SEC-14, ADR 0007). */
function auditEvents(userId, action) {
  const [user] = sql("SELECT id, audit_key FROM users WHERE id = ?", [userId]);
  const actor = crypto.createHmac("sha256", user.audit_key).update(user.id).digest("hex");
  return sql("SELECT * FROM audit_events WHERE actor_hash = ? AND action = ?", [actor, action]);
}

/** The messages that the server wrote for this email, the newest last (no mailbox is set: app/mailer.py). */
function messagesTo(email) {
  const folder = path.join(path.dirname(process.env.SAHTI_E2E_DB), "outbox");
  const files = fs.readdirSync(folder).map((name) => path.join(folder, name));
  files.sort((a, b) => fs.statSync(a).mtimeMs - fs.statSync(b).mtimeMs);
  return files.map((file) => fs.readFileSync(file, "utf8")).filter((text) => text.split(/\r?\n/)[0].endsWith(" " + email));
}

module.exports = { ADULT, PASSWORD, UUID4, api, auditEvents, messagesTo, register, signedIn, sql };
