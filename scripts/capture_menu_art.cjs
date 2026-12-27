// Captures the pictures the remastered menus show (web/src/ui/ConsoleMenus.ts):
//   web/public/remaster/levels/<game>-<n>.webp  a moment of flight in each level, for its card
//   web/public/remaster/card-<game>.webp         each game's half of the start screen, for the title cards
//
// Needs the dev server (cd web && npx vite --port 5173) and Playwright. HD graphics, HH-65.
// Usage: node scripts/capture_menu_art.cjs [http://127.0.0.1:5173/]
// Add level names after the address (rescueblade-6 bermuda-2) to retake only those; "cards" is the title cards.
const path = require('node:path');
const fs = require('node:fs');
const { execFileSync } = require('node:child_process');
const { chromium } = require('playwright');

const URL = process.argv[2] || 'http://127.0.0.1:5173/';
const OUT = path.resolve(__dirname, '..', 'web', 'public', 'remaster');
const TMP = fs.mkdtempSync(path.join(require('node:os').tmpdir(), 'menu-art-'));
const only = process.argv.slice(3);

// The moment to show in each level: how many ticks (30 a second) of flight to the right after
// the start, enough to reach the level's own scenery. The flight is the same every time.
const SCENES = {
  rescueblade: [
    { ticks: 436 }, // palms and bell buoys
    { ticks: 822 }, // treasure on the beach
    { ticks: 462 }, // burning palms
    { ticks: 678 }, // oil rig and raft
    { ticks: 766 }, // sinking cargo ship
    { ticks: 1376 }, // reactor and dome on fire
    { ticks: 782 }, // burning snow station
    { ticks: 262 }, // submarine in the ice
    { ticks: 144 }, // volcano and lightning
  ],
  bermuda: [
    { ticks: 678 }, // tornado, debris and whale
    { ticks: 102 }, // saucer lifting the guests
    { ticks: 540 }, // Bodzilla and the burning liner
    { ticks: 209 }, // submarine, sunken plane and treasure
  ],
};

/** Runs in the page: starts level n and flies the helicopter to the wanted moment. */
function flyTo([n, scene]) {
  const rt = window.__shell.runtime;
  let seed = 7;
  Math.random = () => (seed = (seed * 16807) % 2147483647) / 2147483647;
  rt.updateFixedTimestep = () => {};
  // Picture only: no gauges, score, film counter (3:207), hints or damage flash.
  rt.cueSprites = () => [];
  const all = Object.getPrototypeOf(rt).toRenderSprites;
  rt.toRenderSprites = () => all.call(rt).filter((s) => {
    const { castLib, member } = rt.sprite(s.spriteNum);
    const text = rt.bundle.membersByKey.get(`${castLib}:${member}`)?.type === 15;
    return !s.hud && !text && !(castLib === 3 && member === 207);
  });
  rt.globals.gLevel = n; // the level's ground comes from here
  // Briefing is frame N, flight N+1.
  rt.go(rt.bundle.manifest.frameLabels.find((l) => l.label === `Level${n}`).frame + 1);
  const idle = rt.getInput();
  const clamp = (v, m) => Math.max(-m, Math.min(m, v));
  for (let t = 0; t < scene.ticks; t++) {
    const g = rt.globals;
    g.gDamagePercent = 0;
    g.gfuelPercent = 100;
    g.gGuyDoom = null; // a marlin bite would end the mission
    let moveX = 1;
    let throttle = 0;
    const copter = rt.getActiveSprites().find((s) => s.behaviors.some((b) => b.name === 'Copter' || b.name === 'CopterSubmarine'));
    if (copter) {
      const speed = t < 60 ? 2 : 5; // faster, and the helicopter ends up under the card badge
      const tilt = clamp((speed + g.gXVel) * 4 + speed * 3, 25);
      moveX = clamp((tilt - Number(copter.vars.tiltAngle || 0)) / 2, 1);
      throttle = clamp((copter.locV - 145) * 0.05 + Number(copter.vars.Yvel || 0), 1);
    }
    rt.stepTick({ ...idle, axes: { ...idle.axes, moveX, throttle } });
  }
}

async function ready(page) {
  await page.waitForFunction(() => window.__shell && !window.__shell.loading, null, { timeout: 180000 });
}

async function canvasPng(page, file) {
  const c = await page.$('canvas');
  await c.screenshot({ path: file, timeout: 120000 });
}

/** Converts with Pillow: trims the rounded corners and writes webp. */
function toWebp(src, dst, width) {
  const py = `
import sys
from PIL import Image
im = Image.open(sys.argv[1]).convert('RGB')
w, h = im.size
im = im.crop((int(w * 0.02), int(h * 0.05), int(w * 0.98), int(h * 0.98)))
nw = int(sys.argv[3])
im = im.resize((nw, round(im.size[1] * nw / im.size[0])), Image.LANCZOS)
im.save(sys.argv[2], quality=82, method=6)
`;
  execFileSync('python3', ['-I', '-c', py, src, dst, String(width)]);
}

(async () => {
  fs.mkdirSync(path.join(OUT, 'levels'), { recursive: true });
  const browser = await chromium.launch({ args: ['--use-gl=swiftshader', '--enable-unsafe-swiftshader'] });
  // A 1360 px wide game window at 2x: enough pixels for cards sharp on a 4K screen.
  const page = await browser.newPage({ viewport: { width: 1500, height: 1010 }, deviceScaleFactor: 2 });
  await page.addInitScript(() => {
    const raf = window.requestAnimationFrame.bind(window);
    let held = false;
    let next = null;
    window.requestAnimationFrame = (f) => (held ? ((next = f), 0) : raf(f));
    window.__hold = () => (held = true);
    window.__draw = () =>
      new Promise((done) =>
        raf((t) => {
          const f = next;
          next = null;
          if (f) f(t);
          done();
        }),
      );
  });
  // No first-run setup over the start screen, and a large window.
  await page.addInitScript(() => {
    localStorage.setItem('rc_setup_done', '1');
    localStorage.setItem('rc_stage_width', '1360');
  });

  // Title cards: the split start screen without its titles and without the dimmed half.
  if (!only.length || only.includes('cards')) {
    await page.goto(URL);
    await ready(page);
    await page.evaluate(() => {
      const shell = window.__shell;
      shell.consoleMenusOff = true;
      const t = shell.title;
      t.title = () => [];
      const overlay = t.overlay.bind(t);
      t.overlay = (...a) => ({ ...overlay(...a), blend: 0 });
      const b = shell.settingsButton;
      const label = b.labelSprite.bind(b);
      b.labelSprite = (...a) => ({ ...label(...a), blend: 0 });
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
  }

  for (const [game, scenes] of Object.entries(SCENES)) {
    if (only.length && !only.some((name) => name.startsWith(game))) continue;
    // The page draws only when asked, so the flight takes no longer than its ticks.
    await page.goto(`${URL}?game=${game}`);
    await ready(page);
    await page.addStyleTag({ content: '.stage-grip { display: none !important }' });
    await page.evaluate(async () => {
      window.__hold();
      await new Promise((done) => setTimeout(done, 300));
    });
    // Only the menus' art is there at first; and slow drawing must not switch to the lighter look.
    await page.evaluate(async () => {
      const shell = window.__shell;
      await shell.prepareLevels(shell.runtime.bundle);
      shell.levelsReady = shell.runtime.bundle.gameId;
      shell.pace.frame = () => {};
    });
    for (let n = 1; n <= scenes.length; n++) {
      if (only.length && !only.includes(`${game}-${n}`)) continue;
      await page.evaluate(flyTo, [n, scenes[n - 1]]);
      // The first drawing asks for the level's sky and scenery; the second one shows them.
      await page.evaluate(() => window.__draw());
      await page.waitForFunction(() => window.__shell.levelSky.complete, null, { polling: 100, timeout: 60000 });
      await page.evaluate(() => window.__draw());
      const png = path.join(TMP, `${game}-${n}.png`);
      await canvasPng(page, png);
      toWebp(png, path.join(OUT, 'levels', `${game}-${n}.webp`), 1280);
      console.log(`${game} ${n}`);
    }
  }
  await browser.close();
})();
