# WebKit frame and entrance-animation synchronization

- **Cause:** the initial-shell test released a held map after 800 ms and
  assumed at least ten painted rAF samples existed. A busy WebKit runner
  produced one. Voice geometry similarly assumed that 650 ms of runner wall
  time meant the 620 ms `pandaFx` entrance had completed; its animation
  timeline was still active. The PWA `.pd` wrapper contains the canonical
  red Voice Orb; neither its identity nor its motion was a layout defect.
- **Fix:** retain the minimum held interval and wait for the real ten
  post-FCP frame samples before releasing the map. Observe every frame
  through FCP, including in the coarse-sampling regression. Await the
  wrapper's finite Web Animations `finished` promises before measuring ready
  geometry. Infinite Orb motion is not awaited or disabled.
- **Risk:** test-only synchronization; application HTML, Panda/Orb assets,
  duration, loading shape, auth and telemetry are unchanged. The ten-frame,
  every-frame shell, 8 px shift and 16 px size assertions remain intact.
- **Prevention:** a 120 ms observation cadence and quarter-speed entrance
  reproduce the old failures locally. Cover 320/390/430 px, normal and
  reduced motion on Chromium and WebKit. Never increase geometry tolerance,
  remove a character reaction or change production speed to hide a fixture
  clock assumption. Browser synthetic acceptance is not device or measured
  production-performance acceptance.

Analytics Impact: no runtime/event/metric change. Monitoring Impact: no
route, intake, failure category or incident change.
