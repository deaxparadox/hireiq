from routes import user_routes


def test_gdpr_delete_plan_covers_validated_user_tables():
    table_names = [entry["table"] for entry in user_routes.GDPR_DELETE_OPERATIONS]

    for required_table in [
        "user_profiles",
        "conversation_sessions",
        "interaction_logs",
        "activities",
        "reminders",
        "sent_emails",
        "email_events",
        "outreach_log",
        "user_bookmarks",
        "user_feedback",
        "user_reports",
        "user_assessments",
        "user_preferences",
    ]:
        assert required_table in table_names


def test_gdpr_delete_plan_orders_dependent_tables_before_parents():
    table_names = [entry["table"] for entry in user_routes.GDPR_DELETE_OPERATIONS]

    assert table_names.index("email_events") < table_names.index("sent_emails")
    assert table_names.index("interaction_logs") < table_names.index("conversation_sessions")


def test_gdpr_retention_exceptions_document_shared_tables():
    assert "company_contacts" in user_routes.GDPR_RETENTION_EXCEPTIONS
    assert "suppression_list" in user_routes.GDPR_RETENTION_EXCEPTIONS


def test_gdpr_delete_plan_covers_audit_37c_tables():
    """Audit #37(c) called out 5 tables that the delete sweep was missing."""
    table_names = [entry["table"] for entry in user_routes.GDPR_DELETE_OPERATIONS]

    for required_table in [
        "voice_session_summaries",
        "referral_codes",
        "referral_clicks",
        "digest_preferences",
        "job_pipeline",
    ]:
        assert required_table in table_names, (
            f"{required_table} must be in GDPR_DELETE_OPERATIONS (audit #37c)"
        )


def test_gdpr_delete_plan_user_profiles_last():
    """user_profiles must be deleted last so child tables resolve their FK
    references first (or so CASCADE has a chance to no-op cleanly)."""
    table_names = [entry["table"] for entry in user_routes.GDPR_DELETE_OPERATIONS]
    assert table_names[-1] == "user_profiles"
