import type { GameId, GameManifest } from '../assets/AssetLoader.ts';
import cleanSounds from './cleanSounds.json';
import { MENU_GAIN, type MusicTrack } from './musicTracks.ts';

export interface SoundAsset {
  readonly member: number;
  readonly name: string;
  readonly buffer: AudioBuffer;
  readonly loop: boolean;
}

interface ChannelState {
  member: number;
  source: AudioBufferSourceNode | null;
  gain: GainNode;
  playing: boolean;
  paused: boolean;
  loop: boolean;
  startTime: number;
  offsetSec: number;
  durationSec: number;
}

export interface AudioContextLike {
  readonly state: AudioContextState;
  readonly currentTime: number;
  readonly destination: AudioNode;
  resume(): Promise<void>;
  suspend?(): Promise<void>;
  decodeAudioData(audioData: ArrayBuffer): Promise<AudioBuffer>;
  createBufferSource(): AudioBufferSourceNode;
  createGain(): GainNode;
  createStereoPanner?(): StereoPannerNode;
  close(): Promise<void>;
}

/** A looping sound placed in the scene (e.g. a passing helicopter), kept alive frame by frame. */
interface AmbientVoice {
  readonly owner: object;
  readonly source: AudioBufferSourceNode;
  readonly gain: GainNode;
  readonly panner: StereoPannerNode | null;
  touched: boolean;
}

/** Restored version of each game's sounds, by cast member (scripts/clean_sounds.py). */
const CLEAN_SOUNDS: Record<GameId, Record<string, string>> = cleanSounds;

/**
 * Level of the sounds that are too loud as recorded, by cast member (the same in both games).
 * 14, the flames: a loop 10 dB over the helicopter's engine, for as long as a fire is in view.
 */
const MEMBER_GAIN: Record<number, number | undefined> = { 14: 0.35 };

/** How fast an ambient voice follows its volume and pan, and fades out when it is left. */
const AMBIENT_SMOOTH_SEC = 0.06;
const AMBIENT_FADE_SEC = 0.25;

function glide(param: AudioParam, value: number, now: number, timeConst: number): void {
  if (typeof param.setTargetAtTime === 'function') param.setTargetAtTime(value, now, timeConst);
  else param.value = value;
}

export class SoundEngine {
  private ctx: AudioContextLike | null = null;
  private masterGain: GainNode | null = null;
  private readonly channels = new Map<number, ChannelState>();
  private soundsTurn = 0;
  private readonly buffers = new Map<number, SoundAsset>();
  /** Sounds that stand in for a cast member (e.g. the AW139's own engine loop); kept across games. */
  private readonly overrides = new Map<number, SoundAsset>();
  private readonly overrideLoads = new Map<string, Promise<AudioBuffer | null>>();
  /** Buffers from overrideLoads that have finished decoding, for use within a frame. */
  private readonly urlBuffers = new Map<string, AudioBuffer>();
  private readonly ambient = new Map<string, AmbientVoice>();
  private readonly overrideWanted = new Map<number, string | null>();
  private readonly createCtx: () => AudioContextLike;
  private masterVolume = 0.8;
  private muted = false;
  /** The track that should be playing, and the ones loaded (or loading), by address. */
  private music: MusicTrack | null = null;
  private lastMusicUrl: string | null = null;
  private readonly musicLoads = new Map<string, Promise<AudioBuffer | null>>();
  private musicSource: AudioBufferSourceNode | null = null;
  private musicGain: GainNode | null = null;
  private musicVolume = 1;
  /** The page is hidden (app sent to the background): keep every sound silent. */
  private backgrounded = false;

  constructor(createContext?: () => AudioContextLike) {
    this.createCtx =
      createContext ??
      (() => {
        const Ctor =
          window.AudioContext ||
          (window as unknown as { webkitAudioContext: typeof AudioContext }).webkitAudioContext;
        return new Ctor();
      });
  }

  private ensureContext(): AudioContextLike | null {
    if (!this.ctx) {
      if (typeof window === 'undefined' && !this.createCtx) return null;
      try {
        this.ctx = this.createCtx();
        this.masterGain = this.ctx.createGain();
        this.masterGain.gain.value = this.muted ? 0 : this.masterVolume;
        this.masterGain.connect(this.ctx.destination);
      } catch {
        return null;
      }
    }
    return this.ctx;
  }

  public async unlock(): Promise<void> {
    const ctx = this.ensureContext();
    if (ctx && ctx.state === 'suspended' && !this.backgrounded) {
      await ctx.resume();
    }
  }

  /**
   * Hidden page (home button, another app, screen off): suspend the whole audio context,
   * so music and effects stop with the picture; visible again: carry on where they were.
   */
  public setBackground(hidden: boolean): void {
    this.backgrounded = hidden;
    const ctx = this.ctx;
    if (!ctx) return;
    if (hidden) void ctx.suspend?.().catch(() => {});
    else if (ctx.state === 'suspended') void ctx.resume().catch(() => {});
  }

  public setMasterVolume(vol: number): void {
    this.masterVolume = Math.max(0, Math.min(1, vol));
    if (this.masterGain) {
      this.masterGain.gain.value = this.muted ? 0 : this.masterVolume;
    }
  }

  public getMasterVolume(): number {
    return this.masterVolume;
  }

  public setMuted(muted: boolean): void {
    this.muted = muted;
    if (this.masterGain) {
      this.masterGain.gain.value = this.muted ? 0 : this.masterVolume;
    }
  }

  public isMuted(): boolean {
    return this.muted;
  }

  public registerBuffer(member: number, name: string, buffer: AudioBuffer, loop: boolean): void {
    this.buffers.set(member, { member, name, buffer, loop });
  }

  /**
   * Plays the sound at `url` wherever the game asks for cast member `member` (null: the
   * original again). A looping channel already playing that member switches at once; a
   * paused one picks it up when it resumes.
   */
  public async setSoundOverride(member: number, url: string | null, loop: boolean): Promise<void> {
    this.overrideWanted.set(member, url);
    let buffer: AudioBuffer | null = null;
    if (url) {
      buffer = await this.loadOverrideBuffer(url);
      if (this.overrideWanted.get(member) !== url) return; // a later choice won
    }
    if (buffer) this.overrides.set(member, { member, name: url ?? '', buffer, loop });
    else this.overrides.delete(member);
    for (const st of this.channels.values()) {
      if (st.member !== member || !st.loop || !st.playing || st.paused) continue;
      const asset = this.asset(member);
      if (asset) this.startChannelNode(st, asset, 0);
    }
  }

  private loadOverrideBuffer(url: string): Promise<AudioBuffer | null> {
    let pending = this.overrideLoads.get(url);
    if (!pending) {
      const ctx = this.ensureContext();
      if (!ctx) return Promise.resolve(null);
      pending = fetch(url)
        .then((r) => {
          if (!r.ok) throw new Error(`HTTP ${r.status}`);
          return r.arrayBuffer();
        })
        .then((ab) => ctx.decodeAudioData(ab))
        .then((buf) => {
          this.urlBuffers.set(url, buf);
          return buf;
        })
        .catch(() => null);
      this.overrideLoads.set(url, pending);
    }
    return pending;
  }

  /**
   * Keeps the looping sound `key` playing this frame at `volume` (0..1) and `pan` (-1 left ..
   * 1 right), loading `url` on first use. A voice its owner does not refresh in a frame fades
   * out at that owner's endAmbientFrame, so a paused game or a level left falls silent.
   */
  public setAmbient(owner: object, key: string, url: string, volume: number, pan: number): void {
    const ctx = this.ctx;
    if (!ctx || !this.masterGain || volume <= 0.001) return;
    let voice = this.ambient.get(key);
    if (!voice) {
      const buffer = this.urlBuffers.get(url);
      if (!buffer) {
        void this.loadOverrideBuffer(url);
        return;
      }
      const source = ctx.createBufferSource();
      source.buffer = buffer;
      source.loop = true;
      const gain = ctx.createGain();
      gain.gain.value = 0;
      const panner = ctx.createStereoPanner ? ctx.createStereoPanner() : null;
      source.connect(gain);
      if (panner) {
        gain.connect(panner);
        panner.connect(this.masterGain);
      } else {
        gain.connect(this.masterGain);
      }
      source.start(0, Math.random() * (buffer.duration || 0));
      voice = { owner, source, gain, panner, touched: false };
      this.ambient.set(key, voice);
    }
    voice.touched = true;
    glide(voice.gain.gain, Math.min(1, volume), ctx.currentTime, AMBIENT_SMOOTH_SEC);
    if (voice.panner) glide(voice.panner.pan, Math.max(-1, Math.min(1, pan)), ctx.currentTime, AMBIENT_SMOOTH_SEC);
  }

  /** Ends a frame for `owner`: its voices not refreshed in it fade out and stop. */
  public endAmbientFrame(owner: object): void {
    for (const [key, voice] of this.ambient) {
      if (voice.owner !== owner) continue;
      if (voice.touched) voice.touched = false;
      else this.dropAmbient(key, voice, AMBIENT_FADE_SEC);
    }
  }

  public ambientCount(): number {
    return this.ambient.size;
  }

  private dropAmbient(key: string, voice: AmbientVoice, fadeSec: number): void {
    this.ambient.delete(key);
    const now = this.ctx?.currentTime ?? 0;
    glide(voice.gain.gain, 0, now, fadeSec / 4);
    try {
      voice.source.stop(now + fadeSec);
    } catch {
      // already stopped
    }
    voice.source.onended = () => {
      voice.source.disconnect();
      voice.gain.disconnect();
      voice.panner?.disconnect();
    };
  }

  private asset(member: number): SoundAsset | undefined {
    return this.overrides.get(member) ?? this.buffers.get(member);
  }

  public async loadGameSounds(gameId: GameId, manifest: GameManifest): Promise<void> {
    this.stopAll();
    this.buffers.clear();
    // Sounds load behind the menus: if the player changes game meanwhile, the late ones are dropped.
    const turn = ++this.soundsTurn;
    const ctx = this.ensureContext();
    if (!ctx) return;

    const base = `${import.meta.env.BASE_URL}assets/${gameId}`;
    const tasks: Promise<void>[] = [];
    for (const m of manifest.members) {
      if (m.type === 6 && m.file) {
        const loop = Boolean(m.sound?.loop);
        tasks.push(
          this.fetchGameSound(ctx, gameId, m.member, `${base}/${m.file}`)
            .then((buf) => {
              if (turn === this.soundsTurn) this.registerBuffer(m.member, m.name, buf, loop);
            })
            .catch(() => {})
        );
      }
    }
    await Promise.all(tasks);
  }

  /** The restored sound if there is one, else (or if it does not load) the extracted original. */
  private async fetchGameSound(
    ctx: AudioContextLike,
    gameId: GameId,
    member: number,
    originalUrl: string
  ): Promise<AudioBuffer> {
    const load = async (url: string): Promise<AudioBuffer> => {
      const r = await fetch(url);
      if (!r.ok) throw new Error(`HTTP ${r.status}`);
      return ctx.decodeAudioData(await r.arrayBuffer());
    };
    const clean = CLEAN_SOUNDS[gameId][member];
    if (clean) {
      try {
        return await load(`${import.meta.env.BASE_URL}audio/clean/${clean}`);
      } catch {
        // fall through to the original
      }
    }
    return load(originalUrl);
  }

  /**
   * Background music, apart from the Director sound channels: stopAll() leaves it alone,
   * and it goes through the master gain, so Audio ON/OFF and the volume apply to it too.
   * Loads a track ahead of setMusic; does nothing if it is loaded already.
   */
  public loadMusic(track: MusicTrack): Promise<AudioBuffer | null> {
    const loaded = this.musicLoads.get(track.url);
    if (loaded) return loaded;
    const ctx = this.ensureContext();
    if (!ctx) return Promise.resolve(null);
    const load = fetch(track.url)
      .then((r) => {
        if (!r.ok) throw new Error(`HTTP ${r.status}`);
        return r.arrayBuffer();
      })
      .then((ab) => ctx.decodeAudioData(ab))
      .catch(() => {
        this.musicLoads.delete(track.url); // try again the next time it is asked for
        return null;
      });
    this.musicLoads.set(track.url, load);
    return load;
  }

  /** Plays `track` in a loop, fading out any other; a track already playing carries on. Null: silence. */
  public setMusic(track: MusicTrack | null): void {
    if (track?.url === this.music?.url) return;
    const previous = this.music;
    this.music = track;
    this.fadeOutMusic();
    if (!track) return;
    // A decoded track takes some 30 MB: keep only this one and the one before (menu and level).
    if (previous) this.lastMusicUrl = previous.url;
    for (const url of this.musicLoads.keys()) {
      if (url !== track.url && url !== this.lastMusicUrl) this.musicLoads.delete(url);
    }
    void this.loadMusic(track).then((buf) => {
      if (buf && this.music === track) this.startMusicNode(buf, track);
    });
  }

  /** Music volume 0..1, on top of the master volume. Applies at once to the playing track. */
  public setMusicVolume(vol: number): void {
    this.musicVolume = Math.max(0, Math.min(1, vol));
    if (this.musicGain && this.ctx) {
      this.musicGain.gain.setValueAtTime((this.music?.gain ?? MENU_GAIN) * this.musicVolume, this.ctx.currentTime);
    }
  }

  public getMusicVolume(): number {
    return this.musicVolume;
  }

  public isMusicPlaying(): boolean {
    return this.musicSource !== null;
  }

  private startMusicNode(buf: AudioBuffer, track: MusicTrack): void {
    const ctx = this.ensureContext();
    if (!ctx || !this.masterGain || this.musicSource) return;
    const gain = ctx.createGain();
    gain.gain.value = (track.gain ?? MENU_GAIN) * this.musicVolume;
    gain.connect(this.masterGain);
    const src = ctx.createBufferSource();
    src.buffer = buf;
    src.loop = true;
    const start = leadingSilenceSec(buf); // encoder padding (MP3)
    src.loopStart = start;
    src.loopEnd = Math.min(buf.duration, start + track.loopSec);
    src.connect(gain);
    src.start(0, start);
    this.musicSource = src;
    this.musicGain = gain;
  }

  private fadeOutMusic(): void {
    const src = this.musicSource;
    const gain = this.musicGain;
    this.musicSource = null;
    this.musicGain = null;
    if (!src || !gain || !this.ctx) return;
    const now = this.ctx.currentTime;
    try {
      gain.gain.setValueAtTime(gain.gain.value, now);
      gain.gain.linearRampToValueAtTime(0, now + MUSIC_FADE_SEC);
      src.stop(now + MUSIC_FADE_SEC);
    } catch {
      try { src.stop(); } catch { /* already stopped */ }
    }
    src.onended = () => {
      src.disconnect();
      gain.disconnect();
    };
  }

  private getOrCreateChannel(channel: number): ChannelState | null {
    const ctx = this.ensureContext();
    if (!ctx || !this.masterGain) return null;
    let st = this.channels.get(channel);
    if (!st) {
      const gain = ctx.createGain();
      gain.connect(this.masterGain);
      st = {
        member: 0,
        source: null,
        gain,
        playing: false,
        paused: false,
        loop: false,
        startTime: 0,
        offsetSec: 0,
        durationSec: 0,
      };
      this.channels.set(channel, st);
    }
    return st;
  }

  private startChannelNode(st: ChannelState, asset: SoundAsset, offsetSec: number): void {
    const ctx = this.ensureContext();
    if (!ctx) return;

    if (st.source) {
      try {
        st.source.onended = null;
        st.source.stop();
        st.source.disconnect();
      } catch {
        // already stopped
      }
      st.source = null;
    }

    const src = ctx.createBufferSource();
    src.buffer = asset.buffer;
    src.loop = asset.loop;
    src.connect(st.gain);
    st.gain.gain.value = MEMBER_GAIN[asset.member] ?? 1;

    const dur = asset.buffer.duration || 0;
    const safeOffset = asset.loop && dur > 0 ? offsetSec % dur : Math.min(offsetSec, dur);
    st.member = asset.member;
    st.source = src;
    st.playing = true;
    st.paused = false;
    st.loop = asset.loop;
    st.startTime = ctx.currentTime - safeOffset;
    st.offsetSec = safeOffset;
    st.durationSec = dur;

    src.onended = () => {
      if (st.source === src && !st.paused && !st.loop) {
        st.playing = false;
        st.source = null;
        st.offsetSec = 0;
      }
    };
    src.start(0, safeOffset);
  }

  /** Director puppetSound(channel, memberNum) — member 0 stops the channel. */
  public puppetSound(channel: number, memberNum: number): void {
    if (memberNum <= 0) {
      this.stop(channel);
      return;
    }
    const asset = this.asset(memberNum);
    if (!asset) return;
    const st = this.getOrCreateChannel(channel);
    if (!st) return;
    if (this.ctx && this.ctx.state === 'suspended' && !this.backgrounded) {
      void this.ctx.resume();
    }
    this.startChannelNode(st, asset, 0);
  }

  public soundBusy(channel: number): boolean {
    const st = this.channels.get(channel);
    if (!st || !st.playing || st.paused || !this.ctx) return false;
    if (st.loop) return true;
    return this.ctx.currentTime < st.startTime + st.durationSec;
  }

  public getChannelMember(channel: number): number {
    return this.soundBusy(channel) ? (this.channels.get(channel)?.member ?? 0) : 0;
  }

  public pause(channel: number): void {
    const st = this.channels.get(channel);
    if (!st || !st.playing || st.paused || !this.ctx) return;
    st.offsetSec = Math.max(0, this.ctx.currentTime - st.startTime);
    st.paused = true;
    st.playing = false;
    if (st.source) {
      try {
        st.source.onended = null;
        st.source.stop();
        st.source.disconnect();
      } catch {
        // ignore
      }
      st.source = null;
    }
  }

  public play(channel: number): void {
    const st = this.channels.get(channel);
    if (!st || !st.paused || st.member <= 0) return;
    const asset = this.asset(st.member);
    if (!asset) return;
    this.startChannelNode(st, asset, st.offsetSec);
  }

  public stop(channel: number): void {
    const st = this.channels.get(channel);
    if (!st) return;
    st.playing = false;
    st.paused = false;
    st.offsetSec = 0;
    if (st.source) {
      try {
        st.source.onended = null;
        st.source.stop();
        st.source.disconnect();
      } catch {
        // ignore
      }
      st.source = null;
    }
  }

  /** Stops what would go on for ever (engine, flames, passing helicopters); a one-off sound finishes. */
  public stopLoops(): void {
    for (const [ch, st] of this.channels) if (st.loop && st.playing) this.stop(ch);
    for (const [key, voice] of this.ambient) this.dropAmbient(key, voice, 0.3);
  }

  public stopAll(): void {
    for (const ch of this.channels.keys()) {
      this.stop(ch);
    }
    for (const [key, voice] of this.ambient) this.dropAmbient(key, voice, 0.05);
  }

  public dispose(): void {
    this.stopAll();
    this.setMusic(null);
    if (this.ctx) {
      void this.ctx.close();
      this.ctx = null;
    }
  }
}

const MUSIC_FADE_SEC = 0.4;

/** Seconds of near-silence at the start of a buffer (the padding MP3 decoders may leave). */
export function leadingSilenceSec(buf: AudioBuffer, threshold = 1e-3): number {
  const max = Math.min(buf.length, Math.round(buf.sampleRate * 0.2));
  for (let i = 0; i < max; i++) {
    for (let c = 0; c < buf.numberOfChannels; c++) {
      if (Math.abs(buf.getChannelData(c)[i]) > threshold) return i / buf.sampleRate;
    }
  }
  return 0;
}
