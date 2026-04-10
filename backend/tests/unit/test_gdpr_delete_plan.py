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
