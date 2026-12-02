"""Pre-Bounce Defense via Account Aggregator (AA) balance-vs-installment check."""

from pydantic import BaseModel, Field

from app.schemas.audit import PreBounceAlert


class PreBounceCheckRequest(BaseModel):
    scheduled_debit_inr: float = Field(..., gt=0)
    available_balance_inr: float = Field(..., ge=0)
    hours_until_debit: int = Field(default=48, ge=1, le=720)
    estimated_bounce_fee_inr: float = Field(default=590.0, ge=0)


def evaluate_pre_bounce_risk(req: PreBounceCheckRequest) -> PreBounceAlert:
    """Warn borrowers ahead of auto-debit/NACH when account balance is insufficient."""
    shortfall = round(max(0.0, req.scheduled_debit_inr - req.available_balance_inr), 2)
    is_at_risk = shortfall > 0.0

    if is_at_risk:
        action = (
            f"Top up Rs {shortfall:,.2f} within {req.hours_until_debit} hours or request "
            "a 3-day payment deferment from your lender to avoid NACH bounce charges "
            f"(~Rs {req.estimated_bounce_fee_inr:,.0f}) and CIBIL score impact."
        )
    else:
        buffer = round(req.available_balance_inr - req.scheduled_debit_inr, 2)
        action = f"Balance covers upcoming debit with Rs {buffer:,.2f} buffer remaining."

    return PreBounceAlert(
        is_at_risk=is_at_risk,
        scheduled_debit_inr=round(req.scheduled_debit_inr, 2),
        available_balance_inr=round(req.available_balance_inr, 2),
        shortfall_inr=shortfall,
        hours_until_debit=req.hours_until_debit,
        estimated_bounce_fee_inr=round(req.estimated_bounce_fee_inr, 2),
        recommended_action=action,
    )
