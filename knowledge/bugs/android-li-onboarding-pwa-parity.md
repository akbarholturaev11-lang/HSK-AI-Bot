# Native Li / PWA drift

- **Sabab:** The earlier bounded native adaptation intentionally reused legacy welcome/version/level and omitted PWA introduction/habit/trial scenes. Numeric steps and implicit default answers hid that the two journeys had diverged. Multi-goals also used radio semantics.
- **Fix:** Native Li has named scenes matching the live PWA, deliberate required answers, checkbox multi-goals, original Li poses and direct final provider signup. Loading reflects real existing preview/status reads; generation fencing prevents Back from being undone by a late response. A disabled mid-flow native flag returns the guest to native login. Saved accounts, same-bearer one-use draft claim and server trial/access decisions remain authoritative.
- **Risk:** Never infer an entitlement, saved profile, lesson completion or seven-day trial from an illustration, selected option, loading timer or provider return. Keep native Play policy and flag-off legacy behavior. Safari installation has no Android role. Trial confirmation requires active status and expiry; unknown state remains retryable.
- **Dark-mode text:** Native Li selected titles use `CinnabarInk`, the existing accessible text role. Legacy `CinnabarDark` is a deeper accent and gives insufficient contrast on the dark selected-card surface; light-theme values are identical. Keep this adaptation scoped to the new native Li consumer.
- **Prevention:** `OnboardingViewModelTest`, `OnboardingRepositoryTest`, `LiGuestEntryTest`, `LiOnboardingChoicesTest` and `LinkScreenProviderTest` cover flow/Back, deliberate selection, native rollback, bearer-free guests, existing accounts, trial and responsive locales. The owner's explicit no-Later-button rule is pinned across scenes, locales, trial loading, slides and unknown-status retry. `test_li_onboarding_catalog.py` checks the canonical projection and source/PNG hashes. Re-export changed original artwork with `android/tools/export_li_onboarding_art.py`; never substitute generated lookalikes.

Source and acceptance: `openspec/changes/android-onboarding-pwa-ui-parity/`.
Visual parity respects Android safe insets, 48 dp targets and scalable native
type; it does not mean CSS pixels equal Android dp/sp.

The unrelated launch-mark guard already contradicted main's PR #348
`SectionLimitOverlay` ProPanda consumer. Its assertion now pins that one existing
consumer and continues to reject accidental wiring elsewhere; no limit, launch
or widget behavior was changed here.
