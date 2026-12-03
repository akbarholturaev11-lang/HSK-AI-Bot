# Native Li / PWA drift

- **Sabab:** The earlier bounded native adaptation intentionally reused legacy welcome/version/level and omitted PWA introduction/habit/trial scenes. Numeric steps and implicit default answers hid that the two journeys had diverged. Multi-goals also used radio semantics.
- **Fix:** Native Li has named scenes matching the live PWA, deliberate required answers, checkbox multi-goals, original Li poses and direct final provider signup. Entry metadata renders the local choices immediately; one deduplicated revalidation runs in the background. Ready opens habit directly without fetching or pretending to load a lesson. Generation fencing prevents Back/save from being undone by a late response. A disabled native flag returns the guest to native login when revalidated; final authenticated save always rechecks rollout/access. Saved accounts, same-bearer one-use draft claim and server trial/access decisions remain authoritative.
- **Risk:** Never infer an entitlement, saved profile, lesson completion or seven-day trial from an illustration, selected option, loading timer or provider return. Keep native Play policy and flag-off legacy behavior. Safari installation has no Android role. Trial confirmation requires active status and expiry; unknown state remains retryable.
- **Dark-mode text:** Native Li selected titles use `CinnabarInk`, the existing accessible text role. Legacy `CinnabarDark` is a deeper accent and gives insufficient contrast on the dark selected-card surface; light-theme values are identical. Keep this adaptation scoped to the new native Li consumer.
- **Tablet signup:** The signup column was width-limited but its full-width scene parent placed it at the start edge. Center the bounded column in a full-width parent; keep the same native insets, scroll, provider callbacks and Back behavior. `LinkScreenProviderTest` measures provider-card center against phone/portrait-tablet/landscape-tablet bounds in UZ/RU/TJ. `OnboardingViewModelTest` holds and fails metadata to prove that choices/habit never wait and successful refresh is not duplicated on Back/reentry.
- **Prevention:** `OnboardingViewModelTest`, `OnboardingRepositoryTest`, `LiGuestEntryTest`, `LiOnboardingChoicesTest` and `LinkScreenProviderTest` cover flow/Back, deliberate selection, native rollback, bearer-free guests, existing accounts, trial and responsive locales. The owner's explicit no-Later-button rule is pinned across scenes, locales, trial loading, slides and unknown-status retry. `test_li_onboarding_catalog.py` checks the canonical projection and source/PNG hashes. Re-export changed original artwork with `android/tools/export_li_onboarding_art.py`; never substitute generated lookalikes.

Source and acceptance: `openspec/changes/android-onboarding-pwa-ui-parity/`.
Visual parity respects Android safe insets, 48 dp targets and scalable native
type; it does not mean CSS pixels equal Android dp/sp.

The unrelated launch-mark guard already contradicted main's PR #348
`SectionLimitOverlay` ProPanda consumer. Its assertion now pins that one existing
consumer and continues to reject accidental wiring elsewhere; no limit, launch
or widget behavior was changed here.
