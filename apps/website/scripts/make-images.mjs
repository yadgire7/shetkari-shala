// Posters, logo and icons, made from the masters in media-src/ (not in git).
// Posters are frame 1 of each encoded clip, so video replaces them unnoticed.
import { execFileSync } from 'node:child_process';
import { mkdirSync, readFileSync, readdirSync } from 'node:fs';
import { parse } from 'node:path';
import sharp from 'sharp';

const SRC = new URL('../media-src/', import.meta.url).pathname;
const OUT = new URL('../public/media/', import.meta.url).pathname;
const PUB = new URL('../public/', import.meta.url).pathname;

const frame = (file, seek = []) =>
  execFileSync('ffmpeg', ['-v', 'error', ...seek, '-i', file, '-frames:v', '1', '-f', 'image2pipe', '-c:v', 'png', '-'], {
    maxBuffer: 64 * 1024 * 1024,
  });

async function poster(from, name, width, seek) {
  const img = sharp(frame(from, seek)).resize({ width, withoutEnlargement: true });
  await img.clone().avif({ quality: 50 }).toFile(`${OUT}${name}.avif`);
  await img.clone().jpeg({ quality: 72, mozjpeg: true }).toFile(`${OUT}${name}.jpg`);
}

await poster(`${OUT}a1-scrub.mp4`, 'a1-poster', 1600);
await poster(`${OUT}a1-m.mp4`, 'a1-poster-m', 540);
await poster(`${OUT}a2-scrub.mp4`, 'a2-poster', 1280);
await poster(`${OUT}a2-m.mp4`, 'a2-poster-m', 440);
await poster(`${OUT}a3-scrub.mp4`, 'a3-poster', 1280);
await poster(`${OUT}a3-m.mp4`, 'a3-poster-m', 560);
// The still page shows how the act ends: the seedling, fully up.
const END = ['-sseof', '-0.1'];
await poster(`${OUT}a3-scrub.mp4`, 'a3-still', 1280, END);
await poster(`${OUT}a3-m.mp4`, 'a3-still-m', 560, END);
await poster(`${OUT}a4-scrub.mp4`, 'a4-poster', 1280);
await poster(`${OUT}a4-m.mp4`, 'a4-poster-m', 640);
await poster(`${OUT}a5-scrub.mp4`, 'a5-poster', 1280);
await poster(`${OUT}a5-m.mp4`, 'a5-poster-m', 630);
await poster(`${OUT}a6-scrub.mp4`, 'a6-poster', 1280);
await poster(`${OUT}a6-m.mp4`, 'a6-poster-m', 620);
await poster(`${OUT}a6-scrub.mp4`, 'a6-still', 1280, END);
await poster(`${OUT}a6-m.mp4`, 'a6-still-m', 620, END);
await poster(`${OUT}a7-scrub.mp4`, 'a7-poster', 1600);
await poster(`${OUT}a7-m.mp4`, 'a7-poster-m', 720);
await poster(`${OUT}a7-scrub.mp4`, 'a7-still', 1600, END);
await poster(`${OUT}a7-m.mp4`, 'a7-still-m', 720, END);

// The leaf behind the footer.
await sharp(`${SRC}A8.png`).resize(1280).avif({ quality: 40 }).toFile(`${PUB}media/leaf.avif`);

// The channel's own video covers: one per playlist, and one for the sample chat.
mkdirSync(`${PUB}topics`, { recursive: true });
for (const file of readdirSync(`${SRC}topics`)) {
  const cover = sharp(`${SRC}topics/${file}`).resize(560, 315);
  const out = `${PUB}topics/${parse(file).name}`;
  await cover.clone().avif({ quality: 48 }).toFile(`${out}.avif`);
  await cover.clone().jpeg({ quality: 70, mozjpeg: true }).toFile(`${out}.jpg`);
}

// The logo is a JPG with white corners: cut it to its own circle.
const size = 1600;
const circle = Buffer.from(
  `<svg width="${size}" height="${size}"><circle cx="800" cy="800" r="796" fill="#fff"/></svg>`,
);
const logo = await sharp(readFileSync(`${SRC}shetkari_shala_logo.jpg`))
  .ensureAlpha()
  .composite([{ input: circle, blend: 'dest-in' }])
  .png()
  .toBuffer();
await sharp(logo).resize(192).webp({ quality: 88 }).toFile(`${PUB}logo.webp`);
await sharp(logo).resize(48).png({ palette: true }).toFile(`${PUB}favicon.png`);
await sharp(logo).resize(180).flatten({ background: '#FFF8EC' }).png({ palette: true }).toFile(`${PUB}apple-touch-icon.png`);
