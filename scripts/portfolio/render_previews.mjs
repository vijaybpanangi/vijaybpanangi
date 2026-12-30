// Render the README preview images (top of the page through Fig. 1) for both themes.
// Usage: node render_previews.mjs <docs-dir>
import { chromium } from 'playwright';
import path from 'node:path';

const docs = path.resolve(process.argv[2] ?? 'docs');
const browser = await chromium.launch(process.env.CHROMIUM_PATH ? { executablePath: process.env.CHROMIUM_PATH } : {});
for (const [file, out] of [['index.html', 'portfolio-light.png'], ['dark.html', 'portfolio-dark.png']]) {
  const page = await browser.newPage({ viewport: { width: 1360, height: 900 }, deviceScaleFactor: 2 });
  await page.emulateMedia({ reducedMotion: 'reduce' });
  await page.goto('file://' + path.join(docs, file));
  await page.evaluate(() => document.fonts.ready);
  await page.waitForTimeout(1500);
  await page.evaluate(() => { const l = document.querySelector('.theme-link'); if (l) l.style.display = 'none'; });
  const box = await (await page.$('.container')).boundingBox();
  const fig = await (await page.$$('section.figure'))[0].boundingBox();
  await page.screenshot({
    fullPage: true,
    path: path.join(docs, 'img', out),
    clip: { x: box.x - 24, y: 24, width: box.width + 48, height: fig.y + fig.height - 8 },
  });
  await page.close();
  console.log('wrote', out);
}
await browser.close();
