import type { TextParaStyle, TextRunStyle } from '../render/textLayout.ts';
import { buildHdHudTextures } from '../render/HdHudTextures.ts';
import type { TextureEntry } from '../render/types.ts';
import type { WebGL2StageRenderer } from '../render/WebGL2StageRenderer.ts';
import { turnKeys } from '../runtime/CopterTurn.ts';

export type GameId = 'rescueblade' | 'bermuda';

export interface CastBitmapMeta {
  width: number;
  height: number;
  rect: [number, number, number, number];
  regPoint: [number, number];
  bpp: number;
  flags: number;
  paletteId: number;
  hasAlpha: boolean;
}

export interface CastMemberEntry {
  castLib: number;
  castName: string;
  member: number;
  type: number; // 1=Bitmap, 6=Sound, 11=Script, 15=Xtra/Text
  name: string;
  file?: string;
  bitmap?: CastBitmapMeta;
  sound?: {
    sampleRate: number;
    channels: number;
    sampleSize: number;
    durationSec: number;
    loop?: boolean;
  };
  xtra?: {
    kind: string;
    text?: string;
    /** Text members: character style runs and paragraph styles from the XMED data. */
    runs?: TextRunStyle[];
    paras?: TextParaStyle[];
  };
}

export interface FrameLabelEntry {
  frame: number;
  label: string;
}

export interface GameManifest {
  stage: {
    width: number;
    height: number;
    frameRate: number;
    bgColor: [number, number, number];
  };
  frameLabels: FrameLabelEntry[];
  frameCount: number;
  members: CastMemberEntry[];
}

export interface ScoreSpriteEntry {
  spriteNum: number;
  spriteType: number;
  ink: number;
  castLib: number;
  member: number;
  locH: number;
  locV: number;
  width: number;
  height: number;
  blendByte: number;
  /** Score blend in percent (Director stores it inverted in blendByte: 0 = 100%). */
  blend?: number;
  /** Score rotation in degrees. */
  rotation?: number;
  skew?: number;
  /** Drawn at the score's width and height instead of the member's own size. */
  stretch?: boolean;
  /** Back colour as RGB, when the score stores one (colour code bit 0x20). */
  backColorRGB?: [number, number, number];
  behaviors: { castLib: number; member: number; name?: string; params?: Record<string, unknown> }[];
  memberName?: string;
  memberType?: number;
}

export interface ScoreFrameEntry {
  frame: number;
  frameScript: { castLib: number; member: number; name?: string } | null;
  sprites: ScoreSpriteEntry[];
}

export interface LoadedGameBundle {
  gameId: GameId;
  manifest: GameManifest;
  score: ScoreFrameEntry[];
  membersByKey: Map<string, CastMemberEntry>;
  texturesByKey: Map<string, TextureEntry>;
  /** Bitmaps exactly as extracted. */
  originalTexturesByKey?: Map<string, TextureEntry>;
  /** Procedurally drawn high-resolution HUD pieces. */
  hdTexturesByKey?: Map<string, TextureEntry>;
  /** Upscaled bitmaps for the HD graphics mode, loaded on first use. */
  hdBitmapTexturesByKey?: Map<string, TextureEntry>;
  /** Downloads started so far, by member key: the menus' art comes first, the levels' later. */
  bitmapLoads?: Map<string, Promise<void>>;
  hdBitmapLoads?: Map<string, Promise<void>>;
  hdIndex?: Promise<Record<string, HdIndexEntry>>;
  /** Alternative player helicopters (skins.json): skin id -> its frames, loaded on first use. */
  skinTexturesByKey?: Map<string, Map<string, TextureEntry>>;
  skinsLoading?: Map<string, Promise<void>>;
  /** In-between headings of the player's helicopter as now drawn (see CopterTurn.ts); unset = none. */
  copterTurn?: Map<string, TextureEntry>;
  mapsByLevel: Map<number, { tileIds: number[]; tileHeights: number[]; sceneryIds: number[] }>;
}

export interface TextureModes {
  /** Procedural high-resolution HUD instead of the original HUD bitmaps. */
  hdHud: boolean;
  /** Upscaled bitmaps (when loaded) instead of the original ones. */
  hdGraphics: boolean;
  /** Alternative helicopter whose frames replace the player's (when loaded), e.g. 'aw139'. */
  copter?: string;
  /** The in-between headings of that helicopter (HH-65 when copter is unset), when loaded. */
  copterTurn?: Map<string, TextureEntry>;
}

/** Rebuilds the active texture map: original bitmaps, then HD bitmaps, then the HD HUD. */
export function applyTextureModes(bundle: LoadedGameBundle, modes: TextureModes): void {
  if (!bundle.originalTexturesByKey) return;
  bundle.texturesByKey.clear();
  for (const [key, tex] of bundle.originalTexturesByKey) bundle.texturesByKey.set(key, tex);
  if (modes.hdGraphics && bundle.hdBitmapTexturesByKey) {
    for (const [key, tex] of bundle.hdBitmapTexturesByKey) bundle.texturesByKey.set(key, tex);
  }
  const skin = modes.copter ? bundle.skinTexturesByKey?.get(modes.copter) : undefined;
  if (skin) {
    for (const [key, tex] of skin) bundle.texturesByKey.set(key, tex);
  }
  // They match the HD art only, not the original HH-65 frames.
  bundle.copterTurn = skin || (modes.hdGraphics && !modes.copter) ? modes.copterTurn : undefined;
  if (modes.hdHud && bundle.hdTexturesByKey) {
    for (const [key, tex] of bundle.hdTexturesByKey) bundle.texturesByKey.set(key, tex);
  }
}

/** @deprecated kept for callers that only switch the HUD. */
export function applyHudTextures(bundle: LoadedGameBundle, hd: boolean): void {
  applyTextureModes(bundle, { hdHud: hd, hdGraphics: false });
}

export interface HdIndexEntry {
  file: string;
  scale: number;
  /** Redrawn art with its own transparency (not keyed against white, outline not from the original). */
  alpha?: boolean;
}

/**
 * Bitmaps shown by the frames labelled `labels` ("StartScreen", "MenuScreen"...), with the
 * mask that follows each in the cast: what the menus need before the rest of the game.
 */
export function bitmapsOfFrames(bundle: Pick<LoadedGameBundle, 'manifest' | 'score' | 'membersByKey'>, labels: readonly string[]): Set<string> {
  const marks = [...bundle.manifest.frameLabels].sort((a, b) => a.frame - b.frame);
  const out = new Set<string>();
  marks.forEach((mark, i) => {
    if (!labels.includes(mark.label)) return;
    const end = marks[i + 1]?.frame ?? bundle.score.length + 1;
    for (const frame of bundle.score.slice(mark.frame - 1, end - 1)) {
      for (const sp of frame.sprites) {
        for (const key of [memberKey(sp.castLib, sp.member), memberKey(sp.castLib, sp.member + 1)]) {
          if (bundle.membersByKey.get(key)?.type === 1) out.add(key);
        }
      }
    }
  });
  return out;
}

/** Runs `load` once per key; a failed one is forgotten, so asking again retries it. */
function once(loads: Map<string, Promise<void>>, key: string, load: () => Promise<void>): Promise<void> {
  let p = loads.get(key);
  if (!p) {
    p = load().catch((err) => {
      loads.delete(key);
      throw err;
    });
    loads.set(key, p);
  }
  return p;
}

/** Loads the original bitmaps in `keys` (all of them when left out) that are not loaded yet. */
export async function loadBitmaps(bundle: LoadedGameBundle, renderer: WebGL2StageRenderer, keys?: ReadonlySet<string>): Promise<void> {
  const base = `${import.meta.env.BASE_URL}assets/${bundle.gameId}`;
  const originals = (bundle.originalTexturesByKey ??= new Map());
  const loads = (bundle.bitmapLoads ??= new Map());
  const tasks: Promise<void>[] = [];
  for (const m of bundle.manifest.members) {
    const key = memberKey(m.castLib, m.member);
    if (m.type !== 1 || !m.file || !m.bitmap || (keys && !keys.has(key))) continue;
    const bmp = m.bitmap;
    tasks.push(
      once(loads, key, async () => {
        const img = await loadImage(`${base}/${m.file}`);
        originals.set(key, renderer.createImageTexture(img, bmp.regPoint[0], bmp.regPoint[1], bmp.hasAlpha));
      })
    );
  }
  await Promise.all(tasks);
}

/**
 * Loads the HD bitmaps (see scripts/upscale_hd_assets.py) of `keys`, or all of them.
 * Resolves once they are ready; a missing index or file leaves that member on its original
 * bitmap. The originals of the same keys must be loaded first (loadBitmaps).
 */
export async function loadHdBitmaps(bundle: LoadedGameBundle, renderer: WebGL2StageRenderer, keys?: ReadonlySet<string>): Promise<void> {
  const base = `${import.meta.env.BASE_URL}assets/${bundle.gameId}`;
  bundle.hdIndex ??= fetch(`${base}/hd.json`).then((res) => (res.ok ? (res.json() as Promise<Record<string, HdIndexEntry>>) : {}));
  let index: Record<string, HdIndexEntry>;
  try {
    index = await bundle.hdIndex;
  } catch (err) {
    bundle.hdIndex = undefined;
    throw err;
  }
  const out = (bundle.hdBitmapTexturesByKey ??= new Map());
  const loads = (bundle.hdBitmapLoads ??= new Map());
  const tasks: Promise<void>[] = [];
  for (const m of bundle.manifest.members) {
    const hd = m.type === 1 && m.file && m.bitmap ? index[m.file] : undefined;
    const key = memberKey(m.castLib, m.member);
    if (!hd || !m.bitmap || (keys && !keys.has(key))) continue;
    const bmp = m.bitmap;
    tasks.push(
      once(loads, key, async () => {
        const img = await loadImage(`${base}/${hd.file}`);
        out.set(
          key,
          renderer.createImageTexture(img, bmp.regPoint[0], bmp.regPoint[1], bmp.hasAlpha, {
            logicalWidth: bmp.width,
            logicalHeight: bmp.height,
            lowRes: hd.alpha ? undefined : bundle.originalTexturesByKey?.get(key),
            ownAlpha: hd.alpha,
          })
        );
      }).catch(() => undefined)
    );
  }
  await Promise.all(tasks);
}

/**
 * Loads the frames of an alternative player helicopter listed in skins.json (written by
 * scripts/render_copter_model.py --skin). A missing index, skin or file leaves the original
 * helicopter in place. drawScale draws its frames that much larger than the original ones
 * (see TextureEntry.drawScale), for a helicopter bigger than the HH-65.
 */
export function loadCopterSkin(
  bundle: LoadedGameBundle,
  renderer: WebGL2StageRenderer,
  skin: string,
  drawScale = 1
): Promise<void> {
  bundle.skinsLoading ??= new Map();
  const pending = bundle.skinsLoading.get(skin);
  if (pending) return pending;
  const base = `${import.meta.env.BASE_URL}assets/${bundle.gameId}`;
  const task = (async () => {
    const out = new Map<string, TextureEntry>();
    const res = await fetch(`${base}/skins.json`).catch(() => null);
    const index = res?.ok ? ((await res.json()) as Record<string, Record<string, HdIndexEntry>>) : {};
    const entries = index[skin] ?? {};
    const tasks: Promise<void>[] = [];
    for (const m of bundle.manifest.members) {
      const hd = m.type === 1 && m.file && m.bitmap ? entries[m.file] : undefined;
      if (!hd || !m.bitmap) continue;
      const bmp = m.bitmap;
      const key = memberKey(m.castLib, m.member);
      tasks.push(
        loadImage(`${base}/${hd.file}`)
          .then((img) => {
            out.set(
              key,
              renderer.createImageTexture(img, bmp.regPoint[0], bmp.regPoint[1], bmp.hasAlpha, {
                logicalWidth: bmp.width,
                logicalHeight: bmp.height,
                drawScale,
              })
            );
          })
          .catch(() => undefined)
      );
    }
    await Promise.all(tasks);
    bundle.skinTexturesByKey ??= new Map();
    bundle.skinTexturesByKey.set(skin, out);
  })();
  bundle.skinsLoading.set(skin, task);
  return task;
}

/**
 * Loads a player helicopter's in-between headings (scripts/render_copter_model.py --turn).
 * They are the same in both games, so only RescueBlade's folder has them. A missing file
 * leaves the nearest original heading in its place.
 */
export async function loadCopterTurn(
  renderer: WebGL2StageRenderer,
  copter: string,
  drawScale = 1
): Promise<Map<string, TextureEntry>> {
  const out = new Map<string, TextureEntry>();
  const base = `${import.meta.env.BASE_URL}assets/rescueblade/bitmaps_hd/turn/${copter}`;
  await Promise.all(
    turnKeys().map((key) =>
      loadImage(`${base}/${key}.webp`)
        .then((img) => {
          out.set(
            key,
            renderer.createImageTexture(img, 64, 16, true, { logicalWidth: 128, logicalHeight: 32, drawScale })
          );
        })
        .catch(() => undefined)
    )
  );
  return out;
}

export function memberKey(castLib: number, member: number): string {
  return `${castLib}:${member}`;
}

function loadImage(url: string): Promise<HTMLImageElement> {
  return new Promise((resolve, reject) => {
    const img = new Image();
    img.onload = () => resolve(img);
    img.onerror = () => reject(new Error(`Failed to load image: ${url}`));
    img.src = url;
  });
}

function parseMapText(text: string): { tileIds: number[]; tileHeights: number[]; sceneryIds: number[] } {
  const lines = text
    .split(/\r?\n/)
    .map((l) => l.trim())
    .filter((l) => l.length > 0);
  const parseRow = (line: string | undefined) =>
    line ? line.split(',').map((s) => Number.parseInt(s.trim(), 10) || 0) : [];
  return {
    tileIds: parseRow(lines[0]),
    tileHeights: parseRow(lines[1]),
    sceneryIds: parseRow(lines[2]),
  };
}

/** Loads a game's cast list, score and maps, with no pictures yet (see loadBitmaps). */
export async function loadGameData(gameId: GameId, renderer: WebGL2StageRenderer): Promise<LoadedGameBundle> {
  const base = `${import.meta.env.BASE_URL}assets/${gameId}`;
  const [manifestRes, scoreRes] = await Promise.all([
    fetch(`${base}/manifest.json`),
    fetch(`${base}/score.json`),
  ]);
  if (!manifestRes.ok || !scoreRes.ok) {
    throw new Error(`Failed to fetch manifest/score for ${gameId}`);
  }
  const manifest = (await manifestRes.json()) as GameManifest;
  const score = (await scoreRes.json()) as ScoreFrameEntry[];

  const membersByKey = new Map<string, CastMemberEntry>();
  const mapsByLevel = new Map<number, { tileIds: number[]; tileHeights: number[]; sceneryIds: number[] }>();
  for (const m of manifest.members) {
    membersByKey.set(memberKey(m.castLib, m.member), m);
    if (m.type === 15 && m.castLib === 6 && m.xtra?.text) mapsByLevel.set(m.member, parseMapText(m.xtra.text));
  }

  return {
    gameId,
    manifest,
    score,
    membersByKey,
    texturesByKey: new Map(),
    originalTexturesByKey: new Map(),
    hdTexturesByKey: typeof document !== 'undefined' ? buildHdHudTextures(renderer, gameId) : undefined,
    mapsByLevel,
  };
}

/** A whole game with its original bitmaps. */
export async function loadGameAssets(
  gameId: GameId,
  renderer: WebGL2StageRenderer,
  hdHud = true
): Promise<LoadedGameBundle> {
  const bundle = await loadGameData(gameId, renderer);
  await loadBitmaps(bundle, renderer);
  applyTextureModes(bundle, { hdHud, hdGraphics: false });
  return bundle;
}
