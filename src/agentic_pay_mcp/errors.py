"""Domain errors for Agentic Pay.

``paid_tool`` rolls back a debit only when the tool body raises. Returning a
failure dict would charge the patron for a refused invoice, so every domain
refusal is an exception.
"""

from __future__ import annotations


class PaymentError(ValueError):
    """The payment-approval request cannot be honoured as asked."""
