"""Per-patron anti-spam caps and the kill switch for the Pricing Studio Watch app."""

from __future__ import annotations

from dataclasses import dataclass

from agentic_pay_mcp.errors import PaymentError

DEFAULT_MAX_SATS_PER_REQUEST = 100_000
DEFAULT_MAX_REQUESTS_PER_HOUR = 30
HOUR_SECONDS = 3600

# Hard ceilings so a patron cannot disable the anti-spam guard by writing
# an unbounded policy. Zero is refused: a cap of zero would look like a
# pause without using the kill switch.
MAX_SATS_CEILING = 10_000_000
MAX_REQUESTS_CEILING = 1000


@dataclass(frozen=True, slots=True)
class PatronPolicy:
    patron_npub: str
    max_sats_per_request: int
    max_requests_per_hour: int
    paused: bool
    updated_at: int

    def to_dict(self) -> dict[str, object]:
        return {
            "patron_npub": self.patron_npub,
            "max_sats_per_request": self.max_sats_per_request,
            "max_requests_per_hour": self.max_requests_per_hour,
            "paused": self.paused,
            "updated_at": self.updated_at,
        }


def default_policy(patron_npub: str, *, now: int) -> PatronPolicy:
    return PatronPolicy(
        patron_npub=patron_npub,
        max_sats_per_request=DEFAULT_MAX_SATS_PER_REQUEST,
        max_requests_per_hour=DEFAULT_MAX_REQUESTS_PER_HOUR,
        paused=False,
        updated_at=now,
    )


def validate_policy_values(
    max_sats_per_request: int,
    max_requests_per_hour: int,
    paused: bool,
) -> tuple[int, int, bool]:
    if isinstance(max_sats_per_request, bool) or not isinstance(max_sats_per_request, int):
        raise PaymentError("max_sats_per_request must be an integer")
    if isinstance(max_requests_per_hour, bool) or not isinstance(max_requests_per_hour, int):
        raise PaymentError("max_requests_per_hour must be an integer")
    if not isinstance(paused, bool):
        raise PaymentError("paused must be a boolean")
    if max_sats_per_request < 1 or max_sats_per_request > MAX_SATS_CEILING:
        raise PaymentError(
            f"max_sats_per_request must be between 1 and {MAX_SATS_CEILING}"
        )
    if max_requests_per_hour < 1 or max_requests_per_hour > MAX_REQUESTS_CEILING:
        raise PaymentError(
            f"max_requests_per_hour must be between 1 and {MAX_REQUESTS_CEILING}"
        )
    return max_sats_per_request, max_requests_per_hour, paused


def enforce_spend_policy(
    policy: PatronPolicy,
    *,
    amount_sats: int,
    requests_in_last_hour: int,
) -> None:
    """Refuse a new spending request that the patron's policy does not allow."""
    if policy.paused:
        raise PaymentError("payment approvals are paused for this patron")
    if amount_sats > policy.max_sats_per_request:
        raise PaymentError(
            f"invoice amount {amount_sats} sats exceeds max_sats_per_request "
            f"({policy.max_sats_per_request})"
        )
    if requests_in_last_hour >= policy.max_requests_per_hour:
        raise PaymentError(
            f"max_requests_per_hour ({policy.max_requests_per_hour}) reached"
        )
