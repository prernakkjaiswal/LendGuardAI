"""Deterministic RBI Gold & Silver Collateral compliance checks."""

import json
from pathlib import Path

from app.core.config import get_settings
from app.schemas.audit import RedFlag, Severity
from app.schemas.loan import LoanType, StandardizedLoanData


def gold_ltv_cap_for_amount(sanctioned_amount_inr: float) -> float:
    """Return RBI tiered Gold Loan LTV cap (%) for the sanctioned amount."""
    if sanctioned_amount_inr <= 250_000:
        return 85.0
    if sanctioned_amount_inr <= 500_000:
        return 80.0
    return 75.0


def _load_stress_scenarios() -> list[int]:
    path = Path(get_settings().gold_prices_path)
    if path.exists():
        try:
            data = json.loads(path.read_text(encoding="utf-8"))
            scenarios = data.get("stress_drop_scenarios_pct")
            if isinstance(scenarios, list) and scenarios:
                return [int(x) for x in scenarios]
        except (OSError, ValueError):
            pass
    return [10, 15]


def check_gold_loan_compliance(loan: StandardizedLoanData) -> list[RedFlag]:
    """Check Gold Loan terms against RBI LTV caps, weight deductions, and auction rules."""
    if loan.loan_type != LoanType.GOLD_LOAN and loan.gold_collateral is None:
        return []

    flags: list[RedFlag] = []
    gc = loan.gold_collateral
    if gc is None:
        flags.append(
            RedFlag(
                code="GOLD_VALUATION_MISSING",
                title="Missing Gold Weight & Valuation Breakdown",
                severity=Severity.HIGH,
                explanation=(
                    "Gold loan agreement/receipt is missing gross weight, stone deduction, "
                    "net weight, and purity details."
                ),
                plain_action="Insist on a signed gold assay & net-weight valuation slip.",
            )
        )
        return flags

    # 1. Tiered LTV cap check (85% <= 2.5L, 80% <= 5L, 75% > 5L)
    cap_pct = gold_ltv_cap_for_amount(loan.sanctioned_amount_inr)
    computed_ltv = None
    if gc.assessed_value_inr:
        computed_ltv = round((loan.sanctioned_amount_inr / gc.assessed_value_inr) * 100.0, 2)
    effective_ltv = computed_ltv if computed_ltv is not None else gc.stated_ltv_pct

    if effective_ltv is not None and effective_ltv > cap_pct:
        flags.append(
            RedFlag(
                code="GOLD_LTV_BREACH",
                title="Gold Loan LTV Exceeds RBI Tiered Cap",
                severity=Severity.CRITICAL,
                explanation=(
                    f"Loan-to-Value is {effective_ltv:.1f}%, exceeding RBI's {cap_pct:.0f}% cap "
                    f"for loans in this ticket tier (85% up to Rs 2.5L, 80% up to Rs 5L, 75% above Rs 5L)."
                ),
                plain_action="Reduce sanctioned amount or verify gold valuation to stay safely under LTV cap.",
            )
        )

    # 2. Gold price drop LTV stress test against margin call trigger
    if effective_ltv is not None and gc.margin_call_trigger_pct is not None:
        for drop_pct in _load_stress_scenarios():
            stressed_ltv = round(effective_ltv / (1.0 - drop_pct / 100.0), 1)
            if stressed_ltv >= gc.margin_call_trigger_pct:
                flags.append(
                    RedFlag(
                        code="GOLD_MARGIN_CALL_RISK",
                        title=f"High Margin-Call Risk on {drop_pct}% Gold Price Dip",
                        severity=Severity.HIGH if drop_pct <= 10 else Severity.MEDIUM,
                        explanation=(
                            f"At current {effective_ltv:.1f}% LTV, a {drop_pct}% drop in gold prices "
                            f"pushes LTV to {stressed_ltv:.1f}%, crossing the {gc.margin_call_trigger_pct:.1f}% "
                            "margin-call trigger where urgent top-up cash or partial repayment is demanded."
                        ),
                        plain_action="Avoid borrowing right at maximum LTV; keep a 10-15% price buffer.",
                    )
                )
                break

    # 3. Gross vs. stone/non-gold weight deductions
    if gc.stone_deduction_itemized is False or (
        gc.gross_weight_grams is not None and gc.net_weight_grams is None
    ):
        flags.append(
            RedFlag(
                code="GOLD_WEIGHT_DEDUCTION_UNCLEAR",
                title="Unclear Gross vs. Stone / Net Weight Deduction",
                severity=Severity.HIGH,
                explanation=(
                    "Receipt shows gross weight without clearly itemizing stone/non-gold deductions "
                    "and final net gold weight."
                ),
                plain_action="Ask the appraiser to record gross weight, stone deduction, and net 22K/24K weight.",
            )
        )

    # 4. Short or missing auction notice period
    if gc.auction_notice_days is not None and gc.auction_notice_days < 14:
        flags.append(
            RedFlag(
                code="GOLD_SHORT_AUCTION_NOTICE",
                title="Short Gold Auction Notice Period",
                severity=Severity.CRITICAL if gc.auction_notice_days <= 7 else Severity.HIGH,
                explanation=(
                    f"Contract allows gold auction with only {gc.auction_notice_days} days' notice, "
                    "leaving very little time to cure default or arrange repayment."
                ),
                plain_action="Request at least 14-30 days' written registered notice before any auction.",
            )
        )

    # 5. Auction reserve floor below RBI 90% (or 85% after 2 failed auctions) or off-venue private sale
    if gc.auction_reserve_floor_pct is not None:
        failed_thresh = gc.auction_failed_attempts_threshold
        if gc.auction_reserve_floor_pct < 85.0 or (
            gc.auction_reserve_floor_pct < 90.0 and (failed_thresh is None or failed_thresh < 2)
        ):
            flags.append(
                RedFlag(
                    code="GOLD_RESERVE_PRICE_VIOLATION",
                    title="Auction Reserve Price Below RBI 90% Floor",
                    severity=Severity.CRITICAL,
                    explanation=(
                        f"Auction reserve price is set at {gc.auction_reserve_floor_pct:.1f}% of market value. "
                        "RBI rules mandate a minimum 90% reserve floor (85% permitted only after two failed auctions)."
                    ),
                    plain_action="Demand RBI-compliant 90% minimum reserve price protection in the pledge agreement.",
                )
            )

    if gc.off_venue_private_sale is True:
        flags.append(
            RedFlag(
                code="GOLD_OFF_VENUE_AUCTION",
                title="Unapproved Private / Off-Venue Auction Clause",
                severity=Severity.CRITICAL,
                explanation=(
                    "Contract permits private or off-venue sale of pledged gold instead of "
                    "a transparent public/approved auction process."
                ),
                plain_action="Insist on transparent public auction through RBI-compliant approved venues only.",
            )
        )

    # 6. Surplus refund window past RBI 7 working days
    if gc.surplus_refund_days is not None and gc.surplus_refund_days > 7:
        flags.append(
            RedFlag(
                code="GOLD_SURPLUS_REFUND_DELAY",
                title="Delayed Auction Surplus Refund Window (>7 Working Days)",
                severity=Severity.HIGH,
                explanation=(
                    f"Contract permits {gc.surplus_refund_days} days to return excess auction proceeds. "
                    "RBI collateral rules require surplus refunds within 7 working days."
                ),
                plain_action="Require written commitment to refund any auction surplus within 7 working days.",
            )
        )

    # 7. Bullet repayment balloon / compounding / hidden renewal fee trap
    if gc.bullet_compounding_or_renewal_trap is True or (
        loan.rate_type.value == "bullet" and loan.penal_interest_compounded is True
    ):
        flags.append(
            RedFlag(
                code="GOLD_BULLET_COMPOUNDING_TRAP",
                title="Bullet Repayment Balloon / Compounding Renewal Trap",
                severity=Severity.HIGH,
                explanation=(
                    "Bullet repayment scheme compounds interest/penalties or attaches hidden "
                    "rollover/renewal fees if the lump sum is not cleared at maturity."
                ),
                plain_action="Verify total maturity payout in KFS and switch to monthly servicing if rollover fees apply.",
            )
        )

    # 8. Restricted collateral (bullion/ETFs) or RBI weight cap violation (1 kg ornaments, 50g coins)
    collateral_kind = (gc.collateral_type or "").lower()
    weight_g = gc.gross_weight_grams or gc.net_weight_grams
    restricted_type = collateral_kind in {"bullion", "primary_bullion", "gold_etf", "etf"}
    ornament_cap_exceeded = collateral_kind in {"", "ornaments", "jewellery"} and weight_g is not None and weight_g > 1000.0
    coin_cap_exceeded = collateral_kind == "coins" and weight_g is not None and weight_g > 50.0
    if restricted_type or ornament_cap_exceeded or coin_cap_exceeded:
        flags.append(
            RedFlag(
                code="GOLD_RESTRICTED_COLLATERAL",
                title="Restricted Gold Collateral or RBI Weight Cap Violation",
                severity=Severity.CRITICAL,
                explanation=(
                    "RBI Gold Collateral Directions cap ornaments at 1 kg and bank-minted coins at 50g "
                    "per borrower, and prohibit lending against primary gold bullion or gold ETFs."
                ),
                plain_action="Ensure pledged collateral is eligible jewellery/coins within RBI weight caps.",
            )
        )

    return flags
