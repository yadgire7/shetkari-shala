/** Counts the figures in a section up once. They always land on the real number. */
export function countUp(section: Element, delay = 0) {
  for (const el of section.querySelectorAll<HTMLElement>('[data-count]')) {
    const end = Number(el.dataset.count);
    if (end < 2) continue; // nothing to count
    el.textContent = '0';
    const from = performance.now() + delay;
    const tick = (now: number) => {
      const t = Math.min(1, Math.max(0, (now - from) / 1100));
      el.textContent = String(Math.round(end * (1 - (1 - t) ** 3)));
      if (t < 1) requestAnimationFrame(tick);
    };
    requestAnimationFrame(tick);
  }
}
