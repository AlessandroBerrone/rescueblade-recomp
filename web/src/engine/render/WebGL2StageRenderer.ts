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
// Light from one side, see LevelLook.ts.
uniform float u_relief;
uniform float u_contact;
uniform vec3 u_sun;
uniform vec3 u_key;
uniform vec4 u_shade;
uniform vec3 u_rim;
uniform int u_ground;
uniform vec4 u_groundLook;
uniform vec4 u_glint;
uniform vec2 u_clock;
uniform int u_cast;
uniform float u_grade;
uniform vec2 u_view;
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

float hash(vec2 p) {
  p = fract(p * vec2(0.1031, 0.1130));
  p += dot(p, p.yx + 33.33);
  return fract((p.x + p.y) * p.x * 7.13);
}

float noise(vec2 p) {
  vec2 i = floor(p), f = p - i;
  f = f * f * (3.0 - 2.0 * f);
  return mix(mix(hash(i), hash(i + vec2(1.0, 0.0)), f.x), mix(hash(i + vec2(0.0, 1.0)), hash(i + vec2(1.0, 1.0)), f.x), f.y);
}

float gray(vec4 c) { return dot(c.rgb, vec3(0.3, 0.59, 0.11)) * c.a; }

// The flat drawing taken as a rounded shape: the outline, blurred by the mipmaps, says which way
// each part faces, and the light and dark of the drawing add its own relief. ux, uy: one stage px.
vec3 surface(vec2 uv, vec2 ux, vec2 uy) {
  float perPx = max(length(ux * vec2(textureSize(u_tex, 0))), 0.01);
  vec2 g = vec2(0.0);
  for (int i = 0; i < 2; i++) {
    float d = i == 0 ? 2.0 : 5.0;
    float lod = log2(perPx * d);
    vec2 dx = ux * d, dy = uy * d;
    g += vec2(textureLod(u_tex, uv + dx, lod).a - textureLod(u_tex, uv - dx, lod).a,
              textureLod(u_tex, uv + dy, lod).a - textureLod(u_tex, uv - dy, lod).a) * (i == 0 ? 0.55 : 0.75);
  }
  float lod = log2(perPx * 0.8);
  vec2 dx = ux * 0.9, dy = uy * 0.9;
  g += vec2(gray(textureLod(u_tex, uv + dx, lod)) - gray(textureLod(u_tex, uv - dx, lod)),
            gray(textureLod(u_tex, uv + dy, lod)) - gray(textureLod(u_tex, uv - dy, lod))) * 0.7;
  return normalize(vec3(-g, 0.62));
}

void main() {
  vec2 uv = v_uvq.xy / v_uvq.z;
  float edgeFade = 1.0;
  vec2 st = vec2(0.0);
  if (u_bilinear == 1) {
    st = clamp(invBilinear(v_pos, u_q0, u_q1, u_q2, u_q3), 0.0, 1.0);
    if (u_featherTop > 0.0) edgeFade = smoothstep(0.0, u_featherTop, st.y);
    uv = vec2(mix(u_uvRange.x, u_uvRange.y, st.x), mix(u_uvRange.z, u_uvRange.w, st.y));
  }
  if (u_cast > 0) {
    // The same picture laid on the ground as its shadow, or upside down on the water.
    if (u_cast == 2) {
      float t = u_clock.x;
      uv.x += (sin(v_pos.y * 1.3 + t * 0.12) + 0.6 * sin(v_pos.y * 0.55 - t * 0.07 + v_pos.x * 0.06)) * (0.4 + 2.4 * st.y) * dFdx(uv.x) / max(dFdx(v_pos.x), 1e-5);
    }
    vec2 sz = vec2(textureSize(u_tex, 0));
    float foot = max(max(length(dFdx(uv) * sz), length(dFdy(uv) * sz)), 1e-4);
    vec4 c = textureLod(u_tex, uv, log2(foot) + (u_cast == 1 ? 1.0 + 1.6 * st.y : 0.6));
    if (any(lessThan(uv, vec2(0.0))) || any(greaterThan(uv, vec2(1.0)))) discard;
    float fade = u_cast == 1 ? 1.0 - 0.45 * st.y : (1.0 - st.y) * (0.75 + 0.25 * sin(v_pos.y * 2.1 - u_clock.x * 0.2));
    outColor = vec4(u_cast == 1 ? u_shade.rgb * 0.12 : c.rgb * u_tint * 0.8, c.a * u_alpha * fade);
    return;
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
  vec3 facing = vec3(0.0, 0.0, 1.0);
  if (u_relief > 0.0) {
    vec2 ux = dFdx(uv) / dFdx(v_pos.x), uy = dFdy(uv) / dFdy(v_pos.y);
    facing = surface(uv, ux, uy);
    float turn = dot(facing, u_sun) - u_sun.z;
    float sunny = clamp(turn / (1.0 - u_sun.z), 0.0, 1.0) * u_relief;
    float away = clamp(-turn / u_sun.z, 0.0, 1.0) * u_relief;
    vec3 c = texel.rgb;
    c = c * (1.0 - away * u_shade.a) + c * sunny * u_key;
    c *= mix(vec3(1.0), u_shade.rgb, away * 0.6);
    float low = clamp((uv.y - 0.45) / 0.55, 0.0, 1.0);
    c *= 1.0 - 0.36 * u_contact * low * low;
    vec2 side = -normalize(u_sun.xy) * 1.1;
    float rim = clamp(a - textureLod(u_tex, uv - side.x * ux - side.y * uy, log2(max(length(ux * vec2(textureSize(u_tex, 0))), 0.01))).a, 0.0, 1.0);
    texel.rgb = c + rim * u_rim * u_relief;
  }
  if (u_ground != 0) {
    // Ground x where the tile meets the near line: the pattern lies still on it and widens with it.
    bool front = u_ground > 0;
    float gx = (front ? mix(u_q0.x, u_q1.x, st.x) : mix(u_q3.x, u_q2.x, st.x)) - u_clock.y;
    float deep = front ? st.y : (st.y - 1.0) * 0.5;
    vec2 p = vec2(gx / 95.0, deep * 1.7);
    float patches = smoothstep(0.3, 0.72, 0.65 * noise(p + 7.0) + 0.35 * noise(p * 2.7));
    texel.rgb *= mix(vec3(1.0 - u_groundLook.x), vec3(1.0) + u_groundLook.x * (0.2 + u_key), patches) * (1.0 - u_groundLook.y * pow(max(deep, 0.0), 1.2));
    if (abs(u_ground) == 2 && u_glint.z > 0.0) {
      // The light's path on the water: a sheen, and thin glints that come and go.
      float w = u_glint.y * (1.0 + 2.2 * max(deep, 0.0));
      float path = exp(-pow((v_pos.x - u_glint.x) / w, 2.0));
      vec2 q = vec2(gx / 5.0, deep * 34.0);
      float g = noise(q + vec2(u_clock.x * 0.05, u_clock.x * 0.02)) * noise(q * vec2(0.63, 1.0) - vec2(u_clock.x * 0.06, 31.0));
      texel.rgb = 1.0 - (1.0 - texel.rgb) * (1.0 - clamp((u_key * 0.16 + (0.35 + u_key * 0.65) * 1.2 * smoothstep(0.42, 0.62, g) * (1.0 - 0.6 * max(deep, 0.0))) * path * u_glint.z, 0.0, 1.0));
    }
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
      f *= f;
      if (u_relief > 0.0) {
        vec3 to = normalize(vec3(u_light[i].xy - v_pos, 45.0));
        f *= mix(1.0, clamp(dot(facing, to) * 1.7, 0.0, 1.8), u_relief);
      }
      light += u_lightColor[i] * f;
    }
    // Lying flat, the ground catches more of it.
    if (u_ground != 0) light *= 1.5;
    // The light only fills what is left up to white, so pale things near a fire keep their drawing.
    vec3 base = texel.rgb * mix(vec3(1.0), u_tint, u_lit);
    texel.rgb = 1.0 - (1.0 - base) * exp(-2.4 * texel.rgb * light * u_lamps);
  }
  if (u_grade > 0.0) {
    vec3 c = clamp(texel.rgb, 0.0, 1.0);
    c = mix(vec3(dot(c, vec3(0.333))), c, 1.0 + 0.08 * u_grade);
    c = mix(c, c * c * (3.0 - 2.0 * c), 0.36 * u_grade);
    float corner = smoothstep(0.34, 0.78, length((v_pos - 0.5 * u_view) / u_view));
    texel.rgb = c * (1.0 - 0.3 * u_grade * corner);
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

/** For light, rain and the like, which cover much of the screen: the picture and its strength, nothing else. */
const PLAIN_FRAG = `#version 300 es
precision mediump float;
in highp vec3 v_uvq;
uniform sampler2D u_tex;
uniform float u_alpha;
uniform int u_screen;
out vec4 outColor;
void main() {
  vec4 c = texture(u_tex, v_uvq.xy / v_uvq.z);
  c.a *= u_alpha;
  outColor = vec4(u_screen == 1 ? c.rgb * c.a : c.rgb, c.a);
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
  private readonly uLook: Record<'lit' | 'lamps' | 'tint' | 'light' | 'lightColor' | 'fire' | 'glowPass' | 'glow' | 'relief' | 'contact' | 'sun' | 'key' | 'shade' | 'rim' | 'ground' | 'groundLook' | 'glint' | 'clock' | 'cast' | 'grade' | 'view', WebGLUniformLocation>;
  /** Made the first time a level has light or weather over it. */
  private plain: { program: WebGLProgram; stageSize: WebGLUniformLocation; alpha: WebGLUniformLocation; screen: WebGLUniformLocation } | null = null;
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
    this.uLook = Object.fromEntries(
      (['lit', 'lamps', 'tint', 'light', 'lightColor', 'fire', 'glowPass', 'glow', 'relief', 'contact', 'sun', 'key', 'shade', 'rim', 'ground', 'groundLook', 'glint', 'clock', 'cast', 'grade', 'view'] as const)
        .map((n) => [n, gl.getUniformLocation(prog, `u_${n}`)!]),
    ) as typeof this.uLook;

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
    hd?: { logicalWidth: number; logicalHeight: number; lowRes?: TextureEntry; drawScale?: number; ownAlpha?: boolean; repeatX?: boolean; repeatY?: boolean }
  ): TextureEntry {
    const gl = this.gl;
    const tex = gl.createTexture()!;
    gl.bindTexture(gl.TEXTURE_2D, tex);
    gl.pixelStorei(gl.UNPACK_PREMULTIPLY_ALPHA_WEBGL, 0);
    gl.texImage2D(gl.TEXTURE_2D, 0, gl.RGBA, gl.RGBA, gl.UNSIGNED_BYTE, source);
    gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_WRAP_S, gl.CLAMP_TO_EDGE);
    gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_WRAP_T, gl.CLAMP_TO_EDGE);
    if (hd?.repeatX) gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_WRAP_S, gl.REPEAT);
    if (hd?.repeatY) gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_WRAP_T, gl.REPEAT);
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
    for (const u of ['lamps', 'relief', 'grade'] as const) gl.uniform1f(this.uLook[u], 0);
    for (const u of ['ground', 'cast'] as const) gl.uniform1i(this.uLook[u], 0);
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
    const { sun, ground, glint } = look;
    const n = Math.hypot(...sun.dir);
    gl.uniform3f(this.uLook.sun, sun.dir[0] / n, sun.dir[1] / n, sun.dir[2] / n);
    gl.uniform3f(this.uLook.key, ...sun.key);
    gl.uniform4f(this.uLook.shade, ...sun.shade, sun.dark);
    gl.uniform3f(this.uLook.rim, ...sun.rim);
    gl.uniform4f(this.uLook.groundLook, ground.patches, ground.falloff, 0, 0);
    gl.uniform4f(this.uLook.glint, (glint?.x ?? 0) + e, glint?.width ?? 1, glint?.power ?? 0, 0);
    gl.uniform2f(this.uLook.clock, look.ticks % 100000, look.world + e);
    gl.uniform1f(this.uLook.grade, look.grade);
    gl.uniform2f(this.uLook.view, this.stageWidth * this.stretchX, this.stageHeight);
  }

  private plainProgram(): NonNullable<typeof this.plain> {
    const gl = this.gl;
    if (!this.plain) {
      const program = gl.createProgram()!;
      for (const [type, src] of [[gl.VERTEX_SHADER, VERT_SRC], [gl.FRAGMENT_SHADER, PLAIN_FRAG]] as const) {
        const sh = compileShader(gl, type, src);
        gl.attachShader(program, sh);
        gl.deleteShader(sh);
      }
      // The same buffer layout as the main program.
      for (const name of ['a_pos', 'a_uvq']) gl.bindAttribLocation(program, gl.getAttribLocation(this.program, name), name);
      gl.linkProgram(program);
      if (!gl.getProgramParameter(program, gl.LINK_STATUS)) throw new Error(gl.getProgramInfoLog(program) ?? 'Program link failed');
      const at = (n: string) => gl.getUniformLocation(program, n)!;
      this.plain = { program, stageSize: at('u_stageSize'), alpha: at('u_alpha'), screen: at('u_screen') };
    }
    return this.plain;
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
      if (glowPass && sp.plain) continue;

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
      const [v0, v1] = sp.vSpan ?? (sp.flipV ? [1, 0] : [0, 1]);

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
        sp.screen
          ? 3
          : sp.ink === DIRECTOR_INK.LIGHTEST && !(look && sp.fire)
          ? 2
          : sp.ink === DIRECTOR_INK.ADD || sp.ink === DIRECTOR_INK.ADD_PIN
            ? 1
            : 0;
      if (blendMode !== currentBlendMode) {
        currentBlendMode = blendMode;
        gl.blendEquation(blendMode === 2 ? gl.MAX : gl.FUNC_ADD);
        if (blendMode === 3) gl.blendFunc(gl.ONE, gl.ONE_MINUS_SRC_COLOR);
        else gl.blendFunc(gl.SRC_ALPHA, blendMode === 1 ? gl.ONE : gl.ONE_MINUS_SRC_ALPHA);
      }

      if (sp.plain) {
        const p = this.plainProgram();
        gl.useProgram(p.program);
        gl.uniform2f(p.stageSize, widen ? this.stageWidth * this.stretchX : this.stageWidth, this.stageHeight);
        gl.uniform1f(p.alpha, Math.min(100, sp.blend) / 100);
        gl.uniform1i(p.screen, sp.screen ? 1 : 0);
        gl.activeTexture(gl.TEXTURE0);
        gl.bindTexture(gl.TEXTURE_2D, sp.texture.texture);
        gl.bufferSubData(gl.ARRAY_BUFFER, 0, vd);
        gl.drawArrays(gl.TRIANGLES, 0, 6);
        gl.useProgram(this.program);
        continue;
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
      if (look && !glowPass) {
        // Shapes from the mipmaps: only art that has them, and whose outline is in its alpha.
        const shaped = sp.texture.hd && (sp.texture.hasAlpha || keyed);
        gl.uniform1f(this.uLook.relief, shaped ? (sp.relief ?? 0) : 0);
        gl.uniform1f(this.uLook.contact, sp.contact ?? 0);
        gl.uniform1i(this.uLook.ground, bilinear ? (sp.ground ?? 0) : 0);
        gl.uniform1i(this.uLook.cast, !bilinear || !sp.cast ? 0 : sp.cast === 'shadow' ? 1 : 2);
        gl.uniform1f(this.uLook.grade, sp.cast ? 0 : look.grade);
      }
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
    if (this.plain) gl.deleteProgram(this.plain.program);
  }
}


/** A plain sprite spanning the whole original stage width (after the widen shift). */
export function isBackdrop(c: Quad2D, stageWidth: number, stretchX: number): boolean {
  const e = (stageWidth * (stretchX - 1)) / 2;
  const axisAligned = c[0].y === c[1].y && c[2].y === c[3].y && c[0].x === c[3].x && c[1].x === c[2].x;
  return axisAligned && c[0].x <= e + 1 && c[1].x >= e + stageWidth - 1;
}
