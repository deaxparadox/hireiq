"""HTML sanitization for user-drafted outreach emails.

The /apiv1/email/send endpoint accepts a body_html field directly from
the client (the user can edit a draft in the UI before sending). Until
this module landed, that string was forwarded to Resend with no
sanitization at all — the audit flagged it because a determined user
could inject:

  - <script> tags (most clients block these, but defense in depth)
  - tracking pixels via <img src="https://attacker/p.gif">
  - <style> blocks that affect the recipient's reading pane
  - on*= event handlers
  - javascript: URLs in <a href="...">

Email clients mitigate most of this in practice, but the platform is
in the loop — once a message ships, it's our reputation. This wrapper
runs nh3 (Rust-backed Ammonia) with a conservative allowlist tuned
for plain-prose outreach: prose tags + links only.

Wired in services/email/email_service.py:send_email so every caller
is covered automatically. Digest service does not go through that
path — it has its own server-rendered template that's already escaped
at composition time, so it's not double-sanitized.
"""

from __future__ import annotations

import nh3

# Allowlist of HTML tags that survive sanitization. Deliberately tight:
# professional outreach is paragraph prose with the occasional link,
# bullet list, or emphasis — nothing structural beyond that. Any tag
# absent from this set is stripped (its text content is preserved).
_OUTREACH_ALLOWED_TAGS: frozenset = frozenset(
    {
        "p",
        "br",
        "div",
        "span",
        "b",
        "strong",
        "i",
        "em",
        "u",
        "ul",
        "ol",
        "li",
        "a",
        "h1",
        "h2",
        "h3",
        "h4",
        "blockquote",
    }
)

# Allowlist of attributes per tag. Notably absent:
#   - style=         (no inline CSS that could affect the reader's pane)
#   - on*=           (no event handlers — would also be a no-op in most
#                     clients, but stripping keeps the wire small)
#   - src=           (blocks tracking pixels via <img> — the tag itself
#                     is also stripped, but defense in depth)
#   - id= / class=   (no hooks for sender-side CSS injection)
_OUTREACH_ALLOWED_ATTRS: dict = {
    # rel= is intentionally NOT in this set — nh3 appends rel="noopener
    # noreferrer" automatically via its link_rel default. Listing rel
    # here would conflict with that and raise at clean() time.
    "a": {"href", "title", "target"},
}

# URL schemes permitted on <a href=...>. Excludes javascript:, data:,
# vbscript:, and other exotic schemes that browsers and email clients
# may or may not honor.
_OUTREACH_ALLOWED_SCHEMES: frozenset = frozenset({"http", "https", "mailto"})


def sanitize_outreach_html(html: str) -> str:
    """Sanitize a user-drafted HTML email body.

    Returns a sanitized string suitable for sending via Resend. The
    function never raises on malformed input — nh3 handles HTML
    fragments gracefully — but it does normalize the structure
    (e.g. unbalanced tags get balanced, comments stripped). Empty
    input returns an empty string.
    """
    if not html:
        return ""
    return nh3.clean(
        html,
        tags=set(_OUTREACH_ALLOWED_TAGS),
        attributes={k: set(v) for k, v in _OUTREACH_ALLOWED_ATTRS.items()},
        url_schemes=set(_OUTREACH_ALLOWED_SCHEMES),
        strip_comments=True,
        # rel="noopener noreferrer" appended to every <a> automatically;
        # nh3 default is the right value, no need to override.
    )
