import { describe, expect, it } from 'vitest';
import { leadingSilenceSec, SoundEngine, type AudioContextLike } from '../SoundEngine.ts';

function makeMockAudioContext() {
  let currentTime = 0;
  const started: { offset: number; loop: boolean; stopped: boolean }[] = [];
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
      const rec = { offset: 0, loop: false, stopped: false };
      started.push(rec);
      return {
        buffer: null,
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

describe('menu music', () => {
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
    snd.setMusicPlaying(true);
    await snd.loadMusic('theme.mp3', 0.5);
    expect(snd.isMusicPlaying()).toBe(true);
    const rec = mock.started.at(-1)!;
    expect(rec.loop).toBe(true);
    expect(rec.offset).toBeCloseTo(0.1);

    snd.stopAll();
    expect(snd.isMusicPlaying()).toBe(true);

    snd.setMusicPlaying(false);
    expect(snd.isMusicPlaying()).toBe(false);
    expect(rec.stopped).toBe(true);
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
