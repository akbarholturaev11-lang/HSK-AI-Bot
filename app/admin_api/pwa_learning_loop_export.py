"""Allowlisted numeric Learning Loop files from the existing Admin snapshot."""
import csv
from datetime import datetime, timedelta, timezone
import io
import json
import math

from fastapi.responses import Response

from app.admin_api.pwa_google_transport import _PRIVATE_HEADERS
from app.admin_api.pwa_statistics_export import MAX_EXPORT_BYTES, _date
from app.admin_api.pwa_analytics_learning_loop_safety import PROGRESSION_TYPES, FALLBACK_REASONS
from app.admin_api.pwa_learning_loop_analysis import SRM_THRESHOLD
from app.services.course_learning_loop_service import EXPERIMENT_DURATION, FINAL_REPORT_DELAY

ARMS = ("control", "treatment")
COHORTS = ("new", "existing")
PHASES = ("immediate", "next_day", "next_week")
MODES = ("recognition_choice", "listening_choice", "tiles")
SALES = ("control", "treatment", "unassigned", "non_ab", "unknown")
MOMENTS = ("accounts", "days", "days_squared", "baseline_days", "baseline_days_squared", "days_baseline_product")
PURCHASE = ("eligible_assigned", "matured", "immature", "verified_first_paid", "unknown_outcome",
            "refunded", "chargeback_open", "chargeback_won", "chargeback_lost", "unlinked_attempt")
PROBE = ("eligible", "offered", "issued", "shown", "responded", "helped", "scored", "correct",
         "out_of_window", "unknown_anchor", "closed", "demonstrated_accounts", "unscored")


def _number(value, *, ratio=False, amount=False, nullable=False):
    if value is None and nullable:
        return None
    if (type(value) not in ((int,float) if ratio or amount else (int,)) or not math.isfinite(value)
            or not 0 <= value <= (1 if ratio else 2**63-1)):
        raise ValueError("Invalid Learning Loop aggregate")
    return value


def _counts(data, keys):
    return {key: _number(data[key]) for key in keys}


def _bounds(data):
    return {key: _number(data[key],ratio=True,nullable=True) for key in ("worst","best")}


def _purchase(data):
    return {**_counts(data,PURCHASE),
            "conversion_rate": _number(data["conversion_rate"],ratio=True,nullable=True),
            "missing_bounds": _bounds(data["missing_bounds"])}


def _safety(data):
    return {**_counts(data,("matured","immature","progressed_accounts","observed_error_facts",
        "observed_error_accounts","observed_fallback_accounts","unknown_fallback_facts",
        "recorded_usage_rows","recorded_usage_accounts","unpriced_or_invalid_usage_rows")),
        "progression_events":_counts(data["progression_events"],PROGRESSION_TYPES),
        "fallback_facts":_counts(data["fallback_facts"],FALLBACK_REASONS),
        "recorded_usage_estimate_usd":_number(data["recorded_usage_estimate_usd"],amount=True,nullable=True)}


def _flag(value):
    if type(value) is not bool:
        raise ValueError("Invalid allocation flag")
    return value


def _srm(data):
    result = {**_counts(data,("control","treatment","assigned")),
        **{key:_flag(data[key]) for key in ("checked","mismatch","p_value_is_upper_bound")},
        "p_value":_number(data["p_value"],ratio=True,nullable=True)}
    if (result['assigned']!=result['control']+result['treatment']
            or result['checked']!=bool(result['assigned'])
            or (result['checked'] and (result['p_value'] is None or result['p_value']<=0
                                      or result['mismatch']!=(result['p_value']<SRM_THRESHOLD)))
            or (not result['checked'] and (result['p_value'] is not None or result['mismatch']
                                          or result['p_value_is_upper_bound']))):
        raise ValueError("Invalid allocation check")
    return result


def _integrity(data):
    if (data['status']!='UNCALIBRATED' or data['method']!='two_sided_binomial_50_50'
            or data['threshold']!=SRM_THRESHOLD
            or any(data[key] is not None for key in ('efficacy','commercial_uplift','shipping_decision'))):
        raise ValueError("Unreviewed allocation analysis")
    result = {'status':'UNCALIBRATED','method':'two_sided_binomial_50_50','threshold':SRM_THRESHOLD,
        'overall':_srm(data['overall']),'cohorts':{key:_srm(data['cohorts'][key]) for key in COHORTS},
        'invalid_assignments':_number(data['invalid_assignments']),'investigate':_flag(data['investigate']),
        'scope':'retained validated enrollment; purged/invalid membership is not reconstructed',
        'efficacy':None,'commercial_uplift':None,'shipping_decision':None}
    if (any(result['overall'][arm]!=sum(c[arm] for c in result['cohorts'].values()) for arm in ARMS)
            or result['investigate']!=bool(result['invalid_assignments'] or result['overall']['mismatch']
                or any(c['mismatch'] for c in result['cohorts'].values()))):
        raise ValueError("Invalid allocation coverage")
    return result


def _signed(value, width, *, nullable=False):
    if value is None and nullable:
        return None
    if type(value) not in (int, float) or not math.isfinite(value) or not -width <= value <= width:
        raise ValueError("Invalid fixed-window bound")
    return value


def _comparison(data, width, alpha):
    if data is None:
        return None
    if data['family_alpha'] != alpha or data['outcome_range'] != [0, width]:
        raise ValueError("Unreviewed comparison family")
    def interval(row):
        result = {key: _signed(row[key], width, nullable=key == 'effect')
                  for key in ('effect', 'lower', 'upper')}
        if (result['lower'] > result['upper'] or result['effect'] is not None
                and not result['lower'] <= result['effect'] <= result['upper']):
            raise ValueError("Invalid comparison interval")
        return result
    cohorts, weights = {}, {}
    for key in COHORTS:
        weights[key] = _number(data['cohort_weights'][key], ratio=True)
        row = data['cohorts'][key]
        if row is None:
            cohorts[key] = None
            continue
        counts = _counts(row, ('control_accounts', 'treatment_accounts', 'control_unknown', 'treatment_unknown'))
        if any(not counts[arm+'_accounts'] or counts[arm+'_unknown'] > counts[arm+'_accounts'] for arm in ARMS):
            raise ValueError("Invalid comparison membership")
        bound = interval(row)
        if any(counts[a+'_unknown'] for a in ARMS) and bound['effect'] is not None:
            raise ValueError("Missing outcomes cannot have a point estimate")
        cohorts[key] = {**bound, **counts, 'alpha': _number(row['alpha'], ratio=True)}
    present = [key for key in COHORTS if weights[key]]
    if (not math.isclose(sum(weights.values()), 1 if present else 0)
            or any(row is not None and row['alpha'] != alpha/max(1, len(present))
                   for row in cohorts.values())):
        raise ValueError("Invalid comparison weights")
    overall = interval(data['overall']) if data['overall'] is not None else None
    complete = bool(present) and all(cohorts[key] is not None for key in present)
    if bool(overall) != complete:
        raise ValueError("Unavailable cohort cannot be omitted")
    if overall is not None:
        for field in ('effect', 'lower', 'upper'):
            expected = (math.fsum(weights[c]*cohorts[c][field] for c in present)
                        if all(cohorts[c][field] is not None for c in present) else None)
            if (overall[field] is None) != (expected is None) or (expected is not None
                    and not math.isclose(overall[field], expected, rel_tol=1e-12, abs_tol=1e-12)):
                raise ValueError("Invalid weighted comparison")
    return {'overall': overall, 'cohorts': cohorts, 'cohort_weights': weights,
            'family_alpha': alpha, 'outcome_range': [0, width]}


def _evaluation_window(data, generated):
    if data is None:
        return None
    phase, reason = data['phase'], data['reason']
    if (phase not in ('not_started', 'running', 'paused', 'follow_up', 'ready', 'unavailable')
            or reason not in (None, 'invalid_settings', 'legacy_policy', 'allocation_integrity', 'invalid_totals')
            or data['policy_version'] is not None and type(data['policy_version']) is not int
            or data['policy_version'] not in (None, 1)):
        raise ValueError("Invalid experiment window")
    dates = {key: _date(data[key]) if data[key] is not None else None
             for key in ('activated_at', 'stops_at', 'report_at')}
    diagnostics = _date(data['diagnostics_at'])
    if diagnostics != generated and not (phase == 'ready' and diagnostics == dates['report_at']):
        raise ValueError("Invalid diagnostics cutoff")
    t0 = dates['activated_at']
    if t0 is None:
        if any(dates.values()) or phase not in ('not_started', 'unavailable'):
            raise ValueError("Missing experiment start")
    elif (data['policy_version'] != 1 or dates['stops_at'] != t0+EXPERIMENT_DURATION
          or dates['report_at'] != t0+FINAL_REPORT_DELAY
          or (phase == 'ready') != (generated >= dates['report_at'])):
        raise ValueError("Invalid fixed experiment dates")
    return {'policy_version': data['policy_version'], 'phase': phase, 'reason': reason,
            'diagnostics_at': diagnostics.isoformat(),
            **{key: value.isoformat() if value is not None else None for key, value in dates.items()}}


def _analysis(data, window, generated):
    if data is None:
        return None
    if (window is None or window['phase'] != 'ready' or window['reason'] is not None
            or type(data['version']) is not int or data['version'] != 1
            or data['status'] != 'conditional_fixed_horizon' or data['method'] != 'bounded_hoeffding_itt_v1'
            or data['cuped_theta'] != {'new': 0, 'existing': 0}
            or data['primary_family_alpha'] != .05 or data['secondary_family_alpha'] != .05
            or type(data['secondary_metrics']) is not int or data['secondary_metrics'] != 11
            or any(data[key] is not None for key in ('efficacy', 'commercial_uplift', 'shipping_decision'))
            or _date(data['activated_at']).isoformat() != window['activated_at']
            or _date(data['source_cutoff']).isoformat() != window['report_at']
            or _date(data['reconciled_at']) != generated):
        raise ValueError("Unreviewed fixed-window analysis")
    unavailable = {key: _flag(data['unavailable'][key]) for key in ('purchase_coverage', 'probe_metadata',
        'complete_source_and_retention_coverage', 'non_inferiority_margins')}
    if not unavailable['complete_source_and_retention_coverage'] or not unavailable['non_inferiority_margins']:
        raise ValueError("Unreviewed source or safety certification")
    secondary = .05/11
    purchase = _comparison(data['purchase'], 1, secondary)
    probes = {phase: {mode: _comparison(data['probes'][phase][mode], 1, secondary) for mode in MODES}
              for phase in PHASES}
    if (unavailable['purchase_coverage'] != (purchase is None)
            or unavailable['probe_metadata'] and any(p for modes in probes.values() for p in modes.values())):
        raise ValueError("Invalid fixed-window coverage")
    return {'version': 1, 'status': 'conditional_fixed_horizon', 'method': 'bounded_hoeffding_itt_v1',
        'activated_at': window['activated_at'], 'source_cutoff': window['report_at'],
        'reconciled_at': generated.isoformat(), 'cuped_theta': {'new': 0, 'existing': 0},
        'primary_family_alpha': .05, 'secondary_family_alpha': .05, 'secondary_metrics': 11,
        'primary': _comparison(data['primary'], 7, .05),
        'original_progression': _comparison(data['original_progression'], 1, secondary),
        'purchase': purchase, 'probes': probes, 'unavailable': unavailable,
        'efficacy': None, 'commercial_uplift': None, 'shipping_decision': None}


def learning_loop_export(data, query):
    """Never serialize an unknown source key or a source-supplied label."""
    if (data["platform"] != "overall" or query.platform != "overall" or query.section != "experiments"
            or data["period"] != query.period or data.get("available") is not True):
        raise ValueError("Foreign Learning Loop snapshot")
    generated, expires = _date(data["generated_at"]), _date(data["snapshot"]["expires_at"])
    now = datetime.now(timezone.utc)
    if (expires-generated != timedelta(days=1) or expires<=now or generated>now
            or data["snapshot"]["refresh_interval_seconds"] != 86400):
        raise ValueError("Invalid Learning Loop snapshot age")
    days = {"weekly":7,"monthly":30,"all_time":None}[query.period]
    since = generated-timedelta(days=days) if days else None
    if data["since"] != (since.isoformat() if since else None):
        raise ValueError("Invalid Learning Loop enrollment range")
    source = data["metrics"]["learning_loop"]["outcomes"]
    if source["status"] != "descriptive_uncalibrated":
        raise ValueError("Unreviewed Learning Loop analysis")
    try:
        window = _evaluation_window(source.get('evaluation_window'), generated)
        analysis = _analysis(source['analysis'], window, generated)
    except (KeyError, TypeError, OverflowError) as exc:
        raise ValueError("Invalid fixed-window analysis") from exc
    groups = {}
    for arm in ARMS:
        groups[arm] = {}
        for cohort in COHORTS:
            g = source["groups"][arm][cohort]
            probes = {}
            for phase in PHASES:
                probes[phase] = {}
                for mode in MODES:
                    p = g["probes"][phase][mode]
                    probes[phase][mode] = {**_counts(p,PROBE),
                        "responder_accuracy": _number(p["responder_accuracy"],ratio=True,nullable=True),
                        "all_assigned_demonstrated_lower_bound": _number(p["all_assigned_demonstrated_lower_bound"],ratio=True,nullable=True),
                        "missing_bounds": _bounds(p["missing_bounds"])}
            b = g["business"]
            groups[arm][cohort] = {"assigned":_number(g["assigned"]),
                **{name:_counts(g[name],MOMENTS) for name in ("primary","week_2")},
                **{name:_counts(g[name],("matured","returned")) for name in ("d1","d7","d14")},
                "probes":probes,"safety":_safety(g["safety"]),"business":{
                    "eligibility":_counts(b["eligibility"],("eligible","prior_paid","unknown")),
                    "history_unknown":_number(b["history_unknown"]),
                    "trial_balance":_counts(b["trial_balance"],("used","unused","unknown")),
                    "sales_balance":_counts(b["sales_balance"],SALES),
                    "purchase":_purchase(b["purchase"]),
                    "trial_subgroups":{key:_purchase(b["trial_subgroups"][key]) for key in ("used","unused","unknown")},
                    "sales_subgroups":{key:_purchase(b["sales_subgroups"][key]) for key in SALES},
                    "payments":_counts(b["payments"],("verified","unknown","renewals","orphan_grants",
                                                      "refunded","chargeback_open","chargeback_won","chargeback_lost"))}}
    owners = source["purchase_conversion"]["unresolved_owners"]
    return {"schema_version":1,"dataset":"hskai_learning_loop","experiment":"learning_loop_v1",
        "platform":"overall","period":query.period,"since":since.isoformat() if since else None,
        "generated_at":generated.isoformat(),"expires_at":expires.isoformat(),
        "status":"descriptive_uncalibrated","analysis":analysis,
        **({'evaluation_window': window} if window is not None else {}),
        "allocation_integrity":_integrity(source["allocation_integrity"]),
        "scope":"retained canonical enrollment; purged membership and outside-ledger history unavailable",
        "primary_window_hours":[24,192],"purchase_window_hours":[0,168],
        "safety_window_hours":[0,192],
        "safety_coverage":{
            "technical":"retained legacy Mini App error context and loop fallbacks only; not complete cross-platform rates",
            "progression":"accepted canonical XP refs by kind; completion is not mastery",
            "cost":"stored priced AI usage estimates; TTS/media and infrastructure unmeasured; absent/unpriced/invalid is unknown",
            "latency":None,"satisfaction":None,"save_failure_rate":None,
            "runtime_source_score_access_reward_equivalence":None,"total_cost":None},
        "purchase_denominator":"mature frozen baseline-eligible accounts; attempts remain separate",
        "probe_missingness":"observed units; helped/missing/late recall unscored; nonreturn is not forgetting",
        "reversals":"current ledger state; original approval is not erased or restarted",
        "coverage":{**_counts(source,("assignment_rows","invalid_assignments","unknown_probe_facts")),
                    "unresolved_payment_owners":_number(owners["payments"],nullable=True),
                    "unresolved_grant_owners":_number(owners["ledger_grants"],nullable=True)},
        "groups":groups}


def render_learning_loop_export(data, query):
    result = learning_loop_export(data,query)
    if query.format == "json":
        raw = json.dumps(result,ensure_ascii=False,allow_nan=False,separators=(",",":")).encode()
        media_type = "application/json"
    elif query.format == "csv":
        output = io.StringIO(newline="")
        writer = csv.writer(output)
        writer.writerow(("metric","value"))
        def rows(path,value):
            if isinstance(value,dict):
                for key,child in value.items():
                    rows(path+"."+key if path else key,child)
            else:
                writer.writerow((path,json.dumps(value,separators=(",",":")) if isinstance(value,list) else value))
        # This tree was built exclusively from the constants above. No source
        # key, free-form label, identity or formula string reaches csv.writer.
        rows("",result)
        raw = output.getvalue().encode("utf-8")
        media_type = "text/csv"
    else:
        raise ValueError("Invalid export format")
    if len(raw)>MAX_EXPORT_BYTES:
        raise ValueError("Learning Loop export too large")
    stamp = _date(result["generated_at"]).strftime("%Y%m%dT%H%M%SZ")
    return Response(raw,media_type=media_type,headers={**_PRIVATE_HEADERS,
        "Content-Disposition":f'attachment; filename="hskai-learning-loop-{query.period}-{stamp}.{query.format}"'})
