---
name: hsk-ai-ui
description: HSK AI single mandatory UI/UX reference entrypoint; 45 professional/adapted guideline pages, shared learner PWA/Telegram Mini App and native Android first.
---

# HSK AI UI/UX — professional design system

This is the **existing HSK AI UI skill**, now the single entrypoint for the adapted **45 professional guideline documents** in [references/README.md](references/README.md). Do not reproduce or maintain a competing second set of component rules inside this SKILL.md.

## Mandatory reading order for UI/UX work

1. Read the product root `AGENTS.md` and `AI_RULES.md` for authorization, business logic, Git, privacy, localization, performance and testing constraints.
2. Read [reference index](references/README.md), [professional-first contract](references/PROFESSIONAL_FIRST_CONTRACT.md), and [owner-approved decisions](references/APPROVED_DECISIONS.md).
3. Read [HSK AI product-specific UI/UX contract](references/guidelines/hsk-ai-product-ux-contract.md) to distinguish evergreen UI requirements from approved but unimplemented features.
4. Read **only the relevant detailed guideline files** under [foundations, components and patterns](references/README.md), including the complete visual anatomy, variants, states, spacing, typography, interactions, localization and accessibility conditions.
5. Verify all claimed current functionality against the latest actual PWA, Telegram Mini App and/or native Android source and any relevant current plan. Guidelines and screenshots are not proof of shipped UI.

## Authority and conflict resolution

- **Hard constraints:** real account permissions, privacy/security, accessible interactions, authentic Chinese learning and answer-reveal logic, genuine server-verified payment/Trial/Free/Pro/progress states, native platform capabilities and the actual HSK AI brand, characters and Voice Orb.
- **Visual and interaction target:** the full professional design corpus, preferred over incidental existing styling where it can improve hierarchy, anatomy, alignment, type, consistency, responsive behavior and feedback without violating a hard constraint.
- **Approved product-specific decisions win** over older generic rules for the same narrow scope. Record any evidenced adaptation rather than silently dropping the rest of a guideline. Do not manufacture features, screens, metrics, rewards or payment offers from examples.
- **Short UI copy (permanent owner rule, 2026-12-15):** maximum meaning, minimum text — headlines short, supporting text one short sentence, buttons 1–3 words, natural human UZ/RU/TJ, no AI-style filler. Learning explanations and payment terms are never cut; long detail goes behind the disclosure. See [Typography → Short UI Copy](references/guidelines/design-foundations/typography.md#short-ui-copy--permanent-product-rule).
- **«Yangi» beside every new entry (permanent owner rule, 2026-12-23):** a change that gives learners a new entry — a button, a tile, a link to a new screen, a settings row — puts the label beside it in the same change, without being asked. Web: `newTag("<key>", side)` in the entry's markup; Android: `HskNewLabel("<key>")`; one feature has one key on every client. The word slides out from beside the entry, stays a moment and goes back in, once each time the app is opened, twice in all. Add the key to `tests/test_new_label_contract.py`. Not for a restyled screen, not inside a lesson, test or payment, not in Admin; a feature that is closed by its server switch shows neither the entry nor the label.
- **Nonredundant UI copy:** apply [Typography → No Redundant UI Copy](references/guidelines/design-foundations/typography.md#no-redundant-ui-copy--mandatory-cross-screen-rule) before adding helper sentences, repeated status captions or AI-authored explanations. This is a mandatory cross-screen UX check, with learning, accessibility, safety and payment exceptions defined there.
- **One disclosure rule:** for genuinely optional supporting descriptions only, use the approved **maximum two fully visible lines + top-right, icon-only ⌄/⌃ expansion in place** from [Typography](references/guidelines/design-foundations/typography.md). The former **One-Line Expandable Text** pattern is superseded and must NOT be reused. Never collapse essential Hanzi/pinyin/meaning, questions, answers, real input, price/renewal/limits, blocking errors or required instructions.
- **One unified layout system:** use the six screen families in [Layout](references/guidelines/design-foundations/layout.md) and the 4-point [Spacing](references/guidelines/design-foundations/spacing.md). Match comparable screen chrome, header/title baselines, horizontal gutters, safe-area edges, content-start anchors, navigation and visual rhythm. **Do not impose one fixed page/content height** on all screen types. Content may grow/scroll; immersive Lesson/AI Voice/checkout flows may have deliberate exceptions.
- **Platform parity is semantic, not pixel-identical:** respect iPhone PWA safe areas/browser/keyboard and Android insets, IME, system Back and scalable dp/sp type; verify concrete widths and interaction states on each platform.
- **Loading/interaction stability:** reuse the product's existing progressive-loading, layout-faithful skeleton and local loading/empty/error/retry contracts, including `docs/PERFORMANCE_PWA_PROGRESSIVE_LOADING.md`; do not create another loading system or blank an unrelated screen.

## HSK Chinese-learning and quiz presentation

These HSK-specific UI requirements formerly repeated in root guidance now live here. Course progression, correct grading and instructional truth remain governed by the real backend/course source.

- Make the **course** the primary learning task. AI Voice, XP, streak, rewards and Pro UX should support it, not displace the lesson or invent achievements.
- Display correct **Hanzi (汉字), pinyin and the learner-language translation** at the step where each is pedagogically required. Never hide a question, required explanation, answer feedback or real price/limit behind optional description collapse. A separately approved ready-phrase browse card may intentionally reveal its pinyin and meaning on expansion.
- Appropriate existing quiz interaction families include **full-sentence fill-in**, correct Chinese word, correct pinyin, correct translation, sentence ordering, listening choice and guided mistake correction. These are permitted exercise shapes, not approval to add new exercises or alter scoring and lesson order.
- Avoid rote school-exam presentation, ambiguous correct/incorrect feedback, overwhelming text density and hidden lesson progress. Keep instructions and feedback explicit, accessible, localizable to UZ/RU/TJ, and grounded in verified data.
- Implement visual hierarchy, layout, navigation, color, icons, progress, feedback and error/loading states using the linked detailed 45-page design references rather than duplicating their component specifications here.

## Other surfaces

The skill is the mandatory **starting point** for UI/UX work across HSK AI. Learner PWA and Telegram Mini App are one shared web product; apply the same components and functional UI/UX by default, respecting only the platform exceptions in root AGENTS.md. Native Android remains active. Admin PWA, public site and separately authorized Desktop tasks follow compatible guidance and actual constraints; Admin PWA's independent `docs/admin-pwa/BROWSER_UI_CONTRACT.md` remains binding.

## Implementation boundary

This skill and its reference Markdown files **do not change the application UI**. Only edit learner web/Android code when the user explicitly authorizes a separately scoped implementation, after inspecting actual code, integration risks and tests. Preserve existing scores, progress, purchases, account state, characters, AI Voice and analytics. Respect localization and accessibility at every step.

**Reference provenance:** These files were transferred from the HSK AI Design System's professional restoration branch as **review drafts**, not certified rights-cleared material. See [references/README.md](references/README.md). Some source-derived prose may require independent re-authoring/permission before public integration; linked example images are source references, not imported production art. Avoid adding vendor fonts, vendor screenshots, Storybook or Wonder Blocks to the app.
