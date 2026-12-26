// The app saved on a phone's home screen has its name and its icon.
const { test, expect } = require("@playwright/test");

test("the manifest and its icons are served, with the sizes they announce", async ({ page, request }) => {
  await page.goto("/");
  const manifest = await (await request.get(await page.getAttribute('link[rel="manifest"]', "href"))).json();
  expect(manifest).toMatchObject({ short_name: "Sahti", start_url: "/", display: "standalone" });
  const apple = { src: await page.getAttribute('link[rel="apple-touch-icon"]', "href"), sizes: "180x180" };
  for (const icon of [...manifest.icons, apple]) {
    const size = await page.evaluate(async (src) => {
      const img = new Image(); img.src = src; await img.decode(); return `${img.naturalWidth}x${img.naturalHeight}`;
    }, icon.src);
    expect(size).toBe(icon.sizes);
  }
});
