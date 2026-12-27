import { pxScale, text } from './canvasKit.ts';

/** Face, rim and ribbon of the bronze, silver and gold medals. */
const COLOURS = [
  { light: '#ffd9b0', mid: '#cd7f3f', dark: '#7d4318' },
  { light: '#ffffff', mid: '#b9c6d6', dark: '#65758a' },
  { light: '#fff6c2', mid: '#ffc93c', dark: '#a86a08' },
];

/** A medal `r` in radius centred on x, y: bronze, silver or gold (1..3); 0 draws an empty place for one. */
export function drawMedal(g: CanvasRenderingContext2D, x: number, y: number, r: number, medal: number, ribbon = false): void {
  const c = COLOURS[medal - 1];
  if (!c) {
    g.beginPath();
    g.arc(x, y, r - 0.5, 0, Math.PI * 2);
    g.strokeStyle = 'rgba(160, 210, 255, 0.35)';
    g.lineWidth = 1;
    g.stroke();
    return;
  }
  if (ribbon) {
    for (const side of [-1, 1]) {
      g.beginPath();
      g.moveTo(x + side * r * 0.1, y - r * 0.6);
      g.lineTo(x + side * r * 0.75, y - r * 2.1);
      g.lineTo(x + side * r * 1.35, y - r * 1.9);
      g.lineTo(x + side * r * 0.75, y - r * 0.4);
      g.closePath();
      g.fillStyle = side < 0 ? '#e2540a' : '#ff8a2a';
      g.fill();
    }
  }
  g.save();
  g.shadowColor = 'rgba(0, 0, 0, 0.45)';
  g.shadowBlur = r * 0.35 * pxScale(g);
  const rim = g.createLinearGradient(x - r, y - r, x + r, y + r);
  rim.addColorStop(0, c.light);
  rim.addColorStop(0.5, c.mid);
  rim.addColorStop(1, c.dark);
  g.beginPath();
  g.arc(x, y, r, 0, Math.PI * 2);
  g.fillStyle = rim;
  g.fill();
  g.restore();
  const face = g.createLinearGradient(x - r, y - r, x + r, y + r);
  face.addColorStop(0, c.dark);
  face.addColorStop(0.35, c.mid);
  face.addColorStop(1, c.light);
  g.beginPath();
  g.arc(x, y, r * 0.8, 0, Math.PI * 2);
  g.fillStyle = face;
  g.fill();
  // A star, the same on all three: the metal tells them apart.
  g.beginPath();
  for (let i = 0; i < 10; i++) {
    const a = -Math.PI / 2 + (i * Math.PI) / 5;
    const d = r * (i % 2 ? 0.24 : 0.58);
    g.lineTo(x + Math.cos(a) * d, y + Math.sin(a) * d);
  }
  g.closePath();
  g.fillStyle = c.dark;
  g.fill();
}

/** "● 3  ● 2  ● 1": how many gold, silver and bronze medals. Returns the right edge. */
export function medalTally(g: CanvasRenderingContext2D, x: number, y: number, medals: readonly number[], size = 11): number {
  for (const m of [3, 2, 1]) {
    drawMedal(g, x + size * 0.45, y - size * 0.36, size * 0.45, m);
    const n = String(medals.filter((v) => v === m).length);
    text(g, n, x + size * 1.15, y, size, '#fff', 700);
    x += size * 2.3;
  }
  return x;
}
