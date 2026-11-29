# Android lesson presentation and answer reveal

Cause: the old stage split the instruction, material and answers with expanding
space. Fixed picture-card heights and small text/controls could clip or become
hard to use with native font scaling. Decorative celebration overlays could
cover large headings or review text, and accent-colored metric labels were
hard to read on the dark celebration stage.

Fix: group one compact official coach with the learning material in a per-card
scroll region; pin the existing Check/Continue action. Use the native 48 dp
minimum and semantic text colors. Measure picture reveal content at the current
font scale. Keep the picture stimulus accessible in the learner language; hide
its Chinese answer and pinyin until scoring. Keep listening transcripts,
pinyin and writing shortcuts hidden until their appropriate teaching stage.

Risk: layout changes must not change answer/token order, reveal timing, grading,
the server result, or official correct/wrong character reactions. The heart
display is removed; its internal reaction state remains.

Prevention: `LessonUiContractTest` exercises real Compose lesson, adaptive and
Starter 0 renderers, checks measured click targets and text layout, and exports
top/scroll-end screenshots across UZ/RU/TJ, light/dark, phone sizes and 200%
type. Focused assertions cover selection before grading, exact builder tokens,
hidden listening transcripts and the accessible picture stimulus without its
hidden Chinese answer.
`LessonAuxiliaryUiTest` covers real settings/writer sheets and native Back;
`LessonContrastTest` checks actual theme token pairs. Fixture screenshots do not
establish microphone/provider, backend-account or physical-device acceptance.

Native Starter 0 transition regression: replacing only the saved scroll controller
in a moving keyed group reproducibly crashed the speak → result transition with
a Compose SlotTable error. Keep the controller stable and reset it with
`LaunchedEffect(card.id)`. The screenshot matrix must traverse all starter types
in sequence, including speak → result, rather than mount each type independently.

Native dialog QA must apply and restore the fixture Activity resource locale;
changing only a child LocalContext does not localize a new native dialog window.

Completion QA also traverses checkpoint, streak, named/fallback rank and learning
review scenes at every profile. Large-type celebration characters scroll with
the content rather than covering it; metric labels use readable neutral ink,
and the learning-result heading is not repeated. Award/accuracy/rank calculations
and the server-confirmed scene queue stay unchanged.

Keep the streak weekday strip inside the lesson gutter on a 320 dp viewport:
seven 32 dp cells and six 8 dp gaps fit the 272 dp content width. Use spacing
tokens for the week card and allow its title to wrap beside the count. Native
completion QA brings the week into view before checking all seven label bounds,
so a clipped offscreen semantics rectangle is not mistaken for a layout defect.
