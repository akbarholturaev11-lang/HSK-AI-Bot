/* Onboarding on a wide screen: Li walks to the next stop of the road together
 * with the painting (course-wide-entry.css). The pages draw Li anew on every
 * step, so the way from the last stop is played on the new drawing. */
(function (root) {
  "use strict";
  var doc = root.document, stage = doc.getElementById("stage"), wide = root.matchMedia("(min-width:900px) and (min-height:560px)");
  if (!stage || !root.MutationObserver || !stage.animate) return;
  var last = null;
  function walk() {
    var li = stage.querySelector(".panda,.big"), screen = doc.body.dataset.screen;
    if (!li || !wide.matches) { last = null; return; }
    var box = li.getBoundingClientRect(), from = last;
    last = { screen: screen, x: box.left, y: box.top };
    if (!from || from.screen === screen || root.matchMedia("(prefers-reduced-motion:reduce)").matches) return;
    li.animate([{ transform: "translate(" + (from.x - box.left) + "px," + (from.y - box.top) + "px)" }, { transform: "none" }], { duration: 900, easing: "cubic-bezier(.45,.05,.3,1)" });
    if (li.firstElementChild) li.firstElementChild.animate([{ transform: "none" }, { transform: "translateY(-3%) rotate(-2deg)" }, { transform: "none" }, { transform: "translateY(-3%) rotate(2deg)" }, { transform: "none" }], { duration: 450, iterations: 2 });
  }
  new root.MutationObserver(walk).observe(stage, { childList: true });
  walk();
})(window);
