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
    if source["status"] != "descriptive_uncalibrated" or source["analysis"] is not None:
        raise ValueError("Unreviewed Learning Loop analysis")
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
        "status":"descriptive_uncalibrated","analysis":None,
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
