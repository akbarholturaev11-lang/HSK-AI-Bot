# Spec Delta

## ADDED Requirements

### Requirement: Evidence-backed multi-surface reads
Permitted multiple-surface analytics and directory filters SHALL reuse recorded canonical ownership and source-specific metric definitions. Union account counts MUST be distinct, overlapping platform subtotals labeled, and device, event, payment, signup, presence and reachability grains separate. Unsupported attribution MUST stay unknown.

#### Scenario: S05 overlapping accounts
- **WHEN** one canonical account is known on several surfaces with unverified distribution data
- **THEN** the union counts it once; no invented Play/Direct split or install count is emitted

#### Scenario: S19 and S20 comparable selected scope
- **WHEN** directory, report, chart, export and audience preview use an identical supported predicate, grain and snapshot
- **THEN** matching identities and aggregate totals agree; different eligibility or snapshot boundaries are explicit

#### Scenario: S13 and S21 freshness
- **WHEN** the platform selection or time interval changes while a prior request is outstanding
- **THEN** the old response is ignored; the final view uses its own source, freshness, denominator and metric state without client-page-only filtering

### Requirement: Preserved metric contracts
Existing Overall and source-specific definitions, exact currency, attribution boundaries, denominators, privacy and bounded snapshot lifetime SHALL remain unchanged. New supported unions MUST calculate ratios from the selected eligible population, not sum overlapping counts or average incomparable rates.

#### Scenario: S20 unsupported and overlapping data
- **WHEN** a selected metric lacks trusted source attribution or contains overlapping platform counts
- **THEN** unavailable state is explicit, actual zero is distinct, and canonical deduplication and weighted denominator are preserved

#### Scenario: S17 compatibility
- **WHEN** existing analytics, activation, return retention, checkout and subscription-source deltas are applied together
- **THEN** prior metric definitions remain readable and unsupported values are not substituted

### Requirement: Shop demand evidence without seller-statistics duplication
Shop SHALL reuse canonical eligible region/HSK aggregates and verified product impression/click sources to inform later batch decisions. Attribution MUST distinguish verified purchases from click signals and separately reconciled seller totals. No individual learner-to-buyer matching or copied LakLak dashboard is permitted.

#### Scenario: S44 demand without purchase evidence
- **WHEN** product recommendations have unique impressions and clicks but no verified purchase linkage
- **THEN** comparable cohort/window counts and CTR may inform demand, attributed sales and revenue remain unknown, total seller sales are separately labeled and no automatic purchasing follows
