"""What an installed iPhone app paints behind the clock (iOS 26).

The strip is outside the page. WebKit fills it with the colour of the element
that is stuck to the top edge (LocalFrameView::fixedContainerEdges, the same in
every iOS 26 branch); `theme-color` is not asked. The owner's iPhone showed the
rule on 2026-12-23: the reminder band, a low sticky bar, is one that counts,
while the red Quests page, a fixed layer of the whole screen, left the strip
cream. No test browser draws that strip, so the rule is repeated here:

- the element 4px under the middle of the top edge, or one of its parents, is
  fixed or sticky and spans the width;
- a layer as high as the screen keeps the colour that was there before;
- a lower one, over 10px high, gives its own `background-color`;
- the page is asked again only when a fixed or sticky element comes or goes.
"""

RULE = """() => {
  const W = document.documentElement.clientWidth, H = innerHeight;
  const look = ignore => {
    const all = document.createElement('style'); all.textContent = '*{pointer-events:auto!important}';
    if (ignore) document.head.append(all);
    const hit = document.elementFromPoint(W / 2, 4), colours = []; let retry = false;
    all.remove();
    for (let e = hit; e; e = e.parentElement) {
      const s = getComputedStyle(e), r = e.getBoundingClientRect(), wide = r.width >= W * .9;
      const stuck = s.position === 'fixed' || s.position === 'sticky';
      if (s.visibility !== 'visible' || Number(s.opacity) < .1) { if (stuck) retry = s.pointerEvents === 'none'; continue; }
      if (wide && r.width > 10 && r.height > 10 && !/^rgba.*, 0[)]$/.test(s.backgroundColor) && !colours.includes(s.backgroundColor)) colours.push(s.backgroundColor);
      if (!stuck || !wide) continue;
      if (r.height >= H * 1.05) { retry = s.pointerEvents === 'none'; continue; }
      if (r.height >= H * .9) return 'as before';
      return colours.length === 1 ? '#' + colours[0].match(/[0-9]+/g).slice(0, 3).map(n => (+n).toString(16).padStart(2, '0')).join('').toUpperCase() : 'mixed';
    }
    return ignore && retry ? look(false) : 'none';
  };
  return look(true);
}"""


WATCH = """rule => {
  if (window.CLOCK) return;
  const look = eval(rule); window.CLOCK = {colour: 'none'}; let last = [];
  const step = () => {
    const now = [...document.querySelectorAll('*')].filter(e => { const p = getComputedStyle(e).position; return (p === 'fixed' || p === 'sticky') && e.getClientRects().length; });
    if (now.length !== last.length || now.some((e, i) => e !== last[i])) {
      const seen = look();
      if (seen === 'none') CLOCK.colour = 'none';
      else if (seen !== 'as before') CLOCK.colour = seen;
      last = now;
    }
  };
  step(); setInterval(step, 30);
}"""


def watch_the_clock(page):
    """From now on `CLOCK.colour` is what the strip of an iPhone would show, its memory included."""
    page.evaluate(WATCH, RULE)


def wait_clock(page, colour, timeout=6000):
    try:
        page.wait_for_function("colour => CLOCK.colour === colour", arg=colour, timeout=timeout)
    except Exception:
        raise AssertionError(f"behind the clock: {page.evaluate('CLOCK.colour')}, not {colour}") from None


def behind_the_clock(page):
    """The colour iOS takes now, `as before`, or `none`."""
    return page.evaluate(RULE)
