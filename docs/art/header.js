// Hand-drawn header for Movie as Code: you direct -> an AI writes Blender code -> one timeline, hidden join -> a film.
// node header.js OUT.png   (roughjs for the sketchy strokes, resvg to rasterise, the Caveat font for the lettering)
const fs = require('fs');
const rough = require('roughjs');
const { Resvg } = require('@resvg/resvg-js');

const W = 1600, H = 760;
const gen = rough.generator();
let seed = 7;
const parts = [];
const ink = '#2b2a33';

function draw(d) {
  for (const p of gen.toPaths(d)) {
    parts.push(`<path d="${p.d}" stroke="${p.stroke}" stroke-width="${p.strokeWidth}" fill="${p.fill || 'none'}" stroke-linecap="round" stroke-linejoin="round"/>`);
  }
}
const o = (extra = {}) => Object.assign({ seed: seed++, stroke: ink, strokeWidth: 2.4, roughness: 1.3, bowing: 1.2 }, extra);
const rect = (x, y, w, h, e) => draw(gen.rectangle(x, y, w, h, o(e)));
const line = (x1, y1, x2, y2, e) => draw(gen.line(x1, y1, x2, y2, o(e)));
const ell = (x, y, w, h, e) => draw(gen.ellipse(x, y, w, h, o(e)));
const curve = (pts, e) => draw(gen.curve(pts, o(e)));
const path = (d, e) => draw(gen.path(d, o(e)));
function text(x, y, s, size, extra = '') {
  const fill = extra.includes('fill=') ? '' : `fill="${ink}"`;
  parts.push(`<text x="${x}" y="${y}" font-family="Caveat" font-size="${size}" ${fill} ${extra}>${s}</text>`);
}
function arrow(x1, y1, x2, y2, e = {}) {
  const mx = (x1 + x2) / 2, my = Math.min(y1, y2) - 34;
  curve([[x1, y1], [mx, my], [x2, y2]], Object.assign({ strokeWidth: 2.8 }, e));
  const a = Math.atan2(y2 - my, x2 - mx), L = 18;
  line(x2, y2, x2 - L * Math.cos(a - 0.45), y2 - L * Math.sin(a - 0.45), e);
  line(x2, y2, x2 - L * Math.cos(a + 0.45), y2 - L * Math.sin(a + 0.45), e);
}
const fillOpt = (c, extra = {}) => Object.assign({ fill: c, fillStyle: 'hachure', hachureGap: 7, fillWeight: 1.6 }, extra);

// ---------------------------------------------------------------- title
text(60, 112, 'Movie as Code', 96, 'font-weight="700"');
text(64, 162, 'you direct, an AI writes the Blender code, every frame is built', 38, 'fill-opacity="0.85"');
line(62, 128, 560, 124, { strokeWidth: 3, stroke: '#e07a2e', roughness: 2 });

// ---------------------------------------------------------------- 1. the director
const dx = 150, dy = 430;
ell(dx, dy - 70, 62, 62, fillOpt('#f3d2b3', { hachureGap: 9 }));           // head
line(dx, dy - 39, dx, dy + 60);                                            // body
line(dx, dy - 10, dx - 46, dy + 25); line(dx, dy - 10, dx + 50, dy - 40);  // arms (one pointing)
line(dx, dy + 60, dx - 32, dy + 128); line(dx, dy + 60, dx + 32, dy + 128); // legs
// director's chair
line(dx - 60, dy + 70, dx + 60, dy + 70, { strokeWidth: 3 });
line(dx - 52, dy + 70, dx - 70, dy + 130); line(dx + 52, dy + 70, dx + 70, dy + 130);
line(dx - 70, dy + 70, dx + 70, dy + 130, { strokeWidth: 1.6 }); line(dx + 70, dy + 70, dx - 70, dy + 130, { strokeWidth: 1.6 });
// speech bubble
path('M 70 215 Q 70 190 98 190 L 330 190 Q 356 190 356 216 L 356 282 Q 356 306 330 306 L 205 306 L 182 340 L 180 306 L 98 306 Q 70 306 70 282 Z',
  { fill: '#ffffff', fillStyle: 'solid' });
text(92, 232, 'one long take: dive', 30);
text(92, 264, 'through the cloud,', 30);
text(92, 295, 'out over the sea', 30);
text(78, 610, 'you: the director', 34, 'font-weight="700"');

// ---------------------------------------------------------------- 2. the AI writing code
arrow(330, 400, 450, 380);
const cx = 470, cy = 250;
rect(cx, cy, 250, 290, { fill: '#fffdf6', fillStyle: 'solid' });
rect(cx, cy, 250, 38, fillOpt('#cfd8f6', { hachureGap: 6 }));
text(cx + 14, cy + 28, 'scenes/below.py', 26);
const code = ['def build(sc, ctx):', '  light(sc)', '  clouds(core=JOIN)', '  sea(z=0)', '  camera(path(t))', '  title(at=18.2 s)'];
code.forEach((s, i) => text(cx + 16, cy + 76 + i * 33, s, 26));
// the AI: a small sparkle-headed helper
const ax = cx + 250, ay = cy + 300;
ell(ax, ay, 58, 50, fillOpt('#c9b8f0'));
line(ax - 12, ay - 4, ax - 12, ay + 4, { strokeWidth: 4 }); line(ax + 12, ay - 4, ax + 12, ay + 4, { strokeWidth: 4 });
path(`M ${ax} ${ay - 46} L ${ax + 6} ${ay - 34} L ${ax + 18} ${ay - 30} L ${ax + 6} ${ay - 26} L ${ax} ${ay - 14} L ${ax - 6} ${ay - 26} L ${ax - 18} ${ay - 30} L ${ax - 6} ${ay - 34} Z`,
  fillOpt('#f2c14e', { fillStyle: 'solid' }));
text(cx + 2, 610, 'an AI writes Blender code', 34, 'font-weight="700"');

// ---------------------------------------------------------------- 3. one timeline, a hidden join
arrow(745, 390, 830, 370);
const fx = 840, fy = 238, fw = 150, fh = 110, gap = 18;
rect(fx - 16, fy - 26, 3 * fw + 2 * gap + 32, fh + 52, fillOpt('#3b3a44', { fillStyle: 'solid', stroke: '#3b3a44' }));
for (let i = 0; i < 9; i++) {           // sprocket holes
  rect(fx - 6 + i * 56, fy - 20, 22, 12, { fill: '#fbf8f1', fillStyle: 'solid', stroke: '#fbf8f1', strokeWidth: 1, roughness: 0.6 });
  rect(fx - 6 + i * 56, fy + fh + 12, 22, 12, { fill: '#fbf8f1', fillStyle: 'solid', stroke: '#fbf8f1', strokeWidth: 1, roughness: 0.6 });
}
// frame 1: above the clouds at sunrise
let x = fx;
rect(x, fy, fw, fh, { fill: '#f6d9a8', fillStyle: 'solid' });
ell(x + 112, fy + 34, 26, 26, fillOpt('#f0a63a', { fillStyle: 'solid' }));
for (const [ux, uy, s] of [[x + 30, fy + 82, 46], [x + 74, fy + 92, 54], [x + 118, fy + 84, 40]]) ell(ux, uy, s, s * 0.55, { fill: '#ffffff', fillStyle: 'solid' });
// frame 2: inside the cloud (the hidden join)
x = fx + fw + gap;
rect(x, fy, fw, fh, fillOpt('#d9dde3', { fillStyle: 'cross-hatch', hachureGap: 9, fillWeight: 1 }));
// frame 3: below, over the sea, the title
x = fx + 2 * (fw + gap);
rect(x, fy, fw, fh / 2, { fill: '#f3c99a', fillStyle: 'solid' });
rect(x, fy + fh / 2, fw, fh / 2, fillOpt('#2f7f8c', { hachureGap: 5 }));
ell(x + 100, fy + fh / 2 - 2, 30, 30, fillOpt('#e8743b', { fillStyle: 'solid' }));
text(x + 14, fy + 36, 'MOVIE AS CODE', 17, 'font-weight="700"');
// the timeline under the strip: two scenes overlapping at the join
const ty = fy + fh + 78;
line(fx - 10, ty, fx + 3 * fw + 2 * gap + 10, ty, { strokeWidth: 2 });
for (let i = 0; i <= 6; i++) line(fx - 10 + i * 82, ty - 7, fx - 10 + i * 82, ty + 7, { strokeWidth: 1.8 });
rect(fx - 10, ty + 18, 280, 34, fillOpt('#9bc4e8'));
text(fx, ty + 44, 'above', 28);
rect(fx + 216, ty + 62, 300, 34, fillOpt('#8fd0b8'));
text(fx + 380, ty + 88, 'below', 28);
ell(fx + 244, ty + 56, 92, 104, { strokeWidth: 2.2, stroke: '#e07a2e', strokeLineDash: [7, 7] });
text(fx + 288, ty - 18, 'hidden join', 30, 'fill="#c2601f"');
curve([[fx + 330, ty - 28], [fx + 300, fy + fh + 40], [fx + fw + gap + fw / 2, fy + fh + 30]], { stroke: '#e07a2e', strokeWidth: 2 });
text(fx + 30, 610, 'one timeline, one continuous shot', 34, 'font-weight="700"');

// ---------------------------------------------------------------- 4. the film
arrow(1335, 380, 1362, 362);
const sx = 1370, sy = 250;
rect(sx, sy, 170, 120, fillOpt('#1f2430', { fillStyle: 'solid', stroke: ink }));
ell(sx + 118, sy + 52, 34, 34, fillOpt('#ffb347', { fillStyle: 'solid' }));
rect(sx + 10, sy + 70, 150, 40, fillOpt('#2f7f8c', { hachureGap: 5 }));
line(sx + 85, sy + 120, sx + 85, sy + 150); line(sx + 45, sy + 152, sx + 125, sy + 152, { strokeWidth: 3 });
text(sx + 40, sy + 196, 'HDR10', 38, 'font-weight="700"');
for (let i = 0; i < 3; i++) curve([[sx + 182 + i * 12, sy + 30 - i * 6], [sx + 194 + i * 14, sy + 60], [sx + 182 + i * 12, sy + 90 + i * 6]], { strokeWidth: 2 });
text(sx - 18, 610, 'a film, not a guess', 34, 'font-weight="700"');

// ---------------------------------------------------------------- the review loop
const ly = 680;
curve([[1470, 640], [1300, ly + 40], [800, ly + 52], [300, ly + 40], [150, 640]], { strokeWidth: 2.2, strokeLineDash: [10, 8] });
line(150, 640, 142, 664); line(150, 640, 170, 658);
text(560, ly + 36, 'you look at stills and drafts and approve every step', 32, 'fill-opacity="0.85"');

const svg = `<svg xmlns="http://www.w3.org/2000/svg" width="${W}" height="${H}" viewBox="0 0 ${W} ${H}">
<rect width="100%" height="100%" fill="#fbf8f1"/>
${parts.join('\n')}
</svg>`;
fs.writeFileSync(process.argv[2].replace(/\.png$/, '.svg'), svg);
const png = new Resvg(svg, { font: { fontFiles: [__dirname + '/Caveat.ttf'], loadSystemFonts: false, defaultFontFamily: 'Caveat' },
  fitTo: { mode: 'width', value: W } }).render().asPng();
fs.writeFileSync(process.argv[2], png);
console.log('wrote', process.argv[2]);
