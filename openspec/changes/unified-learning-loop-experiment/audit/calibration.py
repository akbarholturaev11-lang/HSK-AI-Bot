#!/usr/bin/env python3
"""Offline account-level A/A rehearsal and sensitivity, never rollout approval.

No database/network access. Private inputs omit identifiers and must be extracted
once per canonical account under the pinned D10 definitions. Input provenance,
unique arrivals, meaningful effects and operational acceptance are external gates.
"""
import argparse
import json
import math
from pathlib import Path
import random
from statistics import NormalDist, fmean, variance
import sys

ROOT = Path(__file__).resolve().parents[4]
sys.path.insert(0, str(ROOT))
from app.admin_api.pwa_learning_loop_analysis import _srm, bounded_mean_difference

COHORTS = ("new", "existing")
Z = NormalDist().inv_cdf(.975)
POWER_Z = NormalDist().inv_cdf(.8)


def accounts(payload):
    if (type(payload) is not dict or set(payload) != {"schema_version", "accounts"}
            or type(payload["schema_version"]) is not int or payload["schema_version"] != 1
            or type(payload["accounts"]) is not list):
        raise ValueError("Invalid private baseline schema")
    for row in payload["accounts"]:
        if (type(row) is not dict or set(row) != {"cohort", "x", "y", "eligible", "purchased"}
                or row["cohort"] not in COHORTS
                or any(type(row[key]) is not int or not 0 <= row[key] <= bound
                       for key, bound in (("x", 28), ("y", 7)))
                or (row["eligible"] is not None and type(row["eligible"]) is not bool)
                or (row["purchased"] is not None and
                    (type(row["purchased"]) is not int or row["purchased"] not in (0, 1)))
                or (row["eligible"] is not True and row["purchased"] is not None)):
            raise ValueError("Invalid private account; identities and extra fields are forbidden")
    return payload["accounts"]


def baseline(rows):
    result = {}
    for cohort in COHORTS:
        sample = [r for r in rows if r["cohort"] == cohort]
        xs, ys = ([r[key] for r in sample] for key in ("x", "y"))
        mx, my = (fmean(v) if v else None for v in (xs, ys))
        vx, vy = (variance(v) if len(v) > 1 else None for v in (xs, ys))
        covariance = (sum((x-mx)*(y-my) for x, y in zip(xs, ys))/(len(xs)-1)
                      if len(xs) > 1 else None)
        result[cohort] = {"accounts": len(sample), "baseline_mean": mx,
            "outcome_mean": my, "baseline_variance": vx,
            "outcome_variance": vy, "covariance": covariance,
            "theta_candidate": covariance/vx if vx else 0.0 if sample else None}
    return result


def contrast(sample, labels, theta):
    values = [[r["y"]-theta*r["x"] for r, arm in zip(sample, labels) if arm == a] for a in (0, 1)]
    if any(len(v) < 2 for v in values):
        return None
    se2 = sum(variance(v)/len(v) for v in values)
    # Constant/sparse data must not produce a zero-width safety/effect claim.
    return (fmean(values[1])-fmean(values[0]), se2) if se2 > 0 else None


def _bounded_difference(values, labels, width, alpha):
    """Two-arm Hoeffding union bound, using a fixed population range.

    Conditional on Bernoulli arm counts, each arm is a uniform sample without
    replacement. The bound also applies to independent population samples.
    Never substitute the observed sample range for the population range.
    """
    if (len(values) != len(labels) or any(type(a) is not int or a not in (0, 1) for a in labels)
            or any(not math.isfinite(v) for v in values)):
        raise ValueError("Invalid bounded contrast")
    arms = [[v for v, a in zip(values, labels) if a == arm] for arm in (0, 1)]
    return bounded_mean_difference(len(arms[0]), math.fsum(arms[0]), len(arms[1]), math.fsum(arms[1]),
                                   width=width, alpha=alpha)


def bounded_contrast(sample, labels, theta=0.0, *, alpha=.05):
    """Fixed-theta learning contrast; diagnostic only, never calibration admission.

    Y is in [0,7], X in [0,28], hence the adjusted population range is at most
    7+28*abs(theta). Theta must be frozen independently of the evaluated labels
    and outcomes. Constant samples keep a positive uncertainty interval.
    """
    accounts({"schema_version": 1, "accounts": sample})
    if type(theta) not in (int, float) or not math.isfinite(theta):
        raise ValueError("Invalid fixed CUPED coefficient")
    return _bounded_difference([r["y"]-theta*r["x"] for r in sample], labels, 7+28*abs(theta), alpha)


def bounded_purchase_contrast(sample, labels, *, alpha=.05):
    """Sparse binary purchases need no normal approximation or minimum successes.

    Eligibility must be frozen before assignment and completely known; every
    eligible outcome must be mature/reconciled. Missing evidence is unavailable.
    """
    accounts({"schema_version": 1, "accounts": sample})
    # Validate labels/alpha even when missing eligibility prevents inference.
    _bounded_difference([0.0]*len(sample), labels, 1.0, alpha)
    if any(r["eligible"] is None or (r["eligible"] and r["purchased"] is None) for r in sample):
        return None
    observed = [(r["purchased"], arm) for r, arm in zip(sample, labels) if r["eligible"]]
    return _bounded_difference([v for v, _ in observed], [a for _, a in observed], 1.0, alpha)


def bounded_learning_intervals(rows, labels, theta, *, alpha=.05):
    """Simultaneous cohort bounds and their fixed all-assigned weighted primary.

    Splitting alpha across present cohorts makes the weighted overall interval
    valid without assuming cohort independence. An empty arm in any present
    cohort withholds the overall contrast rather than dropping that cohort.
    """
    accounts({"schema_version": 1, "accounts": rows})
    _bounded_difference([0.0]*len(rows), labels, 1.0, alpha)
    if set(theta) != set(COHORTS):
        raise ValueError("Both fixed cohort coefficients are required")
    present = [c for c in COHORTS if any(r["cohort"] == c for r in rows)]
    groups = {}
    weights = {}
    for c in COHORTS:
        selected = [(r, a) for r, a in zip(rows, labels) if r["cohort"] == c]
        sample = [r for r, _ in selected]
        groups[c] = bounded_contrast(sample, [a for _, a in selected], theta[c],
                                     alpha=alpha/max(1, len(present)))
        weights[c] = len(sample)/len(rows) if rows else 0.0
    overall = None
    if present and all(groups[c] is not None for c in present):
        overall = {key: math.fsum(weights[c]*groups[c][key] for c in present)
                   for key in ("effect", "lower", "upper")}
    return {"overall": overall, "cohorts": groups, "all_assigned_cohort_weights": weights,
            "family_alpha": alpha, "method": "fixed_range_hoeffding_cohort_union"}


def bounded_aa_rehearsal(rows, *, trials, seed):
    if type(trials) is not int or not 1 <= trials <= 10000:
        raise ValueError("Invalid simulation count")
    profile = baseline(rows)
    methods = {}
    for method in ("unadjusted", "cuped_candidate"):
        rng = random.Random(seed)
        counters = {c: {"available": 0, "unavailable": 0, "zero_excluded": 0}
                    for c in ("overall", *COHORTS)}
        theta = {c: (profile[c]["theta_candidate"] or 0.0) if method == "cuped_candidate" else 0.0
                 for c in COHORTS}
        for _ in range(trials):
            intervals = bounded_learning_intervals(rows, [rng.randrange(2) for _ in rows], theta)
            for scope, interval in {"overall": intervals["overall"], **intervals["cohorts"]}.items():
                counter = counters[scope]
                if interval is None:
                    counter["unavailable"] += 1
                else:
                    counter["available"] += 1
                    counter["zero_excluded"] += not interval["lower"] <= 0 <= interval["upper"]
        methods[method] = counters
    return {"trials": trials, "seed": seed, "family_alpha": .05,
            "method": "fixed_range_hoeffding_cohort_union", "estimators": methods,
            "limits": "finite-input A/A only; fixed-theta/random-assignment/full-outcome assumptions; not capable-population admission, power or shipping approval"}


def aa_rehearsal(rows, *, trials, seed):
    if type(trials) is not int or not 1 <= trials <= 10000:
        raise ValueError("Invalid simulation count")
    rng, profile = random.Random(seed), baseline(rows)
    counters = {method: {scope: {"usable": 0, "unavailable": 0, "alpha_exceedances": 0}
                        for scope in ("overall", *COHORTS)} for method in ("unadjusted", "cuped_candidate")}
    srm = {scope: 0 for scope in ("overall", *COHORTS)}
    for _ in range(trials):
        draws = {c: [(r, rng.randrange(2)) for r in rows if r["cohort"] == c] for c in COHORTS}
        counts = {c: [sum(arm == a for _, arm in draws[c]) for a in (0, 1)] for c in COHORTS}
        for scope in srm:
            pair = counts[scope] if scope in COHORTS else [sum(v[a] for v in counts.values()) for a in (0, 1)]
            srm[scope] += _srm(*pair)["mismatch"]
        for method, scopes in counters.items():
            effects = {}
            for c in COHORTS:
                sample, labels = zip(*draws[c]) if draws[c] else ((), ())
                theta = profile[c]["theta_candidate"] if method == "cuped_candidate" else 0.0
                effects[c] = contrast(sample, labels, theta or 0.0)
            present = [c for c in COHORTS if draws[c]]
            total = len(rows)
            overall = None
            if present and all(effects[c] is not None for c in present):
                overall = (sum(len(draws[c])/total*effects[c][0] for c in present),
                           sum((len(draws[c])/total)**2*effects[c][1] for c in present))
            for scope, value in {"overall": overall, **effects}.items():
                counter = scopes[scope]
                if value is None:
                    counter["unavailable"] += 1
                else:
                    counter["usable"] += 1
                    counter["alpha_exceedances"] += abs(value[0]) > Z*math.sqrt(value[1])
    for scopes in counters.values():
        for counter in scopes.values():
            n = counter["usable"]
            rate = counter["alpha_exceedances"]/n if n else None
            counter.update(rate=rate, monte_carlo_se=math.sqrt(rate*(1-rate)/n) if n else None)
    return {"trials": trials, "seed": seed, "assignment": "independent_account_bernoulli_50_50",
            "estimators": counters, "srm_flags": srm,
            "limits": "conditional finite-input null rehearsal; no alternative power, real arrivals or coverage certification"}


def sensitivity(rows):
    profile, total = baseline(rows), len(rows)
    present = [g for g in profile.values() if g["accounts"]]
    pooled = (sum(g["accounts"]/total*g["outcome_variance"] for g in present)
              if present and all(g["outcome_variance"] is not None for g in present) else None)
    eligible = [r for r in rows if r["eligible"] is True]
    paid = sum(r["purchased"] == 1 for r in eligible)
    unknown = sum(r["purchased"] is None for r in eligible)
    p = paid/len(eligible) if eligible and not unknown else None
    return {"learning": [{"hypothetical_total_accounts": n,
                "unadjusted_normal_mde_days": 2*(Z+POWER_Z)*math.sqrt(pooled/n) if pooled else None}
                for n in (80, 160, 400)],
        "purchase": {"eligible": len(eligible), "paid": paid, "unknown_outcome": unknown,
            "unknown_eligibility": sum(r["eligible"] is None for r in rows),
            "missing_bounds": [paid/len(eligible), (paid+unknown)/len(eligible)] if eligible else None,
            "normal_mde_at_input_size": (2*(Z+POWER_Z)*math.sqrt(p*(1-p)/len(eligible))
                if p is not None and min(p, 1-p)*len(eligible)/2 >= 10 else None)},
        "limits": "normal sensitivity only, no assumed CUPED gain; sparse/unknown purchases withhold normal precision"}


def synthetic_accounts():
    return [{"cohort": c, "x": 0 if c == "new" else (i*3) % 29, "y": i % 8,
             "eligible": None, "purchased": None} for c in COHORTS for i in range(80)]


def report(payload=None, *, trials=1000, seed=20261211):
    rows = accounts(payload) if payload is not None else synthetic_accounts()
    return {"status": "UNCALIBRATED", "source": "supplied_private_baseline" if payload is not None else "synthetic_only",
        "baseline": baseline(rows), "aa": aa_rehearsal(rows, trials=trials, seed=seed),
        "bounded_aa": bounded_aa_rehearsal(rows, trials=trials, seed=seed),
        "sensitivity": sensitivity(rows),
        "injected_srm": {"balanced": _srm(20, 20), "one_arm": _srm(40, 0),
            "opposing_new": _srm(20, 0), "opposing_existing": _srm(0, 20)},
        "activation_conditions": ["review canonical unique-account input provenance and historical windows",
            "measure capable arrivals and delivery/loss without summing repeated accounts",
            "reconcile first-Pro eligibility, original approvals and reversals",
            "set meaningful effects and each cohort's harm margins before outcomes",
            "validate estimator/coverage and separate purchase precision; no assumed CUPED gain",
            "freeze calendar horizon, stop rules, missingness and protocol before T0",
            "complete candidate, installed-client and OFF-stop acceptance"],
        "efficacy": None, "commercial_uplift": None, "shipping_decision": None}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--baseline", type=Path, help="Optional private anonymous canonical-account JSON")
    parser.add_argument("--trials", type=int, default=1000)
    parser.add_argument("--seed", type=int, default=20261211)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    destination = args.output.resolve()
    if not destination.is_relative_to((ROOT/".claude/private").resolve()):
        parser.error("Output must stay in the ignored .claude/private directory")
    if args.baseline and args.baseline.resolve() == destination:
        parser.error("Output cannot replace the baseline")
    payload = None
    if args.baseline:
        if args.baseline.stat().st_size > 20*1024*1024:
            parser.error("Private baseline exceeds 20 MiB; no truncation is permitted")
        payload = json.loads(args.baseline.read_text())
    result = report(payload, trials=args.trials, seed=args.seed)
    destination.parent.mkdir(parents=True, exist_ok=True)
    # Exclusive creation protects earlier private calibration evidence.
    with destination.open("x") as stream:
        destination.chmod(0o600)
        json.dump(result, stream, indent=2, allow_nan=False)
        stream.write("\n")
    print("UNCALIBRATED private rehearsal written; production/efficacy decisions remain unavailable")


if __name__ == "__main__":
    main()
