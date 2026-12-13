# Public site acquisition

## Purpose
Make HSK AI discoverable through search and useful public content while preserving reliable app entry and truthful acquisition measurement.

## ADDED Requirements

### Requirement: Canonical public discovery
Public acquisition pages SHALL use the official origin, consistent indexing signals, and safe scoped legacy redirects without affecting private service routes.
#### Scenario: Legacy public guide
- **WHEN** an existing public guide is requested on the legacy Railway host
- **THEN** it redirects permanently to the matching official public URL
#### Scenario: Official localized page
- **WHEN** a supported public page is requested
- **THEN** its canonical and applicable reciprocal language alternatives identify official URLs and its indexing signals agree with the public inventory

### Requirement: Useful localized acquisition
Public pages SHALL provide distinct, accurate, accessible human-readable content and working acquisition links in supported locales, without crawler-only duplicate content.
#### Scenario: User or search crawler opens the site
- **WHEN** the same public URL is requested with or without JavaScript
- **THEN** the same essential content and navigation are readable, with accurate metadata and no misleading product claims
#### Scenario: Visitor opens the main landing page
- **WHEN** a visitor opens the homepage in any supported locale or viewport
- **THEN** the first viewport provides a brief explanation of HSK AI, exactly two Android/iPhone download actions and genuine interface/lesson media with accessible fallback; on wide desktop text/actions are left and media right, on narrow/mobile media follows actions below; no extra first-view marketing, topic-list or pricing blocks are required, and essential navigation and legal/help links remain available. Below-fold composition SHALL follow the owner-approved sequence: structured learning path, lesson process, AI help, repeated identical Android/iPhone download pair, compact footer. The three proof sections alternate visual/text columns on desktop and stack text then proof on mobile. No extra promotional sections; preserve essential legal/help access.
#### Scenario: Visitor opens a localized marketing or SEO page
- **WHEN** a visitor opens an existing HSK, beginner, AI tutor or features page in RU/UZ/TJ
- **THEN** the approved shared lightweight template provides a concise localized introduction, distinct useful page-specific content and verified examples where relevant, one primary existing download link, relevant internal links and essential help/legal access; no generic repeated marketing hero, mandatory video, invented capability or new route is required
#### Scenario: Visitor chooses Trial or Pro
- **WHEN** a visitor follows the approved Trial or Pro action
- **THEN** the existing authenticated subscription flow SHALL be reached for the verified same account after any required login/onboarding, preserving only a fixed validated intent; server-owned eligibility, current terms and explicit activation/payment confirmation remain authoritative, no arbitrary redirect or automatic purchase/activation
#### Scenario: Existing download page
- **WHEN** the approved homepage redesign is implemented
- **THEN** the existing first viewport and platform-selection/download behavior SHALL be retained; below-fold installation guidance and the existing post-download quick-guide dialog SHALL use the approved minimalistic layout with clear platform-specific steps, essential security information and accessible close/fallback states. Existing iPhone PWA guide and non-binary open behavior remain distinct; no new installer, false transfer status or distribution mechanism is required
#### Scenario: User selects a platform
- **WHEN** a user selects a supported download or PWA entry
- **THEN** the existing platform-specific destination and permitted language handoff remain functional, including actual Android availability and iPhone browser PWA without a false native App Store claim

### Requirement: Subscription entry and account continuity

#### Scenario: Android Direct or Play opens the public website
- **WHEN** a signed-in Android learner opens the first-party website using the existing app navigation
- **THEN** both distributions SHALL use a short-lived, single-use transfer bound to the canonical user, verified native source session and allowlisted public destination; redemption SHALL recheck source session/device and blocked state, support Google-only accounts, reuse the same browser account or require explicit mismatch choice, and never expose native credentials, merge providers, count an installation or create a Play purchase action

Public Trial/Pro links SHALL preserve the requested subscription purpose through existing verified sign-in; permitted authenticated client entries SHALL resume the intended subscription flow for the same canonical source account without unnecessary reauthentication. Opening a link SHALL NOT activate Trial, purchase Pro, merge identities or silently switch a different authenticated browser account.
#### Scenario: Anonymous or authenticated public visitor
- **WHEN** a visitor follows a Trial or Pro link
- **THEN** the existing verified PWA session is reused, or required sign-in/onboarding completes and the fixed allowlisted intent resumes the existing subscription flow
#### Scenario: Authenticated Mini App or permitted Android client
- **WHEN** a verified source account opens a supported subscription entry in a different browser context
- **THEN** a server-authorized short-lived single-use transfer bound to that canonical account and subscription intent resumes the flow without a duplicate login; an existing different account requires explicit switch or cancel; ordinary public links cannot authenticate a user
#### Scenario: Invalid transfer or restricted client
- **WHEN** source authorization is invalid, revoked, expired, replayed or the client policy disallows an external checkout entry
- **THEN** no unsafe session, entitlement or payment is created; use a safe supported fallback and preserve existing Google Play restrictions and ordinary course/install flows

### Requirement: Language scope and reference content
Acquisition and essential user paths SHALL remain available in RU, UZ and TJ. Extended reference content SHALL use a single English public knowledge section without altering existing legal or account-language obligations.
#### Scenario: Visitor opens an informational, help or legal page
- **WHEN** a visitor opens an existing guide, FAQ, Knowledge, news, release-note or legal page
- **THEN** the approved shared readable article/list family SHALL preserve distinct accurate content, meaningful headings, real support/navigation links and existing legal/account protections; essential safety, legal, account and payment information remains visible, and any optional disclosure is accessible; no additional promotional hero, animation or new route is required
#### Scenario: Visitor opens reference information
- **WHEN** a visitor or crawler follows a reference link
- **THEN** the same readable English content and links to the relevant product are available
#### Scenario: Existing localized URL has distinct purpose
- **WHEN** localized content is assessed for consolidation
- **THEN** distinct acquisition or essential help remains localized and equivalent retired URLs redirect to the matching resource with consistent index signals

### Requirement: Verified public release communication
Major user-facing news SHALL be published in RU, UZ and TJ and minor user-facing release notes in one English stream, with stable dated release identities and verified availability. Existing authorized social news SHALL reference the published official article after rollout.
#### Scenario: Release is not live
- **WHEN** a commit is merged but the feature or store release is not verified available
- **THEN** it is not announced as released
#### Scenario: Verified major release
- **WHEN** a qualifying release is publicly available
- **THEN** its dated localized news is readable and the existing authorized social agent can reference its verified URL without duplicate per-account posts
#### Scenario: Minor user-facing change
- **WHEN** a verified change is minor
- **THEN** its English release note records the change without duplicating a major news article or exposing private internals

### Requirement: Truthful acquisition measurement
Acquisition reporting SHALL reuse existing search and Admin aggregate metrics, keep request/registration/payment units separate, and identify unavailable attribution without introducing new account-linked tracking.
#### Scenario: Visitor follows an approved short social acquisition link
- **WHEN** a visitor follows an allowlisted first-party platform URL with default RU or explicit TJ/UZ and an applicable Professional /pro suffix
- **THEN** the fixed existing download handoff SHALL retain the declared platform, selected language and bounded campaign/account-group metadata without accepting arbitrary destinations, changing entitlement, double-counting the redirect, or breaking old campaign links; existing aggregate reporting remains truthful about unavailable breakdowns and HEAD is not counted. Kantent shall adopt verified live URLs only within existing authorized link-generation and publication contracts
#### Scenario: Attribution cannot be verified
- **WHEN** a public visit cannot be legitimately linked to a registration or payment
- **THEN** reporting does not count that visit as a conversion and identifies the attribution limitation
