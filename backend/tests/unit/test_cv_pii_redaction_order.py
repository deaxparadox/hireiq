from utils.cv_pii import redact_pii


def test_redact_pii_replaces_spans_right_to_left_to_prevent_index_shift():
    """
    Regression test for Sprint 3c Story 15:
    redact_pii() must apply span replacements from right-to-left (descending start),
    otherwise prior replacements shift indices and later replacements may hit the wrong text.

    This test uses a long email span followed by a short PERSON span.
    Email placeholders may be fixed by regex sweep, but PERSON placeholders are not,
    so if PERSON redaction is applied with wrong indices, the original name will leak.
    """
    email = "jane.doe.longaddress.12345@example.com"
    name = "JaneDoe"
    text = f"Contact {email} for details. Candidate: {name}."

    email_start = text.index(email)
    email_end = email_start + len(email)
    name_start = text.index(name)
    name_end = name_start + len(name)

    pii = {
        "names": [(name, name_start, name_end)],
        "emails": [(email, email_start, email_end)],
        "phones": [],
        "addresses": [],
        "urls": [],
    }

    out = redact_pii(text, pii)

    assert "[CANDIDATE]" in out
    assert name not in out
    assert "[EMAIL]" in out
    assert email not in out

