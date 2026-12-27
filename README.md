<div align="center">

  <img src="docs/branding/banner.jpg" alt="RescueBlade Recomp" width="100%" />

  <p align="center">
    <strong>A static recompilation and browser-native runtime for the classic Shockwave Director helicopter rescue games <em>RescueBlade</em> and <em>RescueBlade: Bermuda Triangle</em>. No plugin, no emulator: just TypeScript, WebGL2 and WebAudio.</strong>
  </p>

  <p align="center">
    <a href="https://alessandroberrone.github.io/rescueblade-recomp/"><img src="https://img.shields.io/badge/▶_Play_now-in_your_browser-F97316?style=for-the-badge" alt="Play now in your browser" /></a>
    <a href="https://github.com/lcp97/rescueblade-3d"><img src="https://img.shields.io/badge/🧊_RescueBlade_3D-remake_in_development-0EA5E9?style=for-the-badge&logo=github&logoColor=white" alt="RescueBlade 3D remake in development" /></a>
  </p>

  <p align="center">
    <a href="https://github.com/AlessandroBerrone/rescueblade-recomp/actions/workflows/ci.yml"><img src="https://img.shields.io/github/actions/workflow/status/AlessandroBerrone/rescueblade-recomp/ci.yml?branch=main&style=for-the-badge&logo=githubactions&logoColor=white&label=CI" alt="CI status" /></a>
    <img src="https://img.shields.io/badge/version-0.1.0-2563EB?style=for-the-badge" alt="Version 0.1.0" />
    <img src="https://img.shields.io/badge/TypeScript-5.8-3178C6?style=for-the-badge&logo=typescript&logoColor=white" alt="TypeScript 5.8" />
    <img src="https://img.shields.io/badge/Vite-6-646CFF?style=for-the-badge&logo=vite&logoColor=white" alt="Vite 6" />
    <img src="https://img.shields.io/badge/WebGL2-WebAudio-990000?style=for-the-badge&logo=webgl&logoColor=white" alt="WebGL2 + WebAudio" />
    <img src="https://img.shields.io/badge/PWA-installable-5A0FC8?style=for-the-badge&logo=pwa&logoColor=white" alt="Installable PWA" />
    <a href="LICENSE"><img src="https://img.shields.io/badge/code-MIT-2EA44F?style=for-the-badge" alt="Code under the MIT licence" /></a>
    <a href="#-licensing"><img src="https://img.shields.io/badge/project-Unofficial%20Fan%20Recomp-DB2777?style=for-the-badge" alt="Unofficial fan recompilation" /></a>
  </p>

  <p align="center">
    <a href="#-features">Features</a> •
    <a href="#-architecture">Architecture</a> •
    <a href="#-tech-stack">Tech Stack</a> •
    <a href="#-getting-started">Getting Started</a> •
    <a href="#-controls">Controls</a> •
    <a href="#-roadmap">Roadmap</a> •
    <a href="#-contributing">Contributing</a>
  </p>

</div>

---

## 📖 About the Project

**RescueBlade Recomp** brings two Shockwave-era helicopter games back to life in any modern browser:

- 🚁 **RescueBlade** (`rescueblade`): 9 search-and-rescue missions across *Training*, *Coastal* and *Fire & Ice* scenarios.
- 🛸 **RescueBlade: Bermuda Triangle** (`bermuda`): 4 days of tornadoes, alien abductions, monster-movie mayhem and submarines.

Instead of emulating the Shockwave Player, the original Director movies were decompiled, their assets extracted, and every Lingo behavior was rewritten in TypeScript. A custom engine ([`MovieRuntime`](web/src/engine/runtime/MovieRuntime.ts)) then plays the Director Score timeline, sprite channels and behaviors natively, drawing with **WebGL2** and playing sound through **WebAudio**.

The result runs on desktop and phone, can be installed as an app, works offline once loaded, and stays faithful to the original while offering optional HD graphics and a widescreen view.

---

## 📑 Table of Contents

- [About the Project](#-about-the-project)
- [Screenshots](#-screenshots)
- [Play It](#-play-it)
- [RescueBlade 3D](#-rescueblade-3d)
- [Features](#-features)
- [Architecture](#-architecture)
- [Tech Stack](#-tech-stack)
- [Getting Started](#-getting-started)
- [Scripts](#-scripts)
- [Controls](#-controls)
- [Project Structure](#-project-structure)
- [Roadmap](#-roadmap)
- [Tests and Code Quality](#-tests-and-code-quality)
- [Contributing](#-contributing)
- [Licensing](#-licensing)
- [Maintainers and Contributors](#-maintainers-and-contributors)
- [Acknowledgements](#-acknowledgements)

---

## 📸 Screenshots

<div align="center">

<table>
  <tr>
    <td align="center" width="50%">
      <img src="docs/screenshots/split-title.png" alt="Split start screen with RescueBlade on the left and Bermuda Triangle on the right" />
      <br /><sub><strong>Split start screen</strong>: pick a game right inside the player</sub>
    </td>
    <td align="center" width="50%">
      <img src="docs/screenshots/level-menu.png" alt="RescueBlade level menu with the Title Selection button" />
      <br /><sub><strong>Level menu</strong>: navigable with mouse, keys or gamepad</sub>
    </td>
  </tr>
  <tr>
    <td align="center" width="50%">
      <img src="docs/screenshots/mission-001.png" alt="In game during Mission 001, Helipads and Bell Buoys" />
      <br /><sub><strong>In game</strong>: Mission 001, Helipads &amp; Bell Buoys</sub>
    </td>
    <td align="center" width="50%">
      <img src="docs/screenshots/pause-menu.png" alt="Pause menu with music options, Level Menu and Title Selection" />
      <br /><sub><strong>Pause menu</strong>: music options, level menu and title selection</sub>
    </td>
  </tr>
</table>

</div>

---

## 🎮 Play It

<div align="center">

### **[▶ alessandroberrone.github.io/rescueblade-recomp](https://alessandroberrone.github.io/rescueblade-recomp/)**

</div>

The link opens the split start screen: click (or tap) a half to choose the game. Add `?game=rescueblade` or `?game=bermuda` to the URL to jump straight into one.

> 📱 **Install it like an app.** On Android open the link in Chrome and choose **Install app** (or **Add to Home screen**) from the ⋮ menu. On iPhone open it in Safari, tap **Share** and then **Add to Home Screen**. Once installed it opens full screen, and a game you have already opened a level of also works offline.

---

## 🧊 RescueBlade 3D

<div align="center">

<a href="https://lcp97.github.io/rescueblade-3d/"><img src="https://img.shields.io/badge/▶_Play_RescueBlade_3D-in_your_browser-0EA5E9?style=for-the-badge" alt="Play RescueBlade 3D in your browser" /></a>
<a href="https://github.com/lcp97/rescueblade-3d"><img src="https://img.shields.io/badge/Source-lcp97%2Frescueblade--3d-181717?style=for-the-badge&logo=github&logoColor=white" alt="Source code on GitHub" /></a>

</div>

**RescueBlade 3D** is a 3D remake of RescueBlade, currently in development and built on top of `rescueblade-recomp`. You can already try the work in progress in your browser, or follow the project on GitHub to see how it is coming along.

---

## ✨ Features

### 🕹️ 1. Two Complete, Playable Campaigns
- ✅ **13 levels in total**: all 9 RescueBlade missions and all 4 Bermuda Triangle days, including bosses, submarines and triangle-specific hazards.
- 🎯 **100% behavior coverage**: every `frameScript` and sprite behavior referenced in `score.json` for both games is implemented and verified by [`registry.test.ts`](web/src/games/__tests__/registry.test.ts).
- 🏅 **Medals and mission debrief** ([`DebriefScreen.ts`](web/src/ui/DebriefScreen.ts)): completing a mission earns bronze, and one step up each for being fast (a third of the time bonus left) and for taking at most 25% damage in all ([`MissionStats.ts`](web/src/engine/runtime/MissionStats.ts)). With HD graphics a panel shows the result and leads to the next mission, a retry or the level menu; with the original graphics the game's own lines stay.
- 🌅 **A finale for each game** ([`Finale.ts`](web/src/ui/Finale.ts)): after the last mission the helicopter flies home while your missions, medals and the credits roll by (HD graphics; the originals went straight back to the menu).
- 💾 **Save games**: progress, medals and high scores are saved in the browser, with export and import of save files.
- 🔓 **Level unlock toggle**: **Settings → Gameplay → Levels: Progress / All unlocked** (or the classic `R` + `I` + `X` cheat) opens every level without touching your saves.

### 🖥️ 2. In-Player Game Switching
- 🔀 **Split start screen** ([`SplitTitle.ts`](web/src/ui/SplitTitle.ts)): RescueBlade on the left, Bermuda Triangle on the right, both title screens running live underneath.
- ◀️ **Title Selection**: a `<< TITLE SELECTION` button drawn on both level menus ([`MenuBackButton.ts`](web/src/ui/MenuBackButton.ts)), plus `Esc` / gamepad `B`, takes you back to the split screen.
- 🎮 **Gamepad-friendly menus**: the level menu can be driven with the D-pad, stick or arrow keys.
- ⏸️ **Pause menu** ([`PauseMenu.ts`](web/src/ui/PauseMenu.ts)): resume, music options, back to the level menu or to the title selection.

- ⚙️ **In-game settings** ([`SettingsMenu.ts`](web/src/ui/SettingsMenu.ts)): every option lives in a menu drawn inside the game, opened with **SETTINGS** on the start screen and the level menus or **ALL SETTINGS** in the pause menu, by pointer, touch, keyboard or gamepad. A short setup asks for the main ones on the first start. All choices are remembered in the browser (`localStorage`).

### 🎵 3. New Soundtrack
- 🎶 **A theme for the menus**: the title selection and both games' start and level menus now play a looping theme ([`menu-theme.mp3`](web/public/audio/menu-theme.mp3)). **The original games have no music**: this track is a new addition, generated with ChatGPT following this musical direction:
  - **Rhythm**: dynamic and steady, without becoming aggressive.
  - **Sounds**: analog synths, electronic bass, arcade drums and arpeggios.
  - **Mood**: adventure, flight and action, with a positive and recognisable character.
  - **Structure**: a short intro, main theme, variation and an ending that flows naturally back into the start, so it can loop in the menu.
- 🚁 **A track for each level**, written after what happens in it and all built on the same short motif, the first five notes of the menu theme (D F A · G F), so the game has a musical signature. They are composed and rendered by [`make_level_music.py`](scripts/make_level_music.py) (scores in [`tracks.py`](scripts/level_music/tracks.py)), with the synth lead of the menu and acoustic instruments from the [Fluid R3 GM](https://packages.debian.org/fluid-soundfont-gm) sound font (MIT):

  | Level | Mood | Music |
  | --- | --- | --- |
  | 1 Helipads & Bell Buoys | calm | bright, in the major, with buoy bells; the motif learned a few notes at a time |
  | 2 Introducing Cable Guy | playful | a swinging tune that slides down and climbs up like the winch |
  | 3 Flaming Palm Trees | hot | Spanish guitar, brass and hand drums, cooled by a harp and a flute |
  | 4 Oil Rig Rescue | urgent | heroic brass over metal percussion |
  | 5 Storm Force | stormy | breakers and low brass in 6/8, then a sea tune over them |
  | 6 Nuclear Combustion | very tense | a ticking clock, alarms and harmony that creeps upwards |
  | 7 Ice Station | racing | driving strings and horns under an SOS in Morse code, then a lonely, glassy celesta |
  | 8 Sub Zero Sub | menacing | a missile alarm, shrieking strings and the terrorists' attack, then a cello lament with the clock still running |
  | 9 Manic Volcanic | frantic | a chase, with Cable Guy's tune from level 2 in the minor |
  | Bermuda 1 Tornado of Terror | dizzy | a waltz that spins too fast, with a calm eye |
  | Bermuda 2 Evil Alien Abductathon | eerie | a steel drum beach tune, then a theremin and a laser attack |
  | Bermuda 3 Monster Movie Mayhem | huge | monster footsteps, low brass and a surf guitar |
  | Bermuda 4 Submarine Cash Dash | dreamy | a lazy underwater swing, ghostly around the lost planes |

- 🔈 **Your choice in levels**: the music plays during missions too, at 60% volume. Turn off **Music in levels** in the pause menu for silent missions like the original. **Music volume** is set there too, and both choices are remembered.

- 🧼 **Restored sound effects and voices**: clipping, hiss and loop clicks are repaired and the missing treble is brought back, with RescueBlade using Bermuda Triangle's better copies of the recordings they share ([`clean_sounds.py`](scripts/clean_sounds.py)). The extracted originals stay untouched in `extracted/`.

### 🎨 4. Faithful Rendering, Optional HD
- 🖼️ **Director ink modes**: `COPY`, `MATTE`, `MASK`, `ADD_PIN`, `ADD`, `BG_TRANSPARENT` and `TRANSPARENT`, with `locZ` sorting, registration-point transforms and projective 2.5D quad warping ([`quadMath.ts`](web/src/engine/render/quadMath.ts)).
- ✨ **HD graphics**: every bitmap also ships upscaled 4x (2x for full-screen backgrounds) with Real-ESRGAN's compact general model. The player helicopter's 42 frames are instead re-rendered in Blender from a textured HH-65 Dolphin model ([`render_copter_model.py`](scripts/render_copter_model.py)) at the original headings, scale and pivot. The small objects shown in the mission briefings (fuel barrel, tool box, bell buoy, treasure, steam vent, claw, coconuts), too small for any upscaler, are likewise rendered from simple Blender models ([`render_pickups.py`](scripts/render_pickups.py)), and so are the 96 tumbling frames of Bermuda's tornado debris ([`render_tornado_debris.py`](scripts/render_tornado_debris.py)). The Rescue Control building, Bermuda's hotel, the palms and the eye on the secret message sign are rebuilt in Blender too ([`render_hq.py`](scripts/render_hq.py), [`render_hotel.py`](scripts/render_hotel.py), [`render_palms.py`](scripts/render_palms.py), [`render_sign_hook.py`](scripts/render_sign_hook.py)), and the helipad and medbay ground textures are redrawn at 8x ([`render_ground_pads.py`](scripts/render_ground_pads.py)). **Graphics: HD / Original** (or the `G` key) switches live, while sprite sizes, reg points and collisions stay those of the original. `?gfx=orig` forces the original art.
- 🔠 **HD HUD**: crisp high-DPI HUD elements and text drawn procedurally ([`HdHudTextures.ts`](web/src/engine/render/HdHudTextures.ts)), toggled with **HUD: HD / Original**.
- 📝 **Styled Director text**: text members keep their authored character and paragraph styles decoded from XMED data (size, colour, alignment including justify, line spacing, tabs, word wrap). Agency FB is drawn with the bundled Saira Extra Condensed ([SIL OFL 1.1](web/src/assets/fonts/OFL-SairaExtraCondensed.txt)), squeezed to Agency FB's width.
- 🎞️ **Smooth motion**: the game logic keeps the original 30 ticks a second, but on 60-144 Hz screens sprites are drawn between ticks (**Motion: Smooth / Original**, [`MotionSmoothing.ts`](web/src/engine/runtime/MotionSmoothing.ts)). Jumps such as terrain tiles wrapping around are drawn as they are. The player's helicopter also turns smoothly: the game's 21 headings, 9 degrees apart, are joined by in-between frames every 2.25 degrees, with a soft start and stop ([`CopterTurn.ts`](web/src/engine/runtime/CopterTurn.ts), rendered with `render_copter_model.py --turn`).
- 📐 **Widescreen and resizable window**: in full screen and on phones the picture can stretch up to 16:9 (**Screen: 16:9 / Original**) while the flight HUD keeps its own proportions, pinned to its edge, and on desktop the game window can be resized from its corner (double-click resets it).

### 🎛️ 5. Unified Multi-Device Input
- ⌨️ **Keyboard, mouse, gamepad and touch** blended by [`InputManager`](web/src/engine/InputManager.ts), with a configurable radial gamepad deadzone.
- 📳 **Vibration** ([`Rumble.ts`](web/src/engine/runtime/Rumble.ts)): the gamepad, or the phone, answers to hits, pickups, rescues and crashes. **Settings → Controls → Vibration** turns it off.
- 📱 **Virtual touch controls** on phones: an analog stick, **A** and **B** buttons and pause.
- 🚁 **Two flight models**: **Simplified** and **Pro** helicopter controls.

### 📦 6. Self-Contained Static Site and PWA
- 🌐 **No server needed**: `npm run build` produces `web/dist`, a fully static site deployed to GitHub Pages by CI.
- ⚡ **Quick start**: the start screen needs only the menus' pictures of both games; the levels of the game you pick download while you are on its menu.
- 📲 **Installable PWA** with a network-first service worker ([`sw.js`](web/public/sw.js)) for offline play.
- 🧰 **Pre-extracted assets included**: ready to run right after `npm install`, no extraction step required.

---

## 🏗️ Architecture

```text
┌──────────────────────────────────────────────────────────────────────────────┐
│                               BUILD PIPELINE                                 │
└──────────────────────────────────────┬───────────────────────────────────────┘
                                       │
        ┌──────────────────────────────┼──────────────────────────────┐
        ▼                              ▼                              ▼
┌────────────────────────┐   ┌────────────────────────┐   ┌────────────────────────┐
│   ORIGINAL SOURCES     │   │   ASSET EXTRACTION     │   │   BROWSER RUNTIME      │
│ Shockwave .dcr / .dir  │──►│ extract_dir_assets.py  │──►│ MovieRuntime (Score,   │
│ Lingo dumps (.ls/.lasm)│   │ PNG · WAV · PFR1 fonts │   │ sprites, behaviors)    │
│ via ProjectorRays      │   │ manifest · score.json  │   │ WebGL2 renderer        │
│                        │   │ upscale_hd_assets.py   │   │ WebAudio SoundEngine   │
│                        │   │ (Real-ESRGAN HD art)   │   │ InputManager · PWA     │
└────────────────────────┘   └────────────────────────┘   └────────────────────────┘
```

| Component | Technology | Role |
| :--- | :--- | :--- |
| **Decompilation** | [ProjectorRays](tools/projectorrays-0.2.0.exe) | Turns compressed `.dcr` movies into `.dir` sources and readable Lingo dumps |
| **Asset extractor** | Python 3 + Pillow ([`extract_dir_assets.py`](scripts/extract_dir_assets.py)) | Parses RIFX `.dir` containers into bitmaps, sounds, fonts, texts, `manifest.json` and `score.json` |
| **HD upscaler** | Real-ESRGAN ([`upscale_hd_assets.py`](scripts/upscale_hd_assets.py)) | Builds `bitmaps_hd/` offline for the optional HD graphics |
| **Movie runtime** | TypeScript ([`MovieRuntime.ts`](web/src/engine/runtime/MovieRuntime.ts)) | Steps the Director Score at 30 Hz, manages sprite channels, globals and saves |
| **Game behaviors** | TypeScript ([`web/src/games/`](web/src/games)) | Recompiled Lingo for copter, ocean, hazards, bosses and Bermuda-specific logic |
| **Renderer** | WebGL2 ([`WebGL2StageRenderer.ts`](web/src/engine/render/WebGL2StageRenderer.ts)) | 512×330 Director stage with ink modes, quad warping, HD textures and widescreen stretch |
| **Audio & input** | WebAudio, Gamepad API, Pointer/Touch events | Multi-channel sound engine and unified input providers |
| **Shell & UI** | [`GameShell.ts`](web/src/GameShell.ts), [`web/src/ui/`](web/src/ui) | Split title, in-game settings, touch controls, resizer and screen fit |

<details>
<summary>🔍 <strong>Deep dive: headless runtime</strong></summary>

`MovieRuntime` has no DOM dependency, so it can be driven headlessly in Node.js, as the smoke tests in [`gameplaySmoke.test.ts`](web/src/games/__tests__/gameplaySmoke.test.ts) do:

```ts
import { InputManager } from './engine/InputManager.ts';
import { SoundEngine } from './engine/audio/SoundEngine.ts';
import { MovieRuntime } from './engine/runtime/MovieRuntime.ts';
import { createBehaviorRegistry } from './games/registry.ts';

const input = new InputManager({ deadzone: 0.15, stageWidth: 512, stageHeight: 330 });
const sound = new SoundEngine();
const runtime = new MovieRuntime(
  bundle,
  input,
  sound,
  textCache,
  createBehaviorRegistry('rescueblade')
);

// Step one frame at 30 Hz with live or simulated input
input.keyboard.setKeyForTest('Enter', true);
runtime.stepTick(input.update());
const spritesToDraw = runtime.toRenderSprites();
```

</details>

<details>
<summary>🔍 <strong>Deep dive: how assets are served</strong></summary>

- During `npm run dev` and `npm run preview`, a custom plugin in [`vite.config.ts`](web/vite.config.ts) (`serveExtractedAssets`) maps `/assets/rescueblade/*` and `/assets/bermuda/*` straight to [`extracted/`](extracted).
- `npm run build` copies `extracted/*/assets` into `web/dist/assets/`, so `web/dist` is self-contained.
- To host under a sub-path (as GitHub Pages does), set `BASE_PATH`, e.g. `BASE_PATH=/rescueblade-recomp/ npm run build`.

</details>

---

## 🛠️ Tech Stack

<div align="center">

### Runtime & UI
<p align="center">
  <a href="https://www.typescriptlang.org/"><img src="https://img.shields.io/badge/TypeScript_5.8-3178C6?style=for-the-badge&logo=typescript&logoColor=white" alt="TypeScript 5.8" /></a>
  <a href="https://vitejs.dev/"><img src="https://img.shields.io/badge/Vite_6-646CFF?style=for-the-badge&logo=vite&logoColor=white" alt="Vite 6" /></a>
  <a href="https://registry.khronos.org/webgl/specs/latest/2.0/"><img src="https://img.shields.io/badge/WebGL2-990000?style=for-the-badge&logo=webgl&logoColor=white" alt="WebGL2" /></a>
  <a href="https://developer.mozilla.org/docs/Web/API/Web_Audio_API"><img src="https://img.shields.io/badge/WebAudio-FF6F00?style=for-the-badge&logo=audiomack&logoColor=white" alt="WebAudio" /></a>
  <a href="https://web.dev/explore/progressive-web-apps"><img src="https://img.shields.io/badge/PWA-5A0FC8?style=for-the-badge&logo=pwa&logoColor=white" alt="PWA" /></a>
</p>

### Tooling, Testing & Deploy
<p align="center">
  <a href="https://vitest.dev/"><img src="https://img.shields.io/badge/Vitest_3-6E9F18?style=for-the-badge&logo=vitest&logoColor=white" alt="Vitest 3" /></a>
  <a href="https://nodejs.org/"><img src="https://img.shields.io/badge/Node.js_20+-339933?style=for-the-badge&logo=node.js&logoColor=white" alt="Node.js 20+" /></a>
  <a href="https://www.python.org/"><img src="https://img.shields.io/badge/Python_3-3776AB?style=for-the-badge&logo=python&logoColor=white" alt="Python 3" /></a>
  <a href="https://python-pillow.org/"><img src="https://img.shields.io/badge/Pillow-306998?style=for-the-badge&logo=python&logoColor=white" alt="Pillow" /></a>
  <a href="https://github.com/features/actions"><img src="https://img.shields.io/badge/GitHub_Actions-2088FF?style=for-the-badge&logo=githubactions&logoColor=white" alt="GitHub Actions" /></a>
  <a href="https://pages.github.com/"><img src="https://img.shields.io/badge/GitHub_Pages-222222?style=for-the-badge&logo=githubpages&logoColor=white" alt="GitHub Pages" /></a>
</p>

</div>

---

## 🚀 Getting Started

### Prerequisites
- **Node.js** v20+ (tested with v24) and **npm**
- A modern browser with **WebGL2** and **WebAudio**
- *(Optional, only to re-extract assets)* **Python 3** with **Pillow** (`pip install pillow`)

### Step by Step

1. **Clone the repository** and enter the web workspace:
   ```bash
   git clone https://github.com/AlessandroBerrone/rescueblade-recomp.git
   cd rescueblade-recomp/web
   ```

2. **Install dependencies**:
   ```bash
   npm install
   ```

3. **Start the dev server**:
   ```bash
   npm run dev
   ```
   Then open the URL shown in the terminal (default `http://localhost:5173`).

### Re-Extracting Assets (Optional)

Pre-extracted assets already live in [`extracted/`](extracted). To regenerate them from the `.dir` sources in [`dir/`](dir):

```bash
pip install pillow
python scripts/extract_dir_assets.py
```

---

## 💻 Scripts

Run from the [`web/`](web) directory:

| Command | Description |
| :--- | :--- |
| `npm run dev` | Starts the Vite dev server, serving `../extracted/*/assets` on the fly. |
| `npm run typecheck` | Full TypeScript type-check (`tsc --noEmit`). |
| `npm test` | Runs the Vitest suite: unit tests plus headless gameplay smoke tests. |
| `npm run build` | Type-checks and builds the static site into `web/dist/`, assets included. |
| `npm run preview` | Serves the production build locally. |

### Continuous Integration & GitHub Pages

[`.github/workflows/ci.yml`](.github/workflows/ci.yml) runs typecheck, tests (Vitest + extractor tests) and the build on every push and pull request. On pushes to `main` it also deploys `web/dist` to GitHub Pages. To enable it once: **Settings → Pages → Build and deployment → Source: GitHub Actions**.

---

## 🎮 Controls

| Action | ⌨️ Keyboard | 🎮 Gamepad | 📱 Touch |
| :--- | :--- | :--- | :--- |
| **Fly** *(pitch & throttle)* | `Arrow keys` or `W A S D` | Left stick or D-pad | Virtual stick |
| **Action** *(winch / water / photo)* | `Space` | `A` / `X` / `RT` | **A** |
| **Confirm** *(menus & briefings)* | `Enter` or `Space` | `A` | Tap / **A** |
| **Previous / next scenario** *(RescueBlade level menu)* | | `LB` / `RB` | |
| **Pause** | `P` or `Esc` | `Start` | ⏸ |
| **Cancel / Back** | `Backspace` or `Esc` | `B` | **B** |
| **Toggle HD graphics** | `G` | | |
| **Unlock all levels** *(level menu)* | Hold `R` + `I` + `X` | Hold `LB` + `RB` + `Select` | |

The in-game **SETTINGS** menu has tabs for **Gameplay** (helicopter, pickup, cable guy, levels), **Graphics** (HD / original art and HUD, motion, screen shape, full screen), **Audio** (sound, volumes, music in levels), **Controls** (Simplified / Pro flight, gamepad dead zone, vibration, position of the touch controls) and **Saves** (export, import, first setup). Add `?debug=1` to the address for a live input monitor.

---

## 📁 Project Structure

```text
rescueblade-recomp/
├── .github/workflows/ci.yml       # CI (typecheck, tests, build) + GitHub Pages deploy
├── dcr/                           # Original compressed Shockwave (.dcr) movies
├── dir/                           # Uncompressed Director (.dir) movie sources
├── docs/screenshots/              # Images used in this README
├── extracted/                     # Extracted PNGs, WAVs, texts, manifests, scores, Lingo dumps
│   ├── rescueblade/
│   └── bermuda/
├── scripts/
│   ├── extract_dir_assets.py      # RIFX/.dir asset & score extractor (Python + Pillow)
│   ├── test_extract_dir_assets.py # Extractor tests
│   ├── clean_sounds.py            # Restores the original sounds (numpy + ffmpeg)
│   ├── render_ground_pads.py      # Redrawn helipad and medbay ground textures (HD)
│   ├── render_hotel.py            # Blender render of Hotel Bermuda (HD)
│   ├── render_hq.py               # Blender render of the Rescue Control building (HD)
│   ├── render_palms.py            # Blender render of the palm group (HD)
│   ├── render_pickups.py          # Blender renders of small pickups and briefing objects (HD)
│   ├── render_sign_hook.py        # Blender render of the secret message sign's eye (HD)
│   ├── render_tornado_debris.py   # Blender renders of Bermuda's tornado debris frames (HD)
│   └── upscale_hd_assets.py       # Offline Real-ESRGAN upscaler for HD bitmaps
├── tools/
│   └── projectorrays-0.2.0.exe    # Shockwave/Director decompiler used for script dumps
└── web/                           # TypeScript + Vite + WebGL2 + WebAudio application
    ├── index.html
    ├── vite.config.ts             # Serves ../extracted/*/assets during dev & preview
    ├── public/                    # PWA manifest, service worker, app icons and music
    └── src/
        ├── main.ts                # Browser entry point and animation loop
        ├── GameShell.ts           # Game loading, screens, and what each setting does
        ├── ui/                    # In-game settings and first setup, split title, Title Selection button, pause menu, music prefs, touch controls, resizer, screen fit
        ├── debug/                 # Input & 2.5D quad stage inspection views
        ├── engine/
        │   ├── InputManager.ts    # Unified keyboard/mouse, gamepad and virtual touch input
        │   ├── assets/            # Manifest, score, map and texture loader
        │   ├── audio/             # Multi-channel WebAudio SoundEngine
        │   ├── input/             # Device-specific input providers
        │   ├── render/            # WebGL2 renderer, quad math, HD HUD and text layout
        │   └── runtime/           # MovieRuntime, globals, saves and level unlock
        └── games/
            ├── registry.ts        # Behavior registry wiring for both games
            ├── shared/            # Shared behaviors (copter, ocean, hazards, bosses)
            └── bermuda/           # Bermuda Triangle-specific behaviors and bosses
```

---

## 🗺️ Roadmap

<details>
<summary><strong>Click to see the roadmap</strong></summary>

- [x] Both campaigns fully playable, with 100% behavior registry coverage.
- [x] Faithful WebGL2 renderer with Director ink modes and 2.5D quad warping.
- [x] HD HUD and Real-ESRGAN HD graphics, switchable live.
- [x] Styled Director text decoded from XMED data.
- [x] Keyboard, mouse, gamepad and touch input with Simplified and Pro flight models.
- [x] Save games with export/import and a level unlock toggle.
- [x] Split start screen and in-player game switching.
- [x] Gamepad-navigable level menus.
- [x] Pause menu and a new looping menu theme.
- [x] Installable PWA with offline play.
- [x] Resizable desktop window and 16:9 widescreen view.
- [x] Medals, mission debrief and a finale for each game.
- [x] CI with automatic GitHub Pages deploy.
- [ ] 3D remake: [RescueBlade 3D](https://github.com/lcp97/rescueblade-3d), in development.

</details>

---

## 🧪 Tests and Code Quality

Every push and pull request runs the same checks as CI:

```bash
cd web
npm run typecheck   # 1. Strict TypeScript type-check
npm test            # 2. Vitest: unit tests + headless smoke tests across all levels
npm run build       # 3. Production build

# 4. Asset extractor tests (from the repository root, needs Pillow)
python -m unittest discover -s scripts
```

---

## 🤝 Contributing

Bug reports, fidelity fixes and code contributions are welcome! To propose a change:

1. Fork the repository and create a branch from `main`:
   ```bash
   git checkout -b fix/my-change
   ```
2. Make your changes in [`web/src/`](web/src) (or [`scripts/`](scripts) for the asset extractor).
3. Check that typecheck, tests and build pass:
   ```bash
   cd web && npm run typecheck && npm test && npm run build
   ```
4. If you touch game behaviors, make sure [`registry.test.ts`](web/src/games/__tests__/registry.test.ts) and [`gameplaySmoke.test.ts`](web/src/games/__tests__/gameplaySmoke.test.ts) pass for every level of both games.
5. Open a **Pull Request** describing the context and what changed.

🐞 **Found a bug?** [Open an issue](https://github.com/AlessandroBerrone/rescueblade-recomp/issues) with your browser, device, the game (`rescueblade` or `bermuda`), the level and the steps to reproduce.

---

## 📄 Licensing

The code of **RescueBlade Recomp** is released under the [MIT licence](LICENSE). The licence covers the code only, not the images, the audio or the original games: see [NOTICE.md](NOTICE.md).

This is an **unofficial** fan project. The original Shockwave game binaries and assets under [`dcr/`](dcr), [`dir/`](dir) and [`extracted/`](extracted) remain the intellectual property of their respective copyright holders. The bundled Saira Extra Condensed font is licensed under the [SIL OFL 1.1](web/src/assets/fonts/OFL-SairaExtraCondensed.txt).

---

## 👥 Maintainers and Contributors

- **Maintainer**: Alessandro Berrone ([@AlessandroBerrone](https://github.com/AlessandroBerrone))
- **Contributor**: [@lcp97](https://github.com/lcp97): HD HUD cleanup and animated sea, mobile support (touch controls and phone layout), launch page with level select, save games with export/import, gray horizon block fix, fidelity fixes against the original Lingo, styled Director text, CI and the GitHub Pages build.

### Where to Find Things
- Engine runtime & Director types: [`DirectorTypes.ts`](web/src/engine/runtime/DirectorTypes.ts) and [`MovieRuntime.ts`](web/src/engine/runtime/MovieRuntime.ts)
- Headless test suites: [`web/src/games/__tests__/`](web/src/games/__tests__) and [`web/src/engine/__tests__/`](web/src/engine/__tests__)
- Debug views: [`InputDebugView.ts`](web/src/debug/InputDebugView.ts) and [`StageQuadDemoView.ts`](web/src/debug/StageQuadDemoView.ts)

---

## 🙏 Acknowledgements

- To the original creators of **RescueBlade** and **RescueBlade: Bermuda Triangle**.
- To the [**ProjectorRays**](https://github.com/ProjectorRays/ProjectorRays) project, which made decompiling the Director movies possible.
- To **CadNav** for the [SA365 Dolphin USCG model](https://www.cadnav.com/3d-models/model-35917.html) (non-commercial licence; not included in the repository) used for the HD helicopter renders.
- To [**Real-ESRGAN**](https://github.com/xinntao/Real-ESRGAN) for the HD upscaling model, and to the **Saira** font authors.
- To the open-source tools the project is built on: **TypeScript**, **Vite**, **Vitest** and **Pillow**.

---

<div align="center">
  <sub>Made with ❤️ by <a href="https://github.com/AlessandroBerrone">Alessandro Berrone</a> to keep a little piece of Shockwave history flying 🚁</sub>
</div>
