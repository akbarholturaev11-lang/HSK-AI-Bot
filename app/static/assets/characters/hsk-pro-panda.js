/* HSK AI Pro panda — reusable, visual-only Pro/Trial mascot with effects.
 *
 * ALR-28 (owner 2026-12-15): one Panda everywhere. The Panda is always the
 * shared canonical drawing (hsk-character-pack.js, loaded first on every page
 * that shows it, the public site included); there is no other panda drawing.
 *
 * API (no globals other than window.HSKProPanda):
 *   HSKProPanda.render(pose)             -> markup string ("pro" | "celebrate" | "read")
 *   HSKProPanda.mount(el, {pose, burst}) -> fills el; burst:true plays the spark burst once
 *   HSKProPanda.burst(el)                -> one-time gold spark burst around el's panda
 *   HSKProPanda.glint(el)                -> one-time gold light sweep across any card/badge
 *
 * Effects play once and settle (motion guideline); under
 * prefers-reduced-motion everything renders static. Purely decorative:
 * aria-hidden, no text, no network, no entitlement logic.
 * Styles: /assets/characters/hsk-pro-panda.css (+ /assets/brand/hsk-pro-theme.css).
 */
(function(global){
  "use strict";
  if (global.HSKProPanda) return;
  var POSES=["pro","celebrate","read"];
  function reduced(){
    try { return !!(global.matchMedia && global.matchMedia("(prefers-reduced-motion: reduce)").matches); }
    catch (_) { return false; }
  }

  function render(pose){
    pose=POSES.indexOf(pose)>=0?pose:"pro";
    return "<div class=\"hpp\" data-pose=\""+pose+"\" aria-hidden=\"true\">"
      +"<span class=\"hpp-halo\"></span>"
      +"<span class=\"hpp-figure\">"+(global.HSKCharacters&&global.HSKCharacters.pandaWardrobe
        ?global.HSKCharacters.pandaWardrobe("pro",pose):"")+"</span>"
      +"<span class=\"hpp-sparks\"></span></div>";
  }
  function burst(el){
    var host=el&&el.querySelector?(el.classList&&el.classList.contains("hpp")?el:el.querySelector(".hpp")):null;
    var layer=host&&host.querySelector(".hpp-sparks");
    if (!layer||reduced()) return;
    layer.innerHTML="";
    for (var i=0;i<8;i++){
      var s=document.createElement("i");
      s.style.setProperty("--a",(i*45+22.5)+"deg");
      s.style.setProperty("--d",(i%2?46:60)+"px");
      layer.appendChild(s);
    }
    layer.classList.remove("is-on");
    void layer.offsetWidth;
    layer.classList.add("is-on");
    global.setTimeout(function(){layer.classList.remove("is-on");layer.innerHTML="";},900);
  }
  function glint(el){
    if (!el||!el.classList||reduced()) return;
    el.classList.remove("hpp-glint");
    void el.offsetWidth;
    el.classList.add("hpp-glint");
    global.setTimeout(function(){el.classList.remove("hpp-glint");},1100);
  }
  function mount(el,opts){
    if (!el) return null;
    opts=opts||{};
    el.innerHTML=render(opts.pose);
    if (opts.burst) burst(el);
    return el.firstChild;
  }
  global.HSKProPanda={render:render,mount:mount,burst:burst,glint:glint,poses:POSES.slice()};
})(window);
