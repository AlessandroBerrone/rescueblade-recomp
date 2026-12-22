import { loadTextFonts } from './engine/render/textFonts.ts';
import { ALL_ACTIONS, type ActionId, type InputManager, type InputState } from './engine/InputManager.ts';
import {
  applyTextureModes,
  loadGameAssets,
  loadCopterSkin,
  loadHdBitmaps,
  type GameId,
  type LoadedGameBundle,
} from './engine/assets/AssetLoader.ts';
import { SoundEngine } from './engine/audio/SoundEngine.ts';
import { TextTextureCache } from './engine/render/TextTextureCache.ts';
import { WebGL2StageRenderer } from './engine/render/WebGL2StageRenderer.ts';
import type { TextureEntry } from './engine/render/types.ts';
import { MovieRuntime } from './engine/runtime/MovieRuntime.ts';
import { setCopterShadowScale } from './games/shared/copterShadow.ts';
import { createBehaviorRegistry } from './games/registry.ts';
import { downloadSave, pickAndImportSave } from './engine/runtime/SaveData.ts';
import { isUnlockAll, onUnlockAllChange, setUnlockAll } from './engine/runtime/LevelUnlock.ts';
import { gameUrl } from './ui/GamePicker.ts';
import { SplitTitle } from './ui/SplitTitle.ts';
import { SOUND_CHANNELS } from './games/shared/coreBehaviors.ts';
import { FxTextures } from './engine/render/FxTextures.ts';
import { MenuBackButton, sectionLabel } from './ui/MenuBackButton.ts';
import { MenuRemaster, remapRunColors } from './ui/MenuRemaster.ts';
import { ConsoleMenus } from './ui/ConsoleMenus.ts';
import { MENU_FOCUS_BACK } from './engine/runtime/MovieGlobals.ts';
import { PauseMenu, isLevelSection, type PauseChoice, type PauseSettings } from './ui/PauseMenu.ts';
import { readLevelMusic, readMusicVolume, saveMusicSettings } from './ui/MusicPrefs.ts';
import {
  copterDrawScale,
  copterEngineSound,
  copterLabel,
  ENGINE_SOUND_MEMBER,
  nextCopter,
  readCopter,
  writeCopter,
  type CopterId,
} from './ui/CopterPrefs.ts';
import { withoutInputEdges } from './engine/input/edges.ts';
import type { UpdateMoment } from './ui/UpdateCheck.ts';
import { StageResizer, STAGE_W } from './ui/StageResizer.ts';
import { TouchControls, wantsTouchControls } from './ui/TouchControls.ts';
import { setWideMargin } from './engine/runtime/WideView.ts';
import { fitAspect, nextScreenMode, readScreenMode, screenModeLabel, STAGE_ASPECT, writeScreenMode } from './ui/ScreenFit.ts';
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
  /** True while a game's files load; the stage shows a "Caricamento" veil meanwhile. */
  private get loading(): boolean {
    return this.loadingNow;
  }
  private set loading(on: boolean) {
    this.loadingNow = on;
    this.stageWrap?.classList.toggle('is-loading', on);
    if (!on) hideSplash();
  }
  private hdHud = true;
  private hdGraphics = readGraphicsPref();
  private screenMode = readScreenMode(wantsTouchControls());
  private smoothMotion = readSmoothPref();

  private readonly statusEl: HTMLElement;
  private readonly frameEl: HTMLElement;
  private readonly deviceEl: HTMLElement;
  private readonly padEl: HTMLElement;
  private readonly controlsBtn: HTMLButtonElement;
  private readonly muteBtn: HTMLButtonElement;
  private readonly hudBtn: HTMLButtonElement;
  private gfxBtn!: HTMLButtonElement;
  private readonly actionEls = new Map<ActionId, HTMLElement>();
  private readonly axisEls: Record<'moveX' | 'moveY' | 'throttle', { val: HTMLElement; fill: HTMLElement }>;
  private readonly stageWrap: HTMLElement;
  private readonly touchControls: TouchControls | null = null;
  private readonly resizer: StageResizer | null = null;
  private lastDevice = '';
  /** Phones and tablets go full screen on the first tap, until the player leaves it with ⛶. */
  private autoFullscreen = true;
  private fullscreenPending = false;

  /** Both games' start screens side by side, while the player is choosing. */
  private title: SplitTitle | null = null;
  private menuBack: MenuBackButton | null = null;
  private pauseMenu: PauseMenu | null = null;
  private fxTextures: FxTextures | null = null;
  /** Remastered start screen, level menus and briefings, drawn with Grafica HD. */
  private remaster: MenuRemaster | null = null;
  private console: ConsoleMenus | null = null;
  /** Tools only (scripts/capture_menu_art.cjs): show the game's own menus even with Grafica HD. */
  public consoleMenusOff = false;
  /** Pause-menu settings: the music, and the helicopter the player flies. */
  private readonly music: PauseSettings = {
    levelMusic: readLevelMusic(),
    musicVolume: readMusicVolume(),
    copter: readCopter(),
  };
  private copterBtn!: HTMLButtonElement;
  private wasPaused = false;
  /** Last time the player touched anything (or a game was loading). */
  private lastInputAt = 0;
  private lastPointer = { x: 0, y: 0 };

  /** `initialGame` null: open on the split title screen. */
  constructor(root: HTMLElement, private readonly input: InputManager, initialGame: GameId | null = null) {
    const touch = wantsTouchControls();
    root.innerHTML = `
      <div class="layout">
        <div class="panel stage-wrap">
          <div class="row">
            <h1>RescueBlade Recomp</h1>
            <span id="gs-status" class="badge">Caricamento...</span>
          </div>
          <div class="stage-box"><canvas id="stage-canvas" width="512" height="330"></canvas><div class="loading-veil" aria-live="polite"><span class="loading-spinner"></span>Caricamento…</div></div>
          <div id="gs-options" class="row options-row" style="margin-top:10px;flex-wrap:wrap">
            <button id="gs-controls" type="button">Controlli: Simplified</button>
            <button id="gs-menu" type="button">Menu</button>
            <button id="gs-unlock" type="button" aria-pressed="false" title="Apre tutti i livelli nel menu senza toccare i progressi salvati (R+I+X lo attiva)">Livelli: Progressi</button>
            <button id="gs-gfx" type="button" title="Grafica originale o ridisegnata in alta risoluzione (tasto G)">Grafica: HD</button>
            <button id="gs-copter" type="button" title="L'elicottero che piloti: HH-65 della Guardia Costiera (originale), AW139 dell'Elisoccorso 118 Piemonte, giallo o bianco, o AW139 dei Vigili del Fuoco (anche dal menu di pausa)">Elicottero: HH-65</button>
            <button id="gs-hud" type="button">HUD: HD</button>
            <button id="gs-mute" type="button">Audio: ON</button>
            <button id="gs-fs" type="button">Fullscreen</button>
            <button id="gs-smooth" type="button" title="Fluido: disegna il movimento anche tra un fotogramma e l'altro del gioco (30 al secondo), più morbido sugli schermi a 60 Hz e oltre">Movimento: Fluido</button>
            <button id="gs-grab" type="button" title="Facile: il verricello aggancia le persone appena l'omino le tocca, con un margine un po' più largo (utile sulla nave del livello 5). Originale: la regola del gioco originale">Aggancio: Originale</button>
            <button id="gs-guy" type="button" title="Realistico: fuori dall'acqua l'omino riprende fiato (la barra AIR si ricarica) e se lo sbatti o lo trascini a terra accumula danni (barra HURT): al massimo è KO e la missione fallisce. Originale: come nel gioco originale, l'aria non torna e gli urti fanno solo rumore">Cable Guy: Realistico</button>
            <button id="gs-touch-layout" type="button" title="Trascina stick e pulsanti a schermo dove ti sono comodi e scegli la loro dimensione">Sposta controlli</button>
            <button id="gs-wide" type="button" title="A schermo intero mostra più scena ai lati, senza deformare: 16:9 fino al 16:9, Pieno anche schermi più larghi (telefoni 20:9, monitor 21:9), Originale con le bande nere">Schermo: 16:9</button>
            <button id="gs-home" type="button" title="Torna alla schermata iniziale per scegliere il gioco">Cambia gioco</button>
            <button id="gs-export" type="button" title="Scarica i progressi in un file">Esporta salvataggi</button>
            <button id="gs-import" type="button" title="Carica i progressi da un file">Importa salvataggi</button>
          </div>
          <div class="row hints-row" style="font-size:12px;color:#94a3b8;margin-top:4px">
            <span>Frecce/WASD o Stick: Volo &bull; Spazio/A: Verricello / Acqua / Foto &bull; P/Start: Pausa &bull; G: Grafica HD/originale &bull; Angolo del gioco: ridimensiona &bull; R+I+X: Sblocca tutti i livelli</span>
            <span id="gs-frame">F1</span>
          </div>
        </div>
        <div class="panel">
          <div class="row">
            <span>Input: <span id="dbg-device" class="badge">keyboard</span></span>
            <span id="dbg-pad">Gamepad: nessuno</span>
          </div>
          <div class="row">
            <label for="dbg-dz">Deadzone: <b id="dbg-dz-val">0.15</b></label>
            <input id="dbg-dz" type="range" min="0" max="0.40" step="0.01" value="0.15" />
            <label for="gs-vol">Vol:</label>
            <input id="gs-vol" type="range" min="0" max="1" step="0.05" value="0.8" style="width:70px" />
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
    this.controlsBtn = root.querySelector('#gs-controls')!;
    this.muteBtn = root.querySelector('#gs-mute')!;
    this.hudBtn = root.querySelector('#gs-hud')!;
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
    if (touch) {
      document.body.classList.add('touch-mode');
      this.touchControls = new TouchControls({
        host: root.querySelector<HTMLElement>('.stage-box')!,
        canvas: this.stageCanvas,
        touch: this.input.touch,
        stageWidth: 512,
        stageHeight: 330,
        onToggleOptions: () => this.stageWrap.classList.toggle('show-options'),
        onToggleFullscreen: () => this.toggleFullscreen(),
        fullscreenSupported: Boolean(document.fullscreenEnabled),
        homeScreenHint: wantsHomeScreenHint(),
      });
      document.addEventListener('visibilitychange', () => {
        if (document.hidden) this.touchControls?.releaseAll();
      });
      root.querySelector('#gs-touch-layout')!.addEventListener('click', () => {
        this.stageWrap.classList.remove('show-options');
        this.touchControls?.startEditing();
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
        root.querySelector<HTMLElement>('.stage-box')!,
        root.querySelector<HTMLElement>('.layout')!,
        () => { if (this.hdHud) this.applyHudMode(); },
      );
      if (this.hdHud) this.applyHudMode();
    }

    this.gfxBtn = root.querySelector<HTMLButtonElement>('#gs-gfx')!;
    this.updateGraphicsButton();
    this.copterBtn = root.querySelector<HTMLButtonElement>('#gs-copter')!;
    this.updateCopterButton();
    this.copterBtn.addEventListener('click', (e) => {
      e.stopPropagation();
      this.copterBtn.blur(); // keep Space/Enter going to the game, not to this button
      this.music.copter = nextCopter(this.copter);
      void this.setCopter(this.music.copter);
    });

    this.sound.setMusicVolume(this.music.musicVolume / 100);
    // No music or effects while the app sits in the background.
    document.addEventListener('visibilitychange', () => this.sound.setBackground(document.hidden));
    void this.sound.loadMusic(`${import.meta.env.BASE_URL}audio/menu-theme.mp3`, MENU_THEME_SEC);
    this.applyCopterSound(this.copter);
    this.bindUI(root);
    this.applyScreenFit();
    if (initialGame) void this.switchGame(initialGame);
    else void this.showTitle();
  }

  private bindUI(root: HTMLElement): void {
    const unlockAudio = () => { void this.sound.unlock(); };
    window.addEventListener('pointerdown', unlockAudio, { passive: true });
    // iOS Safari only lets audio start from touchend/click, not pointerdown.
    window.addEventListener('touchend', unlockAudio, { passive: true });
    window.addEventListener('keydown', unlockAudio, { passive: true });

    if (this.touchControls) this.bindAutoFullscreen();

    const homeBtn = root.querySelector<HTMLButtonElement>('#gs-home')!;
    homeBtn.addEventListener('click', (e) => {
      e.stopPropagation();
      homeBtn.blur(); // keep Space/Enter going to the game, not to this button
      this.stageWrap.classList.remove('show-options');
      void this.showTitle();
    });

    root.querySelector<HTMLButtonElement>('#gs-export')!.addEventListener('click', () => downloadSave());
    root.querySelector<HTMLButtonElement>('#gs-import')!.addEventListener('click', () => pickAndImportSave());

    this.controlsBtn.addEventListener('click', () => {
      if (!this.runtime) return;
      this.runtime.globals.gProControls = this.runtime.globals.gProControls === 1 ? 0 : 1;
      this.controlsBtn.textContent = `Controlli: ${this.runtime.globals.gProControls === 1 ? 'Pro' : 'Simplified'}`;
    });

    const unlockBtn = root.querySelector<HTMLButtonElement>('#gs-unlock')!;
    const showUnlock = (on: boolean) => {
      unlockBtn.textContent = `Livelli: ${on ? 'Tutti sbloccati' : 'Progressi'}`;
      unlockBtn.setAttribute('aria-pressed', String(on));
    };
    showUnlock(isUnlockAll());
    onUnlockAllChange((on) => {
      showUnlock(on);
      this.refreshMenuLocks();
    });
    unlockBtn.addEventListener('click', (e) => {
      e.stopPropagation();
      unlockBtn.blur(); // keep Space/Enter going to the game, not to this button
      setUnlockAll(!isUnlockAll());
    });

    root.querySelector<HTMLButtonElement>('#gs-menu')!.addEventListener('click', () => {
      if (!this.runtime || this.title) return;
      this.sound.stopAll();
      this.runtime.go('MenuScreen');
    });

    this.hudBtn.addEventListener('click', () => {
      this.hdHud = !this.hdHud;
      this.applyHudMode();
    });

    this.gfxBtn.addEventListener('click', (e) => {
      e.stopPropagation();
      this.gfxBtn.blur(); // keep Space/Enter going to the game, not to this button
      this.toggleGraphics();
    });
    window.addEventListener('keydown', (e) => {
      if (e.code !== 'KeyG' || e.repeat || e.ctrlKey || e.metaKey || e.altKey) return;
      if (e.target instanceof HTMLInputElement || e.target instanceof HTMLSelectElement) return;
      this.toggleGraphics();
    });

    document.addEventListener('fullscreenchange', () => {
      if (this.hdHud) {
        this.applyHudMode();
      }
      this.applyScreenFit();
    });
    window.addEventListener('resize', () => this.applyScreenFit());

    const wideBtn = root.querySelector<HTMLButtonElement>('#gs-wide')!;
    const showWide = () => {
      wideBtn.textContent = `Schermo: ${screenModeLabel(this.screenMode)}`;
    };
    showWide();
    wideBtn.addEventListener('click', (e) => {
      e.stopPropagation();
      wideBtn.blur(); // keep Space/Enter going to the game, not to this button
      this.screenMode = nextScreenMode(this.screenMode);
      writeScreenMode(this.screenMode);
      showWide();
      this.applyScreenFit();
    });

    const grabBtn = root.querySelector<HTMLButtonElement>('#gs-grab')!;
    setEasyGrab(readEasyGrabPref());
    const showGrab = () => {
      grabBtn.textContent = `Aggancio: ${easyGrab() ? 'Facile' : 'Originale'}`;
      grabBtn.setAttribute('aria-pressed', String(easyGrab()));
    };
    showGrab();
    grabBtn.addEventListener('click', (e) => {
      e.stopPropagation();
      grabBtn.blur(); // keep Space/Enter going to the game, not to this button
      setEasyGrab(!easyGrab());
      writeEasyGrabPref(easyGrab());
      showGrab();
    });

    const guyBtn = root.querySelector<HTMLButtonElement>('#gs-guy')!;
    setGuyCare(readGuyCarePref());
    const showGuy = () => {
      guyBtn.textContent = `Cable Guy: ${guyCare() ? 'Realistico' : 'Originale'}`;
      guyBtn.setAttribute('aria-pressed', String(guyCare()));
    };
    showGuy();
    guyBtn.addEventListener('click', (e) => {
      e.stopPropagation();
      guyBtn.blur(); // keep Space/Enter going to the game, not to this button
      setGuyCare(!guyCare());
      writeGuyCarePref(guyCare());
      showGuy();
    });

    const smoothBtn = root.querySelector<HTMLButtonElement>('#gs-smooth')!;
    const showSmooth = () => {
      smoothBtn.textContent = `Movimento: ${this.smoothMotion ? 'Fluido' : 'Originale'}`;
      smoothBtn.setAttribute('aria-pressed', String(this.smoothMotion));
    };
    showSmooth();
    smoothBtn.addEventListener('click', (e) => {
      e.stopPropagation();
      smoothBtn.blur(); // keep Space/Enter going to the game, not to this button
      this.smoothMotion = !this.smoothMotion;
      writeSmoothPref(this.smoothMotion);
      showSmooth();
      if (this.runtime) this.runtime.smoothMotion = this.smoothMotion;
      this.title?.setSmoothMotion(this.smoothMotion);
    });

    this.muteBtn.addEventListener('click', () => {
      this.sound.setMuted(!this.sound.isMuted());
      this.muteBtn.textContent = `Audio: ${this.sound.isMuted() ? 'OFF' : 'ON'}`;
    });

    root.querySelector<HTMLButtonElement>('#gs-fs')!.addEventListener('click', () => {
      this.toggleFullscreen();
    });

    const dzSlider = root.querySelector<HTMLInputElement>('#dbg-dz')!;
    const dzVal = root.querySelector('#dbg-dz-val')!;
    dzSlider.addEventListener('input', () => {
      const v = Number(dzSlider.value);
      dzVal.textContent = v.toFixed(2);
      this.input.setDeadzone(v);
    });

    root.querySelector<HTMLInputElement>('#gs-vol')!.addEventListener('input', (e) => {
      this.sound.setMasterVolume(Number((e.target as HTMLInputElement).value));
    });
  }

  /** On the menu, enter it again so the lock signs over levels 4-6 and 7-9 follow the setting. */
  private refreshMenuLocks(): void {
    const rt = this.runtime;
    if (!rt || this.title || this.loading) return;
    const menu = rt.bundle.manifest.frameLabels.find((l) => l.label === 'MenuScreen')?.frame;
    if (menu !== undefined && (rt.currentFrame === menu || rt.currentFrame === menu + 1)) rt.go('MenuScreen');
  }

  /**
   * Desktop: the canvas alone goes fullscreen. Touch: the whole stage panel does, so the
   * on-screen controls stay visible, and phones are asked to stay in landscape.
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
    const target = this.touchControls ? this.stageWrap : this.stageCanvas;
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

  /**
   * Full screen (and the phone layout, which always fills the screen) widens the view to
   * the screen's shape, showing more of the scene at the sides without stretching it:
   * up to 16:9 with "Schermo: 16:9", up to 2.4:1 with "Schermo: Pieno".
   * The windowed game keeps 512x330.
   */
  private applyScreenFit(): void {
    const fs = document.fullscreenElement === this.stageCanvas || document.fullscreenElement === this.stageWrap;
    const fills = fs || this.touchControls !== null;
    let aspect = STAGE_ASPECT;
    if (fills) {
      const [w, h] = this.availableScreenSize();
      aspect = fitAspect(w, h, this.screenMode);
    }
    this.renderer.setStretchX(aspect / STAGE_ASPECT);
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
    const box = this.touchControls ? this.stageWrap.querySelector<HTMLElement>('.stage-box') : null;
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
    this.statusEl.textContent = `Carico ${gameId}...`;

    const bundle = await this.loadBundle(gameId);
    await this.sound.loadGameSounds(gameId, bundle.manifest);
    if (this.activeGame !== gameId) return;

    const registry = createBehaviorRegistry(gameId);
    this.runtime = new MovieRuntime(bundle, this.input, this.sound, this.textCache, registry);
    this.runtime.smoothMotion = this.smoothMotion;
    this.controlsBtn.textContent = `Controlli: ${this.runtime.globals.gProControls === 1 ? 'Pro' : 'Simplified'}`;
    this.statusEl.textContent = `${gameId} (${bundle.texturesByKey.size} tex)`;
    this.loading = false;
  }

  /** Loads a game's art once (HD too when it is on) and keeps it for later switches. */
  private async loadBundle(gameId: GameId): Promise<LoadedGameBundle> {
    let bundle = this.bundles.get(gameId);
    if (!bundle) {
      await loadTextFonts();
      bundle = await loadGameAssets(gameId, this.renderer, this.hdHud);
      this.bundles.set(gameId, bundle);
    }
    if (this.hdGraphics && !bundle.hdBitmapTexturesByKey) {
      this.statusEl.textContent = 'Carico la grafica HD...';
      await loadHdBitmaps(bundle, this.renderer);
    }
    setCopterShadowScale(copterDrawScale(this.copter));
    if (this.copter !== 'hh65') await loadCopterSkin(bundle, this.renderer, this.copter, copterDrawScale(this.copter));
    applyTextureModes(bundle, this.textureModes());
    return bundle;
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
    this.statusEl.textContent = 'Carico i giochi...';
    const [rescue, bermuda] = await Promise.all([this.loadBundle('rescueblade'), this.loadBundle('bermuda')]);
    this.title = new SplitTitle(
      {
        rescueblade: new MovieRuntime(rescue, this.input, this.sound, this.textCache, createBehaviorRegistry('rescueblade')),
        bermuda: new MovieRuntime(bermuda, this.input, this.sound, this.textCache, createBehaviorRegistry('bermuda')),
      },
      this.titleTextures(),
      this.textCache,
      this.activeGame,
    );
    this.title.setSmoothMotion(this.smoothMotion);
    this.statusEl.textContent = 'Scegli il gioco';
    this.loading = false;
  }

  private consoleMenus(): ConsoleMenus {
    this.console ??= new ConsoleMenus(this.renderer, import.meta.env.BASE_URL);
    return this.console;
  }

  /** Console-style menus: with Grafica HD, once the remastered helicopter art has loaded. */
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
  private async startFromTitle(gameId: GameId): Promise<void> {
    const title = this.title;
    if (!title) return;
    this.title = null;
    this.loading = true;
    this.activeGame = gameId;
    this.statusEl.textContent = `Carico ${gameId}...`;
    const runtime = title.runtimeOf(gameId);
    await this.sound.loadGameSounds(gameId, runtime.bundle.manifest);
    if (this.activeGame !== gameId || this.title) return;
    runtime.go('MenuScreen');
    this.runtime = runtime;
    runtime.smoothMotion = this.smoothMotion;
    this.controlsBtn.textContent = `Controlli: ${runtime.globals.gProControls === 1 ? 'Pro' : 'Simplified'}`;
    this.statusEl.textContent = `${gameId} (${runtime.bundle.texturesByKey.size} tex)`;
    this.loading = false;
  }

  private getTargetHdScale(): number {
    const dpr = typeof window !== 'undefined' ? window.devicePixelRatio || 1 : 1;
    const isFs =
      typeof document !== 'undefined' &&
      (document.fullscreenElement === this.stageCanvas || document.fullscreenElement === this.stageWrap);
    if (isFs) return 4;
    // A window enlarged past 512px gets a matching resolution, so it stays sharp (up to 6x).
    const zoom = Math.max(1, (this.resizer?.getWidth() ?? STAGE_W) / STAGE_W);
    const base = Math.max(3, Math.min(4, Math.ceil(dpr * 2)));
    return Math.max(base, Math.min(6, Math.ceil(dpr * zoom * 1.5)));
  }

  private applyHudMode(): void {
    const scale = this.hdHud ? this.getTargetHdScale() : 1;
    this.renderer.setRenderScale(scale);
    this.textCache.setScale(scale);
    for (const bundle of this.bundles.values()) {
      applyTextureModes(bundle, this.textureModes());
    }
    this.hudBtn.textContent = `HUD: ${this.hdHud ? 'HD' : 'Originale'}`;
  }

  private textureModes() {
    return { hdHud: this.hdHud, hdGraphics: this.hdGraphics, copter: this.copter === 'hh65' ? undefined : this.copter };
  }

  private get copter(): CopterId {
    return this.savedMusic.copter ?? 'hh65';
  }

  private updateCopterButton(): void {
    this.copterBtn.textContent = `Elicottero: ${copterLabel(this.copter)}`;
  }

  /** Swaps the player helicopter's frames in every loaded game (loading them once) and saves the choice. */
  private async setCopter(id: CopterId): Promise<void> {
    this.savedMusic = { ...this.savedMusic, copter: id };
    writeCopter(id);
    this.updateCopterButton();
    setCopterShadowScale(copterDrawScale(id));
    this.applyCopterSound(id);
    if (id !== 'hh65') {
      const drawScale = copterDrawScale(id);
      await Promise.all([...this.bundles.values()].map((b) => loadCopterSkin(b, this.renderer, id, drawScale)));
    }
    if (this.copter !== id) return;
    for (const bundle of this.bundles.values()) applyTextureModes(bundle, this.textureModes());
  }

  /** Plays the chosen helicopter's own engine loop in place of the original one. */
  private applyCopterSound(id: CopterId): void {
    const url = `${import.meta.env.BASE_URL}${copterEngineSound(id)}`;
    void this.sound.setSoundOverride(ENGINE_SOUND_MEMBER, url, true);
  }

  private toggleGraphics(): void {
    if (this.gfxBtn.disabled) return;
    this.hdGraphics = !this.hdGraphics;
    writeGraphicsPref(this.hdGraphics);
    this.updateGraphicsButton();
    void this.applyGraphicsMode();
  }

  private updateGraphicsButton(): void {
    this.gfxBtn.textContent = `Grafica: ${this.hdGraphics ? 'HD' : 'Originale'}`;
  }

  /** Switches every loaded game between original and upscaled bitmaps (loading them once). */
  private async applyGraphicsMode(): Promise<void> {
    const want = this.hdGraphics;
    if (want) {
      const bundle = this.bundles.get(this.activeGame);
      if (bundle && !bundle.hdBitmapTexturesByKey) {
        this.gfxBtn.disabled = true;
        this.gfxBtn.textContent = 'Grafica: carico HD...';
        await loadHdBitmaps(bundle, this.renderer);
        this.gfxBtn.disabled = false;
        this.updateGraphicsButton();
      }
    }
    if (this.hdGraphics !== want) return;
    for (const bundle of this.bundles.values()) {
      if (want && !bundle.hdBitmapTexturesByKey) await loadHdBitmaps(bundle, this.renderer);
      applyTextureModes(bundle, this.textureModes());
    }
  }

  /**
   * The title selection and both games' start and level menus play the menu theme, and
   * the levels too when "MUSIC IN LEVELS" is on in the pause menu.
   */
  private musicWanted(): boolean {
    if (this.title) return true;
    if (!this.runtime) return false;
    const section = sectionLabel(this.runtime.bundle.manifest.frameLabels, this.runtime.currentFrame);
    if (section === 'StartScreen' || section === 'MenuScreen') return true;
    return this.music.levelMusic && isLevelSection(section);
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
  private leavePause(choice: PauseChoice): boolean {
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

  /** Whether the page may reload now to update the game (see ui/UpdateCheck.ts). */
  public updateMoment(): UpdateMoment {
    if (this.loading || this.touchControls?.isEditing) return 'menu';
    const labels = this.runtime?.bundle.manifest.frameLabels;
    const section = labels ? sectionLabel(labels, this.runtime!.currentFrame) : null;
    if (!this.title && section !== 'StartScreen' && section !== 'MenuScreen') return 'busy';
    return performance.now() - this.lastInputAt >= UPDATE_IDLE_MS ? 'idle' : 'menu';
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
    if (!this.loading) this.sound.setMusicPlaying(this.musicWanted());
    if (this.title && !this.loading) {
      const picked = this.title.update(dtSec, state);
      let sprites = this.title.sprites();
      if (this.consoleOn()) {
        const runtimes = { rescueblade: this.title.runtimeOf('rescueblade'), bermuda: this.title.runtimeOf('bermuda') };
        sprites = [...this.menuRemaster().sky(), ...this.consoleMenus().titleSprites(this.title.selection, runtimes, state)];
      } else if (this.hdGraphics) sprites = this.menuRemaster().decorateTitle(this.title.runtimeOf('bermuda'), sprites);
      this.renderer.renderFrame(this.title.bgColor, sprites);
      this.frameEl.textContent = `Titolo: ${this.title.selection}`;
      if (picked) void this.startFromTitle(picked);
    } else if (this.runtime && !this.loading) {
      const section = sectionLabel(this.runtime.bundle.manifest.frameLabels, this.runtime.currentFrame);
      const onMenu = section === 'MenuScreen';
      this.menuBack ??= new MenuBackButton(this.textCache);
      const backFocused = onMenu && this.runtime.globals.gMenuFocus === MENU_FOCUS_BACK;
      const consoleScreen = this.consoleScreen(section);
      if (consoleScreen !== 'menu') this.console?.resetMenu();
      if (consoleScreen === 'menu') {
        if (this.consoleMenus().menuUpdate(this.runtime, state).kind === 'back') {
          this.console?.resetMenu();
          void this.showTitle();
          return;
        }
      } else if (consoleScreen === 'briefing') {
        this.consoleMenus().briefingUpdate(this.runtime, state);
      } else if (onMenu && this.menuBack.pressed(state, backFocused)) {
        void this.showTitle();
        return;
      }
      const paused = isLevelSection(section) && this.runtime.globals.gPaused !== 0;
      let gameInput = state;
      if (paused && this.wasPaused && this.pauseMenu) {
        const choice = this.pauseMenu.update(state);
        if (choice) {
          if (choice !== 'setting' && this.leavePause(choice)) return;
          // The key or tap that picked the item must not also reach the helicopter.
          gameInput = withoutInputEdges(state);
        }
      }
      // The console screens take the player's input; the game's frame only keeps R+I+X.
      if (consoleScreen) gameInput = keepOnlyCheat(state);
      this.runtime.updateFixedTimestep(dtSec, gameInput);
      const remaster = this.hdGraphics && this.menuRemaster().applies(this.runtime) ? this.menuRemaster() : null;
      this.runtime.textRunRecolor = remaster ? remapRunColors : null;
      let sprites = this.runtime.toRenderSprites();
      this.fxTextures ??= new FxTextures(this.renderer);
      sprites.push(...this.runtime.cueSprites(this.fxTextures));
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
        sprites.push(...back);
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
      this.renderer.renderFrame(this.runtime.bundle.manifest.stage.bgColor, sprites);
      const lbl = this.runtime.bundle.manifest.frameLabels.find((l) => l.frame === this.runtime!.currentFrame)?.label;
      this.frameEl.textContent = lbl ? `F${this.runtime.currentFrame} (${lbl})` : `F${this.runtime.currentFrame}`;
    } else {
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
      : `Gamepad: nessuno (${state.connectedGamepads})`;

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


/** Length of one loop of web/public/audio/menu-theme.mp3 (scripts/make_menu_theme.py). */
const MENU_THEME_SEC = 60;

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
 * and then removes it. Later loads use the in-game "Caricamento" veil instead.
 */
function hideSplash(): void {
  const splash = document.getElementById('splash');
  if (!splash || splash.classList.contains('is-done')) return;
  splash.classList.add('is-done');
  const remove = () => splash.remove();
  splash.addEventListener('transitionend', remove, { once: true });
  window.setTimeout(remove, 600);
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
