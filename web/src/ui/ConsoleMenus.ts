import type { GameId } from '../engine/assets/AssetLoader.ts';
import type { InputState } from '../engine/input/types.ts';
import { AGENCY_SUBSTITUTE } from '../engine/render/textFonts.ts';
import { DIRECTOR_INK, type RenderSprite, type TextureEntry } from '../engine/render/types.ts';
import type { WebGL2StageRenderer } from '../engine/render/WebGL2StageRenderer.ts';
import type { MovieRuntime } from '../engine/runtime/MovieRuntime.ts';
import { isLevelOpen, tryStartLevel } from '../games/shared/coreBehaviors.ts';
import { isMenuCopter } from './MenuRemaster.ts';

/**
 * Console-style start screen, level menu and mission briefing (Grafica HD; the "B" mockup
 * Alessandro picked in Dec 2026).
 *
 * The game's own frames keep running underneath (scores, lock tier, sounds, R+I+X), but
 * their text and buttons are hidden and this draws the screens on one canvas: game cards on
 * the title, level cards with a picture of each level on the menu, and a briefing panel
 * with the mission's text, its pieces, the level's record and a big TAKE OFF. Every item is
 * reachable by pointer, touch, arrows / WASD and gamepad (A confirms, B goes back).
 *
 * Pictures: web/public/remaster (scripts/capture_menu_art.cjs).
 */

const STAGE_W = 512;
const STAGE_H = 330;
/** Canvas pixels per stage pixel. */
const SCALE = 3;
const FONT = `"${AGENCY_SUBSTITUTE}", "Agency FB", "Arial Narrow", sans-serif`;
const ORANGE = '#ff8a2a';
const PALE = '#9cc3ef';
/** Width / height of the level pictures on the cards. */
const PIC_ASPECT = 1.75;

export interface Rect {
  x: number;
  y: number;
  w: number;
  h: number;
}

const inside = (r: Rect, x: number, y: number) => x >= r.x && x < r.x + r.w && y >= r.y && y < r.y + r.h;

/** Level menu: RescueBlade's three scenarios of three missions; Bermuda's four days. */
const SCENARIOS: Record<GameId, { name: string; levels: number[] }[]> = {
  rescueblade: [
    { name: 'TRAINING', levels: [1, 2, 3] },
    { name: 'COASTAL', levels: [4, 5, 6] },
    { name: 'FIRE & ICE', levels: [7, 8, 9] },
  ],
  bermuda: [{ name: 'BERMUDA TRIANGLE', levels: [1, 2, 3, 4] }],
};
/** The two ground tiles of the helipad, far half then near half ("castLib:member"). */
const HELIPAD_HALVES = ['2:64', '2:65'];

/** A briefing piece drawn from its own texture instead of the game's sprites. */
interface SpecialPiece {
  texture: TextureEntry;
  w: number;
  h: number;
}

const LEVEL_COUNT: Record<GameId, number> = { rescueblade: 9, bermuda: 4 };
/** What a locked level asks for (lock tier 1 opens 4-6, tier 2 opens 7-9). */
const UNLOCK_HINT = (lv: number) => (lv <= 6 ? 'Completa Training' : 'Completa Coastal');

const GAME_INFO: Record<GameId, { first: string; second: string; kicker: string; unit: string }> = {
  rescueblade: { first: 'RESCUE', second: 'BLADE', kicker: '9 MISSIONI', unit: 'completate' },
  bermuda: { first: 'BERMUDA', second: 'TRIANGLE', kicker: 'RESCUEBLADE · 4 GIORNI', unit: 'completati' },
};

export type MenuChoice = { kind: 'back' } | { kind: 'none' };

interface Level {
  n: number;
  code: string;
  name: string;
}

/** "Helipads & Bell Buoys 001" -> ("001", name); " cableGuy's Tornado of Terror DAY 1" -> ("DAY 1", name). */
export function splitLevelLabel(raw: string, n: number, game: GameId): Level {
  const text = raw.replace(/\s+/g, ' ').trim();
  const day = text.match(/^(.*?)\s*DAY\s*(\d+)$/i);
  if (day) return { n, code: `DAY ${day[2]}`, name: day[1].trim() };
  const num = text.match(/^(.*?)\s*(\d{3})$/);
  if (num) return { n, code: num[2], name: num[1].trim() };
  return { n, code: game === 'bermuda' ? `DAY ${n}` : String(n).padStart(3, '0'), name: text };
}

/** "MISSION 001  Helipads..." / "DAY 1  Tornado of Terror" -> (code, title). */
export function splitBriefingTitle(line: string): { code: string; title: string } {
  const m = line.trim().match(/^((?:MISSION|DAY)\s+\d+)\s+(.*)$/i);
  return m ? { code: m[1].toUpperCase(), title: m[2].trim() } : { code: '', title: line.trim() };
}

/** Briefing text: first line is the title, then paragraphs; a "TOP TIP" paragraph is set apart. */
export function splitBriefing(text: string): { code: string; title: string; paras: string[]; tip: string | null } {
  const lines = text.replace(/\r/g, '\n').split('\n');
  const head = splitBriefingTitle(lines.shift() ?? '');
  const paras: string[] = [];
  let cur = '';
  for (const l of lines) {
    if (l.trim() === '') {
      if (cur) paras.push(cur.trim());
      cur = '';
    } else cur += ` ${l.trim()}`;
  }
  if (cur) paras.push(cur.trim());
  let tip: string | null = null;
  const at = paras.findIndex((p) => /^TOP TIP/i.test(p));
  if (at >= 0) tip = paras.splice(at, 1)[0].replace(/^TOP TIP:?\s*/i, '');
  return { ...head, paras, tip };
}

type Focus = { kind: 'level'; n: number } | { kind: 'tab'; i: number } | { kind: 'back' } | { kind: 'takeoff' };

export class ConsoleMenus {
  private readonly images = new Map<string, HTMLImageElement>();
  private imagesVersion = 0;
  private canvas: HTMLCanvasElement | null = null;
  private tex: TextureEntry | null = null;
  private drawnKey = '';
  private hits: { r: Rect; f: Focus }[] = [];
  /** Level menu state. */
  private menuFocus: Focus = { kind: 'level', n: 1 };
  private tab = 0;
  private menuEntered = false;
  /** Briefing state. */
  private briefFocus: Focus = { kind: 'takeoff' };
  private briefFrame = -1;
  private lastPointer = { x: -1, y: -1 };
  private lockedFlash: { n: number; until: number } | null = null;

  constructor(private readonly renderer: WebGL2StageRenderer, private readonly baseUrl: string) {
    for (const g of ['rescueblade', 'bermuda'] as const) {
      this.load(`card-${g}`, `remaster/card-${g}.webp`);
      for (let n = 1; n <= LEVEL_COUNT[g]; n++) this.load(`${g}-${n}`, `remaster/levels/${g}-${n}.webp`);
    }
    this.load('pad-far', 'assets/rescueblade/bitmaps_hd/2_065__HELIPA_1.webp');
    this.load('pad-near', 'assets/rescueblade/bitmaps_hd/2_064__HELIPA_1.webp');
  }

  private helipadTex: TextureEntry | null = null;

  /**
   * The briefing draws the helipad as its two ground tiles (far half 2:65 with the
   * lettering upside down, near half 2:64), flat and squashed into a grey square. As a
   * piece it is redrawn whole, from the HD tiles, laid down in perspective like in flight.
   */
  private helipadPiece(): SpecialPiece | null {
    const far = this.images.get('pad-far');
    const near = this.images.get('pad-near');
    if (!far || !near) return null;
    const W = 48;
    const H = 26;
    if (!this.helipadTex) {
      const s = 8; // canvas px per stage px
      const c = document.createElement('canvas');
      c.width = W * s;
      c.height = H * s;
      const g = c.getContext('2d')!;
      // Whole pad, square, from the two halves.
      const pad = document.createElement('canvas');
      pad.width = far.width;
      pad.height = far.height + near.height;
      const pg = pad.getContext('2d')!;
      pg.drawImage(far, 0, 0);
      pg.drawImage(near, 0, far.height);
      // Trapezoid: each output row samples one pad row, narrower towards the far edge.
      const top = 0.62;
      for (let y = 0; y < c.height; y++) {
        const t = y / (c.height - 1);
        // Perspective: width goes as 1/depth, so the pad row is interpolated in 1/depth
        // and rows bunch up towards the far edge, as on a plane seen at an angle.
        const v = t / ((1 - t) * top + t);
        const sy = Math.min(pad.height - 1, Math.floor(v * pad.height));
        const w = c.width * (top + (1 - top) * t);
        g.drawImage(pad, 0, sy, pad.width, 1, (c.width - w) / 2, y, w, 1);
      }
      this.helipadTex = this.renderer.createImageTexture(c, 0, 0, true, { logicalWidth: W, logicalHeight: H, ownAlpha: true });
    }
    return { texture: this.helipadTex, w: W, h: H };
  }

  private load(key: string, file: string): void {
    const img = new Image();
    img.decoding = 'async';
    img.onload = () => {
      this.images.set(key, img);
      this.imagesVersion++;
    };
    img.src = `${this.baseUrl}${file}`;
  }

  /** Called when the player leaves the menus, so the next visit starts on the last level played. */
  public resetMenu(): void {
    this.menuEntered = false;
  }

  // ---------------------------------------------------------------- title

  public titleSprites(selected: GameId, games: Record<GameId, MovieRuntime>, state: InputState): RenderSprite[] {
    const { W, e } = this.view();
    const cards: Record<GameId, Rect> = {
      rescueblade: { x: 22, y: 36, w: 226, h: 250 },
      bermuda: { x: 264, y: 36, w: 226, h: 250 },
    };
    const info = (g: GameId) => {
      const scores = games[g].globals.gLevelScoreList.slice(0, LEVEL_COUNT[g]);
      const total = scores.reduce((a, b) => a + Math.max(0, b || 0), 0);
      return { total, done: scores.filter((s) => s > 0).length };
    };
    const ri = info('rescueblade');
    const bi = info('bermuda');
    const device = state.lastActiveDevice;
    const key = `title|${W}|${selected}|${ri.total}|${ri.done}|${bi.total}|${bi.done}|${device}|${this.imagesVersion}`;
    this.paint(key, W, (g) => {
      this.topBar(g, W, e, 'RESCUE', 'BLADE', ' RECOMP', 'SCEGLI IL GIOCO');
      for (const game of ['rescueblade', 'bermuda'] as const) {
        const r = { ...cards[game], x: cards[game].x + e };
        const sel = game === selected;
        const i = game === 'rescueblade' ? ri : bi;
        this.gameCard(g, r, game, sel, `Punteggio totale ${pad7(i.total)} · ${i.done}/${LEVEL_COUNT[game]} ${GAME_INFO[game].unit}`);
      }
      this.bottomBar(g, W, e, device, [['A', 'Gioca']], null);
    });
    return [this.layer()];
  }

  // ---------------------------------------------------------------- level menu

  /** The level menu; returns 'back' when the player wants the title screen. */
  public menuUpdate(rt: MovieRuntime, state: InputState): MenuChoice {
    const game = rt.bundle.gameId;
    const scen = SCENARIOS[game];
    if (!this.menuEntered) {
      this.menuEntered = true;
      const lv = Math.max(1, Math.min(LEVEL_COUNT[game], rt.globals.gLevel || 1));
      this.menuFocus = { kind: 'level', n: lv };
      this.tab = Math.max(0, scen.findIndex((s) => s.levels.includes(lv)));
    }
    const a = state.actions;
    const p = state.pointer;
    const moved = p.x !== this.lastPointer.x || p.y !== this.lastPointer.y;
    this.lastPointer = { x: p.x, y: p.y };
    if (p.inside && (moved || p.justPressed)) {
      const hit = this.hits.find((h) => inside(h.r, p.x, p.y));
      if (hit && !sameFocus(hit.f, this.menuFocus)) {
        this.menuFocus = hit.f;
        if (hit.f.kind === 'tab') this.tab = hit.f.i;
      }
    }
    if (p.inside && p.justReleased) {
      const hit = this.hits.find((h) => inside(h.r, p.x, p.y));
      if (hit) return this.activateMenu(rt, hit.f);
    }
    if (a.cancel.justPressed) return { kind: 'back' };

    const levels = scen[this.tab].levels;
    const cols = game === 'rescueblade' ? 3 : 2;
    const step = (f: Focus) => {
      this.menuFocus = f;
      if (f.kind === 'level') this.tab = Math.max(0, scen.findIndex((s) => s.levels.includes(f.n)));
      rt.puppetSound(2, 12);
    };
    const f = this.menuFocus;
    if (f.kind === 'level') {
      const at = levels.indexOf(f.n);
      if (a.right.justPressed) {
        const nextN = f.n + 1;
        if (nextN <= LEVEL_COUNT[game]) step({ kind: 'level', n: nextN });
      } else if (a.left.justPressed) {
        if (f.n > 1) step({ kind: 'level', n: f.n - 1 });
      } else if (a.down.justPressed) {
        if (at + cols < levels.length) step({ kind: 'level', n: levels[at + cols] });
        else step({ kind: 'back' });
      } else if (a.up.justPressed) {
        if (at - cols >= 0) step({ kind: 'level', n: levels[at - cols] });
        else if (scen.length > 1) step({ kind: 'tab', i: this.tab });
        else step({ kind: 'back' });
      }
    } else if (f.kind === 'tab') {
      if (a.right.justPressed || a.left.justPressed) {
        const i = (f.i + (a.right.justPressed ? 1 : scen.length - 1)) % scen.length;
        this.tab = i;
        step({ kind: 'tab', i });
      } else if (a.down.justPressed) step({ kind: 'level', n: scen[f.i].levels[0] });
      else if (a.up.justPressed) step({ kind: 'back' });
    } else if (f.kind === 'back') {
      if (a.up.justPressed) step({ kind: 'level', n: levels[levels.length - 1] });
      else if (a.down.justPressed) step(scen.length > 1 ? { kind: 'tab', i: this.tab } : { kind: 'level', n: levels[0] });
    }
    if (a.confirm.justPressed || a.action.justPressed) return this.activateMenu(rt, this.menuFocus);
    return { kind: 'none' };
  }

  private activateMenu(rt: MovieRuntime, f: Focus): MenuChoice {
    if (f.kind === 'back') return { kind: 'back' };
    if (f.kind === 'tab') {
      this.tab = f.i;
      this.menuFocus = { kind: 'level', n: SCENARIOS[rt.bundle.gameId][f.i].levels[0] };
      rt.puppetSound(2, 12);
      return { kind: 'none' };
    }
    if (f.kind === 'level') {
      if (tryStartLevel(rt, f.n)) {
        this.briefFrame = -1;
      } else {
        this.lockedFlash = { n: f.n, until: performance.now() + 450 };
      }
    }
    return { kind: 'none' };
  }

  public menuSprites(rt: MovieRuntime, runtimeSprites: RenderSprite[], state: InputState): RenderSprite[] {
    const game = rt.bundle.gameId;
    const { W, e } = this.view();
    const scen = SCENARIOS[game];
    const g = rt.globals;
    const levels = this.levelNames(rt);
    const scores = g.gLevelScoreList.slice(0, LEVEL_COUNT[game]).map((s) => Math.max(0, s || 0));
    const total = scores.reduce((a, b) => a + b, 0);
    const open = (n: number) => isLevelOpen(String(g.gLockOut), n);
    const flash = this.lockedFlash && this.lockedFlash.until > performance.now() ? this.lockedFlash.n : 0;
    const device = state.lastActiveDevice;
    const focusKey = JSON.stringify(this.menuFocus);
    const key = `menu|${game}|${W}|${this.tab}|${focusKey}|${scores.join(',')}|${[1, 4, 7].map(open).join('')}|${flash}|${device}|${this.imagesVersion}|${levels.map((l) => l.name).join('/')}`;

    const hits: { r: Rect; f: Focus }[] = [];
    const tabsY = 38;
    const gridX = 190;
    const gridY = scen.length > 1 ? 66 : 46;
    const cols = game === 'rescueblade' ? 3 : 2;
    const gap = 7;
    const cardW = cols === 3 ? 98 : 130;
    const cardH = Math.round(cardW / PIC_ASPECT) + 40;

    // Tabs (RescueBlade only).
    let tx = gridX;
    const tabRects: Rect[] = [];
    if (scen.length > 1) {
      for (let i = 0; i < scen.length; i++) {
        const w = textWidth(scen[i].name, 12, 700) + 18;
        const r = { x: tx, y: tabsY, w, h: 20 };
        tabRects.push(r);
        hits.push({ r, f: { kind: 'tab', i } });
        tx += w + 4;
      }
    }
    const shown = scen[this.tab].levels;
    const cardRects = shown.map((n, i) => {
      const r = { x: gridX + (i % cols) * (cardW + gap), y: gridY + Math.floor(i / cols) * (cardH + gap), w: cardW, h: cardH };
      hits.push({ r, f: { kind: 'level', n } });
      return { n, r };
    });
    const backR = { x: 14, y: 300, w: 96, h: 20 };
    hits.push({ r: backR, f: { kind: 'back' } });
    this.hits = hits;

    this.paint(key, W, (c) => {
      const info = GAME_INFO[game];
      this.topBar(c, W, e, info.first, info.second, '', '› SCEGLI LO SCENARIO');
      tabRects.forEach((r, i) => {
        const on = i === this.tab;
        const focused = this.menuFocus.kind === 'tab' && this.menuFocus.i === i;
        pill(c, { ...r, x: r.x + e }, on ? ORANGE : 'rgba(5, 22, 52, 0.72)', on ? '#ffc089' : 'rgba(160, 210, 255, 0.3)');
        if (focused) ring(c, { ...r, x: r.x + e }, r.h / 2);
        text(c, scen[i].name, r.x + e + r.w / 2, r.y + 14.5, 12, on ? '#08142c' : PALE, 700, 'center');
      });
      for (const { n, r } of cardRects) {
        const lv = levels[n - 1];
        const focused = this.menuFocus.kind === 'level' && this.menuFocus.n === n;
        this.levelCard(c, { ...r, x: r.x + e, y: r.y - (focused ? 2 : 0) }, game, lv, scores[n - 1], open(n), focused, flash === n);
      }
      const rows = Math.ceil(shown.length / cols);
      const totalY = Math.max(283, gridY + rows * (cardH + gap) + 12);
      const tw = textWidth('GAME TOTAL', 10.5, 700) + textWidth(pad7(total), 13, 700) + 28;
      c.fillStyle = 'rgba(3, 14, 34, 0.6)';
      roundRect(c, gridX + e, totalY - 13, tw, 18, 9);
      c.fill();
      text(c, 'GAME TOTAL', gridX + e + 10, totalY, 10.5, PALE, 700);
      text(c, pad7(total), gridX + e + 18 + textWidth('GAME TOTAL', 10.5, 700), totalY + 0.5, 13, '#fff', 700);
      this.backPill(c, { ...backR, x: backR.x + e }, '‹ CAMBIA GIOCO', this.menuFocus.kind === 'back');
      this.bottomBar(c, W, e, device, [['A', 'Briefing'], ['B', 'Cambia gioco']], backR);
    });

    // The game's own copter (cut out by MenuRemaster) stays behind; its text and padlocks go.
    return [...runtimeSprites.filter((s) => s.spriteNum === 1), this.layer()];
  }

  /** Level names as the game's menu writes them (its ChooseLevelButtons texts). */
  private levelNames(rt: MovieRuntime): Level[] {
    const game = rt.bundle.gameId;
    const out: Level[] = [];
    for (let n = 1; n <= LEVEL_COUNT[game]; n++) out.push(splitLevelLabel('', n, game));
    for (const sp of rt.getActiveSprites()) {
      if (!sp.behaviors.some((b) => b.name === 'ChooseLevelButtons')) continue;
      const n = sp.spriteNum - 7;
      if (n < 1 || n > out.length) continue;
      out[n - 1] = splitLevelLabel(sp.text ?? rt.getMemberText(sp.castLib, sp.member), n, game);
    }
    return out;
  }

  // ---------------------------------------------------------------- briefing

  /** The briefing: TAKE OFF goes on to the level's flight frame, back returns to the menu. */
  public briefingUpdate(rt: MovieRuntime, state: InputState): void {
    if (this.briefFrame !== rt.currentFrame) {
      this.briefFrame = rt.currentFrame;
      this.briefFocus = { kind: 'takeoff' };
    }
    const a = state.actions;
    const p = state.pointer;
    const moved = p.x !== this.lastPointer.x || p.y !== this.lastPointer.y;
    this.lastPointer = { x: p.x, y: p.y };
    const hit = p.inside ? this.hits.find((h) => inside(h.r, p.x, p.y)) : undefined;
    if (hit && (moved || p.justPressed)) this.briefFocus = hit.f;
    if (hit && p.justReleased) return this.activateBriefing(rt, hit.f);
    if (a.cancel.justPressed) return this.activateBriefing(rt, { kind: 'back' });
    if (a.up.justPressed || a.down.justPressed || a.left.justPressed || a.right.justPressed) {
      this.briefFocus = this.briefFocus.kind === 'takeoff' ? { kind: 'back' } : { kind: 'takeoff' };
      rt.puppetSound(2, 12);
    }
    if (a.confirm.justPressed || a.action.justPressed) this.activateBriefing(rt, this.briefFocus);
  }

  private activateBriefing(rt: MovieRuntime, f: Focus): void {
    rt.puppetSound(2, 12);
    if (f.kind === 'back') {
      rt.go('MenuScreen');
      this.briefFrame = -1;
    } else if (f.kind === 'takeoff') {
      rt.go(rt.currentFrame + 1);
      this.briefFrame = -1;
    }
  }

  public briefingSprites(rt: MovieRuntime, runtimeSprites: RenderSprite[], state: InputState, copterName: string): RenderSprite[] {
    const game = rt.bundle.gameId;
    const { W, e } = this.view();
    const lv = Math.max(1, Math.min(LEVEL_COUNT[game], levelOfFrame(rt) || rt.globals.gLevel || 1));
    const active = rt.getActiveSprites();
    // The briefing text: the longest text sprite that is not a button (sprite 2 or 3).
    const textOf = (s: (typeof active)[number]) => s.text ?? rt.getMemberText(s.castLib, s.member);
    const texts = active.filter(
      (s) =>
        rt.bundle.membersByKey.get(`${s.castLib}:${s.member}`)?.type === 15 &&
        !s.behaviors.some((b) => b.name === 'TakeOffButton' || b.name === 'BackButton'),
    );
    const textSp = texts.sort((a, b) => textOf(b).length - textOf(a).length)[0];
    const raw = textSp ? textOf(textSp) : '';
    const brief = splitBriefing(raw);
    const record = Math.max(0, rt.globals.gLevelScoreList[lv - 1] || 0);
    const device = state.lastActiveDevice;
    const scen = SCENARIOS[game].find((s) => s.levels.includes(lv));

    const panel = { x: 16, y: 38, w: 272, h: 244 };
    const preview = { x: 300, y: 38, w: 196, h: 115 };
    const pieces = { x: 300, y: 160, w: 196, h: 66 };
    const go = { x: 300, y: 236, w: 196, h: 40 };
    const backR = { x: 14, y: 300, w: 86, h: 20 };
    this.hits = [
      { r: go, f: { kind: 'takeoff' } },
      { r: backR, f: { kind: 'back' } },
    ];

    // The briefing's own pictures (helipad, buoy, barrels, tornado debris...) keep their
    // arrangement, scaled into the "pieces" box.
    const pics = active.filter((s) => {
      const key = `${s.castLib}:${s.member}`;
      if (!s.visible || isMenuCopter(key)) return false;
      return rt.bundle.membersByKey.get(key)?.type === 1;
    });

    const key = `brief|${game}|${W}|${rt.currentFrame}|${JSON.stringify(this.briefFocus)}|${record}|${copterName}|${device}|${this.imagesVersion}|${pics.length}`;
    this.paint(key, W, (c) => {
      const info = GAME_INFO[game];
      this.topBar(c, W, e, info.first, info.second, '', `› ${scen?.name ?? ''} › ${brief.code || `LEVEL ${lv}`}`.replace('›  ›', '›'));
      const P = { ...panel, x: panel.x + e };
      glass(c, P, 8);
      text(c, brief.code, P.x + 14, P.y + 20, 11, ORANGE, 700, 'left', 1.5);
      const titleSize = fitSize(brief.title, P.w - 28, 26, 16, 700);
      text(c, brief.title, P.x + 14, P.y + 44, titleSize, '#fff', 700);
      // Paragraphs, then the tip: shrink the type until everything fits the panel.
      const bodyTop = P.y + 56;
      const bodyBottom = P.y + P.h - 10;
      let size = 11.5;
      let layout = layoutBody(brief.paras, brief.tip, P.w - 28, size);
      while (layout.height > bodyBottom - bodyTop && size > 7.5) {
        size -= 0.5;
        layout = layoutBody(brief.paras, brief.tip, P.w - 28, size);
      }
      let y = bodyTop;
      for (const para of layout.paras) {
        c.fillStyle = ORANGE;
        c.beginPath();
        c.arc(P.x + 16, y + size * 0.62, 1.6, 0, Math.PI * 2);
        c.fill();
        for (const line of para) {
          y += size * 1.25;
          text(c, line, P.x + 23, y, size, '#e3eefb', 400);
        }
        y += size * 0.55;
      }
      if (layout.tip.length) {
        const h = layout.tip.length * size * 1.25 + 10;
        const tr = { x: P.x + 12, y: y + 2, w: P.w - 24, h };
        c.fillStyle = 'rgba(255, 196, 72, 0.12)';
        roundRect(c, tr.x, tr.y, tr.w, tr.h, 5);
        c.fill();
        c.fillStyle = '#ffc448';
        c.fillRect(tr.x, tr.y, 2, tr.h);
        let ty = tr.y + 4;
        layout.tip.forEach((line, i) => {
          ty += size * 1.25;
          if (i === 0) {
            text(c, 'TOP TIP: ', tr.x + 8, ty, size, '#ffc448', 700);
            text(c, line, tr.x + 8 + textWidth('TOP TIP: ', size, 700), ty, size, '#ffe2a0', 400);
          } else text(c, line, tr.x + 8, ty, size, '#ffe2a0', 400);
        });
      }
      // Preview of the level with its record and the helicopter flown.
      const V = { ...preview, x: preview.x + e };
      this.picture(c, V, this.images.get(`${game}-${lv}`), 8, false);
      chip(c, V.x + 7, V.y + 7, 'ANTEPRIMA');
      const statY = V.y + V.h - 22;
      c.fillStyle = 'rgba(3, 14, 34, 0.78)';
      roundRect(c, V.x + 6, statY, V.w - 12, 16, 4);
      c.fill();
      text(c, 'RECORD', V.x + 12, statY + 11.5, 9, PALE, 400, 'left', 1);
      text(c, pad7(record), V.x + 12 + textWidth('RECORD', 9, 400) + 8, statY + 12, 11.5, '#fff', 700);
      text(c, copterName, V.x + V.w - 12, statY + 12, 11, '#fff', 700, 'right');
      // Box for the briefing's pictures (drawn by the renderer on top).
      const B = { ...pieces, x: pieces.x + e };
      glass(c, B, 8);
      text(c, 'IN QUESTA MISSIONE', B.x + 10, B.y + 13, 9, PALE, 700, 'left', 1.2);
      // TAKE OFF.
      const G = { ...go, x: go.x + e };
      const lit = this.briefFocus.kind === 'takeoff';
      c.save();
      c.shadowColor = lit ? 'rgba(255, 120, 30, 0.6)' : 'rgba(0, 10, 30, 0.4)';
      c.shadowBlur = (lit ? 12 : 6) * SCALE;
      roundRect(c, G.x, G.y, G.w, G.h, G.h / 2);
      const fill = c.createLinearGradient(0, G.y, 0, G.y + G.h);
      fill.addColorStop(0, lit ? '#ffa04a' : 'rgba(255, 140, 50, 0.75)');
      fill.addColorStop(1, lit ? '#e2540a' : 'rgba(200, 80, 15, 0.75)');
      c.fillStyle = fill;
      c.fill();
      c.restore();
      roundRect(c, G.x + 0.5, G.y + 0.5, G.w - 1, G.h - 1, G.h / 2);
      c.strokeStyle = lit ? '#ffd9b8' : 'rgba(255, 217, 184, 0.5)';
      c.lineWidth = 1;
      c.stroke();
      // The game's own word for it: TAKEOFF, or SUBMERGE on Bermuda's day 4.
      const label = takeOffLabel(rt);
      const lw = textWidth(label, 20, 700);
      const glyph = device === 'gamepad' ? 'A' : device === 'keyboard' ? '⏎' : '';
      const gx = G.x + G.w / 2 - (lw + (glyph ? 22 : 0)) / 2;
      if (glyph) {
        c.fillStyle = '#fff';
        c.beginPath();
        c.arc(gx + 8, G.y + G.h / 2, 8, 0, Math.PI * 2);
        c.fill();
        text(c, glyph, gx + 8, G.y + G.h / 2 + 4, 10, '#e2540a', 700, 'center');
      }
      text(c, label, gx + (glyph ? 22 : 0), G.y + G.h / 2 + 7, 20, '#fff', 700, 'left', 1);
      this.backPill(c, { ...backR, x: backR.x + e }, '‹ INDIETRO', this.briefFocus.kind === 'back');
      this.bottomBar(c, W, e, device, [['A', 'Decolla'], ['B', 'Indietro']], backR);
    });

    const out: RenderSprite[] = [this.layer()];
    out.push(
      ...fitPictures(rt, pics, { x: pieces.x + 8, y: pieces.y + 18, w: pieces.w - 16, h: pieces.h - 22 }, runtimeSprites, (keys) =>
        keys.join(',') === HELIPAD_HALVES.join(',') ? this.helipadPiece() : null,
      ),
    );
    return out;
  }

  // ---------------------------------------------------------------- drawing

  /** Width of the widened view in stage px, and how far the 512 px stage sits from its left edge. */
  private view(): { W: number; e: number } {
    const sx = Math.max(1, this.renderer.getStretchX());
    const W = Math.round(STAGE_W * sx);
    return { W, e: (W - STAGE_W) / 2 };
  }

  /** The UI canvas as one sprite covering the whole (widened) view. */
  private layer(): RenderSprite {
    const { W, e } = this.view();
    return {
      spriteNum: 500,
      texture: this.tex,
      locH: -e,
      locV: 0,
      width: W,
      height: STAGE_H,
      locZ: 500,
      rotation: 0,
      flipH: false,
      flipV: false,
      blend: 100,
      ink: DIRECTOR_INK.COPY,
      quad: null,
    };
  }

  private paint(key: string, W: number, draw: (g: CanvasRenderingContext2D) => void): void {
    if (key === this.drawnKey && this.tex) return;
    this.drawnKey = key;
    const cw = Math.round(W * SCALE);
    const ch = STAGE_H * SCALE;
    this.canvas ??= document.createElement('canvas');
    const resized = this.canvas.width !== cw || this.canvas.height !== ch;
    if (resized) {
      this.canvas.width = cw;
      this.canvas.height = ch;
    }
    const g = this.canvas.getContext('2d')!;
    g.setTransform(1, 0, 0, 1, 0, 0);
    g.clearRect(0, 0, cw, ch);
    g.setTransform(SCALE, 0, 0, SCALE, 0, 0);
    draw(g);
    if (!this.tex || resized) {
      if (this.tex) this.renderer.deleteTexture(this.tex);
      this.tex = this.renderer.createImageTexture(this.canvas, 0, 0, true, { logicalWidth: W, logicalHeight: STAGE_H, ownAlpha: true });
    } else {
      this.renderer.updateTextureFromCanvas(this.tex, this.canvas);
    }
  }

  private topBar(g: CanvasRenderingContext2D, W: number, e: number, first: string, second: string, tail: string, crumb: string): void {
    const fade = g.createLinearGradient(0, 0, 0, 34);
    fade.addColorStop(0, 'rgba(3, 14, 34, 0.85)');
    fade.addColorStop(1, 'rgba(3, 14, 34, 0)');
    g.fillStyle = fade;
    g.fillRect(0, 0, W, 34);
    let x = 14 + e;
    for (const [s, col] of [[first, '#fff'], [second, ORANGE], [tail, '#fff']] as const) {
      if (!s) continue;
      text(g, s, x, 22, 17, col, 700);
      x += textWidth(s, 17, 700);
    }
    text(g, crumb, x + 10, 21, 11, PALE, 400, 'left', 1);
  }

  private bottomBar(g: CanvasRenderingContext2D, W: number, e: number, device: string, hints: [string, string][], backR: Rect | null): void {
    const fade = g.createLinearGradient(0, STAGE_H - 28, 0, STAGE_H);
    fade.addColorStop(0, 'rgba(3, 14, 34, 0)');
    fade.addColorStop(1, 'rgba(3, 14, 34, 0.9)');
    g.fillStyle = fade;
    g.fillRect(0, STAGE_H - 28, W, 28);
    if (device === 'touch') return; // touch: the back pill is the only control needed
    let x = e + STAGE_W - 14;
    for (const [btn, label] of [...hints].reverse()) {
      if (backR && btn === 'B') continue; // shown as the back pill on the left
      const lw = textWidth(label, 11, 400);
      x -= lw;
      text(g, label, x, STAGE_H - 9.5, 11, '#d6e6f8', 400);
      x -= 6;
      const glyph = device === 'gamepad' ? btn : btn === 'A' ? 'INVIO' : 'ESC';
      x = keyGlyph(g, glyph, x, STAGE_H - 13.5, device === 'gamepad' ? (btn === 'A' ? '#7ee07e' : '#ff7b6b') : null);
      x -= 14;
    }
  }

  private backPill(g: CanvasRenderingContext2D, r: Rect, label: string, focused: boolean): void {
    pill(g, r, focused ? ORANGE : 'rgba(5, 22, 52, 0.78)', focused ? '#ffd9b8' : 'rgba(160, 210, 255, 0.35)');
    text(g, label, r.x + r.w / 2, r.y + 14, 11, focused ? '#08142c' : '#d6e6f8', 700, 'center', 0.5);
  }

  private gameCard(g: CanvasRenderingContext2D, r: Rect, game: GameId, sel: boolean, meta: string): void {
    const info = GAME_INFO[game];
    const R = sel ? grow(r, 3) : r;
    g.save();
    g.shadowColor = 'rgba(0, 0, 0, 0.45)';
    g.shadowBlur = 14 * SCALE;
    g.shadowOffsetY = 6 * SCALE;
    roundRect(g, R.x, R.y, R.w, R.h, 10);
    g.fillStyle = '#0a2550';
    g.fill();
    g.restore();
    this.picture(g, R, this.images.get(`card-${game}`), 10, false);
    g.save();
    roundRect(g, R.x, R.y, R.w, R.h, 10);
    g.clip();
    const shade = g.createLinearGradient(0, R.y + R.h, 0, R.y);
    shade.addColorStop(0, 'rgba(3, 14, 34, 0.94)');
    shade.addColorStop(0.42, 'rgba(3, 14, 34, 0.25)');
    shade.addColorStop(0.6, 'rgba(3, 14, 34, 0)');
    g.fillStyle = shade;
    g.fillRect(R.x, R.y, R.w, R.h);
    if (!sel) {
      g.fillStyle = 'rgba(3, 14, 34, 0.3)';
      g.fillRect(R.x, R.y, R.w, R.h);
    }
    g.restore();
    const name = `${info.first} ${info.second}`;
    const size = fitSize(name, R.w - 26, 33, 18, 700);
    text(g, info.kicker, R.x + 13, R.y + R.h - 58, 11, PALE, 700, 'left', 1.2);
    text(g, name, R.x + 13, R.y + R.h - 30, size, '#fff', 700);
    text(g, meta, R.x + 13, R.y + R.h - 12, 10.5, '#cfe0f5', 400);
    if (sel) {
      roundRect(g, R.x - 1, R.y - 1, R.w + 2, R.h + 2, 11);
      g.strokeStyle = ORANGE;
      g.lineWidth = 2;
      g.stroke();
      roundRect(g, R.x - 4, R.y - 4, R.w + 8, R.h + 8, 13);
      g.strokeStyle = 'rgba(255, 138, 42, 0.25)';
      g.lineWidth = 3;
      g.stroke();
    }
  }

  private levelCard(g: CanvasRenderingContext2D, r: Rect, game: GameId, lv: Level, score: number, open: boolean, focused: boolean, shake: boolean): void {
    const R = shake ? { ...r, x: r.x + Math.sin(performance.now() / 25) * 2 } : r;
    g.save();
    g.shadowColor = 'rgba(0, 0, 0, 0.4)';
    g.shadowBlur = (focused ? 10 : 7) * SCALE;
    g.shadowOffsetY = 3 * SCALE;
    roundRect(g, R.x, R.y, R.w, R.h, 6);
    g.fillStyle = '#0a2550';
    g.fill();
    g.restore();
    const picH = Math.round(R.w / PIC_ASPECT);
    this.picture(g, { x: R.x, y: R.y, w: R.w, h: picH }, this.images.get(`${game}-${lv.n}`), 6, true);
    if (!open) {
      g.save();
      roundRect(g, R.x, R.y, R.w, R.h, 6);
      g.clip();
      g.fillStyle = 'rgba(6, 14, 30, 0.62)';
      g.fillRect(R.x, R.y, R.w, picH);
      g.restore();
      padlock(g, R.x + R.w / 2, R.y + picH / 2, shake ? '#ff6b5b' : '#ffc448');
    }
    chip(g, R.x + 5, R.y + 5, lv.code);
    const nameCol = open ? '#fff' : '#6f86a6';
    const lines = wrap(lv.name, R.w - 12, 11, 700).slice(0, 2);
    lines.forEach((l, i) => text(g, l, R.x + 6, R.y + picH + 13 + i * 11.5, 11, nameCol, 700));
    text(g, open ? pad7(score) : UNLOCK_HINT(lv.n), R.x + 6, R.y + R.h - 6, 9.5, open ? PALE : '#6f86a6', 400);
    roundRect(g, R.x + 0.5, R.y + 0.5, R.w - 1, R.h - 1, 6);
    g.strokeStyle = 'rgba(160, 210, 255, 0.3)';
    g.lineWidth = 1;
    g.stroke();
    if (focused) {
      roundRect(g, R.x - 1, R.y - 1, R.w + 2, R.h + 2, 7);
      g.strokeStyle = shake ? '#ff6b5b' : ORANGE;
      g.lineWidth = 1.8;
      g.stroke();
      roundRect(g, R.x - 3.5, R.y - 3.5, R.w + 7, R.h + 7, 9);
      g.strokeStyle = 'rgba(255, 138, 42, 0.22)';
      g.lineWidth = 3;
      g.stroke();
    }
  }

  /** An image filling `r` (cover), clipped to rounded corners (only the top ones when `topOnly`). */
  private picture(g: CanvasRenderingContext2D, r: Rect, img: HTMLImageElement | undefined, radius: number, topOnly: boolean): void {
    g.save();
    if (topOnly) {
      roundRect(g, r.x, r.y, r.w, r.h + radius, radius);
      g.clip();
      g.beginPath();
      g.rect(r.x, r.y, r.w, r.h);
    } else roundRect(g, r.x, r.y, r.w, r.h, radius);
    g.clip();
    if (img) {
      const s = Math.max(r.w / img.width, r.h / img.height);
      const w = img.width * s;
      const h = img.height * s;
      g.drawImage(img, r.x + (r.w - w) / 2, r.y + (r.h - h) / 2, w, h);
    } else {
      g.fillStyle = '#123a72';
      g.fillRect(r.x, r.y, r.w, r.h);
    }
    g.restore();
  }
}

// ---------------------------------------------------------------- helpers

/** The briefing's go button text without its arrows ("TAKEOFF >>" -> "TAKE OFF"). */
export function buttonWord(raw: string): string {
  const w = raw.replace(/[<>]/g, '').trim().toUpperCase();
  return w === 'TAKEOFF' || w === '' ? 'TAKE OFF' : w;
}

function takeOffLabel(rt: MovieRuntime): string {
  const sp = rt.getActiveSprites().find((s) => s.behaviors.some((b) => b.name === 'TakeOffButton'));
  return buttonWord(sp ? (sp.text ?? rt.getMemberText(sp.castLib, sp.member)) : '');
}

/** N of the "LevelN" section the runtime's frame is in (0 if none). */
function levelOfFrame(rt: MovieRuntime): number {
  let best = { frame: -1, label: '' };
  for (const l of rt.bundle.manifest.frameLabels) if (l.frame <= rt.currentFrame && l.frame > best.frame) best = l;
  const m = best.label.match(/^Level(\d+)$/);
  return m ? Number(m[1]) : 0;
}

function sameFocus(a: Focus, b: Focus): boolean {
  return JSON.stringify(a) === JSON.stringify(b);
}

function pad7(v: number): string {
  return String(Math.max(0, Math.floor(v))).padStart(7, '0');
}

function grow(r: Rect, d: number): Rect {
  return { x: r.x - d, y: r.y - d, w: r.w + 2 * d, h: r.h + 2 * d };
}

let measureCtx: CanvasRenderingContext2D | null = null;
function textWidth(s: string, size: number, weight: number): number {
  measureCtx ??= document.createElement('canvas').getContext('2d')!;
  measureCtx.font = `${weight} ${size}px ${FONT}`;
  return measureCtx.measureText(s).width;
}

function fitSize(s: string, maxW: number, size: number, min: number, weight: number): number {
  let z = size;
  while (z > min && textWidth(s, z, weight) > maxW) z -= 0.5;
  return z;
}

function text(g: CanvasRenderingContext2D, s: string, x: number, y: number, size: number, color: string, weight: number, align: CanvasTextAlign = 'left', spacing = 0): void {
  g.font = `${weight} ${size}px ${FONT}`;
  g.fillStyle = color;
  g.textAlign = align;
  g.textBaseline = 'alphabetic';
  if (spacing && 'letterSpacing' in g) (g as unknown as { letterSpacing: string }).letterSpacing = `${spacing}px`;
  g.fillText(s, x, y);
  if (spacing && 'letterSpacing' in g) (g as unknown as { letterSpacing: string }).letterSpacing = '0px';
}

function wrap(s: string, maxW: number, size: number, weight: number): string[] {
  const words = s.split(/\s+/).filter(Boolean);
  const lines: string[] = [];
  let cur = '';
  for (const w of words) {
    const next = cur ? `${cur} ${w}` : w;
    if (cur && textWidth(next, size, weight) > maxW) {
      lines.push(cur);
      cur = w;
    } else cur = next;
  }
  if (cur) lines.push(cur);
  return lines;
}

function layoutBody(paras: string[], tip: string | null, maxW: number, size: number): { paras: string[][]; tip: string[]; height: number } {
  const ps = paras.map((p) => wrap(p, maxW - 9, size, 400));
  // The first tip line starts after "TOP TIP:", so it wraps a little shorter.
  const tipFixed = tip ? rewrapTip(tip, maxW - 18, size) : [];
  let h = 0;
  for (const p of ps) h += p.length * size * 1.25 + size * 0.55;
  if (tipFixed.length) h += tipFixed.length * size * 1.25 + 14;
  return { paras: ps, tip: tipFixed, height: h };
}

function rewrapTip(tip: string, maxW: number, size: number): string[] {
  const lead = textWidth('TOP TIP: ', size, 700);
  const words = tip.split(/\s+/).filter(Boolean);
  const lines: string[] = [];
  let cur = '';
  for (const w of words) {
    const next = cur ? `${cur} ${w}` : w;
    const room = lines.length === 0 ? maxW - lead : maxW;
    if (cur && textWidth(next, size, 400) > room) {
      lines.push(cur);
      cur = w;
    } else cur = next;
  }
  if (cur) lines.push(cur);
  return lines;
}

function roundRect(g: CanvasRenderingContext2D, x: number, y: number, w: number, h: number, r: number): void {
  const rr = Math.max(0, Math.min(r, w / 2, h / 2));
  g.beginPath();
  g.moveTo(x + rr, y);
  g.arcTo(x + w, y, x + w, y + h, rr);
  g.arcTo(x + w, y + h, x, y + h, rr);
  g.arcTo(x, y + h, x, y, rr);
  g.arcTo(x, y, x + w, y, rr);
  g.closePath();
}

function pill(g: CanvasRenderingContext2D, r: Rect, fill: string, stroke: string): void {
  roundRect(g, r.x, r.y, r.w, r.h, r.h / 2);
  g.fillStyle = fill;
  g.fill();
  roundRect(g, r.x + 0.5, r.y + 0.5, r.w - 1, r.h - 1, r.h / 2 - 0.5);
  g.strokeStyle = stroke;
  g.lineWidth = 1;
  g.stroke();
}

function ring(g: CanvasRenderingContext2D, r: Rect, radius: number): void {
  roundRect(g, r.x - 2.5, r.y - 2.5, r.w + 5, r.h + 5, radius + 2.5);
  g.strokeStyle = 'rgba(255, 255, 255, 0.85)';
  g.lineWidth = 1.2;
  g.stroke();
}

function glass(g: CanvasRenderingContext2D, r: Rect, radius: number): void {
  g.save();
  g.shadowColor = 'rgba(0, 8, 25, 0.45)';
  g.shadowBlur = 12 * SCALE;
  g.shadowOffsetY = 5 * SCALE;
  roundRect(g, r.x, r.y, r.w, r.h, radius);
  const fill = g.createLinearGradient(0, r.y, 0, r.y + r.h);
  fill.addColorStop(0, 'rgba(10, 36, 74, 0.88)');
  fill.addColorStop(1, 'rgba(5, 18, 42, 0.93)');
  g.fillStyle = fill;
  g.fill();
  g.restore();
  roundRect(g, r.x + 0.5, r.y + 0.5, r.w - 1, r.h - 1, radius - 0.5);
  g.strokeStyle = 'rgba(160, 210, 255, 0.35)';
  g.lineWidth = 1;
  g.stroke();
}

function chip(g: CanvasRenderingContext2D, x: number, y: number, label: string): void {
  const w = textWidth(label, 9.5, 700) + 9;
  roundRect(g, x, y, w, 13, 6.5);
  g.fillStyle = 'rgba(3, 14, 34, 0.78)';
  g.fill();
  text(g, label, x + w / 2, y + 9.8, 9.5, '#fff', 700, 'center');
}

/** A gamepad button (coloured circle) or a keyboard key (outlined box); returns the new left x. */
function keyGlyph(g: CanvasRenderingContext2D, label: string, right: number, cy: number, color: string | null): number {
  if (color) {
    g.fillStyle = color;
    g.beginPath();
    g.arc(right - 7, cy, 7, 0, Math.PI * 2);
    g.fill();
    text(g, label, right - 7, cy + 3.6, 9.5, '#071d44', 700, 'center');
    return right - 14;
  }
  const w = textWidth(label, 8.5, 700) + 8;
  roundRect(g, right - w, cy - 6.5, w, 13, 3);
  g.strokeStyle = 'rgba(214, 230, 248, 0.8)';
  g.lineWidth = 1;
  g.stroke();
  text(g, label, right - w / 2, cy + 3.2, 8.5, '#d6e6f8', 700, 'center');
  return right - w;
}

function padlock(g: CanvasRenderingContext2D, cx: number, cy: number, color: string): void {
  g.save();
  g.shadowColor = 'rgba(0, 0, 0, 0.5)';
  g.shadowBlur = 4 * SCALE;
  g.strokeStyle = color;
  g.lineWidth = 2.2;
  g.beginPath();
  g.arc(cx, cy - 3, 5, Math.PI, 0);
  g.lineTo(cx + 5, cy + 1);
  g.moveTo(cx - 5, cy - 3);
  g.lineTo(cx - 5, cy + 1);
  g.stroke();
  roundRect(g, cx - 8, cy, 16, 12, 2.5);
  g.fillStyle = color;
  g.fill();
  g.restore();
  g.fillStyle = 'rgba(10, 20, 40, 0.8)';
  g.beginPath();
  g.arc(cx, cy + 5, 1.8, 0, Math.PI * 2);
  g.fill();
  g.fillRect(cx - 0.8, cy + 5, 1.6, 4);
}

interface Box {
  left: number;
  top: number;
  right: number;
  bottom: number;
}

/**
 * Groups rects that touch or overlap (within `gap` px) into one piece: a picture the
 * briefing draws from several sprites (the helipad sign is two) stays whole. Pieces come
 * in reading order, top to bottom then left to right, with the indices of their rects.
 */
export function groupPieces(rects: readonly Box[], gap = 2): { box: Box; members: number[] }[] {
  const parent = rects.map((_, i) => i);
  const find = (i: number): number => (parent[i] === i ? i : (parent[i] = find(parent[i])));
  // Pieces tiled edge to edge (within `gap`), not pictures merely overlapping: a composed
  // scene such as a sub on a cable would otherwise become one tiny picture.
  const near = (a: Box, b: Box) => {
    const ox = Math.min(a.right, b.right) - Math.max(a.left, b.left);
    const oy = Math.min(a.bottom, b.bottom) - Math.max(a.top, b.top);
    if (ox < -gap || oy < -gap) return false;
    const minW = Math.min(a.right - a.left, b.right - b.left);
    const minH = Math.min(a.bottom - a.top, b.bottom - b.top);
    // Side by side (a thin overlap one way) along most of the other side...
    if ((ox <= gap && oy >= 0.6 * minH) || (oy <= gap && ox >= 0.6 * minW)) return true;
    // ...or layered: one mostly on top of the other (the UFO is four sprites in one place).
    return ox > 0 && oy > 0 && ox * oy >= 0.6 * minW * minH;
  };
  for (let i = 0; i < rects.length; i++)
    for (let j = i + 1; j < rects.length; j++) if (near(rects[i], rects[j])) parent[find(i)] = find(j);
  const groups = new Map<number, number[]>();
  rects.forEach((_, i) => groups.set(find(i), [...(groups.get(find(i)) ?? []), i]));
  const out = [...groups.values()].map((members) => ({
    members,
    box: {
      left: Math.min(...members.map((i) => rects[i].left)),
      top: Math.min(...members.map((i) => rects[i].top)),
      right: Math.max(...members.map((i) => rects[i].right)),
      bottom: Math.max(...members.map((i) => rects[i].bottom)),
    },
  }));
  return out.sort((a, b) => a.box.top - b.box.top || a.box.left - b.box.left);
}

/**
 * Lays pieces (width x height) out in a row, or a grid of up to three rows when one row
 * would shrink them clearly more, each centred in an equal cell of `area`. Every piece is
 * fitted to its own cell, so a tiny figure next to a big ship is still readable, but is
 * never drawn more than `maxScale` times larger. Returns each piece's scale and top-left.
 */
export function layoutPieces(sizes: readonly { w: number; h: number }[], area: Rect, maxScale = 2.5, pad = 4): { k: number; x: number; y: number }[] {
  const n = sizes.length;
  if (!n) return [];
  let best: { rows: number; cols: number; k: number } | null = null;
  for (let rows = 1; rows <= Math.min(3, n); rows++) {
    const cols = Math.ceil(n / rows);
    const cw = area.w / cols - pad;
    const ch = area.h / rows - pad;
    // How well this grid fits: the smallest scale any piece gets.
    const k = Math.min(maxScale, ...sizes.map((s) => Math.min(cw / Math.max(1, s.w), ch / Math.max(1, s.h))));
    // A row reads best: only wrap when that makes the pieces clearly bigger.
    if (!best || k > best.k * 1.35) best = { rows, cols, k };
  }
  const { rows, cols } = best!;
  const cw = area.w / cols;
  const ch = area.h / rows;
  return sizes.map((s, i) => {
    const k = Math.min(maxScale, (cw - pad) / Math.max(1, s.w), (ch - pad) / Math.max(1, s.h));
    const r = Math.floor(i / cols);
    const inRow = r === rows - 1 ? n - r * cols : cols;
    // A shorter last row is centred, like the rows above it.
    const rowX = area.x + ((cols - inRow) * cw) / 2;
    const c = i % cols;
    return { k, x: rowX + c * cw + (cw - s.w * k) / 2, y: area.y + r * ch + (ch - s.h * k) / 2 };
  });
}

/** The briefing's pictures, as separate pieces laid out side by side (in a grid if many) in `box`. */
function fitPictures(
  rt: MovieRuntime,
  pics: ReturnType<MovieRuntime['getActiveSprites']>,
  box: Rect,
  rendered: RenderSprite[],
  special: (memberKeys: string[]) => SpecialPiece | null = () => null,
): RenderSprite[] {
  if (!pics.length) return [];
  const rects = pics.map((s) => rt.getSpriteRect(s));
  const pieces = groupPieces(rects);
  const specials = pieces.map((p) => special(p.members.map((m) => `${pics[m].castLib}:${pics[m].member}`).sort()));
  const spots = layoutPieces(
    pieces.map((p, i) => specials[i] ?? { w: p.box.right - p.box.left, h: p.box.bottom - p.box.top }),
    box,
  );
  const byNum = new Map(rendered.map((sp) => [sp.spriteNum, sp]));
  const out: RenderSprite[] = [];
  pieces.forEach((piece, i) => {
    const { k, x, y } = spots[i];
    const sp0 = specials[i];
    if (sp0) {
      out.push({
        spriteNum: 650 + i,
        texture: sp0.texture,
        locH: x,
        locV: y,
        width: sp0.w * k,
        height: sp0.h * k,
        locZ: 650 + i,
        rotation: 0,
        flipH: false,
        flipV: false,
        blend: 100,
        ink: DIRECTOR_INK.COPY,
        quad: null,
      });
      return;
    }
    for (const m of piece.members) {
      const sp = byNum.get(pics[m].spriteNum);
      if (!sp) continue;
      // locH/locV are the registration point: move it with the piece's top-left corner.
      out.push({
        ...sp,
        locH: x + (sp.locH - piece.box.left) * k,
        locV: y + (sp.locV - piece.box.top) * k,
        width: sp.width * k,
        height: sp.height * k,
        locZ: 600 + sp.locZ,
        blend: 100,
      });
    }
  });
  return out;
}
