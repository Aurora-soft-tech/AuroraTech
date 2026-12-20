// The light that runs along the threads of a page's line drawing (assets/art/*.svg).
// The drawing itself stays a still picture: an animated SVG is painted again as a whole for every
// frame, which keeps the processor busy all the time. Only the few moving lights are drawn here,
// on a small canvas over the picture.
const WIDTH = 600, HEIGHT = 500; // the drawings' own measurements
const SPARK = 0.05;              // length of a light, as a part of its thread

/** @returns {Promise<((t: number) => void) | null>} draws the lights at time t (seconds) */
export async function setupDrawing(figure) {
  const img = figure?.querySelector('img');
  if (!img) return null;
  const answer = await fetch(img.currentSrc || img.src);
  if (!answer.ok) return null;
  const svg = new DOMParser().parseFromString(await answer.text(), 'image/svg+xml');
  const measure = document.createElementNS('http://www.w3.org/2000/svg', 'path');
  const lights = [...svg.querySelectorAll('#lights path')].map((p) => {
    const d = p.getAttribute('d');
    measure.setAttribute('d', d);
    return { path: new Path2D(d), length: measure.getTotalLength(), color: p.getAttribute('stroke'), width: +p.getAttribute('stroke-width'), every: +p.dataset.every, from: +p.dataset.from };
  });
  if (!lights.length) return null;

  const canvas = document.createElement('canvas');
  const ctx = canvas.getContext('2d');
  if (!ctx) return null;
  let scale = 0;
  new ResizeObserver(([entry]) => {
    const { width, height } = entry.contentRect;
    const dpr = Math.min(window.devicePixelRatio || 1, 2);
    canvas.width = Math.round(width * dpr);
    canvas.height = Math.round(height * dpr);
    scale = canvas.width / WIDTH;
  }).observe(canvas);
  img.after(canvas);

  return (t) => {
    if (!scale) return;
    ctx.setTransform(scale, 0, 0, scale, 0, 0);
    ctx.clearRect(0, 0, WIDTH, HEIGHT);
    ctx.lineCap = 'round';
    for (const { path, length, color, width, every, from } of lights) {
      const spark = length * SPARK;
      ctx.setLineDash([spark, length - spark]);
      ctx.lineDashOffset = -length * ((from + t / every) % 1);
      ctx.strokeStyle = color;
      ctx.lineWidth = width;
      ctx.stroke(path);
    }
  };
}
