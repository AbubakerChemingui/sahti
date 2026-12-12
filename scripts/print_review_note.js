// Print the pharmacist briefing (docs/clinical-review/note/note_pharmacien.html) to PDF.
//   node scripts/print_review_note.js
// Needs Playwright with Chromium (any recent version). Uses the app's own fonts, so French and
// Arabic render the same as in the app.
const path = require("path");
const { chromium } = require("playwright");

const root = path.resolve(__dirname, "..");
const src = path.join(root, "docs", "clinical-review", "note", "note_pharmacien.html");
const out = path.join(root, "docs", "clinical-review", "Sahti_note_pharmacien.pdf");

(async () => {
  const browser = await chromium.launch();
  const page = await browser.newPage();
  await page.goto("file://" + src);
  await page.evaluate(() => document.fonts.ready);
  await page.pdf({
    path: out, format: "A4", printBackground: true, preferCSSPageSize: true,
    displayHeaderFooter: true, headerTemplate: "<span></span>",
    footerTemplate: '<div style="font:8px Arial;color:#777;width:100%;padding:0 17mm;display:flex;justify-content:space-between">' +
      '<span>Sahti — note pour le pharmacien réviseur · données de démonstration</span>' +
      '<span><span class="pageNumber"></span> / <span class="totalPages"></span></span></div>',
  });
  await browser.close();
  console.log("Written " + out);
})().catch((e) => { console.error(e); process.exit(1); });
