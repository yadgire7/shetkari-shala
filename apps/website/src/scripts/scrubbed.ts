import gsap from 'gsap';
import { ScrollTrigger } from 'gsap/ScrollTrigger';
import Lenis from 'lenis';
import { countUp } from './count';

gsap.registerPlugin(ScrollTrigger);
ScrollTrigger.config({ ignoreMobileResize: true });

/** Ties a clip's time to a scene's scroll. The poster shows until the clip is in. */
function scrub(box: HTMLElement) {
  const video = box.querySelector('video')!;
  const scene = box.closest<HTMLElement>('.scene')!;
  let target = 0;
  let shown = 0;
  let requested = false;

  const load = async () => {
    if (requested) return;
    requested = true;
    try {
      // The whole file, so seeking never waits on the network.
      const response = await fetch(`/media/${box.dataset.media}-scrub.mp4`);
      if (!response.ok) throw new Error(String(response.status));
      video.src = URL.createObjectURL(await response.blob());
      video.addEventListener('loadeddata', () => {
        video.currentTime = shown = target * video.duration;
        video.addEventListener('seeked', () => video.classList.add('is-ready'), { once: true });
        gsap.ticker.add(follow);
      }, { once: true });
      video.load();
    } catch {
      requested = false; // offline or blocked: the poster stays, and a later visit retries
    }
  };

  const follow = () => {
    if (video.seeking) return; // never queue seeks faster than the decoder answers
    const goal = target * (video.duration - 0.05);
    if (Math.abs(goal - shown) < 0.01) return;
    shown += (goal - shown) * 0.25;
    video.currentTime = shown;
  };

  ScrollTrigger.create({
    trigger: scene,
    start: 'top top',
    end: 'bottom bottom',
    onUpdate: (self) => (target = self.progress),
    onRefresh: (self) => (target = self.progress),
  });
  ScrollTrigger.create({ trigger: scene, start: 'top 200%', end: 'bottom top', onToggle: (self) => self.isActive && load() });
}

function hero() {
  gsap
    .timeline({ scrollTrigger: { trigger: '#hero', start: 'top top', end: 'bottom bottom', scrub: true } })
    .to('[data-hero-cue]', { opacity: 0, duration: 0.12, ease: 'none' }, 0)
    .to('[data-hero-copy]', { opacity: 0, yPercent: -18, duration: 0.25, ease: 'power1.in' }, 0.55)
    .to('[data-hero-night]', { opacity: 1, duration: 0.18, ease: 'none' }, 0.82);
}

function question() {
  const lines = gsap.utils.toArray<HTMLElement>('#question .act-line');
  const tl = gsap.timeline({
    scrollTrigger: { trigger: '#question', start: 'top top', end: 'bottom bottom', scrub: true },
  });
  // The last question leaves before the end: the beat is the seed, alone in the soil.
  const slot = 0.29;
  lines.forEach((line, i) => {
    const at = i * slot;
    // The first question is already there when the scene arrives.
    if (i === 0) gsap.set(line, { opacity: 1 });
    else tl.fromTo(line, { opacity: 0, y: 48 }, { opacity: 1, y: 0, duration: 0.06, ease: 'power2.out' }, at);
    tl.to(line, { opacity: 0, y: -48, duration: 0.05, ease: 'power1.in' }, at + slot - 0.05);
  });
  // A slow push towards the seed, which the clip itself barely has.
  tl.fromTo('[data-question-media]', { scale: 1 }, { scale: 1.14, transformOrigin: '63% 70%', duration: 1, ease: 'none' }, 0);
}

function sprout() {
  const section = document.querySelector('#sprout')!;
  const [, second] = gsap.utils.toArray<HTMLElement>('.sprout-part');
  const stats = gsap.utils.toArray<HTMLElement>('.sprout-stat');
  gsap
    .timeline({ scrollTrigger: { trigger: section, start: 'top top', end: 'bottom bottom', scrub: true } })
    // Light comes back as the seedling breaks the soil.
    .fromTo('[data-sprout-dim]', { opacity: 0.55 }, { opacity: 0, duration: 0.3, ease: 'none' }, 0)
    .fromTo(second, { opacity: 0, y: 40 }, { opacity: 1, y: 0, duration: 0.1, ease: 'power2.out' }, 0.14)
    .fromTo(stats, { opacity: 0, y: 40 }, { opacity: 1, y: 0, duration: 0.08, stagger: 0.07, ease: 'power2.out' }, 0.36)
    .to({}, { duration: 0.34 });
  // The count runs on time, not scroll, so nobody is left looking at a half-counted number.
  ScrollTrigger.create({ trigger: section, start: '23% top', once: true, onEnter: () => countUp(section) });

  for (const leaf of gsap.utils.toArray<HTMLElement>('[data-leaf]')) {
    const depth = Number(leaf.dataset.leaf);
    gsap.fromTo(
      leaf,
      { y: `${depth}vh` },
      { y: `${-depth / 4}vh`, ease: 'none', scrollTrigger: { trigger: section, start: 'top bottom', end: 'bottom top', scrub: true } },
    );
  }
}

/** Scrolling down moves the cards sideways. */
function topics(lenis: Lenis) {
  const strip = document.querySelector<HTMLElement>('[data-strip]')!;
  const last = strip.lastElementChild as HTMLElement;
  strip.scrollLeft = 0;
  strip.classList.add('is-driven');
  // Ends with the last card as far from the right edge as the first was from the left.
  const inset = () => parseFloat(getComputedStyle(strip).paddingLeft);
  const distance = () => Math.max(0, last.offsetLeft + last.offsetWidth + inset() - strip.clientWidth);

  // A short rest at both ends, so the first and last cards can be read.
  const rest = 0.06;
  const trigger = gsap
    .timeline({
      scrollTrigger: { trigger: '#topics', start: 'top top', end: 'bottom bottom', scrub: true, invalidateOnRefresh: true },
    })
    .to(strip, { x: () => -distance(), duration: 1 - 2 * rest, ease: 'none' }, rest)
    .to({}, { duration: rest }).scrollTrigger!;

  // Tabbing to a card that is off screen scrolls the page to it.
  strip.addEventListener('focusin', (event) => {
    const card = event.target as HTMLElement;
    if (!card.matches(':focus-visible')) return;
    const item = card.closest('li')!;
    const along = Math.min(1, (item.offsetLeft - inset()) / distance());
    lenis.scrollTo(trigger.start + (trigger.end - trigger.start) * (rest + along * (1 - 2 * rest)), { duration: 0.6 });
  });
}

function problem(lenis: Lenis) {
  const [, second] = gsap.utils.toArray<HTMLElement>('.problem-part');
  const messages = gsap.utils.toArray<HTMLElement>('.msg');
  const body = '.problem-body';
  const rise = { opacity: 0, y: 32 };
  const rest = { opacity: 1, y: 0, duration: 0.05, ease: 'power2.out' };
  const tl = gsap
    .timeline({ scrollTrigger: { trigger: '#problem', start: 'top top', end: 'bottom bottom', scrub: true } })
    .fromTo(second, rise, rest, 0.13)
    .to('.problem-head', { opacity: 0, y: -40, duration: 0.06, ease: 'power1.in' }, 0.36)
    .to('[data-problem-dim]', { opacity: 1, duration: 0.1, ease: 'none' }, 0.36)
    .set(body, { pointerEvents: 'auto' }, 0.42)
    .fromTo('.formula', rise, rest, 0.42)
    .fromTo('.chat', rise, rest, 0.44);
  gsap.set(body, { pointerEvents: 'none' });
  // The farmer's first message fills in the four parts; the last reply is the answer.
  const at = [0.46, 0.56, 0.66, 0.75];
  messages.forEach((message, i) => tl.fromTo(message, rise, rest, at[i]));
  tl.fromTo('.formula-example', { opacity: 0 }, { opacity: 1, duration: 0.03, stagger: 0.012, ease: 'none' }, at[0] + 0.02)
    .fromTo('.formula-answer', { opacity: 0.35 }, { opacity: 1, duration: 0.05, ease: 'none' }, at[3])
    .to({}, { duration: 1 - at[3] - 0.05 }, at[3] + 0.05);

  showOnFocus(body, tl, lenis);
}

/** The sun comes up, then the invitation and the three buttons. */
function harvest(lenis: Lenis) {
  const copy = '.harvest-copy';
  const tl = gsap
    .timeline({ scrollTrigger: { trigger: '#harvest', start: 'top top', end: 'bottom bottom', scrub: true } })
    .fromTo('[data-harvest-night]', { opacity: 0.6 }, { opacity: 0, duration: 0.2, ease: 'none' }, 0)
    .fromTo('[data-harvest-haze]', { opacity: 0 }, { opacity: 1, duration: 0.2, ease: 'none' }, 0)
    .fromTo('[data-harvest-top]', { opacity: 1 }, { opacity: 0, duration: 0.2, ease: 'none' }, 0)
    .set(copy, { pointerEvents: 'auto' }, 0.2)
    .fromTo('.harvest-part', { opacity: 0, y: 40 }, { opacity: 1, y: 0, duration: 0.12, stagger: 0.09, ease: 'power2.out' }, 0.2)
    .to({}, { duration: 0.41 });
  gsap.set(copy, { pointerEvents: 'none' });
  showOnFocus(copy, tl, lenis);
}

/** Tabbing to a link that has not appeared yet scrolls to where it has. */
function showOnFocus(container: string, tl: gsap.core.Timeline, lenis: Lenis) {
  const trigger = tl.scrollTrigger!;
  document.querySelector(container)!.addEventListener('focusin', (event) => {
    if ((event.target as HTMLElement).matches(':focus-visible')) {
      lenis.scrollTo(trigger.start + (trigger.end - trigger.start) * 0.9, { duration: 0.6 });
    }
  });
}

export async function start(media: HTMLElement[]) {
  await document.fonts.ready;

  // One animation loop for everything: GSAP's ticker drives Lenis.
  const lenis = new Lenis({ anchors: true });
  lenis.on('scroll', ScrollTrigger.update);
  gsap.ticker.add((time) => lenis.raf(time * 1000));
  gsap.ticker.lagSmoothing(0);

  // Changes the section's height, so it comes before anything is measured.
  document.querySelector('#problem')!.classList.add('is-driven');

  hero();
  question();
  sprout();
  topics(lenis);
  problem(lenis);
  harvest(lenis);
  // Clips start downloading only after the page itself has loaded.
  const clips = () => {
    media.forEach(scrub);
    ScrollTrigger.refresh();
  };
  if (document.readyState === 'complete') clips();
  else addEventListener('load', clips, { once: true });
}
