import { memberKey, type LoadedGameBundle } from '../assets/AssetLoader.ts';
import type { SoundEngine } from '../audio/SoundEngine.ts';
import type { InputManager, InputState } from '../InputManager.ts';
import { hasInputEdges, mergeInputEdges, withoutInputEdges } from '../input/edges.ts';
import type { TextTextureCache } from '../render/TextTextureCache.ts';
import { collapseStyles, type TextAlign, type TextRunStyle, type TextStyles } from '../render/textLayout.ts';
import { DIRECTOR_INK, type RenderSprite, type TextureEntry } from '../render/types.ts';
import { sortSpritesForRender } from '../render/quadMath.ts';
import {
  type BehaviorFactory,
  type BehaviorInstance,
  type DirectorRect,
  type MovieGlobals,
  type MovieRuntimeContext,
  type SpriteInstance,
} from './DirectorTypes.ts';
import { angleGrind, createInitialGlobals, directorRandom } from './MovieGlobals.ts';
import { earnedLockOut } from './LevelUnlock.ts';
import { FeedbackFx, type FeedbackKind, type FxTextureSource } from './FeedbackFx.ts';
import { snapshot, StatusCues, type StatusTextureSource } from './StatusCues.ts';
import { MissionStats } from './MissionStats.ts';
import { rumbleFor, type RumbleEffect } from './Rumble.ts';
import { turnFrame } from './CopterTurn.ts';
import { blendPose, capturePose, headingOf, type SpritePose } from './MotionSmoothing.ts';
import { tilesNeeded, wideMargin } from './WideView.ts';
import {
  applyProgress,
  browserStorage,
  parseProgress,
  PREF_PREFIX,
  progressKey,
  snapshotProgress,
} from './SaveData.ts';

export type BehaviorRegistry = ReadonlyMap<string, BehaviorFactory>;

/**
 * Unstretched score sprites whose stored rect is stale: Director draws an unstretched
 * sprite at its member's own size, and these members were redrawn larger after being
 * placed. Bermuda level 4: the underwater backdrop is 512x200 (score says 512x150) and
 * the surface shade 512x64 (score says 32). At the stored size the backdrop stops at
 * y=105 while the water surface quads end at y=80, leaving a band of light-blue stage
 * colour; at natural size it spans exactly 80..280. Not applied to every unstretched
 * sprite, because the tornado debris are also flagged unstretched but are drawn at the
 * smaller score size.
 */
const NATURAL_SIZE_MEMBERS: Partial<Record<string, ReadonlySet<string>>> = {
  bermuda: new Set(['3:153', '3:144']),
};

/**
 * Figures whose animation steps have different sizes. Director draws an unstretched sprite
 * at its current member's own size, so a survivor stretching up goes from 13x15 to 8x18 to
 * 6x20. The sprite keeps the score's rect here, which squashed every step into the first
 * one's box (the last pose came out twice as wide, the diver half as wide, and the shark
 * that takes the cable guy as small as he is). Only the drawing changes: the sprite's own
 * width and height, which the rescue checks use, stay as they were.
 */
const RESCUEBLADE_FIGURES = '46 64-66 74-83 146 150-152 183-186 198 201-205 207 208 212';
const BERMUDA_FIGURES = '46 74-83 150-152 183-185 188-190 368';

function memberSet(ranges: string): ReadonlySet<string> {
  const out = new Set<string>();
  for (const part of ranges.split(' ')) {
    const [from, to = from] = part.split('-').map(Number);
    for (let m = from; m <= to; m++) out.add(memberKey(3, m));
  }
  return out;
}

const FIGURE_MEMBERS: Record<string, ReadonlySet<string>> = {
  rescueblade: memberSet(RESCUEBLADE_FIGURES),
  bermuda: memberSet(BERMUDA_FIGURES),
};

export class MovieRuntime implements MovieRuntimeContext {
  public readonly globals: MovieGlobals;
  public currentFrame = 1;

  private readonly labelMap = new Map<string, number>();
  private readonly memberTextOverrides = new Map<string, string>();
  private readonly sprites = new Map<number, SpriteInstance>();
  private readonly textStyleCache = new Map<string, TextStyles>();
  private frameScript: BehaviorInstance | null = null;
  private pendingGoto: number | null = null;
  /** go() requested from outside a tick (e.g. the shell's Menu button). */
  private externalGoto: number | null = null;
  private inTick = false;
  private lastRolloverSprite = 0;
  private latestInput: InputState;
  private accumulatorSec = 0;
  /** Input edges from display frames that ran no score tick, waiting for the next tick. */
  private carriedInput: InputState | null = null;
  private readonly prefStore = new Map<string, string>();
  private lastSavedProgress = '';
  /** Draw sprites between ticks on fast screens ("Motion: Smooth", see MotionSmoothing.ts). */
  public smoothMotion = false;
  /** Bumped whenever a score frame is entered: poses from another frame are never blended. */
  private frameEpoch = 0;
  private prevPoses = new Map<number, SpritePose>();
  private prevPosesEpoch = -1;
  /**
   * Where a widened view's extra ground tiles run in the tick (see extendTileRings): right
   * after their own ring, not at their high sprite number. Sprites without an entry run at
   * their own number.
   */
  private runSlot = new Map<number, number>();
  /** How far the display is into the next tick (0..1); 1 draws the current poses. */
  private renderAlpha = 1;
  /** Visual cues for sounds (Bell Buoy rocking and ringing, points scored). */
  public readonly fx = new FeedbackFx();
  /** Cues read from the game state: points, damage, the cable guy's air, refuelling. */
  public readonly status = new StatusCues();
  private cueTick = 0;
  /** Time and damage of the mission in flight, for its medal. */
  public readonly mission = new MissionStats();
  /** Called when the player should feel something (the shell vibrates the pad or phone). */
  public onRumble: ((e: RumbleEffect) => void) | null = null;

  constructor(
    public readonly bundle: LoadedGameBundle,
    input: InputManager,
    private readonly sound: SoundEngine,
    private readonly textCache: TextTextureCache,
    private readonly behaviorRegistry: BehaviorRegistry,
    private readonly storage?: Pick<Storage, 'getItem' | 'setItem'>
  ) {
    const gameName = bundle.gameId === 'bermuda' ? 'RBlade2' : 'RBlade';
    this.globals = createInitialGlobals(gameName);
    this.latestInput = input.getState();

    for (const lbl of bundle.manifest.frameLabels) {
      this.labelMap.set(lbl.label.toLowerCase(), lbl.frame);
    }

    const progress = parseProgress(this.getPref(progressKey(gameName)), this.numLevels);
    if (progress) applyProgress(this.globals, progress);
    // The lock-out tier follows the levels really completed. Older saves could hold '2'
    // from the R+I+X cheat; that is now the "Levels: All unlocked" setting instead.
    // Without per-level scores (saves from before they were kept) the saved tier stands.
    const savedLock = this.getPref(gameName);
    const lock = progress ? earnedLockOut(this.globals.gLevelScoreList) : savedLock ?? '0';
    this.globals.gLockOut = lock;
    if (savedLock !== lock) {
      this.setPref(gameName, lock);
    }
    this.lastSavedProgress = JSON.stringify(snapshotProgress(this.globals, this.numLevels));

    // Start at StartScreen (frame 4 -> naturally steps into 5, or jump straight to StartScreen)
    this.inTick = true;
    this.enterFrame(this.labelMap.get('startscreen') ?? 1);
    this.inTick = false;
  }

  public getFrameRate(): number {
    return this.bundle.manifest.stage.frameRate || 30;
  }

  public go(target: string | number): void {
    let resolved: number | undefined;
    if (typeof target === 'number') {
      resolved = Math.max(1, Math.min(this.bundle.manifest.frameCount, Math.round(target)));
    } else {
      resolved = this.labelMap.get(target.trim().toLowerCase());
    }
    if (resolved === undefined) return;
    if (!this.inTick) {
      // stepTick() clears pendingGoto when it starts, so a request made between
      // ticks would be silently dropped. Queue it and apply it on the next tick.
      this.externalGoto = resolved;
      return;
    }
    // Do not let a frame-loop `go(the frame)` overwrite an already-queued scene transition
    if (this.pendingGoto !== null && this.pendingGoto !== this.currentFrame && resolved === this.currentFrame) {
      return;
    }
    this.pendingGoto = resolved;
  }

  public sprite(num: number): SpriteInstance {
    const existing = this.sprites.get(num);
    if (existing) return existing;
    const dummy: SpriteInstance = {
      spriteNum: num,
      castLib: 0,
      member: 0,
      locH: -1000,
      locV: -1000,
      width: 0,
      height: 0,
      locZ: num,
      blend: 100,
      rotation: 0,
      flipH: false,
      flipV: false,
      ink: 0,
      quad: null,
      visible: false,
      text: null,
      vars: {},
      behaviors: [],
    };
    this.sprites.set(num, dummy);
    return dummy;
  }

  public getActiveSprites(): SpriteInstance[] {
    return [...this.sprites.values()];
  }

  private getTextureMeta(castLib: number, memberNum: number): TextureEntry | undefined {
    return this.bundle.texturesByKey.get(memberKey(castLib, memberNum));
  }

  public getSpriteRect(sp: SpriteInstance): DirectorRect {
    const tex = this.getTextureMeta(sp.castLib, sp.member);
    const tw = tex?.width || sp.width || 1;
    const th = tex?.height || sp.height || 1;
    const rx = tex ? (sp.flipH ? tw - tex.regX : tex.regX) : 0;
    const ry = tex ? (sp.flipV ? th - tex.regY : tex.regY) : 0;
    const sx = sp.width / tw;
    const sy = sp.height / th;
    const left = sp.locH - rx * sx;
    const top = sp.locV - ry * sy;
    return {
      left,
      top,
      right: left + sp.width,
      bottom: top + sp.height,
    };
  }


  public spritesIntersect(a: SpriteInstance, b: SpriteInstance): boolean {
    const ra = this.getSpriteRect(a);
    const rb = this.getSpriteRect(b);
    return ra.left < rb.right && ra.right > rb.left && ra.top < rb.bottom && ra.bottom > rb.top;
  }

  public pointInSprite(sp: SpriteInstance, x: number, y: number): boolean {
    if (!sp.visible || sp.blend <= 0 || sp.width <= 0 || sp.height <= 0) return false;
    const r = this.getSpriteRect(sp);
    return x >= r.left && x <= r.right && y >= r.top && y <= r.bottom;
  }

  public getRollover(): number {
    const ptr = this.latestInput.pointer;
    if (!ptr.inside) return 0;
    const ordered = sortSpritesForRender([...this.sprites.values()]);
    for (let i = ordered.length - 1; i >= 0; i--) {
      const sp = ordered[i];
      if (this.pointInSprite(sp, ptr.x, ptr.y)) {
        return sp.spriteNum;
      }
    }
    return 0;
  }

  public puppetSound(channel: number, memberNum: number): void {
    this.sound.puppetSound(channel, memberNum);
  }

  public soundBusy(channel: number): boolean {
    return this.sound.soundBusy(channel);
  }

  public soundMember(channel: number): number {
    return this.sound.getChannelMember(channel);
  }

  public soundControl(channel: number, cmd: 'play' | 'pause' | 'stop'): void {
    if (cmd === 'play') this.sound.play(channel);
    else if (cmd === 'pause') this.sound.pause(channel);
    else this.sound.stop(channel);
  }

  public ambientSound(key: string, file: string, volume: number, pan: number): void {
    this.sound.setAmbient(this, key, `${import.meta.env.BASE_URL}${file}`, volume, pan);
  }

  public getMemberText(castLib: number, memberNum: number): string {
    const key = memberKey(castLib, memberNum);
    const override = this.memberTextOverrides.get(key);
    if (override !== undefined) return override;
    return this.bundle.membersByKey.get(key)?.xtra?.text ?? '';
  }

  /**
   * Character/paragraph styles to draw a text sprite with: the member's own runs while
   * it shows its authored text, the first run and paragraph once a script replaced it
   * (as Director does), with any colour/alignment/size a behaviour set on the sprite.
   */
  /**
   * Re-colours the authored text runs (the remastered menus draw text on dark glass, where
   * the original's dark blue and black words would vanish). Null: the member's own colours.
   */
  public textRunRecolor: ((runs: readonly TextRunStyle[]) => TextRunStyle[]) | null = null;

  private textStylesFor(key: string, text: string, sp: SpriteInstance): TextStyles | undefined {
    const xtra = this.bundle.membersByKey.get(key)?.xtra;
    if (!xtra?.runs?.length || !xtra.paras?.length) return undefined;
    const authored = text === (xtra.text ?? '');
    const recolor = this.textRunRecolor;
    const cacheKey = `${key}|${authored ? 1 : 0}|${sp.textColor ?? ''}|${sp.textAlign ?? ''}|${sp.textFontSize ?? ''}|${recolor ? 'r' : ''}`;
    let st = this.textStyleCache.get(cacheKey);
    if (!st) {
      st = authored ? { runs: xtra.runs, paras: xtra.paras } : collapseStyles({ runs: xtra.runs, paras: xtra.paras });
      if (sp.textColor || sp.textAlign || sp.textFontSize) {
        const color = sp.textColor ? parseCssColor(sp.textColor) : null;
        const align = sp.textAlign === 'start' ? 'left' : sp.textAlign === 'end' ? 'right' : sp.textAlign;
        st = {
          runs: st.runs.map((r) => ({
            ...r,
            ...(color ? { color } : {}),
            ...(sp.textFontSize ? { size: sp.textFontSize, ascent: sp.textFontSize, descent: Math.round(sp.textFontSize * 0.22) } : {}),
          })),
          paras: st.paras.map((p) => (align ? { ...p, align: align as TextAlign } : p)),
        };
      }
      if (recolor) st = { ...st, runs: recolor(st.runs) };
      this.textStyleCache.set(cacheKey, st);
    }
    return st;
  }

  public setMemberText(castLib: number, memberNum: number, text: string): void {
    const key = memberKey(castLib, memberNum);
    this.memberTextOverrides.set(key, text);
    for (const sp of this.sprites.values()) {
      if (sp.castLib === castLib && sp.member === memberNum) {
        sp.text = text;
      }
    }
  }

  /** Prefs live in localStorage; where the browser blocks it they last for the session only. */
  public getPref(key: string): string | null {
    const store = this.storage ?? browserStorage();
    try {
      if (store) return store.getItem(`${PREF_PREFIX}${key}`);
    } catch {
      // fall through to the in-memory copy
    }
    return this.prefStore.get(key) ?? null;
  }

  public setPref(key: string, val: string): void {
    this.prefStore.set(key, val);
    const store = this.storage ?? browserStorage();
    try {
      store?.setItem(`${PREF_PREFIX}${key}`, val);
    } catch {
      // quota or privacy mode: keep the in-memory copy
    }
  }

  private get numLevels(): number {
    return this.bundle.gameId === 'bermuda' ? 4 : 9;
  }

  /** Writes level reached, per-level scores and control mode whenever they change. */
  private saveProgressIfChanged(): void {
    const snap = JSON.stringify(snapshotProgress(this.globals, this.numLevels));
    if (snap === this.lastSavedProgress) return;
    this.lastSavedProgress = snap;
    this.setPref(progressKey(this.globals.gGameName), snap);
  }

  public random(max: number): number {
    return directorRandom(max);
  }

  public angleGrind(ox: number, oy: number, tx: number, ty: number): number {
    return angleGrind(ox, oy, tx, ty);
  }

  public cue(kind: FeedbackKind, x: number, y: number, value?: number): void {
    this.fx.spawn(kind, x, y, value);
    if (kind === 'points') this.status.pointsShown = true;
  }

  /** The cues' sprites, at the same in-between position as the sprites they follow. */
  public cueSprites(tex: FxTextureSource & StatusTextureSource): RenderSprite[] {
    if (this.fx.count === 0 && !this.status.active) return [];
    const blending = this.renderAlpha < 1 && this.prevPosesEpoch === this.frameEpoch;
    const alpha = blending ? this.renderAlpha : 1;
    const at = (num: number) => {
      const sp = this.sprites.get(num);
      if (!sp || !sp.visible) return null;
      const prev = blending ? this.prevPoses.get(num) : undefined;
      const pose = prev ? blendPose(prev, sp, alpha) : null;
      return pose ? { x: pose.locH, y: pose.locV } : { x: sp.locH, y: sp.locV };
    };
    return [...this.fx.sprites(tex, alpha), ...this.status.sprites(tex, at, alpha, this.cueTick)];
  }

  /** How far the world has scrolled in all, and the ticks played, for the drifting skies. */
  private scroll = { world: 0, ticks: 0 };
  private prevScroll = this.scroll;

  public worldScroll(): { world: number; ticks: number } {
    const { prevScroll: a, scroll: b, renderAlpha: t } = this;
    return { world: a.world + (b.world - a.world) * t, ticks: a.ticks + (b.ticks - a.ticks) * t };
  }

  /** The level's helicopter (or Bermuda's submarine), when this frame is a level in flight. */
  public flyingCopter(): SpriteInstance | null {
    const sp = this.sprites.get(4);
    return sp && sp.behaviors.some((b) => b.name.startsWith('Copter')) ? sp : null;
  }

  public getInput(): InputState {
    return this.latestInput;
  }

  private enterFrame(frameNum: number): void {
    for (const sp of this.sprites.values()) {
      for (const b of sp.behaviors) b.endSprite?.(this, sp);
    }
    this.sprites.clear();
    this.fx.clear();
    this.status.reset();
    this.mission.reset();
    this.frameEpoch++;
    this.frameScript = null;
    this.lastRolloverSprite = 0;
    this.currentFrame = frameNum;
    this.runSlot.clear();

    const sf = this.bundle.score[frameNum - 1];
    if (!sf) return;

    if (sf.frameScript) {
      const fsName = sf.frameScript.name ?? memberKey(sf.frameScript.castLib, sf.frameScript.member);
      const factory = this.behaviorRegistry.get(fsName);
      if (factory) {
        this.frameScript = factory();
      }
    }

    for (const raw of sf.sprites) {
      const key = memberKey(raw.castLib, raw.member);
      const mem = this.bundle.membersByKey.get(key);
      const initialText = mem?.type === 15 ? this.getMemberText(raw.castLib, raw.member) : null;
      const behs: BehaviorInstance[] = [];
      for (const b of raw.behaviors) {
        const bName = b.name ?? memberKey(b.castLib, b.member);
        const factory = this.behaviorRegistry.get(bName);
        if (factory) {
          const inst = factory(b.params);
          behs.push(inst);
        }
      }

      const natural = NATURAL_SIZE_MEMBERS[this.bundle.gameId]?.has(key) ? mem?.bitmap : undefined;

      const sp: SpriteInstance = {
        spriteNum: raw.spriteNum,
        castLib: raw.castLib,
        member: raw.member,
        locH: raw.locH,
        locV: raw.locV,
        width: natural?.width ?? raw.width,
        height: natural?.height ?? raw.height,
        stretch: raw.stretch ?? false,
        locZ: raw.spriteNum,
        blend: raw.blend ?? 100,
        rotation: raw.rotation ?? 0,
        flipH: false,
        flipV: false,
        ink: raw.ink,
        bgColor: raw.backColorRGB,
        quad: null,
        visible: true,
        text: initialText,
        vars: {},
        behaviors: behs,
      };
      this.sprites.set(raw.spriteNum, sp);
    }

    this.extendTileRings();

    for (const num of this.spritesInRunOrder()) {
      const sp = this.sprites.get(num)!;
      for (const b of sp.behaviors) {
        b.beginSprite?.(this, sp);
      }
    }
  }


  /** Sprite numbers in the order their behaviours run each tick. */
  private spritesInRunOrder(): number[] {
    const slot = (n: number) => this.runSlot.get(n) ?? n;
    return [...this.sprites.keys()].sort((a, b) => slot(a) - slot(b));
  }

  /**
   * Widened view: give each ring of ground tiles enough copies of its own tiles to cover
   * the wider screen, so no tile is recycled in sight (see WideView.ts). Copies get high
   * sprite numbers, free of the score's, but run right after the ring's last score tile:
   * every tile of a ring must scroll by the same gXVel. Sprites after the ring may change
   * it within the tick (a seagull or the yellow helicopter hitting the copter stops it
   * dead), and copies running after them drifted away from the score tiles, leaving a
   * sky-blue crack between the two groups for the rest of the level.
   */
  private extendTileRings(): void {
    const e = wideMargin();
    if (e <= 0) return;
    const rings: { name: string; scale: number; scenery: boolean }[] = [
      { name: 'QuadTileNear', scale: 1, scenery: true },
      { name: 'QuadTileFar', scale: 0.5, scenery: false },
      { name: 'UnderSeaQuadTileFar', scale: 0.5, scenery: false },
    ];
    let nextNum = 1000;
    for (const ring of rings) {
      const tiles = [...this.sprites.values()]
        .filter((sp) => sp.behaviors.some((b) => b.name === ring.name))
        .sort((a, b) => a.locH - b.locH);
      if (tiles.length === 0) continue;
      const factory = this.behaviorRegistry.get(ring.name);
      if (!factory) continue;
      const count = tilesNeeded(tiles.length, e, ring.scale);
      const step = tiles[0].width;
      let left = tiles[0].locH;
      let right = tiles[tiles.length - 1].locH;
      const original = tiles.length;
      const lastScoreTile = Math.max(...tiles.map((sp) => sp.spriteNum));
      for (let k = 0; k < count - original; k++) {
        // Alternate sides so the ring stays centred on the stage.
        const x = k % 2 === 0 ? (right += step) : (left -= step);
        const src = tiles[k % 2 === 0 ? original - 1 : 0];
        const copy: SpriteInstance = {
          ...src,
          spriteNum: nextNum,
          locH: x,
          locZ: nextNum,
          quad: null,
          vars: {},
          behaviors: [factory()],
        };
        this.sprites.set(copy.spriteNum, copy);
        this.runSlot.set(copy.spriteNum, lastScoreTile + (k + 1) / 1000);
        if (ring.scenery) {
          const scenerySrc = this.sprites.get(src.spriteNum + 5);
          const scenery: SpriteInstance = scenerySrc
            ? { ...scenerySrc, spriteNum: nextNum + 1, locH: x, locZ: nextNum + 1, vars: {}, behaviors: [] }
            : { ...copy, spriteNum: nextNum + 1, behaviors: [] };
          this.sprites.set(scenery.spriteNum, scenery);
          copy.vars.sceneryNum = scenery.spriteNum;
          nextNum++;
        }
        nextNum++;
        tiles.push(copy);
      }
      for (const sp of tiles) sp.vars.tileCount = count;
    }
  }

  public stepTick(inputState: InputState): void {
    this.inTick = true;
    try {
      this.runTick(inputState);
    } finally {
      this.inTick = false;
    }
  }

  private runTick(inputState: InputState): void {
    this.latestInput = inputState;
    this.pendingGoto = null;

    if (this.externalGoto !== null) {
      const target = this.externalGoto;
      this.externalGoto = null;
      this.enterFrame(target);
      return;
    }

    const rolloverNum = this.getRollover();
    if (this.lastRolloverSprite !== 0 && this.lastRolloverSprite !== rolloverNum) {
      const prevSp = this.sprites.get(this.lastRolloverSprite);
      if (prevSp) {
        for (const b of prevSp.behaviors) b.mouseLeave?.(this, prevSp);
      }
    }
    if (rolloverNum !== 0) {
      const hitSp = this.sprites.get(rolloverNum);
      if (hitSp) {
        for (const b of hitSp.behaviors) b.mouseWithin?.(this, hitSp);
      }
    }
    this.lastRolloverSprite = rolloverNum;

    if (inputState.pointer.justPressed) {
      const hitSp = rolloverNum !== 0 ? this.sprites.get(rolloverNum) : undefined;
      if (hitSp) {
        for (const b of hitSp.behaviors) b.mouseDown?.(this, hitSp);
      }
      this.frameScript?.mouseDown?.(this, this.sprite(0));
    }

    if (inputState.pointer.justReleased) {
      const hitSp = rolloverNum !== 0 ? this.sprites.get(rolloverNum) : undefined;
      if (hitSp) {
        for (const b of hitSp.behaviors) b.mouseUp?.(this, hitSp);
      }
      this.frameScript?.mouseUp?.(this, this.sprite(0));
    }

    if (inputState.actions.pause.justPressed) {
      this.frameScript?.keyDown?.(this, this.sprite(0));
    }

    if (this.pendingGoto !== null && this.pendingGoto !== this.currentFrame) {
      this.enterFrame(this.pendingGoto);
      return;
    }

    const before = snapshot(this.globals);
    const wasPaused = this.globals.gPaused !== 0;
    for (const num of this.spritesInRunOrder()) {
      const sp = this.sprites.get(num);
      if (!sp) continue;
      for (const b of sp.behaviors) {
        b.exitFrame?.(this, sp);
      }
    }
    this.frameScript?.exitFrame?.(this, this.sprite(0));
    this.sound.endAmbientFrame(this);
    this.prevScroll = this.scroll;
    if (this.globals.gPaused === 0) {
      this.scroll = { world: this.scroll.world + this.globals.gXVel + this.globals.gXOffset, ticks: this.scroll.ticks + 1 };
    }
    if (this.globals.gPaused === 0 && this.fx.count > 0) this.fx.tick(this.globals.gXVel + this.globals.gXOffset);
    const copter = !wasPaused && this.globals.gPaused === 0 ? this.flyingCopter() : null;
    if (copter) {
      this.status.observe(before, this.globals, this.fx, copter, this.sprites.get(6));
      this.cueTick++;
      this.mission.observe(before, this.globals);
      if (before.result !== 'COMPLETE' && this.globals.gLevelResult === 'COMPLETE') {
        const at = this.globals.gLevel - 1;
        this.globals.gLevelMedals[at] = Math.max(this.globals.gLevelMedals[at] ?? 0, this.mission.result().medal);
      }
      const rumble = rumbleFor(before, this.globals);
      if (rumble) this.onRumble?.(rumble);
    }

    const nextFrame =
      this.pendingGoto !== null
        ? this.pendingGoto
        : Math.min(this.bundle.manifest.frameCount, this.currentFrame + 1);

    if (nextFrame !== this.currentFrame) {
      this.enterFrame(nextFrame);
    }
  }

  /** Fixed 30 Hz Director Score timestep accumulator regardless of display refresh rate. */
  public updateFixedTimestep(dtSec: number, inputState: InputState): void {
    const step = 1 / this.getFrameRate();
    this.accumulatorSec = Math.min(this.accumulatorSec + dtSec, step * 4);
    const withEdges = this.carriedInput ? mergeInputEdges(this.carriedInput, inputState) : inputState;
    let ticked = false;
    while (this.accumulatorSec >= step) {
      if (this.smoothMotion) this.capturePoses();
      // Only the first tick of this display frame sees the edges, so a tap or key press
      // fires once: never lost on 60-120 Hz screens, never doubled on slow frames.
      this.stepTick(ticked ? withoutInputEdges(inputState) : withEdges);
      ticked = true;
      this.accumulatorSec -= step;
    }
    this.carriedInput = !ticked && hasInputEdges(withEdges) ? withEdges : null;
    if (ticked) this.saveProgressIfChanged();
    this.renderAlpha = this.smoothMotion ? Math.min(1, this.accumulatorSec / step) : 1;
  }

  /** Remembers every sprite's pose before a tick, to draw in-between frames from. */
  private capturePoses(): void {
    this.prevPoses.clear();
    for (const sp of this.sprites.values()) this.prevPoses.set(sp.spriteNum, capturePose(sp));
    this.prevPosesEpoch = this.frameEpoch;
  }

  public toRenderSprites(): RenderSprite[] {
    const out: RenderSprite[] = [];
    const blending = this.renderAlpha < 1 && this.prevPosesEpoch === this.frameEpoch;
    for (const sp of this.sprites.values()) {
      if (!sp.visible || sp.blend <= 0) continue;
      const prevPose = blending ? this.prevPoses.get(sp.spriteNum) : undefined;
      const pose = prevPose ? blendPose(prevPose, sp, this.renderAlpha) : null;
      const key = memberKey(sp.castLib, sp.member);
      const mem = this.bundle.membersByKey.get(key);
      let tex = this.bundle.texturesByKey.get(key) ?? null;
      let maskTex: TextureEntry | null = null;

      const heading = this.smoothMotion ? (pose?.heading ?? headingOf(sp)) : undefined;
      if (heading !== undefined) {
        const turn = turnFrame(heading, sp.member);
        tex =
          (turn.key ? this.bundle.copterTurn?.get(turn.key) : undefined) ??
          this.bundle.texturesByKey.get(memberKey(sp.castLib, turn.member)) ??
          tex;
      }

      // Gfx member 68 is a 1x1 pixel that the terrain scripts use as "no scenery here".
      // The scenery sprites keep their 128x100 score rect, so it was stretched into a
      // grey (teal in Bermuda) block on the horizon. A single pixel is never real art:
      // skip it instead of scaling it up.
      if (tex && tex.width === 1 && tex.height === 1 && (sp.width > 1 || sp.height > 1)) continue;

      let height = sp.height;
      if (!tex && mem?.type === 15) {
        const txt = sp.text ?? this.getMemberText(sp.castLib, sp.member);
        tex = this.textCache.getOrCreate(
          `${this.bundle.gameId}:${key}:${sp.spriteNum}`,
          txt,
          sp.width,
          sp.height,
          {
            fontSize: sp.textFontSize,
            color: sp.textColor,
            align: sp.textAlign,
            styles: this.textStylesFor(key, txt, sp),
          }
        );
        height = Math.max(sp.height, this.textCache.heightOf(tex));
      }

      if (sp.ink === DIRECTOR_INK.MASK) {
        maskTex = this.bundle.texturesByKey.get(memberKey(sp.castLib, sp.member + 1)) ?? null;
      }

      const figure = !sp.stretch && FIGURE_MEMBERS[this.bundle.gameId]?.has(key) ? mem?.bitmap : undefined;

      out.push({
        spriteNum: sp.spriteNum,
        texture: tex,
        maskTexture: maskTex,
        locH: pose ? pose.locH : sp.locH,
        locV: pose ? pose.locV : sp.locV,
        width: figure ? figure.width : pose && height === sp.height ? pose.width : sp.width,
        height: figure ? figure.height : pose && height === sp.height ? pose.height : height,
        locZ: sp.locZ,
        rotation: pose ? pose.rotation : sp.rotation,
        flipH: sp.flipH,
        flipV: sp.flipV,
        blend: sp.blend,
        // Text is drawn on a transparent canvas, so Background Transparent / Matte have
        // nothing left to key out (keying white would erase the white text itself).
        ink: mem?.type === 15 && (sp.ink === DIRECTOR_INK.BG_TRANSPARENT || sp.ink === DIRECTOR_INK.MATTE) ? DIRECTOR_INK.COPY : sp.ink,
        keyColor: sp.bgColor,
        quad: pose ? pose.quad : sp.quad,
        featherTopPx: sp.featherTopPx,
        visible: sp.visible,
        member: key,
        text: mem?.type === 15,
        hud: isHudMember(this.bundle.gameId, sp.castLib, sp.member),
      });
    }
    return out;
  }
}

/**
 * The in-flight HUD: score digits and bezel, damage and fuel bars, Bermuda's coconut
 * strip. The 16:9 view draws these with their own proportions instead of widened.
 */
const HUD_MEMBERS = new Set([50, 51, 52, 53, 54, 55, 56, 57, 58, 59, 60, 61, 62, 63, 67]);

function isHudMember(gameId: string, castLib: number, member: number): boolean {
  if (castLib !== 3) return false;
  return HUD_MEMBERS.has(member) || (gameId === 'bermuda' && member === 202);
}

function parseCssColor(c: string): [number, number, number] | null {
  const m = /^#([0-9a-f]{6})$/i.exec(c.trim());
  if (!m) return null;
  const n = parseInt(m[1], 16);
  return [(n >> 16) & 255, (n >> 8) & 255, n & 255];
}
