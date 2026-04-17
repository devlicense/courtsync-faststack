"""Mock email sender — persists to the MockEmail collection, no SMTP.

BUG: BE-15 — the booking and payment routes `await` this helper on the
request path, and if it raises the whole handler fails. It should be
fire-and-forget.
"""

from typing import Any

from src.models import MockEmail


async def send_email(
    *,
    to: str,
    subject: str,
    body: str,
    type: str,
    metadata: dict[str, Any] | None = None,
) -> MockEmail:
    email = MockEmail(
        to=to,
        subject=subject,
        body=body,
        type=type,  # type: ignore[arg-type]
        metadata=metadata or {},
    )
    await email.insert()
    print(f"Mock email sent to {to}: {subject}")
    return email
