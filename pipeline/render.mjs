// Renders a film's index.html frame by frame with headless Chromium and pipes the frames to ffmpeg.
//   node pipeline/render.mjs films/<id> <out.mp4> [fps=page FPS] [crf=18]
// A lower fps makes a quick draft at full size (a device scale below 1 changes Chromium's layout, so drafts never shrink the page).
// The page must follow the skill's build contract: window.DUR, window.FPS, window.READY (promise)
// and window.seek(t) (may return a promise). Time is the only input.
// The film folder is served over a local HTTP server, so the page can fetch voice.json,
// timeline.json and assets/ (file:// would block fetch).
import { chromium } from "playwright";
import { spawn } from "node:child_process";
import { once } from "node:events";
import http from "node:http";
import fs from "node:fs";
import path from "node:path";

const [filmDir, outFile, fpsArg, crfArg] = process.argv.slice(2);
if (!filmDir || !outFile) { console.error("usage: render.mjs films/<id> out.mp4 [fps] [crf]"); process.exit(2); }
const root = path.resolve(filmDir);
const film = JSON.parse(fs.readFileSync(path.join(root, "film.json"), "utf8"));
const W = film.width ?? 1920, H = film.height ?? 1080;
const crf = String(crfArg ?? 18);

const TYPES = { ".html": "text/html", ".js": "text/javascript", ".mjs": "text/javascript", ".json": "application/json",
  ".css": "text/css", ".png": "image/png", ".jpg": "image/jpeg", ".jpeg": "image/jpeg", ".svg": "image/svg+xml",
  ".webp": "image/webp", ".woff2": "font/woff2", ".woff": "font/woff", ".ttf": "font/ttf", ".otf": "font/otf",
  ".wav": "audio/wav", ".mp3": "audio/mpeg" };
const server = http.createServer((req, res) => {
  const rel = decodeURIComponent(new URL(req.url, "http://x").pathname);
  const file = path.join(root, rel === "/" ? "index.html" : rel);
  if (!file.startsWith(root) || !fs.existsSync(file) || fs.statSync(file).isDirectory()) { res.writeHead(404); return res.end(); }
  res.writeHead(200, { "Content-Type": TYPES[path.extname(file).toLowerCase()] ?? "application/octet-stream" });
  fs.createReadStream(file).pipe(res);
});
server.listen(0, "127.0.0.1");
await once(server, "listening");
const url = `http://127.0.0.1:${server.address().port}/index.html`;

const browser = await chromium.launch({ args: ["--force-color-profile=srgb", "--font-render-hinting=none", "--disable-lcd-text"] });
const page = await (await browser.newContext({ viewport: { width: W, height: H }, deviceScaleFactor: 1 })).newPage();
const errors = [];
page.on("pageerror", e => errors.push(String(e)));
page.on("console", m => {
  if (m.type() !== "error") return;
  // A missing optional file (voice.json before the first voice run) is the page's to handle.
  if (m.text().startsWith("Failed to load resource")) console.warn("warn:", m.text(), m.location()?.url ?? "");
  else errors.push(m.text());
});
await page.goto(url, { waitUntil: "load" });
await page.evaluate(async () => { await window.READY; await document.fonts.ready; });
const { DUR, FPS: pageFps } = await page.evaluate(() => ({ DUR: window.DUR, FPS: window.FPS }));
const FPS = Number(fpsArg || pageFps);
if (!(DUR > 0) || !(FPS > 0)) { console.error("page must set window.DUR and window.FPS"); process.exit(1); }
if (errors.length) { console.error("page errors:\n" + errors.join("\n")); process.exit(1); }

const frames = Math.round(DUR * FPS);
const ff = spawn("ffmpeg", ["-hide_banner", "-loglevel", "error", "-y", "-f", "image2pipe", "-framerate", String(FPS),
  "-c:v", "png", "-i", "-", "-c:v", "libx264", "-preset", FPS < pageFps ? "veryfast" : "medium", "-crf", crf,
  "-pix_fmt", "yuv420p", "-r", String(FPS), outFile], { stdio: ["pipe", "inherit", "inherit"] });

const t0 = Date.now();
let lastPct = -1;
for (let i = 0; i < frames; i++) {
  await page.evaluate(t => window.seek(t), i / FPS);
  const buf = await page.screenshot({ type: "png" });
  if (!ff.stdin.write(buf)) await once(ff.stdin, "drain");
  if (errors.length) { console.error(`page error at frame ${i}:\n` + errors.join("\n")); ff.kill(); process.exit(1); }
  const pct = Math.floor((100 * (i + 1)) / frames);
  if (pct % 5 === 0 && pct !== lastPct) {
    lastPct = pct;
    const s = (Date.now() - t0) / 1000;
    console.log(`render ${pct}%  frame ${i + 1}/${frames}  ${s.toFixed(0)} s elapsed, ~${((s / (i + 1)) * (frames - i - 1)).toFixed(0)} s left`);
  }
}
ff.stdin.end();
const [code] = await once(ff, "close");
await browser.close();
server.close();
if (code !== 0) { console.error("ffmpeg failed"); process.exit(1); }
console.log(`wrote ${outFile}: ${frames} frames at ${FPS} fps, ${W}x${H}`);
