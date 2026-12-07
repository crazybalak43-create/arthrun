"""Observation only. Never dispatch or infer a counterfactual dollar saving."""
from .core import identity


def opportunity(event, threshold="0.001"):
    from .core import money
    identity(event.event_id)
    from .core import Invalid
    try:
        cost = event.fully_loaded()
    except Invalid:
        return dict(event_id=event.event_id, opportunity="accounting_review", action_taken=False,
                    counterfactual_savings_usd=None)
    return dict(event_id=event.event_id,
                opportunity="evaluate_alternative_policy" if cost >= money(threshold) else "none",
                action_taken=False, counterfactual_savings_usd=None)
