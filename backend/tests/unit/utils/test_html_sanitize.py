"""utils.html_sanitize regression tests.

Audit minor finding — outreach email body_html flowed from the user's
edited draft straight to Resend with no HTML sanitization. Email
clients mitigate most of the risk in practice, but the platform is
in the loop, so we strip dangerous content at the service boundary.

These tests pin the contract for the conservative outreach allowlist:
prose tags + links survive; scripts, event handlers, style attrs,
tracking pixels, and javascript: URLs are stripped.
"""

from utils.html_sanitize import sanitize_outreach_html


def test_safe_paragraph_passes_through():
    src = "<p>Hi Jane,</p><p>Loved your <b>Series B</b> announcement.</p>"
    out = sanitize_outreach_html(src)
    assert "Hi Jane" in out
    assert "<b>" in out
    assert "<p>" in out


def test_link_with_http_scheme_survives_with_noopener():
    src = '<p>See <a href="https://example.com" target="_blank">here</a>.</p>'
    out = sanitize_outreach_html(src)
    assert 'href="https://example.com"' in out
    # nh3 default link_rel is "noopener noreferrer" — must not be lost.
    assert "noopener" in out and "noreferrer" in out


def test_mailto_link_survives():
    out = sanitize_outreach_html('<a href="mailto:hi@example.com">say hi</a>')
    assert "mailto:hi@example.com" in out


def test_javascript_url_in_href_is_stripped():
    """The classic XSS vector. nh3 must drop the href attribute (or
    the whole anchor) when the URL scheme isn't allowlisted."""
    src = '<a href="javascript:alert(1)">click</a>'
    out = sanitize_outreach_html(src)
    assert "javascript:" not in out


def test_script_tag_is_stripped():
    src = "<p>hello</p><script>alert('xss')</script>"
    out = sanitize_outreach_html(src)
    assert "<script" not in out.lower()
    assert "alert" not in out


def test_style_tag_is_stripped():
    """A <style> block in the body could affect the recipient's pane."""
    src = "<style>p{color:red}</style><p>hi</p>"
    out = sanitize_outreach_html(src)
    assert "<style" not in out.lower()


def test_iframe_is_stripped():
    src = '<iframe src="https://attacker.example"></iframe><p>hi</p>'
    out = sanitize_outreach_html(src)
    assert "<iframe" not in out.lower()


def test_img_tracking_pixel_is_stripped():
    """<img> is not in the allowlist — strips tracking pixels regardless
    of src scheme. The text content (none here) is preserved."""
    src = '<p>Open me</p><img src="https://tracker.example/p.gif" width="1" height="1">'
    out = sanitize_outreach_html(src)
    assert "<img" not in out.lower()
    assert "tracker.example" not in out


def test_inline_style_attribute_is_stripped():
    """style= on prose tags is dropped — outreach should be plain text."""
    src = '<p style="color:red">hi</p>'
    out = sanitize_outreach_html(src)
    assert "style=" not in out
    assert "color:red" not in out


def test_on_event_handler_attribute_is_stripped():
    src = '<p onclick="alert(1)">hi</p>'
    out = sanitize_outreach_html(src)
    assert "onclick" not in out.lower()
    assert "alert" not in out


def test_html_comment_is_stripped():
    out = sanitize_outreach_html("<!-- internal note --><p>hi</p>")
    assert "<!--" not in out
    assert "internal note" not in out


def test_class_id_attrs_dropped_on_prose_tags():
    """No CSS hooks survive — keeps the wire small and prevents abuse."""
    src = '<p class="urgent" id="x">hi</p>'
    out = sanitize_outreach_html(src)
    assert "class=" not in out
    assert "id=" not in out


def test_empty_input_returns_empty_string():
    assert sanitize_outreach_html("") == ""
    assert sanitize_outreach_html(None) == ""  # type: ignore[arg-type]


def test_lists_and_emphasis_preserved():
    src = "<p>I built:</p><ul><li><strong>Acme</strong>: 30%</li></ul>"
    out = sanitize_outreach_html(src)
    assert "<ul>" in out
    assert "<li>" in out
    assert "<strong>" in out
    assert "30%" in out


def test_unbalanced_html_is_normalized_not_rejected():
    """nh3 fixes up unbalanced markup rather than raising."""
    out = sanitize_outreach_html("<p>hi <b>there")
    assert "hi" in out
    assert "there" in out
