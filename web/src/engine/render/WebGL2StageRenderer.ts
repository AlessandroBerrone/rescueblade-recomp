import { computeQuadProjectiveFactors, computeSpriteCorners, raiseQuadTop, sortSpritesForRender } from './quadMath.ts';
import { MAX_LIGHTS } from './LevelLook.ts';
import { DIRECTOR_INK, type LevelLook, type Point2D, type Quad2D, type RenderSprite, type TextureEntry } from './types.ts';
import { cleanKeyedHd, cleanKeyedLowRes, type Rgb } from './KeyedEdges.ts';

type ImageSource = HTMLImageElement | ImageBitmap | OffscreenCanvas;
interface KeySource {
  source: ImageSource;
  /** HD textures: the original bitmap's entry, whose outline the HD art follows. */
  lowRes?: TextureEntry;
}

function readPixels(source: ImageSource): { data: Uint8ClampedArray; width: number; height: number } | null {
  const width = 'naturalWidth' in source ? source.naturalWidth : source.width;
  const height = 'naturalHeight' in source ? source.naturalHeight : source.height;
  if (!width || !height || typeof document === 'undefined') return null;
  const canvas = document.createElement('canvas');
  canvas.width = width;
  canvas.height = height;
  const ctx = canvas.getContext('2d', { willReadFrequently: true });
  if (!ctx) return null;
  ctx.drawImage(source, 0, 0);
  return { data: ctx.getImageData(0, 0, width, height).data, width, height };
}

const VERT_SRC = `#version 300 es
precision highp float;
in vec2 a_pos;
in vec3 a_uvq;
uniform vec2 u_stageSize;
out vec3 v_uvq;
out vec2 v_pos;
void main() {
  v_pos = a_pos;
  vec2 ndc = vec2(
    (a_pos.x / u_stageSize.x) * 2.0 - 1.0,
    1.0 - (a_pos.y / u_stageSize.y) * 2.0
  );
  gl_Position = vec4(ndc, 0.0, 1.0);
  v_uvq = a_uvq;
}
`;

const FRAG_SRC = `#version 300 es
precision highp float;
in vec3 v_uvq;
in vec2 v_pos;
uniform int u_bilinear;
uniform float u_featherTop;
uniform vec2 u_q0;
uniform vec2 u_q1;
uniform vec2 u_q2;
uniform vec2 u_q3;
uniform vec4 u_uvRange;
uniform sampler2D u_tex;
uniform sampler2D u_maskTex;
uniform float u_alpha;
uniform int u_ink;
uniform int u_hasAlpha;
uniform vec3 u_keyColor;
uniform int u_softKey;
uniform float u_lit;
uniform float u_lamps;
uniform vec3 u_tint;
uniform vec4 u_light[${MAX_LIGHTS}];
uniform vec3 u_lightColor[${MAX_LIGHTS}];
uniform int u_fire;
uniform int u_glowPass;
uniform float u_glow;
out vec4 outColor;
float cross2(vec2 a, vec2 b) { return a.x * b.y - a.y * b.x; }

// (s, t) of point p in the quad q0 (TL), q1 (TR), q2 (BR), q3 (BL) under bilinear mapping.
vec2 invBilinear(vec2 p, vec2 a, vec2 b, vec2 c, vec2 d) {
  vec2 e = b - a, f = d - a, g = a - b + c - d, h = p - a;
  float k2 = cross2(g, f);
  float k1 = cross2(e, f) + cross2(h, g);
  float k0 = cross2(h, e);
  float t;
  if (abs(k2) < 1e-6 * max(1.0, abs(k1))) {
    t = -k0 / k1;
  } else {
    float w = sqrt(max(k1 * k1 - 4.0 * k0 * k2, 0.0));
    t = (-k1 - w) / (2.0 * k2);
    if (t < -0.01 || t > 1.01) t = (-k1 + w) / (2.0 * k2);
  }
  vec2 den = e + g * t;
  float s = abs(den.x) > abs(den.y) ? (h.x - f.x * t) / den.x : (h.y - f.y * t) / den.y;
  return vec2(s, t);
}

void main() {
  vec2 uv = v_uvq.xy / v_uvq.z;
  float edgeFade = 1.0;
  if (u_bilinear == 1) {
    vec2 st = clamp(invBilinear(v_pos, u_q0, u_q1, u_q2, u_q3), 0.0, 1.0);
    if (u_featherTop > 0.0) edgeFade = smoothstep(0.0, u_featherTop, st.y);
    uv = vec2(mix(u_uvRange.x, u_uvRange.y, st.x), mix(u_uvRange.z, u_uvRange.w, st.y));
  }
  vec4 texel;
  if (u_softKey == 1) {
    // HD art is mipmapped. The terrain tiles are strongly squashed quads, and the mip
    // level follows the most squashed direction, so a whole tile came out blurrier than
    // the unmipmapped original. Cap the footprint at 2:1 to keep the detail along the
    // other direction (anisotropic filtering, where available, does the rest).
    vec2 sz = vec2(textureSize(u_tex, 0));
    vec2 gx = dFdx(uv), gy = dFdy(uv);
    float lx = length(gx * sz), ly = length(gy * sz);
    float lmin = max(min(lx, ly), 1e-6);
    if (lx > 2.0 * lmin) gx *= 2.0 * lmin / lx;
    if (ly > 2.0 * lmin) gy *= 2.0 * lmin / ly;
    texel = textureGrad(u_tex, uv, gx, gy);
  } else {
    texel = texture(u_tex, uv);
  }
  float a = texel.a;

  if (u_ink == 9) {
    vec4 m = texture(u_maskTex, uv);
    float maskLuma = dot(m.rgb, vec3(0.299, 0.587, 0.114));
    a = (1.0 - maskLuma) * m.a;
  } else if (u_ink == 36 || (u_ink == 8 && u_hasAlpha == 0)) {
    vec3 diff = abs(texel.rgb - u_keyColor);
    if (u_softKey == 1) {
      // Upscaled art blends the key colour into the sprite's edge pixels. Key those
      // softly and take the key colour back out of their RGB, so no white or magenta
      // rim is left around the sprite.
      float k = smoothstep(0.04, 0.22, max(diff.r, max(diff.g, diff.b)));
      if (k > 0.0 && k < 1.0) {
        texel.rgb = clamp((texel.rgb - u_keyColor * (1.0 - k)) / k, 0.0, 1.0);
      }
      a *= k;
    } else if (all(lessThan(diff, vec3(0.04)))) {
      a = 0.0;
    }
  }

  if (u_fire == 1) {
    // Fire is painted on black. Make black transparent and lay its colours over the scene.
    float m = max(texel.r, max(texel.g, texel.b));
    a *= smoothstep(0.02, 0.6, m);
    texel.rgb *= mix(m, 1.0, 0.6) / max(m, 0.35);
  }
  if (u_glowPass == 1) {
    // Only what shines, on black: everything else just hides what is behind it.
    float m = max(texel.r, max(texel.g, texel.b));
    texel.rgb *= u_glow * smoothstep(0.3, 0.9, m);
  } else if (u_lamps > 0.0) {
    vec3 light = vec3(0.0);
    for (int i = 0; i < ${MAX_LIGHTS}; i++) {
      if (u_light[i].z <= 0.0) break;
      // Reaches a little further sideways than up, as on the ground around a fire.
      float d = length((v_pos - u_light[i].xy) * vec2(0.9, 1.0)) / u_light[i].z;
      float f = max(0.0, 1.0 - d);
      light += u_lightColor[i] * f * f;
    }
    // The light only fills what is left up to white, so pale things near a fire keep their drawing.
    vec3 base = texel.rgb * mix(vec3(1.0), u_tint, u_lit);
    texel.rgb = 1.0 - (1.0 - base) * exp(-2.4 * texel.rgb * light * u_lamps);
  }
  a *= u_alpha * edgeFade;
  if (a <= 0.002) discard;
  if (u_ink == 37) {
    // Lightest: blended with a MAX equation, so fold the alpha into the colour.
    outColor = vec4(texel.rgb * a, a);
    return;
  }
  outColor = vec4(texel.rgb, a);
}
`;

/** Full-screen pass of the glow: blurs along u_dir, or just copies when it is zero. */
const POST_VERT = `#version 300 es
out vec2 v_uv;
void main() {
  vec2 p = vec2(gl_VertexID == 1 ? 3.0 : -1.0, gl_VertexID == 2 ? 3.0 : -1.0);
  v_uv = p * 0.5 + 0.5;
  gl_Position = vec4(p, 0.0, 1.0);
}
`;
const POST_FRAG = `#version 300 es
precision mediump float;
in vec2 v_uv;
uniform sampler2D u_tex;
uniform vec2 u_dir;
uniform float u_gain;
out vec4 outColor;
void main() {
  vec3 c = texture(u_tex, v_uv).rgb;
  if (u_dir != vec2(0.0)) {
    c *= 0.2270270;
    c += 0.3162162 * (texture(u_tex, v_uv + u_dir * 1.3846154).rgb + texture(u_tex, v_uv - u_dir * 1.3846154).rgb);
    c += 0.0702703 * (texture(u_tex, v_uv + u_dir * 3.2307692).rgb + texture(u_tex, v_uv - u_dir * 3.2307692).rgb);
  }
  outColor = vec4(c * u_gain, 1.0);
}
`;

/** Sprites from this depth on (gauges, texts, menus) stay clear of the level's light and glow. */
const FRONT_Z = 2000;

interface Target {
  fbo: WebGLFramebuffer;
  tex: WebGLTexture;
  w: number;
  h: number;
}

const WHITE = [255, 255, 255] as const;

function compileShader(gl: WebGL2RenderingContext, type: number, src: string): WebGLShader {
  const sh = gl.createShader(type);
  if (!sh) throw new Error('Failed to create WebGL shader');
  gl.shaderSource(sh, src);
  gl.compileShader(sh);
  if (!gl.getShaderParameter(sh, gl.COMPILE_STATUS)) {
    const info = gl.getShaderInfoLog(sh) ?? 'Unknown shader error';
    gl.deleteShader(sh);
    throw new Error(info);
  }
  return sh;
}

export class WebGL2StageRenderer {
  public readonly gl: WebGL2RenderingContext;
  public readonly stageWidth: number;
  public readonly stageHeight: number;
  private renderScale: number;
  /** Horizontal widening of the picture (1 = original shape), e.g. to fill a 16:9 screen. */
  /** How much wider than 512x330 the view is (1 = original): the scene shows more at the sides. */
  private stretchX = 1;

  private readonly canvas: HTMLCanvasElement;
  private readonly program: WebGLProgram;
  private readonly vao: WebGLVertexArrayObject;
  private readonly vbo: WebGLBuffer;
  private readonly vertexData = new Float32Array(6 * 5);
  private readonly whiteFallbackTex: WebGLTexture;
  private readonly ownedTextures = new Set<WebGLTexture>();
  /** Pixels of the bitmaps that a keying ink may draw, for their cleaned copies. */
  private readonly keySources = new WeakMap<TextureEntry, KeySource>();
  private readonly keyedCache = new WeakMap<TextureEntry, Map<string, WebGLTexture | null>>();
  /** Draw keyed sprites (ink 36/8) with their white anti-aliasing ring taken out. */
  public cleanKeyedEdges = true;
  private readonly anisotropy: { ext: EXT_texture_filter_anisotropic; max: number } | null;

  private readonly uStageSize: WebGLUniformLocation;
  private readonly uTex: WebGLUniformLocation;
  private readonly uMaskTex: WebGLUniformLocation;
  private readonly uAlpha: WebGLUniformLocation;
  private readonly uInk: WebGLUniformLocation;
  private readonly uHasAlpha: WebGLUniformLocation;
  private readonly uKeyColor: WebGLUniformLocation;
  private readonly uSoftKey: WebGLUniformLocation;
  private readonly uBilinear: WebGLUniformLocation;
  private readonly uFeatherTop: WebGLUniformLocation;
  private readonly uQuad: WebGLUniformLocation[];
  private readonly uUvRange: WebGLUniformLocation;
  private readonly uLook: Record<'lit' | 'lamps' | 'tint' | 'light' | 'lightColor' | 'fire' | 'glowPass' | 'glow', WebGLUniformLocation>;
  /** The glow's own program and buffers, made the first time a level glows. */
  private post: { program: WebGLProgram; vao: WebGLVertexArrayObject; dir: WebGLUniformLocation; gain: WebGLUniformLocation; targets: Target[]; width: number } | null = null;
  /**
   * Map quads bilinearly instead of projectively. The terrain tiles are trapezoids whose
   * corners only differ in height; a projective mapping reads them as planes tilted away
   * in depth and squeezes the texture into one end, which smears the other end.
   */
  public bilinearQuads = true;

  constructor(canvas: HTMLCanvasElement, stageWidth = 512, stageHeight = 330, renderScale = 1) {
    this.canvas = canvas;
    this.stageWidth = stageWidth;
    this.stageHeight = stageHeight;
    this.renderScale = Math.max(1, Math.min(8, renderScale));
    canvas.width = Math.round(stageWidth * this.renderScale);
    canvas.height = Math.round(stageHeight * this.renderScale);

    const gl = canvas.getContext('webgl2', {
      alpha: false,
      antialias: true,
      premultipliedAlpha: false,
    });
    if (!gl) {
      throw new Error('WebGL2 is not supported in this browser');
    }
    this.gl = gl;

    const vs = compileShader(gl, gl.VERTEX_SHADER, VERT_SRC);
    const fs = compileShader(gl, gl.FRAGMENT_SHADER, FRAG_SRC);
    const prog = gl.createProgram();
    if (!prog) throw new Error('Failed to create WebGL program');
    gl.attachShader(prog, vs);
    gl.attachShader(prog, fs);
    gl.linkProgram(prog);
    gl.deleteShader(vs);
    gl.deleteShader(fs);
    if (!gl.getProgramParameter(prog, gl.LINK_STATUS)) {
      throw new Error(gl.getProgramInfoLog(prog) ?? 'Program link failed');
    }
    this.program = prog;

    this.uStageSize = gl.getUniformLocation(prog, 'u_stageSize')!;
    this.uTex = gl.getUniformLocation(prog, 'u_tex')!;
    this.uMaskTex = gl.getUniformLocation(prog, 'u_maskTex')!;
    this.uAlpha = gl.getUniformLocation(prog, 'u_alpha')!;
    this.uInk = gl.getUniformLocation(prog, 'u_ink')!;
    this.uHasAlpha = gl.getUniformLocation(prog, 'u_hasAlpha')!;
    this.uKeyColor = gl.getUniformLocation(prog, 'u_keyColor')!;
    this.uSoftKey = gl.getUniformLocation(prog, 'u_softKey')!;
    this.uBilinear = gl.getUniformLocation(prog, 'u_bilinear')!;
    this.uFeatherTop = gl.getUniformLocation(prog, 'u_featherTop')!;
    this.uQuad = [0, 1, 2, 3].map((i) => gl.getUniformLocation(prog, `u_q${i}`)!);
    this.uUvRange = gl.getUniformLocation(prog, 'u_uvRange')!;
    this.uLook = {
      lit: gl.getUniformLocation(prog, 'u_lit')!,
      lamps: gl.getUniformLocation(prog, 'u_lamps')!,
      tint: gl.getUniformLocation(prog, 'u_tint')!,
      light: gl.getUniformLocation(prog, 'u_light')!,
      lightColor: gl.getUniformLocation(prog, 'u_lightColor')!,
      fire: gl.getUniformLocation(prog, 'u_fire')!,
      glowPass: gl.getUniformLocation(prog, 'u_glowPass')!,
      glow: gl.getUniformLocation(prog, 'u_glow')!,
    };

    this.vao = gl.createVertexArray()!;
    this.vbo = gl.createBuffer()!;
    gl.bindVertexArray(this.vao);
    gl.bindBuffer(gl.ARRAY_BUFFER, this.vbo);
    gl.bufferData(gl.ARRAY_BUFFER, this.vertexData.byteLength, gl.DYNAMIC_DRAW);

    const aPos = gl.getAttribLocation(prog, 'a_pos');
    const aUvq = gl.getAttribLocation(prog, 'a_uvq');
    gl.enableVertexAttribArray(aPos);
    gl.vertexAttribPointer(aPos, 2, gl.FLOAT, false, 20, 0);
    gl.enableVertexAttribArray(aUvq);
    gl.vertexAttribPointer(aUvq, 3, gl.FLOAT, false, 20, 8);
    gl.bindVertexArray(null);

    const aniso = gl.getExtension('EXT_texture_filter_anisotropic');
    this.anisotropy = aniso
      ? { ext: aniso, max: Math.min(16, gl.getParameter(aniso.MAX_TEXTURE_MAX_ANISOTROPY_EXT) as number) }
      : null;

    this.whiteFallbackTex = this.createSolidTexture(255, 255, 255, 255);
    gl.enable(gl.BLEND);
    gl.blendFunc(gl.SRC_ALPHA, gl.ONE_MINUS_SRC_ALPHA);
  }


  private createSolidTexture(r: number, g: number, b: number, a: number): WebGLTexture {
    const gl = this.gl;
    const tex = gl.createTexture()!;
    gl.bindTexture(gl.TEXTURE_2D, tex);
    gl.texImage2D(gl.TEXTURE_2D, 0, gl.RGBA, 1, 1, 0, gl.RGBA, gl.UNSIGNED_BYTE, new Uint8Array([r, g, b, a]));
    gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_MIN_FILTER, gl.NEAREST);
    gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_MAG_FILTER, gl.NEAREST);
    this.ownedTextures.add(tex);
    return tex;
  }

  public createImageTexture(
    source: HTMLImageElement | HTMLCanvasElement | ImageBitmap | OffscreenCanvas,
    regX: number,
    regY: number,
    hasAlpha: boolean,
    hd?: { logicalWidth: number; logicalHeight: number; lowRes?: TextureEntry; drawScale?: number; ownAlpha?: boolean; repeatX?: boolean }
  ): TextureEntry {
    const gl = this.gl;
    const tex = gl.createTexture()!;
    gl.bindTexture(gl.TEXTURE_2D, tex);
    gl.pixelStorei(gl.UNPACK_PREMULTIPLY_ALPHA_WEBGL, 0);
    gl.texImage2D(gl.TEXTURE_2D, 0, gl.RGBA, gl.RGBA, gl.UNSIGNED_BYTE, source);
    gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_WRAP_S, gl.CLAMP_TO_EDGE);
    gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_WRAP_T, gl.CLAMP_TO_EDGE);
    if (hd?.repeatX) gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_WRAP_S, gl.REPEAT);
    if (hd) {
      // Upscaled art is often drawn smaller than its pixel size (far sprites, 2x
      // backgrounds on small screens): mipmaps keep it from shimmering.
      gl.generateMipmap(gl.TEXTURE_2D);
      gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_MIN_FILTER, gl.LINEAR_MIPMAP_LINEAR);
      // The terrain tiles are drawn as strongly slanted quads. Plain trilinear filtering
      // picks the mip level from the most squashed direction and blurs the whole tile,
      // so near tiles looked low-res next to their neighbours: filter anisotropically.
      if (this.anisotropy) {
        gl.texParameterf(gl.TEXTURE_2D, this.anisotropy.ext.TEXTURE_MAX_ANISOTROPY_EXT, this.anisotropy.max);
      }
    } else {
      gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_MIN_FILTER, gl.LINEAR);
    }
    gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_MAG_FILTER, gl.LINEAR);
    this.ownedTextures.add(tex);

    let entry: TextureEntry;
    if (hd) {
      // Report the member's own size, so sprite rects, collisions and reg points are
      // exactly those of the original bitmap; only the sampled image is sharper.
      entry = {
        texture: tex,
        width: hd.logicalWidth,
        height: hd.logicalHeight,
        regX,
        regY,
        hasAlpha: hasAlpha || !!hd.ownAlpha,
        hd: true,
        ...(hd.ownAlpha ? { ownAlpha: true } : {}),
      };
      if (hd.drawScale !== undefined && hd.drawScale !== 1) entry = { ...entry, drawScale: hd.drawScale };
    } else {
      const w = 'naturalWidth' in source ? source.naturalWidth : source.width;
      const h = 'naturalHeight' in source ? source.naturalHeight : source.height;
      entry = { texture: tex, width: w, height: h, regX, regY, hasAlpha };
    }
    if (!entry.hasAlpha && !(source instanceof HTMLCanvasElement)) {
      this.keySources.set(entry, { source, lowRes: hd?.lowRes });
    }
    return entry;
  }

  /**
   * The bitmap as drawn by a keying ink (36, or 8 without alpha): keyed pixels transparent
   * and the anti-aliased white ring around the sprite unmixed (see KeyedEdges.ts). Built on
   * first use for each key colour; null when the source pixels are not available.
   */
  private keyedTexture(entry: TextureEntry, key: readonly [number, number, number]): WebGLTexture | null {
    const src = this.keySources.get(entry);
    if (!src) return null;
    const id = key.join(',');
    let cache = this.keyedCache.get(entry);
    if (!cache) {
      cache = new Map();
      this.keyedCache.set(entry, cache);
    }
    const hit = cache.get(id);
    if (hit !== undefined) return hit;
    let tex: WebGLTexture | null = null;
    try {
      tex = this.buildKeyedTexture(entry, src, key);
    } catch (err) {
      console.warn('Keyed edge cleanup failed', err);
    }
    cache.set(id, tex);
    return tex;
  }

  private buildKeyedTexture(entry: TextureEntry, src: KeySource, key: Rgb): WebGLTexture | null {
    let pixels: Uint8ClampedArray;
    let w: number;
    let h: number;
    if (entry.hd) {
      const lowSrc = src.lowRes ? this.keySources.get(src.lowRes) : undefined;
      if (!lowSrc) return null;
      const low = readPixels(lowSrc.source);
      const hi = readPixels(src.source);
      if (!low || !hi) return null;
      const cleanLow = cleanKeyedLowRes(low.data, low.width, low.height, key);
      pixels = cleanKeyedHd(hi.data, hi.width, hi.height, cleanLow, low.width, low.height, key);
      w = hi.width;
      h = hi.height;
    } else {
      const low = readPixels(src.source);
      if (!low) return null;
      pixels = cleanKeyedLowRes(low.data, low.width, low.height, key).data;
      w = low.width;
      h = low.height;
    }
    const gl = this.gl;
    const tex = gl.createTexture()!;
    gl.bindTexture(gl.TEXTURE_2D, tex);
    gl.pixelStorei(gl.UNPACK_PREMULTIPLY_ALPHA_WEBGL, 0);
    gl.texImage2D(gl.TEXTURE_2D, 0, gl.RGBA, w, h, 0, gl.RGBA, gl.UNSIGNED_BYTE, new Uint8Array(pixels.buffer, pixels.byteOffset, pixels.byteLength));
    gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_WRAP_S, gl.CLAMP_TO_EDGE);
    gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_WRAP_T, gl.CLAMP_TO_EDGE);
    if (entry.hd) {
      gl.generateMipmap(gl.TEXTURE_2D);
      gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_MIN_FILTER, gl.LINEAR_MIPMAP_LINEAR);
      if (this.anisotropy) {
        gl.texParameterf(gl.TEXTURE_2D, this.anisotropy.ext.TEXTURE_MAX_ANISOTROPY_EXT, this.anisotropy.max);
      }
    } else {
      gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_MIN_FILTER, gl.LINEAR);
    }
    gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_MAG_FILTER, gl.LINEAR);
    this.ownedTextures.add(tex);
    return tex;
  }

  public setRenderScale(scale: number): void {
    const next = Math.max(1, Math.min(8, scale));
    if (next === this.renderScale) return;
    this.renderScale = next;
    this.resizeBuffer();
  }

  /** Widens the view by `factor`: the stage keeps its shape, centred, with more of the scene to each side. */
  public setStretchX(factor: number): void {
    const next = Math.max(1, Math.min(2, factor));
    if (Math.abs(next - this.stretchX) < 1e-4) return;
    this.stretchX = next;
    this.resizeBuffer();
  }

  public getStretchX(): number {
    return this.stretchX;
  }

  private resizeBuffer(): void {
    this.canvas.width = Math.round(this.stageWidth * this.renderScale * this.stretchX);
    this.canvas.height = Math.round(this.stageHeight * this.renderScale);
  }

  public getRenderScale(): number {
    return this.renderScale;
  }

  public deleteTexture(entry: TextureEntry): void {
    if (this.ownedTextures.has(entry.texture)) {
      this.ownedTextures.delete(entry.texture);
      this.gl.deleteTexture(entry.texture);
    }
  }

  public updateTextureFromCanvas(entry: TextureEntry, canvas: HTMLCanvasElement): void {
    const gl = this.gl;
    gl.bindTexture(gl.TEXTURE_2D, entry.texture);
    gl.pixelStorei(gl.UNPACK_PREMULTIPLY_ALPHA_WEBGL, 0);
    gl.texImage2D(gl.TEXTURE_2D, 0, gl.RGBA, gl.RGBA, gl.UNSIGNED_BYTE, canvas);
  }

  public renderFrame(
    bgColor: readonly [number, number, number],
    sprites: readonly RenderSprite[],
    look?: LevelLook
  ): void {
    const gl = this.gl;
    gl.viewport(0, 0, gl.drawingBufferWidth, gl.drawingBufferHeight);
    gl.clearColor(bgColor[0] / 255, bgColor[1] / 255, bgColor[2] / 255, 1);
    gl.clear(gl.COLOR_BUFFER_BIT);

    const ordered = sortSpritesForRender(sprites);
    if (!look) {
      this.drawSprites(ordered);
      return;
    }
    const front = ordered.findIndex((s) => s.locZ >= FRONT_Z);
    const scene = front < 0 ? ordered : ordered.slice(0, front);
    this.drawSprites(scene, look);
    if (look.bloom > 0 && scene.some((s) => s.glow && s.visible !== false && s.blend > 0 && this.onView(s))) this.addGlow(scene, look);
    if (front >= 0) this.drawSprites(ordered.slice(front));
  }

  /** Whether a sprite may reach into the view (generously: its size either side of its loc). */
  private onView(sp: RenderSprite): boolean {
    if (sp.panorama || sp.quad) return true;
    const e = (this.stageWidth * (this.stretchX - 1)) / 2;
    const r = sp.width + sp.height;
    return sp.locH + r > -e && sp.locH - r < this.stageWidth + e && sp.locV + r > 0 && sp.locV - r < this.stageHeight;
  }

  private setLook(look: LevelLook | undefined, glowPass: boolean): void {
    const gl = this.gl;
    gl.uniform1i(this.uLook.glowPass, glowPass ? 1 : 0);
    gl.uniform1f(this.uLook.lamps, 0);
    if (!look || glowPass) return;
    const at = new Float32Array(MAX_LIGHTS * 4);
    const color = new Float32Array(MAX_LIGHTS * 3);
    const e = (this.stageWidth * (this.stretchX - 1)) / 2;
    look.lights.slice(0, MAX_LIGHTS).forEach((l, i) => {
      at.set([l.x + e, l.y, l.radius, 0], i * 4);
      color.set(l.color, i * 3);
    });
    gl.uniform3f(this.uLook.tint, look.tint[0], look.tint[1], look.tint[2]);
    gl.uniform4fv(this.uLook.light, at);
    gl.uniform3fv(this.uLook.lightColor, color);
  }

  private target(w: number, h: number): Target {
    const gl = this.gl;
    const tex = gl.createTexture()!;
    gl.bindTexture(gl.TEXTURE_2D, tex);
    gl.texImage2D(gl.TEXTURE_2D, 0, gl.RGBA8, w, h, 0, gl.RGBA, gl.UNSIGNED_BYTE, null);
    for (const p of [gl.TEXTURE_WRAP_S, gl.TEXTURE_WRAP_T]) gl.texParameteri(gl.TEXTURE_2D, p, gl.CLAMP_TO_EDGE);
    for (const p of [gl.TEXTURE_MIN_FILTER, gl.TEXTURE_MAG_FILTER]) gl.texParameteri(gl.TEXTURE_2D, p, gl.LINEAR);
    const fbo = gl.createFramebuffer()!;
    gl.bindFramebuffer(gl.FRAMEBUFFER, fbo);
    gl.framebufferTexture2D(gl.FRAMEBUFFER, gl.COLOR_ATTACHMENT0, gl.TEXTURE_2D, tex, 0);
    return { fbo, tex, w, h };
  }

  /** Two sizes of buffer pairs: one stage px per pixel for the halo, a quarter of it for the wide glow. */
  private glowBuffers(): NonNullable<typeof this.post> {
    const gl = this.gl;
    const width = Math.round(this.stageWidth * this.stretchX);
    if (!this.post) {
      const program = gl.createProgram()!;
      for (const [type, src] of [[gl.VERTEX_SHADER, POST_VERT], [gl.FRAGMENT_SHADER, POST_FRAG]] as const) {
        const sh = compileShader(gl, type, src);
        gl.attachShader(program, sh);
        gl.deleteShader(sh);
      }
      gl.linkProgram(program);
      if (!gl.getProgramParameter(program, gl.LINK_STATUS)) throw new Error(gl.getProgramInfoLog(program) ?? 'Program link failed');
      this.post = {
        program,
        vao: gl.createVertexArray()!,
        dir: gl.getUniformLocation(program, 'u_dir')!,
        gain: gl.getUniformLocation(program, 'u_gain')!,
        targets: [],
        width: 0,
      };
    }
    if (this.post.width !== width) {
      this.deleteTargets();
      this.post.width = width;
      const h = this.stageHeight;
      const small = [Math.ceil(width / 4), Math.ceil(h / 4)] as const;
      this.post.targets = [this.target(width, h), this.target(width, h), this.target(...small), this.target(...small)];
    }
    return this.post;
  }

  private deleteTargets(): void {
    for (const t of this.post?.targets ?? []) {
      this.gl.deleteFramebuffer(t.fbo);
      this.gl.deleteTexture(t.tex);
    }
  }

  /** Draws the shining parts of the scene small, blurs them and adds them over the picture. */
  private addGlow(scene: readonly RenderSprite[], look: LevelLook): void {
    const gl = this.gl;
    const post = this.glowBuffers();
    const [a, b, c, d] = post.targets;
    const into = (t: Target | null): void => {
      gl.bindFramebuffer(gl.FRAMEBUFFER, t?.fbo ?? null);
      gl.viewport(0, 0, t?.w ?? gl.drawingBufferWidth, t?.h ?? gl.drawingBufferHeight);
    };
    into(a);
    gl.clearColor(0, 0, 0, 1);
    gl.clear(gl.COLOR_BUFFER_BIT);
    this.drawSprites(scene, look, true);

    gl.useProgram(post.program);
    gl.bindVertexArray(post.vao);
    gl.activeTexture(gl.TEXTURE0);
    gl.disable(gl.BLEND);
    const pass = (from: Target, to: Target | null, dx: number, dy: number, gain = 1): void => {
      into(to);
      gl.bindTexture(gl.TEXTURE_2D, from.tex);
      gl.uniform2f(post.dir, dx / from.w, dy / from.h);
      gl.uniform1f(post.gain, gain);
      gl.drawArrays(gl.TRIANGLES, 0, 3);
    };
    pass(a, b, 2, 0);
    pass(b, a, 0, 2);
    pass(a, c, 2, 0);
    for (let i = 0; i < 2; i++) {
      pass(c, d, 1.6 + i, 0);
      pass(d, c, 0, 1.6 + i);
    }
    gl.enable(gl.BLEND);
    gl.blendEquation(gl.FUNC_ADD);
    // Screen, not plain addition: a bright sky is not burnt out.
    gl.blendFunc(gl.ONE, gl.ONE_MINUS_SRC_COLOR);
    pass(a, null, 0, 0, 0.35 * look.bloom);
    pass(c, null, 0, 0, 0.55 * look.bloom);
    gl.bindVertexArray(null);
  }

  private drawSprites(ordered: readonly RenderSprite[], look?: LevelLook, glowPass = false): void {
    const gl = this.gl;
    gl.useProgram(this.program);
    this.setLook(look, glowPass);
    const widen = this.stretchX > 1;
    gl.uniform2f(this.uStageSize, widen ? this.stageWidth * this.stretchX : this.stageWidth, this.stageHeight);
    gl.uniform1i(this.uTex, 0);
    gl.uniform1i(this.uMaskTex, 1);
    gl.bindVertexArray(this.vao);
    gl.bindBuffer(gl.ARRAY_BUFFER, this.vbo);

    let currentBlendMode = -1;

    for (const sp of ordered) {
      if (sp.visible === false || !sp.texture || sp.blend <= 0 || !this.onView(sp)) continue;

      let corners = computeSpriteCorners({
        locH: sp.locH,
        locV: sp.locV,
        width: sp.width,
        height: sp.height,
        texWidth: sp.texture.width,
        texHeight: sp.texture.height,
        regX: sp.texture.regX,
        regY: sp.texture.regY,
        drawScale: sp.texture.drawScale,
        rotation: sp.rotation,
        flipH: sp.flipH,
        flipV: sp.flipV,
        quad: sp.quad,
      });

      if (widen) corners = this.widenCorners(corners, Boolean(sp.hud));
      // Soft top edge (HD only; the original graphics keep the hard one): raise the quad's
      // top by featherTopPx (along its side edges, see raiseQuadTop) and fade it in over that strip, so the fade lies over what
      // is drawn above the quad instead of uncovering the empty stage under its edge.
      const bilinear = this.bilinearQuads && sp.quad !== null;
      let featherFrac = 0;
      const feather = bilinear && sp.texture.hd ? (sp.featherTopPx ?? 0) : 0;
      if (feather > 0) {
        const [c0, c1, c2, c3] = corners;
        corners = raiseQuadTop(corners, feather);
        const h = (c3.y - c0.y + c2.y - c1.y) / 2 + feather;
        featherFrac = h > feather ? feather / h : 0;
      }
      let [p0, p1, p2, p3] = corners;
      const [q0, q1, q2, q3] = sp.quad
        ? computeQuadProjectiveFactors(p0, p1, p2, p3)
        : ([1, 1, 1, 1] as const);

      let u0 = sp.flipH ? 1 : 0;
      let u1 = sp.flipH ? 0 : 1;
      if (sp.uSpan) [u0, u1] = sp.uSpan;
      // A full-width backdrop (sky, storm, underwater) is only 512 wide: carry its edge
      // colours out to the widened sides, so the sky goes on instead of a flat panel.
      if (widen && !sp.panorama && !sp.quad && !sp.hud && !sp.rotation && isBackdrop(corners, this.stageWidth, this.stretchX)) {
        const L = p0.x;
        const R = p1.x;
        const left = 0;
        const right = this.stageWidth * this.stretchX;
        const du = u1 - u0;
        const nu0 = u0 + ((left - L) / (R - L)) * du;
        const nu1 = u0 + ((right - L) / (R - L)) * du;
        u0 = nu0;
        u1 = nu1;
        p0 = { x: left, y: p0.y };
        p3 = { x: left, y: p3.y };
        p1 = { x: right, y: p1.y };
        p2 = { x: right, y: p2.y };
      }
      if (sp.panorama) {
        const { offset, period } = sp.panorama;
        const e = widen ? (this.stageWidth * (this.stretchX - 1)) / 2 : 0;
        const right = this.stageWidth + 2 * e;
        const bottom = sp.locV + sp.height;
        p0 = { x: 0, y: sp.locV };
        p1 = { x: right, y: sp.locV };
        p2 = { x: right, y: bottom };
        p3 = { x: 0, y: bottom };
        u0 = (-e - offset) / period;
        u1 = (this.stageWidth + e - offset) / period;
      }
      const v0 = sp.flipV ? 1 : 0;
      const v1 = sp.flipV ? 0 : 1;

      // Two triangles: (p0, p1, p2) and (p0, p2, p3) with projective (u*q, v*q, q)
      const vd = this.vertexData;
      // v0: TL
      vd[0] = p0.x; vd[1] = p0.y; vd[2] = u0 * q0; vd[3] = v0 * q0; vd[4] = q0;
      // v1: TR
      vd[5] = p1.x; vd[6] = p1.y; vd[7] = u1 * q1; vd[8] = v0 * q1; vd[9] = q1;
      // v2: BR
      vd[10] = p2.x; vd[11] = p2.y; vd[12] = u1 * q2; vd[13] = v1 * q2; vd[14] = q2;
      // v3: TL
      vd[15] = p0.x; vd[16] = p0.y; vd[17] = u0 * q0; vd[18] = v0 * q0; vd[19] = q0;
      // v4: BR
      vd[20] = p2.x; vd[21] = p2.y; vd[22] = u1 * q2; vd[23] = v1 * q2; vd[24] = q2;
      // v5: BL
      vd[25] = p3.x; vd[26] = p3.y; vd[27] = u0 * q3; vd[28] = v1 * q3; vd[29] = q3;

      const blendMode =
        sp.ink === DIRECTOR_INK.LIGHTEST && !(look && sp.fire)
          ? 2
          : sp.ink === DIRECTOR_INK.ADD || sp.ink === DIRECTOR_INK.ADD_PIN
            ? 1
            : 0;
      if (blendMode !== currentBlendMode) {
        currentBlendMode = blendMode;
        gl.blendEquation(blendMode === 2 ? gl.MAX : gl.FUNC_ADD);
        gl.blendFunc(gl.SRC_ALPHA, blendMode === 1 ? gl.ONE : gl.ONE_MINUS_SRC_ALPHA);
      }

      const key = sp.keyColor ?? WHITE;
      const keyingInk = sp.ink === DIRECTOR_INK.BG_TRANSPARENT || (sp.ink === DIRECTOR_INK.MATTE && !sp.texture.hasAlpha);
      // Redrawn art with its own alpha has nothing to key: its light parts must stay.
      const ownAlphaCopy = keyingInk && !!sp.texture.ownAlpha;
      const keying = keyingInk && !ownAlphaCopy;
      const keyed = keying && this.cleanKeyedEdges ? this.keyedTexture(sp.texture, key) : null;

      gl.activeTexture(gl.TEXTURE0);
      gl.bindTexture(gl.TEXTURE_2D, keyed ?? sp.texture.texture);

      gl.activeTexture(gl.TEXTURE1);
      gl.bindTexture(gl.TEXTURE_2D, sp.maskTexture?.texture ?? this.whiteFallbackTex);

      gl.uniform1f(this.uAlpha, Math.max(0, Math.min(100, sp.blend)) / 100);
      // A cleaned keyed texture carries its transparency in alpha: draw it as plain Copy.
      const fire = look !== undefined && sp.fire === true;
      gl.uniform1i(this.uInk, keyed || ownAlphaCopy || fire ? DIRECTOR_INK.COPY : sp.ink);
      gl.uniform1i(this.uHasAlpha, sp.texture.hasAlpha ? 1 : 0);
      gl.uniform3f(this.uKeyColor, key[0] / 255, key[1] / 255, key[2] / 255);
      gl.uniform1i(this.uSoftKey, sp.texture.hd ? 1 : 0);
      gl.uniform1i(this.uBilinear, bilinear ? 1 : 0);
      gl.uniform1f(this.uFeatherTop, featherFrac);
      gl.uniform1i(this.uLook.fire, fire ? 1 : 0);
      gl.uniform1f(this.uLook.glow, sp.glow ?? 0);
      gl.uniform1f(this.uLook.lit, sp.lit ?? 0);
      gl.uniform1f(this.uLook.lamps, look && !glowPass ? (sp.lit !== undefined ? 1 : (sp.skyLit ?? 0)) : 0);
      if (bilinear) {
        corners.forEach((c, i) => gl.uniform2f(this.uQuad[i], c.x, c.y));
        gl.uniform4f(this.uUvRange, u0, u1, v0, v1);
      }

      gl.bufferSubData(gl.ARRAY_BUFFER, 0, vd);
      gl.drawArrays(gl.TRIANGLES, 0, 6);
    }

    gl.blendEquation(gl.FUNC_ADD);
    gl.bindVertexArray(null);
  }

  /** Scene moves right by the extra margin; HUD pieces stick to their screen edge. */
  private widenCorners(corners: Quad2D, hud: boolean): Quad2D {
    const e = (this.stageWidth * (this.stretchX - 1)) / 2;
    let dx = e;
    if (hud) {
      const cx = (corners[0].x + corners[1].x + corners[2].x + corners[3].x) / 4;
      const w = this.stageWidth;
      dx = cx < w / 3 ? 0 : cx > (w * 2) / 3 ? 2 * e : e;
    }
    const at = (p: Point2D): Point2D => ({ x: p.x + dx, y: p.y });
    return [at(corners[0]), at(corners[1]), at(corners[2]), at(corners[3])];
  }

  public dispose(): void {
    const gl = this.gl;
    for (const tex of this.ownedTextures) {
      gl.deleteTexture(tex);
    }
    this.ownedTextures.clear();
    this.deleteTargets();
    if (this.post) {
      gl.deleteProgram(this.post.program);
      gl.deleteVertexArray(this.post.vao);
    }
    gl.deleteBuffer(this.vbo);
    gl.deleteVertexArray(this.vao);
    gl.deleteProgram(this.program);
  }
}


/** A plain sprite spanning the whole original stage width (after the widen shift). */
export function isBackdrop(c: Quad2D, stageWidth: number, stretchX: number): boolean {
  const e = (stageWidth * (stretchX - 1)) / 2;
  const axisAligned = c[0].y === c[1].y && c[2].y === c[3].y && c[0].x === c[3].x && c[1].x === c[2].x;
  return axisAligned && c[0].x <= e + 1 && c[1].x >= e + stageWidth - 1;
}
