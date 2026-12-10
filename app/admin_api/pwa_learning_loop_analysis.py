"""D11 retained-allocation integrity; no efficacy or shipping decision."""
import math

SRM_THRESHOLD = .001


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
