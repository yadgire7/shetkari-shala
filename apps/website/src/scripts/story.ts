// Picks one of three versions of the page (the classes are set in Base.astro):
//   still     reduced motion: posters, with a play button on each
//   stepped   phones and touch: short muted loops, text changes in steps. No GSAP.
//   scrubbed  desktop: scroll drives the clips. GSAP and Lenis load only here.
import { WIDE } from '../wide';
import { countUp } from './count';
import { startDaily } from './daily';

const root = document.documentElement.classList;
const media = [...document.querySelectorAll<HTMLElement>('[data-media]')];

const nav = document.querySelector<HTMLElement>('[data-mini-nav]')!;
new IntersectionObserver((entries) => {
  nav.classList.toggle('is-on', !entries.at(-1)!.isIntersecting); // the latest record
}).observe(document.querySelector('#hero')!);

startDaily();
if (!root.contains('motion')) still();
else if (root.contains('stepped')) stepped();
else import('./scrubbed').then((m) => m.start(media));

/** Downloads a whole clip, then hands it to the player. Apple says iPhones need
 *  servers that can send part of a file, which Cloudflare Pages does not do. */
async function loadClip(video: HTMLVideoElement, name: string) {
  const av1 = video.canPlayType('video/webm; codecs="av01.0.04M.08"') !== '';
  const files = matchMedia(WIDE).matches ? ['scrub.mp4'] : av1 ? ['m.webm', 'm.mp4'] : ['m.mp4'];
  const next = async () => {
    const response = await fetch(`/media/${name}-${files.shift()}`);
    if (!response.ok) throw new Error(String(response.status));
    video.src = URL.createObjectURL(await response.blob());
  };
  // A phone may claim AV1 and still fail to decode it.
  video.addEventListener('error', () => files.length && next().catch(() => {}));
  await next();
}

function still() {
  for (const button of document.querySelectorAll<HTMLButtonElement>('[data-play]')) {
    button.addEventListener('click', async () => {
      const name = button.dataset.play!;
      const video = document.querySelector<HTMLVideoElement>(`[data-media="${name}"] video`)!;
      button.disabled = true;
      try {
        await loadClip(video, name);
      } catch {
        button.disabled = false; // offline: the picture stays, and they can try again
        return;
      }
      video.controls = true;
      video.removeAttribute('tabindex');
      video.removeAttribute('aria-hidden');
      video.classList.add('is-ready');
      video.play().catch(() => {}); // refused: the controls are there
      button.remove();
    });
  }
}

function stepped() {
  const pause = document.querySelector<HTMLButtonElement>('[data-pause]')!;
  const visible = new Set<HTMLVideoElement>();
  let paused = false;

  const sync = (video: HTMLVideoElement) => {
    if (!paused && visible.has(video)) video.play().catch(() => {}); // poster stays if blocked
    else video.pause();
  };

  // Each act's clip is fetched when the act is half a screen away.
  const near = new IntersectionObserver(
    (entries) => {
      for (const { isIntersecting, target } of entries) {
        if (!isIntersecting) continue;
        near.unobserve(target);
        const box = target as HTMLElement;
        const video = box.querySelector('video')!;
        video.loop = 'loop' in box.dataset;
        video.addEventListener('playing', () => video.classList.add('is-ready'), { once: true });
        loadClip(video, box.dataset.media!).then(
          () => sync(video),
          () => setTimeout(() => near.observe(target), 5000), // offline: try again later
        );
      }
    },
    { rootMargin: '50% 0px' },
  );
  const onScreen = new IntersectionObserver(
    (entries) => {
      for (const { intersectionRatio, target } of entries) {
        const video = target.querySelector('video')!;
        // A clip that plays once waits until most of it can be seen.
        const enough = 'loop' in (target as HTMLElement).dataset ? 0.25 : 0.6;
        if (intersectionRatio >= enough) visible.add(video);
        else visible.delete(video);
        if (video.src) sync(video);
      }
      pause.hidden = visible.size === 0;
    },
    { threshold: [0.25, 0.6] },
  );
  const watch = () => media.forEach((box) => (near.observe(box), onScreen.observe(box)));
  // Clips wait until the page itself has finished loading.
  if (document.readyState === 'complete') watch();
  else addEventListener('load', watch, { once: true });

  pause.addEventListener('click', () => {
    paused = !paused;
    pause.setAttribute('aria-label', (paused ? pause.dataset.resumeLabel : pause.dataset.pauseLabel)!);
    pause.querySelector('[data-icon="pause"]')!.classList.toggle('hidden', paused);
    pause.querySelector('[data-icon="resume"]')!.classList.toggle('hidden', !paused);
    document.querySelectorAll('video').forEach(sync);
  });

  // Acts 2 to 4, and 6: words come in once the scene is mostly on screen.
  const enter = new IntersectionObserver(
    (entries) => {
      for (const { isIntersecting, target } of entries) {
        if (!isIntersecting) continue;
        enter.unobserve(target);
        target.classList.add('is-in');
        countUp(target, 800);
      }
    },
    { rootMargin: '0px 0px -55% 0px' },
  );
  document.querySelectorAll('#sprout, #topics, #problem, #harvest').forEach((section) => enter.observe(section));

  // Act 4: the chat arrives message by message as you scroll to it.
  const arrive = new IntersectionObserver(
    (entries) => {
      for (const { isIntersecting, target } of entries) {
        if (!isIntersecting) continue;
        arrive.unobserve(target);
        target.classList.add('is-in');
      }
    },
    { rootMargin: '0px 0px -15% 0px' },
  );
  document.querySelectorAll('.formula, .msg').forEach((piece) => arrive.observe(piece));

  // Act 1: which question shows depends on how far through the scene we are.
  const scene = document.querySelector<HTMLElement>('#question')!;
  const lines = [...scene.querySelectorAll('.act-line')];
  let queued = false;
  const step = () => {
    queued = false;
    const { top, height } = scene.getBoundingClientRect();
    const progress = -top / (height - innerHeight);
    const current = progress < -0.25 ? -1 : Math.min(lines.length - 1, Math.max(0, Math.floor(progress * lines.length)));
    lines.forEach((line, i) => line.classList.toggle('is-on', i === current));
  };
  addEventListener('scroll', () => {
    if (!queued) requestAnimationFrame(step);
    queued = true;
  }, { passive: true });
  step();
}
