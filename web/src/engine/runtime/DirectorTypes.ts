import type { LoadedGameBundle } from '../assets/AssetLoader.ts';
import type { Quad2D } from '../render/types.ts';

export interface DirectorRect {
  readonly left: number;
  readonly top: number;
  readonly right: number;
  readonly bottom: number;
}

export interface SpriteInstance {
  readonly spriteNum: number;
  castLib: number;
  member: number;
  locH: number;
  locV: number;
  width: number;
  height: number;
  locZ: number;
  blend: number;
  rotation: number;
  flipH: boolean;
  flipV: boolean;
  ink: number;
  /** Score back colour as RGB 0..255, keyed out by Background Transparent ink. White when unset. */
  bgColor?: readonly [number, number, number];
  quad: Quad2D | null;
  /** Score flag: drawn at its own width and height rather than its member's. */
  stretch?: boolean;
  /** See RenderSprite.featherTopPx. Not a Director property. */
  featherTopPx?: number;
  visible: boolean;
  /** Mutable text override for TextXtra sprites (e.g. Mission, Score, SubmitScore). */
  text: string | null;
  textColor?: string;
  textAlign?: CanvasTextAlign;
  textFontSize?: number;
  /** Dynamic behavior properties accessible cross-sprite (e.g. sprite.vars.survivorState). */
  vars: Record<string, unknown>;
  /** Attached behavior instances for this sprite on the current frame. */
  behaviors: BehaviorInstance[];
}

export interface BehaviorInstance {
  readonly name: string;
  readonly spriteNum: number;
  beginSprite?(ctx: MovieRuntimeContext, sprite: SpriteInstance): void;
  endSprite?(ctx: MovieRuntimeContext, sprite: SpriteInstance): void;
  exitFrame?(ctx: MovieRuntimeContext, sprite: SpriteInstance): void;
  mouseDown?(ctx: MovieRuntimeContext, sprite: SpriteInstance): void;
  mouseUp?(ctx: MovieRuntimeContext, sprite: SpriteInstance): void;
  mouseWithin?(ctx: MovieRuntimeContext, sprite: SpriteInstance): void;
  mouseLeave?(ctx: MovieRuntimeContext, sprite: SpriteInstance): void;
  keyDown?(ctx: MovieRuntimeContext, sprite: SpriteInstance): void;
}

export type BehaviorFactory = (params?: Record<string, unknown>) => BehaviorInstance;

export interface MovieGlobals {
  gFirstTime: number;
  gGameName: string;
  gCurrentLevel: number;
  gLevel: number;
  gLevelResult: string | null;
  gLevelScoreList: number[];
  /** Not in the original: best medal of each level, 0 none .. 3 gold (MissionStats.ts). */
  gLevelMedals: number[];
  gScore: number;
  gScoreTotal: number;
  gTimeBonus: number;
  gFlyingPoints: number;
  gLockOut: string;
  gPaused: number;
  gProControls: number;
  gTileIDList: number[];
  gTileHeightList: number[];
  gSceneryList: number[];
  gUnderSeaHeightList: number[];
  gXVel: number;
  gXOffset: number;
  gXVelChange: number;
  gSeaFrame: number;
  gfuelPercent: number;
  gDamagePercent: number;
  gCableItem: number;
  gCableLength: number;
  gRescueCount: number;
  gRescuedList: SpriteInstance[];
  gSmokeList: SpriteInstance[];
  gPickupList: SpriteInstance[];
  gPloshList: SpriteInstance[];
  gPloshX: number;
  gWaterFlow: number;
  gCopterTile: number;
  gGuyDoom: string | null;
  /** Not in the original: the helicopter blew up on hitting the ground with 100% damage. */
  gCopterWrecked: boolean;
  // Bermuda Triangle extras
  gCoconuts: number;
  gCoconutList: SpriteInstance[];
  /** Level highlighted by arrows / D-pad / stick on the level menu (0 = none, -1 = TITLE SELECTION). */
  gMenuFocus: number;
  /** Sprite of the TAKE OFF / BACK button picked by arrows / D-pad / stick on a briefing (0 = none). */
  gButtonFocus: number;
  gAbducteeList: SpriteInstance[];
  yDonk: number;
}

export interface MovieRuntimeContext {
  readonly bundle: LoadedGameBundle;
  readonly globals: MovieGlobals;
  readonly currentFrame: number;
  go(target: string | number): void;
  sprite(num: number): SpriteInstance;
  /** Sprites on the stage now (no dummy channels are created). */
  getActiveSprites(): SpriteInstance[];
  getSpriteRect(sp: SpriteInstance): DirectorRect;
  spritesIntersect(a: SpriteInstance, b: SpriteInstance): boolean;
  pointInSprite(sp: SpriteInstance, x: number, y: number): boolean;
  getRollover(): number;
  puppetSound(channel: number, memberNum: number): void;
  soundBusy(channel: number): boolean;
  soundMember(channel: number): number;
  soundControl(channel: number, cmd: 'play' | 'pause' | 'stop'): void;
  /**
   * A looping sound placed in the scene (file under the app's base URL), at `volume` 0..1 and
   * `pan` -1..1. Call it every frame it should be heard; it fades out when no longer called.
   */
  ambientSound(key: string, file: string, volume: number, pan: number): void;
  getMemberText(castLib: number, memberNum: number): string;
  setMemberText(castLib: number, memberNum: number, text: string): void;
  getPref(key: string): string | null;
  setPref(key: string, val: string): void;
  random(max: number): number;
  angleGrind(ox: number, oy: number, tx: number, ty: number): number;
  getInput(): import('../InputManager.ts').InputState;
  /** Shows a visual cue for something the player would otherwise only hear (FeedbackFx). */
  cue(kind: import('./FeedbackFx.ts').FeedbackKind, x: number, y: number, value?: number): void;
}
