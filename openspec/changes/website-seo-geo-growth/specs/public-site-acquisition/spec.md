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
#### Scenario: User selects a platform
- **WHEN** a user selects a supported download or PWA entry
- **THEN** the existing platform-specific destination and permitted language handoff remain functional

### Requirement: Truthful acquisition measurement
Acquisition reporting SHALL distinguish source visits, CTA actions, registrations and verified payments using supported attribution, and explicitly identify unavailable metrics.
#### Scenario: Attribution cannot be verified
- **WHEN** a public visit cannot be legitimately linked to a registration or payment
- **THEN** reporting does not count that visit as a conversion and identifies the attribution limitation
