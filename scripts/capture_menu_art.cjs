// Captures the pictures the remastered menus show (web/src/ui/ConsoleMenus.ts):
//   web/public/remaster/levels/<game>-<n>.webp  a moment of flight in each level, for its card
//   web/public/remaster/card-<game>.webp         each game's half of the start screen, for the title cards
//
// Needs the dev server (cd web && npx vite --port 5173) and Playwright. HD graphics, HH-65.
// Usage: node scripts/capture_menu_art.cjs [http://127.0.0.1:5173/]
const path = require('node:path');
const fs = require('node:fs');
const { execFileSync } = require('node:child_process');
const { chromium } = require('playwright');

const URL = process.argv[2] || 'http://127.0.0.1:5173/';
const OUT = path.resolve(__dirname, '..', 'web', 'public', 'remaster');
const TMP = fs.mkdtempSync(path.join(require('node:os').tmpdir(), 'menu-art-'));
const LEVELS = { rescueblade: 9, bermuda: 4 };

async function ready(page) {
  await page.waitForFunction(() => window.__shell && !window.__shell.loading, null, { timeout: 180000 });
}

async function canvasPng(page, file) {
  const c = await page.$('canvas');
  await c.screenshot({ path: file });
}

/** Converts with Pillow: crops off the HUD strip (levels) and writes webp. */
function toWebp(src, dst, crop, width) {
  const py = `
import sys
from PIL import Image
im = Image.open(sys.argv[1]).convert('RGB')
w, h = im.size
top = float(sys.argv[3])
# Drop the HUD strip along the top, the fuel gauge on the left edge and the stage's
# resize grip in the bottom right corner.
im = im.crop((int(w * 0.06), int(h * top), int(w * 0.97), int(h * 0.97)))
nw = int(sys.argv[4])
im = im.resize((nw, round(im.size[1] * nw / im.size[0])), Image.LANCZOS)
im.save(sys.argv[2], quality=82, method=6)
`;
  execFileSync('python3', ['-I', '-c', py, src, dst, String(crop), String(width)]);
}

(async () => {
  fs.mkdirSync(path.join(OUT, 'levels'), { recursive: true });
  const browser = await chromium.launch({ args: ['--use-gl=swiftshader', '--enable-unsafe-swiftshader'] });
  const page = await browser.newPage({ viewport: { width: 1100, height: 760 }, deviceScaleFactor: 2 });

  // Title cards: the split start screen without its titles and without the dimmed half.
  await page.goto(URL);
  await ready(page);
  await page.evaluate(() => {
    const shell = window.__shell;
    shell.consoleMenusOff = true;
    const t = shell.title;
    t.title = () => [];
    const overlay = t.overlay.bind(t);
    t.overlay = (...a) => ({ ...overlay(...a), blend: 0 });
  });
  await page.waitForTimeout(5000);
  const title = path.join(TMP, 'title.png');
  await canvasPng(page, title);
  const halves = `
import sys
from PIL import Image
im = Image.open(sys.argv[1]).convert('RGB')
w, h = im.size
im.crop((0, 0, w // 2, h)).save(sys.argv[2], quality=84, method=6)
im.crop((w // 2, 0, w, h)).save(sys.argv[3], quality=84, method=6)
`;
  execFileSync('python3', ['-I', '-c', halves, title, path.join(OUT, 'card-rescueblade.webp'), path.join(OUT, 'card-bermuda.webp')]);

  for (const [game, count] of Object.entries(LEVELS)) {
    await page.goto(`${URL}?game=${game}`);
    await ready(page);
    const labels = await page.evaluate(() => window.__shell.runtime.bundle.manifest.frameLabels);
    for (let n = 1; n <= count; n++) {
      const f = labels.find((l) => l.label === `Level${n}`);
      if (!f) continue;
      // Briefing is frame N, flight N+1: climb a little and fly right so the scenery shows.
      await page.evaluate((fr) => window.__shell.runtime.go(fr + 1), f.frame);
      await page.keyboard.down('ArrowUp');
      await page.waitForTimeout(1500);
      await page.keyboard.up('ArrowUp');
      await page.keyboard.down('ArrowRight');
      await page.waitForTimeout(1200);
      await page.keyboard.up('ArrowRight');
      const png = path.join(TMP, `${game}-${n}.png`);
      await canvasPng(page, png);
      toWebp(png, path.join(OUT, 'levels', `${game}-${n}.webp`), 0.09, 480);
      console.log(`${game} ${n}`);
    }
  }
  await browser.close();
})();
