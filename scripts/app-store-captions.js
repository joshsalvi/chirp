// Captioned App Store screenshots (6.9-inch iPhone, 1320 x 2868): headline,
// a line, and the screen in a phone frame.
//   npm i @fontsource/lora@5.1.0 @fontsource/dm-sans@5.1.0   (in the folder you run from)
//   node app-store-captions.js <plain screenshots dir> <out dir>
// Plain screenshots come from monitor/chirp-ss-5.py (app-store/raw-<date>).
const { chromium } = require('playwright');
const fs = require('fs'), path = require('path');
const SRC = process.argv[2];
const OUT = process.argv[3] || 'out';
fs.mkdirSync(OUT, { recursive: true });
const F = 'node_modules/@fontsource';
const font = (fam, file, w) => `@font-face{font-family:'${fam}';font-weight:${w};src:url(data:font/woff2;base64,${fs.readFileSync(path.join(F, file)).toString('base64')}) format('woff2')}`;
const FONTS = font('Lora', 'lora/files/lora-latin-600-normal.woff2', 600) + font('DM Sans', 'dm-sans/files/dm-sans-latin-400-normal.woff2', 400) + font('DM Sans', 'dm-sans/files/dm-sans-latin-500-normal.woff2', 500);
// [output name, headline, line under it, yellow label, plain screenshot]
const SHOTS = [
  ['1-today.png', 'Who came by today?', 'Open the app and find out.', 'Free · try it without an account', 'standard.png'],
  ['2-recording.png', 'Listen to any of them', 'Chirp keeps the recording, so you can check.', '', 'woodpecker.png'],
  ['3-owl.png', 'It listens at night too', "You'll be surprised who's out there.", '', 'owl.png'],
  ['4-bird.png', 'Get to know the regulars', 'Photos, songs, and when each one visits.', '', 'bluebird.png'],
  ['5-life-list.png', 'Your list fills in by itself', 'Every kind of bird your yard has had.', '', 'life-list.png'],
  ['6-field-guide.png', 'Who else is around?', "Birds near you this month that you haven't heard yet.", '', 'field-guide.png'],
  ['7-live-detect.png', 'Works on a walk', 'Hold up your iPhone and it names the birds.', '', 'live-detect.png'],
  ['8-notifications.png', 'Get told about new birds', "Or only the one you've been waiting for.", '', 'notifications.png'],
];
const html = (img, h, sub, pill) => `<!doctype html><html><head><style>${FONTS}
*{margin:0;box-sizing:border-box}
html,body{width:1320px;height:2868px;overflow:hidden}
body{background:radial-gradient(ellipse 1100px 820px at 50% 0%,rgba(212,175,55,.30),rgba(212,175,55,0) 70%),linear-gradient(180deg,#14200f 0%,#0b130a 55%,#070c06 100%);
 display:flex;flex-direction:column;align-items:center;font-family:'DM Sans',sans-serif;color:#f4efe2}
h1{white-space:nowrap;font-family:'Lora',serif;font-weight:600;font-size:118px;letter-spacing:-1.5px;line-height:1.05;margin-top:150px;text-align:center;padding:0 70px}
p{font-size:52px;color:rgba(244,239,226,.72);margin-top:30px;text-align:center;padding:0 90px;line-height:1.25}
.pill{margin-top:38px;padding:18px 44px;border-radius:999px;background:#f2c230;color:#1b1a0e;font-weight:500;font-size:44px;box-shadow:0 10px 40px rgba(242,194,48,.35)}
.phone{position:absolute;top:${pill ? 640 : 560}px;width:1010px;border-radius:96px;padding:22px;background:#0c0f0b;
 border:3px solid rgba(255,255,255,.14);box-shadow:0 40px 120px rgba(0,0,0,.65),0 0 0 2px rgba(0,0,0,.6)}
.phone img{display:block;width:100%;border-radius:76px}
</style></head><body><h1>${h}</h1><p>${sub}</p>${pill ? `<div class="pill">${pill}</div>` : ''}
<div class="phone"><img src="data:image/png;base64,${fs.readFileSync(path.join(SRC, img)).toString('base64')}"></div></body></html>`;
(async () => {
  const b = await chromium.launch();
  const p = await b.newPage({ viewport: { width: 1320, height: 2868 }, deviceScaleFactor: 1 });
  for (const [out, h, sub, pill, img] of SHOTS) {
    await p.setContent(html(img, h, sub, pill), { waitUntil: 'load' });
    await p.evaluate(async () => {
      await document.fonts.ready
      const h = document.querySelector('h1'); let f = 118
      while (h.scrollWidth > 1200 && f > 80) { f -= 2; h.style.fontSize = f + 'px' }
    });
    await p.screenshot({ path: path.join(OUT, out) });
    console.log('ok', out);
  }
  await b.close();
})();
