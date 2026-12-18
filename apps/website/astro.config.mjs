import tailwindcss from '@tailwindcss/vite';
import { defineConfig } from 'astro/config';

export default defineConfig({
  // With www: the bare domain can't point at Cloudflare while its DNS is at GoDaddy.
  site: 'https://www.shetkarishala.com',
  vite: { plugins: [tailwindcss()] },
});
