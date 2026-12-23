import fs from 'node:fs';
import { afterEach, describe, expect, it, vi } from 'vitest';
import cleanSounds from '../cleanSounds.json';
import { levelMusic, MENU_MUSIC } from '../musicTracks.ts';
import { leadingSilenceSec, SoundEngine, type AudioContextLike } from '../SoundEngine.ts';

function makeMockAudioContext() {
  let currentTime = 0;
  const started: { offset: number; loop: boolean; stopped: boolean; buffer: AudioBuffer | null }[] = [];
  const masterGain = { gain: { value: 1 }, connect: () => {} } as unknown as GainNode;

  const ctx: AudioContextLike = {
    state: 'running',
    get currentTime() {
      return currentTime;
    },
    destination: {} as AudioNode,
    resume: async () => {},
    decodeAudioData: async () => ({ duration: 1 } as AudioBuffer),
    createGain: () => masterGain,
    createBufferSource: () => {
      const rec = { offset: 0, loop: false, stopped: false, buffer: null as AudioBuffer | null };
      started.push(rec);
      return {
        set buffer(b: AudioBuffer | null) {
          rec.buffer = b;
        },
        get buffer() {
          return rec.buffer;
        },
        set loop(v: boolean) {
          rec.loop = v;
        },
        get loop() {
          return rec.loop;
        },
        onended: null,
        connect: () => {},
        disconnect: () => {},
        start: (_when?: number, offset = 0) => {
          rec.offset = offset;
        },
        stop: () => {
          rec.stopped = true;
        },
      } as unknown as AudioBufferSourceNode;
    },
    close: async () => {},
  };

  return {
    ctx,
    started,
    advanceTime: (dt: number) => {
      currentTime += dt;
    },
  };
}

describe('SoundEngine', () => {
  it('handles puppetSound, soundBusy, and puppetSound(ch, 0) stop', () => {
    const mock = makeMockAudioContext();
    const snd = new SoundEngine(() => mock.ctx);
    snd.registerBuffer(8, 'getPOints', { duration: 1.5 } as AudioBuffer, false);
    snd.registerBuffer(7, 'copterengine', { duration: 2.0 } as AudioBuffer, true);

    expect(snd.soundBusy(3)).toBe(false);
    snd.puppetSound(3, 8);
    expect(snd.soundBusy(3)).toBe(true);

    mock.advanceTime(1.6);
    expect(snd.soundBusy(3)).toBe(false);

    snd.puppetSound(1, 7);
    mock.advanceTime(10);
    expect(snd.soundBusy(1)).toBe(true); // looping remains busy

    snd.puppetSound(1, 0);
    expect(snd.soundBusy(1)).toBe(false);
  });

  it('pauses and resumes from saved offset', () => {
    const mock = makeMockAudioContext();
    const snd = new SoundEngine(() => mock.ctx);
    snd.registerBuffer(7, 'copterengine', { duration: 2.0 } as AudioBuffer, true);

    snd.puppetSound(1, 7);
    mock.advanceTime(1.25);
    snd.pause(1);
    expect(snd.soundBusy(1)).toBe(false);
    expect(mock.started[0].stopped).toBe(true);

    snd.play(1);
    expect(snd.soundBusy(1)).toBe(true);
    expect(mock.started[1].offset).toBeCloseTo(1.25, 5);
  });
});

function fakeBuffer(samples: number[], sampleRate = 10): AudioBuffer {
  const data = Float32Array.from(samples);
  return {
    length: data.length,
    sampleRate,
    numberOfChannels: 1,
    duration: data.length / sampleRate,
    getChannelData: () => data,
  } as unknown as AudioBuffer;
}

describe('sound overrides (the AW139 engine loop)', () => {
  it('plays the override for the member, switches a running loop at once and goes back', async () => {
    const mock = makeMockAudioContext();
    const aw139 = { duration: 2.0 } as AudioBuffer;
    mock.ctx.decodeAudioData = async () => aw139;
    globalThis.fetch = (async () => ({ ok: true, arrayBuffer: async () => new ArrayBuffer(0) })) as unknown as typeof fetch;
    const snd = new SoundEngine(() => mock.ctx);
    const original = { duration: 2.2 } as AudioBuffer;
    snd.registerBuffer(7, 'copterengine', original, true);

    snd.puppetSound(1, 7);
    expect(mock.started.at(-1)!.buffer).toBe(original);

    await snd.setSoundOverride(7, 'aw139-rotor.wav', true);
    expect(mock.started.at(-2)!.stopped).toBe(true);
    expect(mock.started.at(-1)!.buffer).toBe(aw139);
    expect(mock.started.at(-1)!.loop).toBe(true);
    expect(snd.getChannelMember(1)).toBe(7);

    // Kept when a game's own sounds are (re)loaded, and used by the next level start.
    await snd.loadGameSounds('rescueblade', { members: [] } as never);
    snd.registerBuffer(7, 'copterengine', original, true);
    snd.puppetSound(1, 7);
    expect(mock.started.at(-1)!.buffer).toBe(aw139);

    // Paused (pause menu), back to the HH-65, resumed: the original loop.
    snd.pause(1);
    await snd.setSoundOverride(7, null, true);
    snd.play(1);
    expect(mock.started.at(-1)!.buffer).toBe(original);
  });

  it('ignores a slow load that a later choice overtook', async () => {
    const mock = makeMockAudioContext();
    let release!: () => void;
    const gate = new Promise<void>((r) => { release = r; });
    mock.ctx.decodeAudioData = async () => { await gate; return { duration: 2 } as AudioBuffer; };
    globalThis.fetch = (async () => ({ ok: true, arrayBuffer: async () => new ArrayBuffer(0) })) as unknown as typeof fetch;
    const snd = new SoundEngine(() => mock.ctx);
    const original = { duration: 2.2 } as AudioBuffer;
    snd.registerBuffer(7, 'copterengine', original, true);

    const slow = snd.setSoundOverride(7, 'aw139-rotor.wav', true);
    await snd.setSoundOverride(7, null, true);
    release();
    await slow;
    snd.puppetSound(1, 7);
    expect(mock.started.at(-1)!.buffer).toBe(original);
  });
});

describe('ambient voices (the yellow helicopters)', () => {
  it('starts once loaded, keeps playing while refreshed and fades out when left', async () => {
    const mock = makeMockAudioContext();
    const rotor = { duration: 2.0 } as AudioBuffer;
    mock.ctx.decodeAudioData = async () => rotor;
    globalThis.fetch = (async () => ({ ok: true, arrayBuffer: async () => new ArrayBuffer(0) })) as unknown as typeof fetch;
    const snd = new SoundEngine(() => mock.ctx);
    await snd.unlock();
    const level = {};
    const other = {};

    snd.setAmbient(level, 'yellow-12', 'seaking.wav', 0.5, -0.3); // first call only loads it
    expect(snd.ambientCount()).toBe(0);
    await new Promise((r) => setTimeout(r, 0));

    snd.setAmbient(level, 'yellow-12', 'seaking.wav', 0.5, -0.3);
    expect(snd.ambientCount()).toBe(1);
    const voice = mock.started.at(-1)!;
    expect(voice.buffer).toBe(rotor);
    expect(voice.loop).toBe(true);

    snd.endAmbientFrame(other); // another runtime's frame leaves it alone
    snd.endAmbientFrame(level);
    snd.setAmbient(level, 'yellow-12', 'seaking.wav', 0.6, 0);
    snd.endAmbientFrame(level);
    expect(snd.ambientCount()).toBe(1);
    expect(mock.started.length).toBe(1); // same voice, not restarted

    snd.endAmbientFrame(level); // not refreshed (paused, hit, gone): fades out
    expect(snd.ambientCount()).toBe(0);
    expect(voice.stopped).toBe(true);

    snd.setAmbient(level, 'yellow-12', 'seaking.wav', 0, 0); // silent: nothing starts
    expect(snd.ambientCount()).toBe(0);
    snd.setAmbient(level, 'yellow-12', 'seaking.wav', 0.4, 0);
    snd.stopAll();
    expect(snd.ambientCount()).toBe(0);
  });
});

describe('sound levels', () => {
  it('plays the flames lower, and the next sound on that channel at full level', () => {
    const mock = makeMockAudioContext();
    const gains: { gain: { value: number } }[] = [];
    mock.ctx.createGain = () => {
      const node = { gain: { value: 1 }, connect: () => {} };
      gains.push(node);
      return node as unknown as GainNode;
    };
    const snd = new SoundEngine(() => mock.ctx);
    snd.registerBuffer(14, 'flames', { duration: 2 } as AudioBuffer, true);
    snd.registerBuffer(12, 'copter', { duration: 1 } as AudioBuffer, false);
    snd.puppetSound(2, 14);
    expect(gains.at(-1)!.gain.value).toBeCloseTo(0.35);
    snd.puppetSound(2, 12);
    expect(gains.at(-1)!.gain.value).toBe(1);
  });
});

describe('music', () => {
  it('skips leading decoder silence', () => {
    expect(leadingSilenceSec(fakeBuffer([0, 0, 0.0001, 0.5, 0.2], 100))).toBeCloseTo(0.03);
    expect(leadingSilenceSec(fakeBuffer([0.4, 0]))).toBe(0);
  });

  it('loops one bar-exact length, survives stopAll and stops when the menus are left', async () => {
    const mock = makeMockAudioContext();
    const buf = fakeBuffer([0, 0.5, 0.5, 0.5, 0.5, 0.5, 0.5]);
    mock.ctx.decodeAudioData = async () => buf;
    globalThis.fetch = (async () => ({ ok: true, arrayBuffer: async () => new ArrayBuffer(0) })) as unknown as typeof fetch;
    const snd = new SoundEngine(() => mock.ctx);
    const theme = { url: 'theme.mp3', loopSec: 0.5 };
    snd.setMusic(theme);
    await snd.loadMusic(theme);
    expect(snd.isMusicPlaying()).toBe(true);
    const rec = mock.started.at(-1)!;
    expect(rec.loop).toBe(true);
    expect(rec.offset).toBeCloseTo(0.1);

    snd.stopAll();
    expect(snd.isMusicPlaying()).toBe(true);

    snd.setMusic(null);
    expect(snd.isMusicPlaying()).toBe(false);
    expect(rec.stopped).toBe(true);
  });

  it('changes track and keeps only the last two loaded', async () => {
    const mock = makeMockAudioContext();
    mock.ctx.decodeAudioData = async () => fakeBuffer([0.5, 0.5, 0.5, 0.5, 0.5, 0.5]);
    const urls: string[] = [];
    vi.stubGlobal('fetch', async (url: string) => {
      urls.push(url);
      return { ok: true, arrayBuffer: async () => new ArrayBuffer(0) };
    });
    const snd = new SoundEngine(() => mock.ctx);
    const play = async (url: string) => {
      const track = { url, loopSec: 0.5 };
      snd.setMusic(track);
      await snd.loadMusic(track);
    };
    await play('menu');
    await play('fire');
    expect(mock.started.map((r) => r.stopped)).toEqual([true, false]);
    await play('menu');
    expect(urls).toEqual(['menu', 'fire']);
    await play('sea');
    await play('fire');
    expect(urls).toEqual(['menu', 'fire', 'sea', 'fire']);
    vi.unstubAllGlobals();
  });

  it('does not start a track that is no longer wanted once it has loaded', async () => {
    const mock = makeMockAudioContext();
    mock.ctx.decodeAudioData = async () => fakeBuffer([0.5, 0.5]);
    vi.stubGlobal('fetch', async () => ({ ok: true, arrayBuffer: async () => new ArrayBuffer(0) }));
    const snd = new SoundEngine(() => mock.ctx);
    const track = { url: 'sea', loopSec: 0.1 };
    snd.setMusic(track);
    snd.setMusic(null);
    await snd.loadMusic(track);
    expect(mock.started).toHaveLength(0);
    vi.unstubAllGlobals();
  });
});

describe('levelMusic', () => {
  it('gives each mission its own track, long enough for its loop', () => {
    const tracks = [
      ...[1, 2, 3, 4, 5, 6, 7, 8, 9].map((n) => levelMusic('rescueblade', `Level${n}`)!),
      ...[1, 2, 3, 4].map((n) => levelMusic('bermuda', `Level${n}`)!),
    ];
    expect(new Set(tracks.map((t) => t.url)).size).toBe(13);
    for (const t of tracks) {
      // 160 kbit/s: the size of the file tells how long it plays.
      const seconds = fs.statSync(`public${t.url}`).size / 20000;
      expect(seconds - t.loopSec, t.url).toBeGreaterThan(0.2);
      expect(seconds - t.loopSec, t.url).toBeLessThan(0.5);
    }
    expect(levelMusic('rescueblade', 'MissionDebriefScreen')).toBeNull();
    // Louder than the menu theme, to be heard over the engine.
    expect(levelMusic('bermuda', 'Level1')!.gain).toBeGreaterThan(MENU_MUSIC.gain!);
  });
});

describe('SoundEngine in the background', () => {
  it('suspends the audio context while hidden and resumes it when visible', async () => {
    const calls: string[] = [];
    let state: AudioContextState = 'running';
    const mock = makeMockAudioContext();
    const ctx = Object.defineProperties(Object.assign({}, mock.ctx), {
      state: { get: () => state },
    }) as AudioContextLike;
    Object.assign(ctx, {
      suspend: async () => {
        calls.push('suspend');
        state = 'suspended';
      },
      resume: async () => {
        calls.push('resume');
        state = 'running';
      },
    });
    const snd = new SoundEngine(() => ctx);
    snd.registerBuffer(8, 'getPOints', { duration: 1.5 } as AudioBuffer, false);
    await snd.unlock();

    snd.setBackground(true);
    await Promise.resolve();
    expect(calls).toEqual(['suspend']);
    // A sound the game starts while hidden must not wake the context up.
    snd.puppetSound(3, 8);
    await snd.unlock();
    expect(calls).toEqual(['suspend']);

    snd.setBackground(false);
    await Promise.resolve();
    expect(calls).toEqual(['suspend', 'resume']);
  });
});

describe('restored game sounds', () => {
  const manifest = {
    members: [
      { type: 6, member: 8, name: 'getPOints', file: 'sounds/5_008__getPOints.wav', sound: { loop: false } },
      { type: 6, member: 7, name: 'copterengine', file: 'sounds/5_007__copterengine.wav', sound: { loop: true } },
    ],
  } as never;

  afterEach(() => vi.unstubAllGlobals());

  function stubFetch(missing: (url: string) => boolean): string[] {
    const urls: string[] = [];
    vi.stubGlobal('fetch', async (url: string) => {
      urls.push(url);
      return { ok: !missing(url), status: missing(url) ? 404 : 200, arrayBuffer: async () => new ArrayBuffer(0) };
    });
    return urls;
  }

  it('loads the restored file, and the original where there is none', async () => {
    const urls = stubFetch(() => false);
    await new SoundEngine(() => makeMockAudioContext().ctx).loadGameSounds('rescueblade', manifest);
    expect(urls.sort()).toEqual([
      '/assets/rescueblade/sounds/5_007__copterengine.wav',
      `/audio/clean/${cleanSounds.rescueblade['8']}`,
    ]);
  });

  it('falls back to the original when the restored file does not load', async () => {
    const urls = stubFetch((u) => u.includes('/clean/'));
    const mock = makeMockAudioContext();
    const snd = new SoundEngine(() => mock.ctx);
    await snd.loadGameSounds('bermuda', manifest);
    expect(urls).toContain('/assets/bermuda/sounds/5_008__getPOints.wav');
    snd.puppetSound(3, 8);
    expect(mock.started).toHaveLength(1);
  });

  it('has a file for every sound of both games except the replaced engine loop', () => {
    for (const game of ['rescueblade', 'bermuda'] as const) {
      const root = new URL('../../../../../', import.meta.url);
      const m = JSON.parse(fs.readFileSync(new URL(`extracted/${game}/assets/manifest.json`, root), 'utf8'));
      const members = m.members.filter((e: { type: number; file?: string }) => e.type === 6 && e.file);
      const files: Record<string, string> = cleanSounds[game];
      for (const { member } of members) {
        if (member === 7) continue;
        expect(fs.existsSync(new URL(`web/public/audio/clean/${files[member]}`, root)), `${game} ${member}`).toBe(true);
      }
    }
  });
});
