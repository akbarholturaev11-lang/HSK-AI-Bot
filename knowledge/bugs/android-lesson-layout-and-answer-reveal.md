# Android lesson presentation and answer reveal

Cause: the old stage split the instruction, material and answers with expanding
space. Fixed picture-card heights and small text/controls could clip or become
hard to use with native font scaling. The picture's accessibility description
also contained its meaning before the visible answer was revealed.

Fix: group one compact official coach with the learning material in a per-card
scroll region; pin the existing Check/Continue action. Use the native 48 dp
minimum and semantic text colors. Measure picture reveal content at the current
font scale. Remove pre-reveal answer semantics and keep listening transcripts,
pinyin and writing shortcuts hidden until their appropriate teaching stage.

Risk: layout changes must not change answer/token order, reveal timing, grading,
the server result, or official correct/wrong character reactions. The heart
display is removed; its internal reaction state remains.

Prevention: `LessonUiContractTest` exercises real Compose lesson, adaptive and
Starter 0 renderers, checks measured click targets and text layout, and exports
top/scroll-end screenshots across UZ/RU/TJ, light/dark, phone sizes and 200%
type. Focused assertions cover selection before grading, exact builder tokens,
hidden listening transcripts and hidden picture accessibility answers.
`LessonAuxiliaryUiTest` covers real settings/writer sheets and native Back;
`LessonContrastTest` checks actual theme token pairs. Fixture screenshots do not
establish microphone/provider, backend-account or physical-device acceptance.

Native Starter 0 transition regression: replacing only the saved scroll controller
in a moving keyed group reproducibly crashed the speak → result transition with
a Compose SlotTable error. Keep the controller stable and reset it with
`LaunchedEffect(card.id)`. The screenshot matrix must traverse all starter types
in sequence, including speak → result, rather than mount each type independently.
