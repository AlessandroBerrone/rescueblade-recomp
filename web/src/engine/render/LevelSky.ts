import type { SkyName } from './LevelLook.ts';
import { foreground, ranges, weatherSprites, type FrontTextures, type Scenery } from './LevelScenery.ts';
import { DIRECTOR_INK, type RenderSprite, type TextureEntry } from './types.ts';
import type { WebGL2StageRenderer } from './WebGL2StageRenderer.ts';

/**
 * The skies of the levels in flight, drawn by scripts/render_level_skies.py as wide layers in
 * place of the original's single still picture. Drifting layers repeat and move with the wind
 * and, far slower than the ground, with the flight, which gives the scene depth.
 */
interface Layer {
  file: string;
  height: number;
  /** Share of the ground's speed; still layers have none. */
  depth?: number;
  /** Stage px per tick, blown to the left. */
  wind?: number;
  glow?: number;
}

const STILL_PAD = 160;
const STILL_WIDTH = 832;
const LOOP = 1024;

export const SKY_LAYERS: Record<SkyName, readonly Layer[]> = {
  clear: [
    { file: 'blue', height: 250 },
    { file: 'blue_high', height: 130, depth: 0.02, wind: 0.04 },
    { file: 'blue_clouds', height: 250, depth: 0.06, wind: 0.08 },
  ],
  storm: [
    { file: 'storm', height: 249, depth: 0.03, wind: 0.14 },
    { file: 'storm_low', height: 249, depth: 0.08, wind: 0.4 },
  ],
  night: [
    { file: 'night', height: 250 },
    { file: 'night_smoke', height: 250, depth: 0.05, wind: 0.15 },
  ],
  arctic: [
    { file: 'arctic', height: 250 },
    { file: 'arctic_veil', height: 250, depth: 0.04, wind: 0.06 },
  ],
  volcano: [
    { file: 'ash', height: 250, depth: 0.02, wind: 0.16 },
    { file: 'volcano', height: 250, glow: 0.7 },
  ],
  deep: [{ file: 'deep', height: 200, depth: 0.12, wind: 0.03 }],
  tornado: [{ file: 'tornado', height: 330 }],
};

/** The torn cloud over Bermuda's tornado, a sprite of its own in front of the scene. */
const FRINGE = { member: '3:218', layer: { file: 'tornado_top', height: 64 } as Layer };

/** Where a layer's left end lies: `world` is the ground's total scroll, `ticks` the wind's clock. */
export function layerSpan(layer: Pick<Layer, 'depth' | 'wind'>, world: number, ticks: number): { offset: number; period: number } {
  if (layer.depth === undefined) return { offset: -STILL_PAD, period: STILL_WIDTH };
  const shift = (world * layer.depth - ticks * (layer.wind ?? 0)) % LOOP;
  return { offset: shift > 0 ? shift - LOOP : shift, period: LOOP };
}

/** Pieces drawn on the near ground, darker the closer: not repeated sideways. */
const isPiece = (file: string): boolean => file.startsWith('fg_');

export class LevelSky {
  private sky: SkyName | null = null;
  private readonly textures = new Map<string, TextureEntry>();
  private ready: SkyName | null = null;
  private scenery: Scenery | null = null;
  private readonly tilePhase: { at: number | null } = { at: null };
  private readonly props = new Map<string, TextureEntry>();

  constructor(private readonly renderer: WebGL2StageRenderer, private readonly baseUrl: string) {}

  /** Starts loading a level's sky (its briefing calls this); only one sky is kept in memory. */
  public prepare(sky: SkyName): void {
    if (this.sky === sky) return;
    this.sky = sky;
    this.ready = null;
    for (const t of this.textures.values()) this.renderer.deleteTexture(t);
    this.textures.clear();
    const layers = [...SKY_LAYERS[sky], ...(sky === 'tornado' ? [FRINGE.layer] : [])];
    void Promise.all(layers.map((l) => this.load(sky, l)))
      .then(() => {
        if (this.sky === sky) this.ready = sky;
      })
      .catch((err) => console.warn(`Sky ${sky} not loaded, keeping the plain one`, err));
  }

  /** The same for what stands on the horizon and close by; each picture shows as soon as it is there. */
  public prepareScenery(scenery: Scenery | null): void {
    if (this.scenery === scenery) return;
    this.scenery = scenery;
    this.tilePhase.at = null;
    for (const t of this.props.values()) this.renderer.deleteTexture(t);
    this.props.clear();
    for (const p of [...(scenery?.ranges ?? []), ...(scenery?.pieces ?? [])]) {
      const width = 'width' in p ? p.width : LOOP;
      void this.image(`scenery/${p.file}`)
        .then((img) => {
          if (this.scenery !== scenery) return;
          this.props.set(p.file, this.renderer.createImageTexture(img, 0, 0, true, { logicalWidth: width, logicalHeight: p.height, repeatX: !isPiece(p.file) }));
        })
        .catch((err) => console.warn(`Scenery ${p.file} not loaded`, err));
    }
  }

  /** Whether everything asked for is loaded (for captures). */
  public get complete(): boolean {
    return this.ready !== null && this.props.size === (this.scenery ? this.scenery.ranges.length + this.scenery.pieces.length : 0);
  }

  /** The distant ranges, the pieces close by and the weather of the level. */
  public decorate(sky: SkyName, sprites: readonly RenderSprite[], world: number, ticks: number, front: FrontTextures): RenderSprite[] {
    const s = this.scenery;
    if (!s) return [];
    const tex = (file: string) => this.props.get(file);
    return [
      ...ranges(s, sky, world, ticks, tex, front),
      ...foreground(s, sprites, world, this.tilePhase, tex),
      ...(s.weather ? weatherSprites(s.weather, world, ticks, front) : []),
    ];
  }

  private async image(path: string): Promise<HTMLImageElement> {
    const img = new Image();
    img.src = `${this.baseUrl}assets/rescueblade/bitmaps_hd/${path}.webp`;
    await img.decode();
    return img;
  }

  private async load(sky: SkyName, layer: Layer): Promise<void> {
    const img = await this.image(`sky/${layer.file}`);
    if (this.sky !== sky) return;
    const still = layer.depth === undefined;
    this.textures.set(
      layer.file,
      this.renderer.createImageTexture(img, 0, 0, true, {
        logicalWidth: still ? STILL_WIDTH : LOOP,
        logicalHeight: layer.height,
        repeatX: !still,
      }),
    );
  }

  /** The sprites with the sky's own picture replaced by its layers, once they are loaded. */
  public replace(sky: SkyName, sprites: readonly RenderSprite[], isSky: (sp: RenderSprite) => boolean, world: number, ticks: number): RenderSprite[] {
    this.prepare(sky);
    if (this.ready !== sky) return [...sprites];
    return sprites.flatMap((sp) => {
      const layers = isSky(sp) ? SKY_LAYERS[sky] : sky === 'tornado' && sp.member === FRINGE.member ? [FRINGE.layer] : null;
      if (!layers) return [sp];
      const top = sp.locV - (sp.texture ? (sp.texture.regY / sp.texture.height) * sp.height : sp.height / 2);
      const scale = sp.height / layers[0].height;
      return layers.map((l, i): RenderSprite => ({
        ...sp,
        texture: this.textures.get(l.file)!,
        locH: 0,
        locV: top,
        height: l.height * scale,
        locZ: sp.locZ + i * 0.1,
        ink: DIRECTOR_INK.COPY,
        panorama: layerSpan(l, world, ticks),
        glow: l.glow ?? 0,
        // Lightning and fire show on the clouds too, the ambient colour does not.
        lit: undefined,
        skyLit: l.depth === undefined ? 0 : 0.5,
      }));
    });
  }
}
