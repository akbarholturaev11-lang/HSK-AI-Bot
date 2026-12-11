"""D11 retained-allocation integrity; no efficacy or shipping decision."""
import math

SRM_THRESHOLD = .001


def bounded_mean_difference(control_n, control_sum, treatment_n, treatment_sum, *, width, alpha=.05):
    """Fixed population-range, two-arm Hoeffding union bound.

    This needs no estimated variance or successes. Conditional on Bernoulli
    counts each arm is a uniform finite-population sample. The range and alpha
    must be fixed before outcomes; source/missingness admission is separate.
    """
    if (any(type(n) is not int or not 0 <= n < 2**63 for n in (control_n, treatment_n))
            or any(type(v) not in (int, float) or not math.isfinite(v)
                   for v in (control_sum, treatment_sum, width, alpha))
            or width <= 0 or not 0 < alpha < 1):
        raise ValueError("Invalid bounded contrast")
    if not control_n or not treatment_n:
        return None
    effect = treatment_sum/treatment_n-control_sum/control_n
    radius = width*sum(math.sqrt((math.log(4)-math.log(alpha))/(2*n))
                       for n in (control_n, treatment_n))
    if not all(math.isfinite(v) for v in (effect, radius, effect-radius, effect+radius)):
        raise ValueError("Bounded contrast exceeds finite precision")
    return {"effect": effect, "lower": effect-radius, "upper": effect+radius,
            "alpha": alpha, "population_range": width, "arm_accounts": [control_n, treatment_n]}


def cohort_bounded_comparison(groups, *, width, alpha=.05):
    """All-assigned cohort comparison, including worst/best missing outcomes.

    Each arm/cohort supplies n, observed sum and unknown account count. A missing
    outcome has its whole prespecified [0,width] range. Cohort alpha splitting
    covers the weighted primary and cohort bounds simultaneously; no available-
    cohort or responder-only substitution is permitted.
    """
    if type(alpha) not in (int, float) or not math.isfinite(alpha) or not 0 < alpha < 1:
        raise ValueError("Invalid comparison alpha")
    counts = {}
    for arm in ("control", "treatment"):
        for cohort in ("new", "existing"):
            value = groups[arm][cohort]
            n, unknown, total = value["n"], value["unknown"], value["sum"]
            if (type(n) is not int or type(unknown) is not int or not 0 <= unknown <= n < 2**63
                    or type(total) not in (int, float) or not math.isfinite(total)
                    or type(width) not in (int, float) or not math.isfinite(width) or width <= 0
                    or not 0 <= total <= width*(n-unknown)):
                raise ValueError("Invalid bounded cohort totals")
            counts[arm, cohort] = (n, unknown, total)
    sizes = {c: sum(counts[a, c][0] for a in ("control", "treatment")) for c in ("new", "existing")}
    present = [c for c in sizes if sizes[c]]
    intervals = {}
    for c in sizes:
        cn, cu, cs = counts["control", c]
        tn, tu, ts = counts["treatment", c]
        allocated = alpha/max(1, len(present))
        low = bounded_mean_difference(cn, cs+width*cu, tn, ts, width=width, alpha=allocated)
        high = bounded_mean_difference(cn, cs, tn, ts+width*tu, width=width, alpha=allocated)
        intervals[c] = ({"effect": low["effect"] if not cu+tu else None,
            "lower": max(-width, low["lower"]), "upper": min(width, high["upper"]),
            "control_accounts": cn, "treatment_accounts": tn,
            "control_unknown": cu, "treatment_unknown": tu,
            "alpha": allocated} if low is not None else None)
    total = sum(sizes.values())
    weights = {c: sizes[c]/total if total else 0.0 for c in sizes}
    overall = None
    if present and all(intervals[c] is not None for c in present):
        overall = {key: (math.fsum(weights[c]*intervals[c][key] for c in present)
                        if all(intervals[c][key] is not None for c in present) else None)
                   for key in ("effect", "lower", "upper")}
    return {"overall": overall, "cohorts": intervals, "cohort_weights": weights,
            "family_alpha": alpha, "outcome_range": [0, width]}


def fixed_horizon_aggregate_analysis(report, formal_probes):
    """Conditional retained-history contrasts, never an automatic win/rollout.

    The caller must enforce policy version, T0/window, fixed lock and integrity.
    Theta is frozen at zero; covariate moments never fit it after outcomes.
    Every prespecified secondary keeps its alpha allocation even if unavailable.
    """
    groups = report["groups"]
    def comparison(extract, width, alpha):
        return cohort_bounded_comparison({arm: {c: extract(groups[arm][c], arm, c)
            for c in ("new", "existing")} for arm in ("control", "treatment")}, width=width, alpha=alpha)

    primary = comparison(lambda g, _a, _c: {"n": g["assigned"], "sum": g["primary"]["days"],
        "unknown": g["assigned"]-g["primary"]["accounts"]}, 7, .05)
    secondary_alpha = .05/11  # progression, purchase, three phases times three modes
    progression = comparison(lambda g, _a, _c: {"n": g["assigned"], "sum": g["safety"]["progressed_accounts"],
        "unknown": g["assigned"]-g["safety"]["matured"]}, 1, secondary_alpha)

    coverage = report["purchase_conversion"]["unresolved_owners"]
    purchase_unavailable = any(g["business"]["eligibility"]["unknown"]
        for arm in groups.values() for g in arm.values())
    purchase_unavailable = purchase_unavailable or any(coverage[key] != 0 for key in ("payments", "ledger_grants"))
    purchase = None
    if not purchase_unavailable:
        def paid(g, _a, _c):
            p = g["business"]["purchase"]
            return {"n": p["eligible_assigned"], "sum": p["verified_first_paid"],
                    "unknown": p["unknown_outcome"]+p["immature"]}
        purchase = comparison(paid, 1, secondary_alpha)

    probes = {}
    probe_unavailable = bool(report["unknown_probe_facts"])
    for phase in ("immediate", "next_day", "next_week"):
        probes[phase] = {}
        for mode in ("recognition_choice", "listening_choice", "tiles"):
            def probe(g, arm, cohort):
                facts = formal_probes[arm][cohort][phase][mode]
                return {"n": g["assigned"], "sum": facts["correct"],
                        "unknown": g["assigned"]-facts["scored"]}
            probes[phase][mode] = None if probe_unavailable else comparison(probe, 1, secondary_alpha)
    return {"version": 1, "status": "conditional_fixed_horizon", "method": "bounded_hoeffding_itt_v1",
        "primary": primary, "original_progression": progression, "purchase": purchase, "probes": probes,
        "cuped_theta": {"new": 0, "existing": 0}, "primary_family_alpha": .05,
        "secondary_family_alpha": .05, "secondary_metrics": 11,
        "unavailable": {"purchase_coverage": bool(purchase_unavailable), "probe_metadata": probe_unavailable,
            "complete_source_and_retention_coverage": True, "non_inferiority_margins": True},
        "efficacy": None, "commercial_uplift": None, "shipping_decision": None}


def _srm(control, treatment):
    if any(type(n) is not int or n<0 for n in (control,treatment)):
        raise ValueError("Invalid allocation count")
    total = control+treatment
    result = dict(control=control,treatment=treatment,assigned=total,checked=bool(total),
                  p_value=None,p_value_is_upper_bound=False,mismatch=False)
    if not total:
        return result
    k = min(control,treatment)
    if k==total//2:
        result['p_value'] = 1.0
        return result
    # For p=.5 the probability-ordered two-sided binomial test is twice the
    # smaller inclusive tail. Sum from its largest term down, without factorial
    # overflow or cancellation of a tiny tail from 1. No normal approximation.
    log_term = math.lgamma(total+1)-math.lgamma(k+1)-math.lgamma(total-k+1)-total*math.log(2)
    # Normalize before summing: an individual term can underflow even when
    # the complete inclusive tail is still representable.
    term = tail = 1.0
    for i in range(k,0,-1):
        term *= i/(total-i+1)
        tail += term
        if term<=tail*1e-16:
            break
    log_probability = math.log(2)+log_term+math.log(tail)
    probability = min(1.0,math.exp(log_probability))
    if log_probability<math.log(math.ulp(0.0)):
        # A nonempty tail has positive probability; do not serialize numeric
        # underflow as an exact zero. This conservative bound still flags SRM.
        probability = math.ulp(0.0)
        result['p_value_is_upper_bound'] = True
    result.update(p_value=probability,mismatch=probability<SRM_THRESHOLD)
    return result


def allocation_integrity(groups, *, invalid_assignments):
    if type(invalid_assignments) is not int or invalid_assignments<0:
        raise ValueError("Invalid assignment coverage")
    cohorts = {key:_srm(groups['control'][key]['assigned'],groups['treatment'][key]['assigned'])
               for key in ('new','existing')}
    overall = _srm(sum(g['control'] for g in cohorts.values()),sum(g['treatment'] for g in cohorts.values()))
    return {'status':'UNCALIBRATED','method':'two_sided_binomial_50_50',
        'threshold':SRM_THRESHOLD,'overall':overall,'cohorts':cohorts,
        'invalid_assignments':invalid_assignments,
        'investigate':bool(invalid_assignments or overall['mismatch'] or any(g['mismatch'] for g in cohorts.values())),
        'scope':'retained validated enrollment; purged/invalid membership is not reconstructed',
        'efficacy':None,'commercial_uplift':None,'shipping_decision':None}
