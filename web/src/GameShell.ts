import { loadTextFonts } from './engine/render/textFonts.ts';
import { ALL_ACTIONS, type ActionId, type InputManager, type InputState } from './engine/InputManager.ts';
import {
  applyTextureModes,
  loadCopterSkin,
  loadCopterTurn,
  bitmapsOfFrames,
  loadBitmaps,
  loadGameData,
  loadHdBitmaps,
  type GameId,
  type LoadedGameBundle,
} from './engine/assets/AssetLoader.ts';
import { levelMusic, MENU_MUSIC, type MusicTrack } from './engine/audio/musicTracks.ts';
import { SoundEngine } from './engine/audio/SoundEngine.ts';
import { TextTextureCache } from './engine/render/TextTextureCache.ts';
import { WebGL2StageRenderer } from './engine/render/WebGL2StageRenderer.ts';
import type { LevelLook, RenderSprite, TextureEntry } from './engine/render/types.ts';
import { applyLevelLook, levelSkyName, skyOf } from './engine/render/LevelLook.ts';
import { LevelSky } from './engine/render/LevelSky.ts';
import { FramePace, lighterLook } from './engine/render/FramePace.ts';
import { sceneryOf } from './engine/render/LevelScenery.ts';
import { MovieRuntime } from './engine/runtime/MovieRuntime.ts';
import { setCopterShadowScale } from './games/shared/copterShadow.ts';
import { createBehaviorRegistry } from './games/registry.ts';
import { downloadSave, pickAndImportSave } from './engine/runtime/SaveData.ts';
import { earnedLockOut, isUnlockAll, onUnlockAllChange, setUnlockAll } from './engine/runtime/LevelUnlock.ts';
import { gameUrl } from './ui/GamePicker.ts';
import { SplitTitle } from './ui/SplitTitle.ts';
import { SOUND_CHANNELS } from './games/shared/coreBehaviors.ts';
import { FxTextures } from './engine/render/FxTextures.ts';
import { MenuBackButton, sectionLabel } from './ui/MenuBackButton.ts';
import { MenuRemaster, remapRunColors } from './ui/MenuRemaster.ts';
import { ConsoleMenus, LEVEL_COUNT, missionTitle } from './ui/ConsoleMenus.ts';
import { MENU_FOCUS_BACK, MENU_FOCUS_SETTINGS } from './engine/runtime/MovieGlobals.ts';
import { PauseMenu, isLevelSection, type PauseChoice, type PauseSettings } from './ui/PauseMenu.ts';
import { readLevelMusic, readMusicVolume, saveMusicSettings } from './ui/MusicPrefs.ts';
import {
  copterDrawScale,
  copterEngineSound,
  copterLabel,
  copterMenuLabel,
  COPTERS,
  ENGINE_SOUND_MEMBER,
  readCopter,
  writeCopter,
  type CopterId,
} from './ui/CopterPrefs.ts';
import { CanvasLayer } from './ui/canvasKit.ts';
import { FullscreenButton } from './ui/FullscreenButton.ts';
import { SettingsMenu, type SettingsPage, type SetupPage } from './ui/SettingsMenu.ts';
import { SettingsButton } from './ui/SettingsButton.ts';
import {
  MAX_DEADZONE,
  readDeadzone,
  readHdHud,
  readLevelFx,
  writeLevelFx,
  readProControls,
  readSetupDone,
  readSoundOn,
  readVolume,
  writeDeadzone,
  writeHdHud,
  writeProControls,
  writeSetupDone,
  writeSoundOn,
  writeVolume,
} from './ui/ShellPrefs.ts';
import { DebriefScreen, missionMessage, parseDebrief, type DebriefChoice } from './ui/DebriefScreen.ts';
import { Finale } from './ui/Finale.ts';
import { playRumble, rumbleOn, setRumbleOn } from './engine/runtime/Rumble.ts';
import { settleCompletedMission } from './games/shared/copterBehaviors.ts';
import { isLevelOpen } from './games/shared/coreBehaviors.ts';
import { withoutInputEdges } from './engine/input/edges.ts';
import type { UpdateMoment } from './ui/UpdateCheck.ts';
import { StageResizer, STAGE_W } from './ui/StageResizer.ts';
import { TouchControls, wantsTouchControls } from './ui/TouchControls.ts';
import { setWideMargin } from './engine/runtime/WideView.ts';
import { fitAspect, MAX_RENDER_SCALE, nativeRenderScale, readScreenMode, STAGE_ASPECT, writeScreenMode, type ScreenMode } from './ui/ScreenFit.ts';
import { readSmoothPref, writeSmoothPref } from './engine/runtime/MotionSmoothing.ts';
import { easyGrab, readEasyGrabPref, setEasyGrab, writeEasyGrabPref } from './engine/runtime/EasyGrab.ts';
import { guyCare, readGuyCarePref, setGuyCare, writeGuyCarePref } from './engine/runtime/CableGuyCare.ts';

export class GameShell {
  public readonly stageCanvas: HTMLCanvasElement;
  private readonly renderer: WebGL2StageRenderer;
  private readonly textCache: TextTextureCache;
  private readonly sound: SoundEngine;
  private readonly bundles = new Map<GameId, LoadedGameBundle>();
  private runtime: MovieRuntime | null = null;
  private activeGame: GameId = 'rescueblade';
  private loadingNow = false;
  /** True while a game's files load; the stage shows a "Loading" veil meanwhile. */
  private get loading(): boolean {
    return this.loadingNow;
  }
  private set loading(on: boolean) {
    this.loadingNow = on;
    this.stageWrap?.classList.toggle('is-loading', on);
    if (!on) hideSplash();
  }
  private hdHud = readHdHud();
  private hdGraphics = readGraphicsPref();
  private screenMode = readScreenMode(wantsTouchControls());
  private smoothMotion = readSmoothPref();
  private levelFx = readLevelFx();
  private levelSky: LevelSky | null = null;
  private readonly pace = new FramePace();
  /** In-between headings of each helicopter flown so far (see CopterTurn.ts). */
  private readonly copterTurns = new Map<CopterId, Map<string, TextureEntry>>();
  private readonly turnsRequested = new Set<CopterId>();

  private readonly statusEl: HTMLElement;
  private readonly frameEl: HTMLElement;
  private readonly deviceEl: HTMLElement;
  private readonly padEl: HTMLElement;
  private readonly actionEls = new Map<ActionId, HTMLElement>();
  private readonly axisEls: Record<'moveX' | 'moveY' | 'throttle', { val: HTMLElement; fill: HTMLElement }>;
  private readonly stageWrap: HTMLElement;
  /** The canvas and what is drawn over it: what goes full screen on desktop. */
  private readonly stageBox: HTMLElement;
  private readonly touchControls: TouchControls | null = null;
  private readonly resizer: StageResizer | null = null;
  private readonly fullscreenButton: FullscreenButton | null = null;
  private lastDevice = '';
  /** Phones and tablets go full screen on the first tap, until the player leaves it with ⛶. */
  private autoFullscreen = true;
  private fullscreenPending = false;

  /** Both games' start screens side by side, while the player is choosing. */
  private title: SplitTitle | null = null;
  private menuBack: MenuBackButton | null = null;
  private pauseMenu: PauseMenu | null = null;
  private fxTextures: FxTextures | null = null;
  /** Remastered start screen, level menus and briefings, drawn with HD graphics. */
  private remaster: MenuRemaster | null = null;
  private console: ConsoleMenus | null = null;
  /** Tools only (scripts/capture_menu_art.cjs): show the game's own menus even with HD graphics. */
  public consoleMenusOff = false;
  /** Pause-menu settings: the music, and the helicopter the player flies. */
  private readonly music: PauseSettings = {
    levelMusic: readLevelMusic(),
    musicVolume: readMusicVolume(),
    copter: readCopter(),
  };
  /** The in-game settings and first-run setup, drawn over whatever screen is showing. */
  private settingsMenu: SettingsMenu | null = null;
  private settingsButton: SettingsButton | null = null;
  /** HD art still downloading after switching to it: the setting waits. */
  private graphicsLoading = false;
  /** "Move controls" was opened from the settings: go back there when it closes. */
  private settingsAfterEditing = false;
  private wasPaused = false;
  /** Last time the player touched anything (or a game was loading). */
  private lastInputAt = 0;
  private lastPointer = { x: 0, y: 0 };

  /** `initialGame` null: open on the split title screen. */
  constructor(root: HTMLElement, private readonly input: InputManager, initialGame: GameId | null = null) {
    const touch = wantsTouchControls();
    // ?debug=1 shows the live input monitor and the current frame.
    document.body.classList.toggle('debug', new URLSearchParams(window.location.search).has('debug'));
    root.innerHTML = `
      <div class="layout">
        <div class="panel stage-wrap">
          <div class="row">
            <h1>RescueBlade Recomp</h1>
            <span class="debug-only"><span id="gs-status" class="badge">Loading...</span> <span id="gs-frame">F1</span></span>
          </div>
          <div class="stage-box"><canvas id="stage-canvas" width="512" height="330"></canvas><div class="loading-veil" aria-live="polite"><span class="loading-spinner"></span>Loading…</div></div>
        </div>
        <div class="panel debug-only">
          <div class="row">
            <span>Input: <span id="dbg-device" class="badge">keyboard</span></span>
            <span id="dbg-pad">Gamepad: none</span>
          </div>
          <div style="margin:8px 0">
            <div class="row"><span>moveX</span><div class="axis-bar"><div id="fill-moveX" class="axis-fill"></div></div><b id="val-moveX">0.00</b></div>
            <div class="row"><span>moveY</span><div class="axis-bar"><div id="fill-moveY" class="axis-fill"></div></div><b id="val-moveY">0.00</b></div>
            <div class="row"><span>throttle</span><div class="axis-bar"><div id="fill-throttle" class="axis-fill"></div></div><b id="val-throttle">0.00</b></div>
          </div>
          <div id="dbg-actions" class="actions-grid"></div>
        </div>
      </div>
    `;

    const initialScale = this.getTargetHdScale();
    this.stageCanvas = root.querySelector<HTMLCanvasElement>('#stage-canvas')!;
    this.renderer = new WebGL2StageRenderer(this.stageCanvas, 512, 330, initialScale);
    this.textCache = new TextTextureCache(this.renderer, initialScale);
    this.sound = new SoundEngine();

    this.statusEl = root.querySelector('#gs-status')!;
    this.frameEl = root.querySelector('#gs-frame')!;
    this.deviceEl = root.querySelector('#dbg-device')!;
    this.padEl = root.querySelector('#dbg-pad')!;
    this.axisEls = {
      moveX: { val: root.querySelector('#val-moveX')!, fill: root.querySelector('#fill-moveX')! },
      moveY: { val: root.querySelector('#val-moveY')!, fill: root.querySelector('#fill-moveY')! },
      throttle: { val: root.querySelector('#val-throttle')!, fill: root.querySelector('#fill-throttle')! },
    };

    const actionsGrid = root.querySelector('#dbg-actions')!;
    for (const a of ALL_ACTIONS) {
      const el = document.createElement('span');
      el.className = 'badge';
      el.textContent = a;
      actionsGrid.appendChild(el);
      this.actionEls.set(a, el);
    }

    this.stageWrap = root.querySelector<HTMLElement>('.stage-wrap')!;
    this.stageBox = root.querySelector<HTMLElement>('.stage-box')!;
    if (touch) {
      document.body.classList.add('touch-mode');
      this.input.noteActiveDevice('touch'); // until a key or a controller is used
      this.touchControls = new TouchControls({
        host: this.stageBox,
        canvas: this.stageCanvas,
        touch: this.input.touch,
        stageWidth: 512,
        stageHeight: 330,
        onToggleFullscreen: () => this.toggleFullscreen(),
        fullscreenSupported: Boolean(document.fullscreenEnabled),
        homeScreenHint: wantsHomeScreenHint(),
        onEditingChange: (editing) => {
          if (editing || !this.settingsAfterEditing) return;
          this.settingsAfterEditing = false;
          this.openSettings('settings', 'CONTROLS');
        },
      });
      document.addEventListener('visibilitychange', () => {
        if (document.hidden) this.touchControls?.releaseAll();
      });
      // A controller hides the on-screen controls; any finger on the screen brings them back,
      // also outside the game picture.
      window.addEventListener(
        'pointerdown',
        (e) => {
          if (e.pointerType !== 'mouse') this.input.noteActiveDevice('touch');
        },
        { capture: true, passive: true },
      );
    } else {
      // Desktop: the corner grip resizes the game window; the render resolution follows.
      this.resizer = new StageResizer(
        this.stageBox,
        root.querySelector<HTMLElement>('.layout')!,
        () => { if (this.hdHud) this.applyHudMode(); },
      );
      if (this.hdHud) this.applyHudMode();
      if (document.fullscreenEnabled) {
        this.fullscreenButton = new FullscreenButton(
          this.stageWrap.querySelector<HTMLElement>('.row')!,
          this.stageBox,
          () => this.toggleFullscreen(),
        );
      }
    }

    setEasyGrab(readEasyGrabPref());
    setGuyCare(readGuyCarePref());
    this.input.setDeadzone(readDeadzone() / 100);
    this.sound.setMasterVolume(readVolume() / 100);
    this.sound.setMuted(!readSoundOn());
    this.sound.setMusicVolume(this.music.musicVolume / 100);
    // No music or effects while the app sits in the background.
    document.addEventListener('visibilitychange', () => this.sound.setBackground(document.hidden));
    void this.sound.loadMusic(MENU_MUSIC);
    this.applyCopterSound(this.copter);
    this.bindUI();
    this.applyScreenFit();
    if (initialGame) void this.switchGame(initialGame);
    else void this.showTitle();
  }

  private bindUI(): void {
    const unlockAudio = () => { void this.sound.unlock(); };
    window.addEventListener('pointerdown', unlockAudio, { passive: true });
    // iOS Safari only lets audio start from touchend/click, not pointerdown.
    window.addEventListener('touchend', unlockAudio, { passive: true });
    window.addEventListener('keydown', unlockAudio, { passive: true });

    if (this.touchControls) this.bindAutoFullscreen();

    onUnlockAllChange(() => this.refreshMenuLocks());

    window.addEventListener('keydown', (e) => {
      if (e.code !== 'KeyG' || e.repeat || e.ctrlKey || e.metaKey || e.altKey) return;
      if (e.target instanceof HTMLInputElement || e.target instanceof HTMLSelectElement) return;
      this.setGraphics(!this.hdGraphics);
    });

    document.addEventListener('fullscreenchange', () => {
      this.fullscreenButton?.update(this.isFullscreen());
      this.applyScreenFit();
    });
    window.addEventListener('resize', () => this.applyScreenFit());
  }

  // ---------------------------------------------------------------- settings

  private settings(): SettingsMenu {
    if (!this.settingsMenu) {
      const { pages, setup } = this.settingsPages();
      this.settingsMenu = new SettingsMenu(new CanvasLayer(this.renderer, 9500), pages, setup, (mode) => {
        document.body.classList.remove('settings-open');
        if (mode === 'setup') writeSetupDone();
      });
    }
    return this.settingsMenu;
  }

  private openSettings(mode: 'settings' | 'setup', tab?: string): void {
    this.settings().open(mode, tab);
    // The on-screen stick and buttons would cover the lines, which are tapped directly.
    document.body.classList.add('settings-open');
  }

  /** Every setting of the game, by tab, and the few of them the first-run setup asks about. */
  private settingsPages(): { pages: SettingsPage[]; setup: SetupPage[] } {
    const onOff = [{ value: 'on', label: 'ON' }, { value: 'off', label: 'OFF' }];
    const copter = {
      kind: 'choice' as const,
      id: 'copter',
      label: 'HELICOPTER',
      help: 'The Coast Guard HH-65 of the original game, or an AW139 in Italian air ambulance, Italian fire service or Dutch coastguard colours.',
      options: COPTERS.map((c) => ({ value: c.id, label: copterMenuLabel(c.id) })),
      get: () => this.copter,
      set: (v: string) => this.changeMusicSettings({ copter: v as CopterId }),
    };
    const flight = {
      kind: 'choice' as const,
      id: 'flight',
      label: 'FLIGHT CONTROLS',
      help: 'Simplified: the helicopter steadies itself. Pro: you balance tilt and throttle.',
      options: [{ value: 'simple', label: 'SIMPLIFIED' }, { value: 'pro', label: 'PRO' }],
      get: () => (this.proControls() ? 'pro' : 'simple'),
      set: (v: string) => {
        writeProControls(v === 'pro');
        this.applyProControls();
      },
    };
    const pickup = {
      kind: 'choice' as const,
      id: 'pickup',
      label: 'PICKUP',
      help: 'Easy: the cable guy grabs people as soon as he touches them. Original: he must stay on them for a moment.',
      options: [{ value: 'easy', label: 'EASY' }, { value: 'original', label: 'ORIGINAL' }],
      get: () => (easyGrab() ? 'easy' : 'original'),
      set: (v: string) => {
        setEasyGrab(v === 'easy');
        writeEasyGrabPref(easyGrab());
      },
    };
    const guy = {
      kind: 'choice' as const,
      id: 'guy',
      label: 'CABLE GUY',
      help: 'Realistic: he gets his breath back out of the water, but hard knocks hurt him. Original: neither.',
      options: [{ value: 'realistic', label: 'REALISTIC' }, { value: 'original', label: 'ORIGINAL' }],
      get: () => (guyCare() ? 'realistic' : 'original'),
      set: (v: string) => {
        setGuyCare(v === 'realistic');
        writeGuyCarePref(guyCare());
      },
    };
    const levels = {
      kind: 'choice' as const,
      id: 'levels',
      label: 'LEVELS',
      help: 'All unlocked opens every level without touching your saved progress.',
      options: [{ value: 'progress', label: 'PROGRESS' }, { value: 'all', label: 'ALL UNLOCKED' }],
      get: () => (isUnlockAll() ? 'all' : 'progress'),
      set: (v: string) => setUnlockAll(v === 'all'),
    };
    const graphics = {
      kind: 'choice' as const,
      id: 'graphics',
      label: 'GRAPHICS',
      help: 'HD: everything redrawn in high resolution. Original: the pictures and menus of the original game.',
      options: [{ value: 'hd', label: 'HD' }, { value: 'original', label: 'ORIGINAL' }],
      get: () => (this.hdGraphics ? 'hd' : 'original'),
      set: (v: string) => this.setGraphics(v === 'hd'),
      busy: () => (this.graphicsLoading ? 'LOADING HD…' : null),
    };
    const hud = {
      kind: 'choice' as const,
      id: 'hud',
      label: 'HUD',
      help: 'The gauges and texts shown in flight: sharp, or at the original resolution.',
      options: [{ value: 'hd', label: 'HD' }, { value: 'original', label: 'ORIGINAL' }],
      get: () => (this.hdHud ? 'hd' : 'original'),
      set: (v: string) => {
        this.hdHud = v === 'hd';
        writeHdHud(this.hdHud);
        this.applyHudMode();
      },
    };
    const levelFx = {
      kind: 'choice' as const,
      id: 'levelfx',
      label: 'LEVEL EFFECTS',
      help: 'Sunlight, shadows, moving skies, distant scenery and weather in the levels, with HD graphics. Off is lighter on slow phones.',
      options: [{ value: 'full', label: 'FULL' }, { value: 'off', label: 'OFF' }],
      get: () => (this.levelFx ? 'full' : 'off'),
      set: (v: string) => {
        this.levelFx = v === 'full';
        this.pace.reset();
        writeLevelFx(this.levelFx);
      },
    };
    const motion = {
      kind: 'choice' as const,
      id: 'motion',
      label: 'MOTION',
      help: 'Smooth also draws the movement between the 30 frames a second of the original game.',
      options: [{ value: 'smooth', label: 'SMOOTH' }, { value: 'original', label: 'ORIGINAL' }],
      get: () => (this.smoothMotion ? 'smooth' : 'original'),
      set: (v: string) => {
        this.smoothMotion = v === 'smooth';
        writeSmoothPref(this.smoothMotion);
        if (this.runtime) this.runtime.smoothMotion = this.smoothMotion;
        this.title?.setSmoothMotion(this.smoothMotion);
      },
    };
    const screenMode = {
      kind: 'choice' as const,
      id: 'screen',
      label: 'SCREEN SHAPE',
      help: 'In full screen: up to 16:9, the whole of wider screens (Full), or the original shape with black bars.',
      options: [{ value: 'wide', label: '16:9' }, { value: 'full', label: 'FULL' }, { value: 'orig', label: 'ORIGINAL' }],
      get: () => this.screenMode,
      set: (v: string) => {
        this.screenMode = v as ScreenMode;
        writeScreenMode(this.screenMode);
        this.applyScreenFit();
      },
    };
    const fullscreen = {
      kind: 'choice' as const,
      id: 'fullscreen',
      label: 'FULL SCREEN',
      help: 'Your browser only allows this from a key, a click or a tap, not from a gamepad.',
      options: onOff,
      visible: () => Boolean(document.fullscreenEnabled),
      get: () => (document.fullscreenElement ? 'on' : 'off'),
      set: () => this.toggleFullscreen(),
    };
    const sound = {
      kind: 'choice' as const,
      id: 'sound',
      label: 'SOUND',
      help: 'Turns off everything you hear, music included.',
      options: onOff,
      get: () => (this.sound.isMuted() ? 'off' : 'on'),
      set: (v: string) => {
        this.sound.setMuted(v === 'off');
        writeSoundOn(v === 'on');
      },
    };
    const volume = {
      kind: 'range' as const,
      id: 'volume',
      label: 'VOLUME',
      help: 'Overall volume of the game.',
      min: 0,
      max: 100,
      step: 10,
      get: () => Math.round(this.sound.getMasterVolume() * 100),
      set: (v: number) => {
        this.sound.setMasterVolume(v / 100);
        writeVolume(v);
      },
    };
    const musicVolume = {
      kind: 'range' as const,
      id: 'musicVolume',
      label: 'MUSIC VOLUME',
      help: 'The music only, compared with the other sounds.',
      min: 0,
      max: 100,
      step: 10,
      get: () => this.music.musicVolume,
      set: (v: number) => this.changeMusicSettings({ musicVolume: v }),
    };
    const levelMusic = {
      kind: 'choice' as const,
      id: 'levelMusic',
      label: 'MUSIC IN LEVELS',
      help: 'A soundtrack made for each level. Turn it off for silent missions, as in the original game.',
      options: onOff,
      get: () => (this.music.levelMusic ? 'on' : 'off'),
      set: (v: string) => this.changeMusicSettings({ levelMusic: v === 'on' }),
    };
    const deadzone = {
      kind: 'range' as const,
      id: 'deadzone',
      label: 'GAMEPAD DEAD ZONE',
      help: 'How far the stick moves before the helicopter reacts. Raise it if it drifts by itself.',
      min: 0,
      max: MAX_DEADZONE,
      step: 5,
      get: () => Math.round(this.input.getDeadzone() * 100),
      set: (v: number) => {
        this.input.setDeadzone(v / 100);
        writeDeadzone(v);
      },
    };
    const rumble = {
      kind: 'choice' as const,
      id: 'rumble',
      label: 'VIBRATION',
      help: 'The gamepad or the phone vibrates when you are hit, hook something or bring someone home.',
      options: onOff,
      get: () => (rumbleOn() ? 'on' : 'off'),
      set: (v: string) => {
        setRumbleOn(v === 'on');
        playRumble({ strong: 0.5, weak: 0.7, ms: 200 }, this.input.getState().lastActiveDevice, this.input.gamepad.getActiveGamepad());
      },
    };
    const touchLayout = {
      kind: 'action' as const,
      id: 'touchLayout',
      label: 'TOUCH CONTROLS',
      help: 'Drag the on-screen stick and buttons where they are comfortable for you, and choose their size.',
      button: 'MOVE CONTROLS',
      visible: () => this.touchControls !== null,
      run: () => {
        this.settingsAfterEditing = true;
        this.settings().close();
        this.touchControls?.startEditing();
      },
    };
    const exportSaves = {
      kind: 'action' as const,
      id: 'export',
      label: 'EXPORT SAVES',
      help: 'Downloads your progress in both games as a file.',
      button: 'DOWNLOAD',
      run: () => downloadSave(),
    };
    const importSaves = {
      kind: 'action' as const,
      id: 'import',
      label: 'IMPORT SAVES',
      help: 'Loads your progress from a file, in place of the current one. Use a key, a click or a tap for this one.',
      button: 'CHOOSE FILE',
      run: () => pickAndImportSave(),
    };
    const setupAgain = {
      kind: 'action' as const,
      id: 'setup',
      label: 'FIRST SETUP',
      help: 'Goes through the questions of the first start again. Your current choices are kept until you change them.',
      button: 'RUN AGAIN',
      run: () => this.openSettings('setup'),
    };

    const keys = (device: string): [string, string][] => {
      if (device === 'gamepad') {
        return [['FLY', 'Left stick or D-pad'], ['WINCH, WATER, PHOTO', 'A, X or RT'], ['PAUSE', 'Start'], ['BACK', 'B']];
      }
      if (device === 'touch') return [['FLY', 'Stick'], ['WINCH, WATER, PHOTO', 'A'], ['PAUSE', '❚❚'], ['BACK', 'B']];
      return [['FLY', 'Arrow keys or W A S D'], ['WINCH, WATER, PHOTO', 'Space'], ['PAUSE', 'P or Esc'], ['HD / ORIGINAL GRAPHICS', 'G']];
    };
    return {
      pages: [
        { title: 'GAMEPLAY', items: [copter, pickup, guy, levels] },
        { title: 'GRAPHICS', items: [graphics, levelFx, hud, motion, screenMode, fullscreen] },
        { title: 'AUDIO', items: [sound, volume, musicVolume, levelMusic] },
        { title: 'CONTROLS', items: [flight, deadzone, rumble, touchLayout], notes: keys },
        { title: 'SAVES', items: [exportSaves, importSaves, setupAgain] },
      ],
      setup: [
        { title: 'CHOOSE YOUR HELICOPTER', intro: 'You can change everything later in SETTINGS.', items: [copter], pictures: copterPictures() },
        { title: 'HOW DO YOU WANT TO FLY?', intro: 'Easier or closer to the original game: it is up to you.', items: [flight, pickup, guy] },
        { title: 'PICTURE AND SOUND', intro: 'Find these and more in SETTINGS, on the start screen, the level menus and the pause menu.', items: [graphics, screenMode, volume, levelMusic] },
      ],
    };
  }

  /** Changes the settings the pause menu shows too, so both always agree. */
  private changeMusicSettings(change: Partial<PauseSettings>): void {
    Object.assign(this.music, change);
    this.applyMusicSettings(this.music);
  }

  /** Pro controls in the running game or, before one starts, as last chosen or saved. */
  private proControls(): boolean {
    const rt = this.runtime ?? this.title?.runtimeOf(this.activeGame);
    return rt ? rt.globals.gProControls === 1 : readProControls() ?? false;
  }

  /** Gives the games the chosen flight controls; with no choice yet, each keeps its save's. */
  private applyProControls(): void {
    const pro = readProControls();
    if (pro === null) return;
    const games = [this.runtime, this.title?.runtimeOf('rescueblade'), this.title?.runtimeOf('bermuda')];
    for (const rt of games) if (rt) rt.globals.gProControls = pro ? 1 : 0;
  }

  /** On the menu, enter it again so the lock signs over levels 4-6 and 7-9 follow the setting. */
  private refreshMenuLocks(): void {
    const rt = this.runtime;
    if (!rt || this.title || this.loading) return;
    const menu = rt.bundle.manifest.frameLabels.find((l) => l.label === 'MenuScreen')?.frame;
    if (menu !== undefined && (rt.currentFrame === menu || rt.currentFrame === menu + 1)) rt.go('MenuScreen');
  }

  /**
   * Desktop: the stage box goes fullscreen, so the button to leave it stays visible.
   * Touch: the whole stage panel does, with the on-screen controls, and phones are asked to stay in landscape.
   */
  private toggleFullscreen(): void {
    if (document.fullscreenElement) {
      // The player chose the window: stop going back to full screen by itself.
      this.autoFullscreen = false;
      void document.exitFullscreen?.();
      return;
    }
    this.autoFullscreen = true;
    this.enterFullscreen();
  }

  /**
   * Touch devices start in full screen. Browsers only allow it from a tap, so the first
   * touch anywhere enters it (and the next one after the system dropped it, e.g. when
   * switching apps). An installed app already runs full screen and is left alone.
   */
  private bindAutoFullscreen(): void {
    const standalone = () =>
      window.matchMedia('(display-mode: fullscreen), (display-mode: standalone)').matches ||
      (navigator as Navigator & { standalone?: boolean }).standalone === true;
    const onTap = () => {
      if (!this.autoFullscreen || document.fullscreenElement || !document.fullscreenEnabled || standalone()) return;
      this.enterFullscreen();
    };
    // touchend/click carry the user activation that requestFullscreen needs; pointerdown from a finger does not.
    window.addEventListener('touchend', onTap, { passive: true, capture: true });
    window.addEventListener('click', onTap, { capture: true });
  }

  private enterFullscreen(): void {
    if (this.fullscreenPending) return; // one tap fires both touchend and click
    const target = this.touchControls ? this.stageWrap : this.stageBox;
    const req = target.requestFullscreen?.({ navigationUI: 'hide' });
    if (!req) return;
    this.fullscreenPending = true;
    void req
      .then(() => {
        if (this.touchControls) {
          return (screen.orientation as ScreenOrientation & { lock?: (o: string) => Promise<void> }).lock?.('landscape');
        }
      })
      .catch(() => undefined)
      .finally(() => { this.fullscreenPending = false; });
  }

  private isFullscreen(): boolean {
    const el = document.fullscreenElement;
    return el !== null && (el === this.stageBox || el === this.stageWrap);
  }

  /** The picture fills the screen: full screen, or the phone layout, which always does. */
  private fillsScreen(): boolean {
    return this.isFullscreen() || this.touchControls !== null;
  }

  /**
   * Full screen (and the phone layout, which always fills the screen) widens the view to
   * the screen's shape, showing more of the scene at the sides without stretching it:
   * up to 16:9 with "Screen: 16:9", up to 2.4:1 with "Screen: Full".
   * The windowed game keeps 512x330.
   */
  private applyScreenFit(): void {
    let aspect = STAGE_ASPECT;
    if (this.fillsScreen()) {
      const [w, h] = this.availableScreenSize();
      aspect = fitAspect(w, h, this.screenMode);
    }
    this.renderer.setStretchX(aspect / STAGE_ASPECT);
    this.applyRenderScale();
    // Levels lay out their ground for the widest view this screen can show in this mode,
    // so entering full screen mid-level needs no rebuild (see WideView.ts).
    const long = Math.max(screen.width, screen.height);
    const short = Math.min(screen.width, screen.height);
    const widest = Math.max(aspect, fitAspect(long, short, this.screenMode));
    setWideMargin((330 * widest - 512) / 2);
    document.documentElement.style.setProperty('--stage-aspect', String(aspect));
  }

  /**
   * Room the picture can take: on phones the whole stage box, camera cutout included
   * (Alessandro wants the game edge to edge, even under the camera).
   */
  private availableScreenSize(): [number, number] {
    const box = this.touchControls ? this.stageBox : null;
    if (box && box.clientWidth > 0 && box.clientHeight > 0) {
      const cs = getComputedStyle(box);
      const px = (v: string) => Number.parseFloat(v) || 0;
      return [
        box.clientWidth - px(cs.paddingLeft) - px(cs.paddingRight),
        box.clientHeight - px(cs.paddingTop) - px(cs.paddingBottom),
      ];
    }
    return [window.innerWidth, window.innerHeight];
  }

  private async switchGame(gameId: GameId): Promise<void> {
    this.activeGame = gameId;
    this.title = null;
    this.loading = true;
    this.sound.stopAll();
    this.statusEl.textContent = `Loading ${gameId}...`;

    const bundle = await this.loadMenus(gameId);
    if (this.activeGame !== gameId) return;

    const registry = createBehaviorRegistry(gameId);
    this.runtime = this.withRumble(new MovieRuntime(bundle, this.input, this.sound, this.textCache, registry));
    this.runtime.smoothMotion = this.smoothMotion;
    this.applyProControls();
    this.statusEl.textContent = `${gameId} (${bundle.texturesByKey.size} tex)`;
    this.loading = false;
    this.prepareLevels(bundle);
  }

  private withRumble(rt: MovieRuntime): MovieRuntime {
    rt.onRumble = (e) => playRumble(e, this.input.getState().lastActiveDevice, this.input.gamepad.getActiveGamepad());
    return rt;
  }

  /**
   * Loads what a game shows before its first mission: its start screen and level menu, a
   * few pictures. Everything else waits until the game is picked (prepareLevels), so the
   * start screen opens after a small part of the download.
   */
  private async loadMenus(gameId: GameId): Promise<LoadedGameBundle> {
    let bundle = this.bundles.get(gameId);
    if (!bundle) {
      const [data] = await Promise.all([loadGameData(gameId, this.renderer), loadTextFonts()]);
      bundle = this.bundles.get(gameId) ?? data;
      this.bundles.set(gameId, bundle);
    }
    await this.loadArt(bundle);
    return bundle;
  }

  /** Loads a game's pictures for the current graphics: the menus' only, or all once its levels were asked for. */
  private async loadArt(bundle: LoadedGameBundle): Promise<void> {
    const keys = this.levelsWanted.has(bundle.gameId) ? undefined : bitmapsOfFrames(bundle, ['StartScreen', 'MenuScreen']);
    await loadBitmaps(bundle, this.renderer, keys);
    if (this.hdGraphics) await loadHdBitmaps(bundle, this.renderer, keys);
    applyTextureModes(bundle, this.textureModes());
  }

  /** Games picked so far: their levels are loaded, or loading. */
  private readonly levelsWanted = new Set<GameId>();
  /** The game whose level art and sounds are all there. */
  private levelsReady: GameId | null = null;
  private levelsLoading: { game: GameId; done: Promise<void> } | null = null;

  /** Loads the rest of the game just picked (its levels' art and all its sounds) behind its menus. */
  private prepareLevels(bundle: LoadedGameBundle): Promise<void> {
    const game = bundle.gameId;
    if (this.levelsReady === game) return Promise.resolve();
    if (this.levelsLoading?.game === game) return this.levelsLoading.done;
    this.levelsWanted.add(game);
    this.levelsReady = null;
    const load = async () => {
      const sounds = this.sound.loadGameSounds(game, bundle.manifest);
      setCopterShadowScale(copterDrawScale(this.copter));
      const skin = this.copter === 'hh65' ? null : loadCopterSkin(bundle, this.renderer, this.copter, copterDrawScale(this.copter));
      await Promise.all([this.loadArt(bundle), sounds, skin]);
      applyTextureModes(bundle, this.textureModes());
      void this.loadTurn();
    };
    const entry = { game, done: load() };
    this.levelsLoading = entry;
    const settle = (ok: boolean) => {
      if (this.levelsLoading !== entry) return;
      this.levelsLoading = null;
      if (ok) this.levelsReady = game;
    };
    entry.done.then(() => settle(true), () => settle(false));
    return entry.done;
  }

  /** The menu picture stays under the veil meanwhile. */
  private waitingForLevels = false;
  /** The level's files did not come: on the way back to the menu, where it can be tried again. */
  private levelFailed = false;

  /** A level is opening and its art or sounds are not all there: the "Loading" veil until they are. */
  private async waitForLevels(rt: MovieRuntime): Promise<void> {
    this.loading = true;
    this.waitingForLevels = true;
    try {
      await this.prepareLevels(rt.bundle);
      // Another game may have been asked for in between; its own loading then goes on.
      if (this.runtime === rt) this.levelsReady = rt.bundle.gameId;
    } catch (err) {
      console.warn('Level not loaded', err);
      if (this.runtime === rt) {
        this.levelFailed = true;
        rt.go('MenuScreen');
        this.showLoadError();
      }
    } finally {
      this.waitingForLevels = false;
      if (this.runtime === rt) this.loading = false;
    }
  }

  private showLoadError(): void {
    const note = document.createElement('div');
    note.className = 'load-error';
    note.setAttribute('role', 'alert');
    note.textContent = 'This mission could not be downloaded. Check your connection and try again.';
    this.stageBox.append(note);
    window.setTimeout(() => note.remove(), 6000);
  }

  /**
   * The split start screen: both games load, and each runs its own start screen
   * underneath, so picking a half carries on from that game's title into its menu.
   */
  private async showTitle(): Promise<void> {
    this.loading = true;
    this.title = null;
    this.runtime = null;
    this.sound.stopAll();
    history.replaceState(null, '', gameUrl(null, window.location));
    this.statusEl.textContent = 'Loading games...';
    const [rescue, bermuda] = await Promise.all([this.loadMenus('rescueblade'), this.loadMenus('bermuda')]);
    this.title = new SplitTitle(
      {
        rescueblade: this.withRumble(new MovieRuntime(rescue, this.input, this.sound, this.textCache, createBehaviorRegistry('rescueblade'))),
        bermuda: this.withRumble(new MovieRuntime(bermuda, this.input, this.sound, this.textCache, createBehaviorRegistry('bermuda'))),
      },
      this.titleTextures(),
      this.textCache,
      this.activeGame,
    );
    this.title.setSmoothMotion(this.smoothMotion);
    this.applyProControls();
    if (!readSetupDone()) this.openSettings('setup');
    this.statusEl.textContent = 'Choose a game';
    this.loading = false;
  }

  private consoleMenus(): ConsoleMenus {
    this.console ??= new ConsoleMenus(this.renderer, import.meta.env.BASE_URL);
    return this.console;
  }

  /** Console-style menus: with HD graphics, once the remastered helicopter art has loaded. */
  private consoleOn(): boolean {
    return this.hdGraphics && !this.consoleMenusOff && this.menuRemaster().ready();
  }

  /** Which console screen the running game shows in `section`, if any. */
  private consoleScreen(section: string | null): 'menu' | 'briefing' | null {
    const rt = this.runtime;
    if (!rt || !this.consoleOn()) return null;
    if (section === 'MenuScreen') return this.menuRemaster().applies(rt) ? 'menu' : null;
    // Not every briefing shows the helicopter (Bermuda's day 4 has a submarine and SUBMERGE).
    const briefing = isLevelSection(section) && rt.getActiveSprites().some((s) => s.behaviors.some((b) => b.name === 'TakeOffButton'));
    return briefing ? 'briefing' : null;
  }

  /** Light, glow, moving sky, shadows and foam of the level in flight (HD graphics, LEVEL EFFECTS on). */
  private levelLook(sprites: RenderSprite[], cues: RenderSprite[], tex: FxTextures): { sprites: RenderSprite[]; look?: LevelLook } {
    const rt = this.runtime!;
    const plain = { sprites: [...sprites, ...cues] };
    if (!this.hdGraphics || !this.levelFx) return plain;
    this.levelSky ??= new LevelSky(this.renderer, import.meta.env.BASE_URL);
    const section = sectionLabel(rt.bundle.manifest.frameLabels, rt.currentFrame);
    const next = levelSkyName(rt.bundle.gameId, section);
    if (next) this.levelSky.prepareScenery(sceneryOf(rt.bundle.gameId, Number(section!.slice(5))));
    if (!rt.flyingCopter()) {
      // The briefing: time to load the sky of the level it leads to.
      if (next) this.levelSky.prepare(next);
      return plain;
    }
    const sky = skyOf(rt.bundle.gameId, sprites);
    if (!sky) return plain;
    const { world, ticks } = rt.worldScroll();
    const lit = applyLevelLook(rt.bundle.gameId, sprites, cues, tex, ticks, world);
    if (!lit) return plain;
    const extra = next ? this.levelSky.decorate(sky, sprites, world, ticks, tex) : [];
    const all = [...this.levelSky.replace(sky, lit.sprites, (sp) => skyOf(rt.bundle.gameId, [sp]) !== null, world, ticks), ...extra];
    return this.pace.lighter ? lighterLook(all, lit.look) : { sprites: all, look: lit.look };
  }

  private copterLabel(): string {
    return copterLabel(this.copter).toUpperCase();
  }

  private menuRemaster(): MenuRemaster {
    this.remaster ??= new MenuRemaster(this.renderer, import.meta.env.BASE_URL);
    return this.remaster;
  }

  private titleTex: { shade: TextureEntry; line: TextureEntry } | null = null;

  private titleTextures(): { shade: TextureEntry; line: TextureEntry } {
    if (!this.titleTex) {
      const solid = (color: string) => {
        const c = document.createElement('canvas');
        c.width = c.height = 4;
        const g = c.getContext('2d')!;
        g.fillStyle = color;
        g.fillRect(0, 0, 4, 4);
        return this.renderer.createImageTexture(c, 0, 0, false);
      };
      this.titleTex = { shade: solid('#000'), line: solid('#fff') };
    }
    return this.titleTex;
  }

  /** The player picked a half: that game leaves its start screen for its menu, as a click there does. */
  private startFromTitle(gameId: GameId): void {
    const title = this.title;
    if (!title) return;
    this.title = null;
    this.activeGame = gameId;
    const runtime = title.runtimeOf(gameId);
    runtime.go('MenuScreen');
    this.runtime = runtime;
    runtime.smoothMotion = this.smoothMotion;
    this.applyProControls();
    this.statusEl.textContent = `${gameId} (${runtime.bundle.texturesByKey.size} tex)`;
    this.prepareLevels(runtime.bundle).catch(() => undefined); // asked for again when a level opens
  }

  private getTargetHdScale(): number {
    const dpr = typeof window !== 'undefined' ? window.devicePixelRatio || 1 : 1;
    const base = Math.max(3, Math.min(4, Math.ceil(dpr * 2)));
    if (this.fillsScreen()) {
      // One render pixel per screen pixel, up to 4K; smaller screens keep at least the old size.
      const [w, h] = this.availableScreenSize();
      const native = nativeRenderScale(w, h, fitAspect(w, h, this.screenMode), dpr);
      return Math.max(this.isFullscreen() ? 4 : base, native);
    }
    // A window enlarged past 512px gets a matching resolution, so it stays sharp (up to 4K).
    const zoom = Math.max(1, (this.resizer?.getWidth() ?? STAGE_W) / STAGE_W);
    return Math.max(base, Math.min(MAX_RENDER_SCALE, Math.ceil(dpr * zoom * 1.5)));
  }

  private applyRenderScale(): void {
    const scale = this.hdHud ? this.getTargetHdScale() : 1;
    this.renderer.setRenderScale(scale);
    this.textCache.setScale(scale);
  }

  private applyHudMode(): void {
    this.applyRenderScale();
    for (const bundle of this.bundles.values()) {
      applyTextureModes(bundle, this.textureModes());
    }
  }

  private textureModes() {
    return {
      hdHud: this.hdHud,
      hdGraphics: this.hdGraphics,
      copter: this.copter === 'hh65' ? undefined : this.copter,
      copterTurn: this.copterTurns.get(this.copter),
    };
  }

  /**
   * Loads the chosen helicopter's in-between headings (once) for smooth turns, in the
   * background: until they are ready it turns through the original headings.
   */
  private async loadTurn(): Promise<void> {
    const id = this.copter;
    if (this.turnsRequested.has(id) || (id === 'hh65' && !this.hdGraphics)) return;
    this.turnsRequested.add(id);
    this.copterTurns.set(id, await loadCopterTurn(this.renderer, id, copterDrawScale(id)));
    for (const bundle of this.bundles.values()) applyTextureModes(bundle, this.textureModes());
  }

  private get copter(): CopterId {
    return this.savedMusic.copter ?? 'hh65';
  }

  /** Swaps the player helicopter's frames in every loaded game (loading them once) and saves the choice. */
  private async setCopter(id: CopterId): Promise<void> {
    this.savedMusic = { ...this.savedMusic, copter: id };
    writeCopter(id);
    setCopterShadowScale(copterDrawScale(id));
    this.applyCopterSound(id);
    if (id !== 'hh65') {
      const drawScale = copterDrawScale(id);
      // Only where levels were asked for: the menus never show it.
      const flown = [...this.bundles.values()].filter((b) => this.levelsWanted.has(b.gameId));
      await Promise.all(flown.map((b) => loadCopterSkin(b, this.renderer, id, drawScale)));
    }
    if (this.copter !== id) return;
    for (const bundle of this.bundles.values()) applyTextureModes(bundle, this.textureModes());
    void this.loadTurn();
  }

  /** Plays the chosen helicopter's own engine loop in place of the original one. */
  private applyCopterSound(id: CopterId): void {
    const url = `${import.meta.env.BASE_URL}${copterEngineSound(id)}`;
    void this.sound.setSoundOverride(ENGINE_SOUND_MEMBER, url, true);
  }

  private setGraphics(hd: boolean): void {
    if (this.graphicsLoading || hd === this.hdGraphics) return;
    this.hdGraphics = hd;
    writeGraphicsPref(hd);
    void this.applyGraphicsMode();
  }

  /** Switches every loaded game between original and upscaled bitmaps (loading them once). */
  private async applyGraphicsMode(): Promise<void> {
    const want = this.hdGraphics;
    this.graphicsLoading = want;
    try {
      const active = this.bundles.get(this.activeGame);
      if (active) await this.loadArt(active);
      for (const bundle of this.bundles.values()) if (bundle !== active) await this.loadArt(bundle);
    } catch (err) {
      console.warn('HD graphics not loaded', err);
    } finally {
      this.graphicsLoading = false;
    }
    if (this.levelsWanted.size > 0) void this.loadTurn();
  }

  /**
   * The title selection and both games' start and level menus play the menu theme;
   * each level plays its own track when "MUSIC IN LEVELS" is on in the pause menu.
   */
  private musicWanted(): MusicTrack | null {
    if (this.title || this.finale?.isOpen) return MENU_MUSIC;
    if (!this.runtime) return null;
    const section = sectionLabel(this.runtime.bundle.manifest.frameLabels, this.runtime.currentFrame);
    if (section === 'StartScreen' || section === 'MenuScreen') return MENU_MUSIC;
    return this.music.levelMusic ? levelMusic(this.runtime.bundle.gameId, section) : null;
  }

  /** Last saved music settings, to tell which one the pause menu just changed. */
  private savedMusic: PauseSettings = { ...this.music };

  private applyMusicSettings(s: PauseSettings): void {
    if (s.copter && s.copter !== this.copter) {
      void this.setCopter(s.copter);
      return;
    }
    saveMusicSettings(this.savedMusic, s);
    this.savedMusic = { ...s };
    this.sound.setMusicVolume(s.musicVolume / 100);
  }

  /** Acts on the pause menu's choice. True when the game was left for the start screen. */
  private leavePause(choice: Exclude<PauseChoice, 'settings'>): boolean {
    const rt = this.runtime!;
    rt.globals.gPaused = 0;
    if (choice === 'resume') {
      for (let ch = 1; ch <= SOUND_CHANNELS; ch++) rt.soundControl(ch, 'play');
      return false;
    }
    if (choice === 'menu') {
      this.sound.stopAll();
      rt.go('MenuScreen');
      return false;
    }
    void this.showTitle();
    return true;
  }

  /** The end of a mission, and of a game, with HD graphics (see DebriefScreen.ts and Finale.ts). */
  private debrief: DebriefScreen | null = null;
  private finale: Finale | null = null;
  /** Seconds since the mission ended. */
  private overSec = 0;

  /** Whether the debrief covers the level now; opens it a moment after the mission ends. */
  private missionOver(dtSec: number, section: string | null, paused: boolean): boolean {
    const rt = this.runtime!;
    const message = isLevelSection(section) && this.consoleOn() ? missionMessage(rt) : null;
    if (!message) {
      this.overSec = 0;
      this.debrief?.close();
      return false;
    }
    if (this.debrief?.isOpen) return true;
    if (!paused) this.overSec += dtSec;
    const text = parseDebrief(message);
    // Time to see the last rescue, or the helicopter blow up.
    const wait = text.complete ? 1 : rt.globals.gCopterWrecked ? 2.2 : 1.4;
    if (this.overSec < wait) return false;
    const g = rt.globals;
    const game = rt.bundle.gameId;
    const last = g.gLevel >= LEVEL_COUNT[game];
    const scores = g.gLevelScoreList;
    const tier = Math.max(Number(earnedLockOut(scores)), Number(g.gLockOut) || 0);
    this.debrief ??= new DebriefScreen(this.renderer);
    this.debrief.open({
      ...text,
      code: missionTitle(rt, g.gLevel).code,
      score: g.gScore,
      result: rt.mission.result(),
      next: last ? 'finale' : isLevelOpen(String(tier), g.gLevel + 1) ? 'next' : null,
    });
    this.sound.stopLoops();
    if (last && text.complete) this.consoleMenus().loadLevelPictures(game);
    return true;
  }

  private leaveMission(choice: DebriefChoice): void {
    const rt = this.runtime!;
    const g = rt.globals;
    const level = g.gLevel;
    const complete = g.gLevelResult === 'COMPLETE';
    this.debrief!.close();
    this.overSec = 0;
    this.sound.stopAll();
    if (complete) settleCompletedMission(rt);
    if (choice === 'retry') {
      g.gLevel = level;
      rt.go(rt.currentFrame - 1); // its briefing, as the game does after a failure
    } else if (choice === 'next') rt.go(`Level${level + 1}`);
    else if (choice === 'finale') this.openFinale(rt);
    else rt.go('MenuScreen');
    rt.puppetSound(2, 12);
  }

  private openFinale(rt: MovieRuntime): void {
    const game = rt.bundle.gameId;
    this.finale ??= new Finale(this.renderer, this.menuRemaster());
    this.finale.open({
      game,
      levels: Array.from({ length: LEVEL_COUNT[game] }, (_, i) => {
        const { code, title } = missionTitle(rt, i + 1);
        return {
          code,
          name: title,
          score: Math.max(0, rt.globals.gLevelScoreList[i] || 0),
          medal: rt.globals.gLevelMedals[i] ?? 0,
          picture: this.consoleMenus().levelPicture(game, i + 1),
        };
      }),
    });
  }

  /** Whether the page may reload now to update the game (see ui/UpdateCheck.ts). */
  public updateMoment(): UpdateMoment {
    if (this.loading || this.touchControls?.isEditing || this.settingsMenu?.isOpen) return 'menu';
    const labels = this.runtime?.bundle.manifest.frameLabels;
    const section = labels ? sectionLabel(labels, this.runtime!.currentFrame) : null;
    if (!this.title && section !== 'StartScreen' && section !== 'MenuScreen') return 'busy';
    return performance.now() - this.lastInputAt >= UPDATE_IDLE_MS ? 'idle' : 'menu';
  }

  private settingsSprites(state: InputState): RenderSprite[] {
    return this.settingsMenu?.isOpen ? this.settingsMenu.sprites(state) : [];
  }

  public tick(dtSec: number, state: InputState): void {
    const { x, y, isDown } = state.pointer;
    if (
      this.loading || isDown || x !== this.lastPointer.x || y !== this.lastPointer.y ||
      ALL_ACTIONS.some((a) => state.actions[a].isPressed)
    ) {
      this.lastInputAt = performance.now();
      this.lastPointer = { x, y };
    }
    // While a game loads, keep whatever plays: the theme carries on from the title into a menu.
    if (!this.loading) this.sound.setMusic(this.musicWanted());
    const shown = state;
    if (this.settingsMenu?.isOpen && !this.loading) {
      this.settingsMenu.update(state);
      // The screen underneath goes on (a paused level stays paused) but gets none of this input.
      state = withoutInput(state);
    }
    if (this.finale?.isOpen && !this.loading) {
      if (this.finale.update(dtSec, state)) {
        this.finale.close();
        this.runtime?.go('MenuScreen');
        state = withoutInput(state);
      } else {
        this.renderer.renderFrame([0, 0, 0], [...this.finale.sprites(state), ...this.settingsSprites(shown)]);
      }
    }
    if (this.finale?.isOpen) {
      // Drawn above.
    } else if (this.title && !this.loading) {
      this.settingsButton ??= new SettingsButton(this.textCache);
      const { pressed, rest } = this.settingsButton.updateOnTitle(state, this.consoleOn());
      if (pressed) this.openSettings('settings');
      const picked = this.title.update(dtSec, rest);
      let sprites = this.title.sprites();
      if (this.consoleOn()) {
        const runtimes = { rescueblade: this.title.runtimeOf('rescueblade'), bermuda: this.title.runtimeOf('bermuda') };
        sprites = [...this.menuRemaster().sky(), ...this.consoleMenus().titleSprites(this.title.selection, runtimes, state, this.settingsButton.focused)];
      } else if (this.hdGraphics) sprites = this.menuRemaster().decorateTitle(this.title.runtimeOf('bermuda'), sprites);
      if (!this.consoleOn()) sprites.push(this.settingsButton.labelSprite(state, this.settingsButton.focused));
      sprites.push(...this.settingsSprites(shown));
      this.renderer.renderFrame(this.title.bgColor, sprites);
      this.frameEl.textContent = `Title: ${this.title.selection}`;
      if (picked) this.startFromTitle(picked);
    } else if (this.runtime && !this.loading) {
      const section = sectionLabel(this.runtime.bundle.manifest.frameLabels, this.runtime.currentFrame);
      const onMenu = section === 'MenuScreen';
      if (!isLevelSection(section)) this.levelFailed = false;
      else if (!this.levelFailed && this.levelsReady !== this.runtime.bundle.gameId) {
        void this.waitForLevels(this.runtime);
        return;
      }
      this.menuBack ??= new MenuBackButton(this.textCache);
      const backFocused = onMenu && this.runtime.globals.gMenuFocus === MENU_FOCUS_BACK;
      this.settingsButton ??= new SettingsButton(this.textCache);
      const settingsFocused = onMenu && this.runtime.globals.gMenuFocus === MENU_FOCUS_SETTINGS;
      const consoleScreen = this.consoleScreen(section);
      if (consoleScreen !== 'menu') this.console?.resetMenu();
      if (consoleScreen === 'menu') {
        const choice = this.consoleMenus().menuUpdate(this.runtime, state).kind;
        if (choice === 'settings') this.openSettings('settings');
        if (choice === 'back') {
          this.console?.resetMenu();
          void this.showTitle();
          return;
        }
      } else if (consoleScreen === 'briefing') {
        this.consoleMenus().briefingUpdate(this.runtime, state);
      } else if (onMenu && this.menuBack.pressed(state, backFocused)) {
        void this.showTitle();
        return;
      } else if (onMenu && this.settingsButton.pressedOnMenu(state, settingsFocused)) {
        this.openSettings('settings');
        state = withoutInput(state);
      }
      const paused = isLevelSection(section) && this.runtime.globals.gPaused !== 0;
      let gameInput = state;
      if (paused && this.wasPaused && this.pauseMenu) {
        const choice = this.pauseMenu.update(state);
        if (choice) {
          if (choice === 'settings') this.openSettings('settings');
          else if (choice !== 'setting' && this.leavePause(choice)) return;
          // The key or tap that picked the item must not also reach the helicopter.
          gameInput = withoutInputEdges(state);
        }
      }
      // The console screens take the player's input; the game's frame only keeps R+I+X.
      if (consoleScreen) gameInput = keepOnlyCheat(state);
      const over = this.missionOver(dtSec, section, paused);
      if (over) {
        const choice = this.debrief!.update(dtSec, state, () => this.runtime!.puppetSound(2, 12));
        if (choice) {
          this.leaveMission(choice);
          return;
        }
      } else this.runtime.updateFixedTimestep(dtSec, gameInput); // the level stands still behind the debrief
      const remaster = this.hdGraphics && this.menuRemaster().applies(this.runtime) ? this.menuRemaster() : null;
      this.runtime.textRunRecolor = remaster ? remapRunColors : null;
      let sprites = this.runtime.toRenderSprites();
      this.fxTextures ??= new FxTextures(this.renderer);
      const looked = this.levelLook(sprites, this.runtime.cueSprites(this.fxTextures), this.fxTextures);
      if (looked.look) this.pace.frame(dtSec);
      sprites = looked.sprites;
      const nowScreen = consoleScreen ? this.consoleScreen(sectionLabel(this.runtime.bundle.manifest.frameLabels, this.runtime.currentFrame)) : null;
      if (nowScreen) {
        const mr = this.menuRemaster();
        const member = mr.backdropMember(this.runtime);
        const withCopter = sprites.map((sp) => (sp.spriteNum === 1 && member ? mr.cutout(member, sp) : sp));
        sprites =
          nowScreen === 'menu'
            ? [...mr.sky(), ...this.consoleMenus().menuSprites(this.runtime, withCopter, state)]
            : [...mr.sky(), ...this.consoleMenus().briefingSprites(this.runtime, withCopter, state, this.copterLabel())];
      } else if (remaster) {
        const nowSection = sectionLabel(this.runtime.bundle.manifest.frameLabels, this.runtime.currentFrame);
        const briefing = isLevelSection(nowSection) && this.runtime.getActiveSprites().some((s) => s.behaviors.some((b) => b.name === 'TakeOffButton'));
        sprites = remaster.decorate(this.runtime, sprites, nowSection, briefing);
      }
      if (onMenu && !nowScreen) {
        const back = this.menuBack.sprites(state, backFocused);
        if (remaster) sprites.push(remaster.backButtonPill(back.some((b) => b.blend >= 100)));
        sprites.push(...back, this.settingsButton.labelSprite(state, settingsFocused));
      }
      if (over) {
        const message = this.runtime.getActiveSprites().find((s) => s.behaviors.some((b) => b.name === 'Mission'))?.spriteNum;
        sprites = [...sprites.filter((s) => s.spriteNum !== message), ...this.debrief!.sprites(shown)];
      }
      const nowPaused =
        isLevelSection(sectionLabel(this.runtime.bundle.manifest.frameLabels, this.runtime.currentFrame)) &&
        this.runtime.globals.gPaused !== 0;
      if (nowPaused) {
        this.pauseMenu ??= new PauseMenu(this.textCache, this.titleTextures().shade, this.music, (m) =>
          this.applyMusicSettings(m),
        );
        if (!this.wasPaused) this.pauseMenu.reset();
        sprites.push(...this.pauseMenu.sprites());
      }
      this.wasPaused = nowPaused;
      sprites.push(...this.settingsSprites(shown));
      this.renderer.renderFrame(this.runtime.bundle.manifest.stage.bgColor, sprites, looked.look);
      const lbl = this.runtime.bundle.manifest.frameLabels.find((l) => l.frame === this.runtime!.currentFrame)?.label;
      this.frameEl.textContent = lbl ? `F${this.runtime.currentFrame} (${lbl})` : `F${this.runtime.currentFrame}`;
    } else if (!this.waitingForLevels) {
      this.renderer.renderFrame([119, 187, 255], []);
    }

    if (state.lastActiveDevice !== this.lastDevice) {
      this.lastDevice = state.lastActiveDevice;
      this.deviceEl.textContent = state.lastActiveDevice;
      // A controller paired to the phone takes over: hide the on-screen controls until touched again.
      if (this.touchControls && state.lastActiveDevice !== 'keyboard') {
        document.body.classList.toggle('touch-hidden', state.lastActiveDevice === 'gamepad');
      }
    }
    this.padEl.textContent = state.activeGamepad
      ? `Gamepad #${state.activeGamepad.index}: ${state.activeGamepad.id.slice(0, 24)}`
      : `Gamepad: none (${state.connectedGamepads})`;

    for (const axis of ['moveX', 'moveY', 'throttle'] as const) {
      const v = state.axes[axis];
      this.axisEls[axis].val.textContent = v.toFixed(2);
      const fill = this.axisEls[axis].fill;
      if (v >= 0) {
        fill.style.left = '50%';
        fill.style.width = `${v * 50}%`;
      } else {
        fill.style.left = `${50 + v * 50}%`;
        fill.style.width = `${-v * 50}%`;
      }
    }
    for (const a of ALL_ACTIONS) {
      this.actionEls.get(a)!.classList.toggle('active', state.actions[a].isPressed);
    }
  }
}


/** On a menu, no input for this long means an update may reload the page. */
const UPDATE_IDLE_MS = 2000;

const GFX_PREF_KEY = 'rc_graphics';

/** HD unless the player chose the original graphics, or the URL asks for them (?gfx=orig). */
function readGraphicsPref(): boolean {
  if (typeof window === 'undefined') return false;
  const param = new URLSearchParams(window.location.search).get('gfx');
  if (param === 'orig' || param === 'original') return false;
  if (param === 'hd') return true;
  try {
    return window.localStorage.getItem(GFX_PREF_KEY) !== 'original';
  } catch {
    return true;
  }
}

function writeGraphicsPref(hd: boolean): void {
  try {
    window.localStorage.setItem(GFX_PREF_KEY, hd ? 'hd' : 'original');
  } catch {
    // Private mode or blocked storage: the choice just isn't remembered.
  }
}

const HOME_HINT_KEY = 'rc_home_hint_seen';

/**
 * iPhone Safari has no full screen for pages: only the app added to the Home Screen
 * runs full screen. Say so once, outside the installed app.
 */
function wantsHomeScreenHint(): boolean {
  if (document.fullscreenEnabled) return false;
  if ((navigator as Navigator & { standalone?: boolean }).standalone === true) return false;
  if (window.matchMedia('(display-mode: standalone), (display-mode: fullscreen)').matches) return false;
  if (!/iPhone|iPod/.test(navigator.userAgent)) return false;
  try {
    if (localStorage.getItem(HOME_HINT_KEY)) return false;
    localStorage.setItem(HOME_HINT_KEY, '1');
  } catch {
    /* private mode: show it every time */
  }
  return true;
}

/**
 * Fades out the start screen of index.html (the banner shown while the games first load)
 * and then removes it. Later loads use the in-game "Loading" veil instead.
 */
function hideSplash(): void {
  const splash = document.getElementById('splash');
  if (!splash || splash.classList.contains('is-done')) return;
  splash.classList.add('is-done');
  const remove = () => splash.remove();
  splash.addEventListener('transitionend', remove, { once: true });
  window.setTimeout(remove, 600);
}

/** The pictures of the helicopters for the first-run setup, by id; they appear as they load. */
function copterPictures(): Map<string, HTMLImageElement> {
  const out = new Map<string, HTMLImageElement>();
  for (const { id } of COPTERS) {
    const img = new Image();
    img.onload = () => out.set(id, img);
    img.src = `${import.meta.env.BASE_URL}assets/rescueblade/bitmaps_hd/${id === 'hh65' ? '' : `skins/${id}/`}3_001__COASTG_4.webp`;
  }
  return out;
}

/** Input for a screen under the settings: nothing pressed, no pointer on it. */
function withoutInput(state: InputState): InputState {
  const quiet = withoutInputEdges(state);
  return { ...quiet, pointer: { ...quiet.pointer, inside: false, isDown: false } };
}

/** Input for a game frame under a console screen: nothing but the R+I+X unlock. */
function keepOnlyCheat(state: InputState): InputState {
  const quiet = withoutInputEdges(state);
  return {
    ...quiet,
    actions: { ...quiet.actions, cheatUnlock: state.actions.cheatUnlock },
    pointer: { ...quiet.pointer, inside: false, isDown: false },
  };
}
