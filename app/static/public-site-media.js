// One clock for the actual course, lesson, dialogue and AI-help recordings.
(function () {
  "use strict";
  if (window.HSKProPanda) {
    document.querySelectorAll("[data-panda-pose]").forEach(function (visual) {
      window.HSKProPanda.mount(visual, {pose: visual.dataset.pandaPose});
    });
  }
  // The Panda behind the hero changes its pose together with the background colour.
  var poses = {map: "cheer", path: "teach", word: "write", voice: "listen", dialogue: "say", ai: "ask"};
  var hero = document.querySelector(".home-hero");
  var pandas = document.createElement("div");
  function showPanda(name) {
    Array.prototype.forEach.call(pandas.children, function (panda) {
      panda.classList.toggle("is-on", panda.dataset.pose === poses[name]);
    });
  }
  if (hero && window.HSKPandaScenes) {
    pandas.className = "scene-pandas";
    pandas.setAttribute("aria-hidden", "true");
    pandas.innerHTML = Object.keys(poses).map(function (name) {
      return '<span data-pose="' + poses[name] + '">' + window.HSKPandaScenes.svg(poses[name], .9, "-10 0 124 110") + "</span>";
    }).join("");
    hero.prepend(pandas);
    showPanda("map");
  }
  var video = document.querySelector("[data-product-video]");
  if (!video) return;
  var motion = matchMedia("(prefers-reduced-motion: reduce)");
  var data = matchMedia("(prefers-reduced-data: reduce)");
  var visible = false;
  var failed = false;
  var wantsMotion = true;
  function scene() {
    var seconds = video.currentTime;
    var name = seconds < 1.65 ? "map" : seconds < 4 ? "path" : seconds < 7.5 ? "word" :
      seconds < 10 ? "voice" : seconds < 14.4 ? "dialogue" : "ai";
    if (document.body.dataset.scene === name) return;
    document.body.dataset.scene = name;
    showPanda(name);
  }
  function update() {
    if (failed || !visible || document.hidden || !wantsMotion || motion.matches ||
        data.matches || (navigator.connection && navigator.connection.saveData)) {
      video.pause();
      return;
    }
    if (!video.src) video.src = video.dataset.src;
    video.muted = true;
    video.play().catch(function () { /* Browser power saving may block autoplay. */ });
  }
  video.addEventListener("timeupdate", scene);
  video.addEventListener("error", function () {
    failed = true;
    delete document.body.dataset.scene;
    showPanda("map");
    var poster = new Image(video.width, video.height);
    poster.alt = video.getAttribute("aria-label");
    poster.src = video.poster;
    video.replaceWith(poster);
  });
  // Keep the frame clear of player chrome. Keyboard users can stop motion.
  video.tabIndex = 0;
  video.addEventListener("keydown", function (event) {
    if (event.key !== " " && event.key !== "Enter") return;
    event.preventDefault();
    wantsMotion = !wantsMotion;
    update();
  });
  if (!window.IntersectionObserver) return;
  new IntersectionObserver(function (entries) {
    visible = entries[entries.length - 1].isIntersecting;
    update();
  }).observe(video);
  document.addEventListener("visibilitychange", update);
  motion.addEventListener("change", update);
  data.addEventListener("change", update);
})();
