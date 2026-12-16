## ADDED Requirements

### Requirement: Lifecycle states from verified use

The Admin PWA Course analytics (Overall) SHALL place every account registered by the report time in exactly one state — new, current, reactivated, at risk or dormant — using only the verified return evidence of the last 30 rolling 24-hour days, and SHALL mark current accounts with fewer active days this week than last week as declining.

#### Scenario: Partition of the learner base

- **WHEN** the owner opens Course analytics
- **THEN** the counts of new, current, reactivated, at-risk and dormant accounts add up to all registered accounts, and declining is not counted twice

#### Scenario: Only verified use counts

- **WHEN** an account only received a reminder, opened a card passively or started Voice without a spoken turn
- **THEN** that row does not make the account active

### Requirement: Activity and weekly transition rates

The lifecycle projection SHALL report DAU, WAU, MAU and DAU/MAU from the same verified use, the weekly current-user retention and the weekly reactivation rate, and SHALL report no percentage when a denominator is zero.

#### Scenario: Weekly rates

- **WHEN** accounts registered at least 14 days ago were active in the previous two weeks, or inactive in the previous week
- **THEN** the panel shows the share of the first group active this week (current-user retention) and the share of the second group active this week (reactivation rate)

### Requirement: D14 and D30 cross-app return

The Overall cross-app return series SHALL report D14 (336–360 h) and D30 (720–744 h) beside D1 and D7 with the same matured-cohort rule, while the legacy course-open series and the platform return series keep D1 and D7 only.

#### Scenario: Matured cohort

- **WHEN** the owner views a period
- **THEN** D14 and D30 count only accounts whose window has fully passed, with returned and eligible counts

### Requirement: Lifecycle is Overall-only and bounded

The lifecycle projection SHALL be shown under the Overall filter only and reported as not instrumented under platform filters, and SHALL be computed in one statement without a per-account correlated subquery.

#### Scenario: Platform filter

- **WHEN** the owner selects Android, Telegram or iPhone PWA
- **THEN** the lifecycle panel is not drawn and the metric is listed as not instrumented
