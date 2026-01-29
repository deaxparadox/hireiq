#!/usr/bin/env python
"""
Phase 2A Acceptance Test Script

Validates email sending matches the plan and intent.
Run this on localhost with Resend test domain.

Usage:
    cd backend
    source venv/bin/activate
    python test_phase2a_acceptance.py
"""

import asyncio
import os
import sys
from datetime import datetime
from dotenv import load_dotenv

load_dotenv()

# Test configuration
TEST_EMAIL = "rrsn2006@gmail.com"
FAKE_USER_ID = None  # Will be set from DB
FAKE_COMPANY_ID = None  # Will be set from DB
FAKE_CONTACT_ID = None  # Will be set from DB


def print_header(title: str):
    print(f"\n{'='*60}")
    print(f"  {title}")
    print(f"{'='*60}")


def print_result(name: str, passed: bool, details: str = ""):
    status = "✅ PASS" if passed else "❌ FAIL"
    print(f"  {status}: {name}")
    if details:
        print(f"         {details}")


async def test_preconditions():
    """Test 0: Verify preconditions."""
    print_header("0. PRECONDITIONS")

    from services.email import email_service

    # Check RESEND_API_KEY
    api_key = os.getenv("RESEND_API_KEY")
    print_result("RESEND_API_KEY set", bool(api_key), f"Length: {len(api_key) if api_key else 0}")

    # Check email service configured
    configured = email_service.is_configured()
    print_result("Email service configured", configured)

    # Check database connection
    from utils.db_auth import db_auth_manager
    db_available = db_auth_manager.is_available()
    print_result("Database available", db_available)

    return api_key and configured and db_available


async def get_test_data():
    """Get a real user, company, and contact for testing."""
    global FAKE_USER_ID, FAKE_COMPANY_ID, FAKE_CONTACT_ID

    from utils.db_auth import db_auth_manager

    if not db_auth_manager.is_available():
        print("  ⚠️  Database not available, using fake IDs")
        return False

    # Get any user
    users = db_auth_manager.supabase.table('user_profiles').select('user_id').limit(1).execute()
    if users.data:
        FAKE_USER_ID = users.data[0]['user_id']
        print(f"  Found user: {FAKE_USER_ID[:8]}...")

    # Get a saved company in 'interested' status
    companies = db_auth_manager.supabase.table('saved_companies')\
        .select('id, company_id, status, user_id')\
        .eq('status', 'interested')\
        .limit(1)\
        .execute()

    if companies.data:
        FAKE_COMPANY_ID = companies.data[0]['id']
        FAKE_USER_ID = companies.data[0]['user_id']  # Use the owner
        print(f"  Found company in 'interested': {FAKE_COMPANY_ID[:8]}...")
    else:
        print("  ⚠️  No company in 'interested' status found")
        # Try any company
        companies = db_auth_manager.supabase.table('saved_companies')\
            .select('id, company_id, status, user_id')\
            .limit(1)\
            .execute()
        if companies.data:
            FAKE_COMPANY_ID = companies.data[0]['id']
            FAKE_USER_ID = companies.data[0]['user_id']
            print(f"  Using company (status={companies.data[0]['status']}): {FAKE_COMPANY_ID[:8]}...")

    # Get a contact
    contacts = db_auth_manager.supabase.table('company_contacts')\
        .select('id, email')\
        .not_.is_('email', 'null')\
        .limit(1)\
        .execute()

    if contacts.data:
        FAKE_CONTACT_ID = contacts.data[0]['id']
        print(f"  Found contact: {FAKE_CONTACT_ID[:8]}...")

    return bool(FAKE_USER_ID)


async def test_happy_path():
    """Test 1: Email Send - Happy Path."""
    print_header("1. EMAIL SEND - HAPPY PATH")

    from services.email import email_service, EmailStatus
    from utils.db_auth import db_auth_manager

    if not FAKE_USER_ID:
        print_result("Skipped - no test user available", False)
        return False

    # Send email
    result = await email_service.send_email(
        user_id=FAKE_USER_ID,
        user_name="Phase 2A Test",
        user_email="test@example.com",
        to_email=TEST_EMAIL,
        subject=f"Phase 2A Test - {datetime.now().strftime('%H:%M:%S')}",
        body_html="<p>This is a Phase 2A acceptance test email.</p><p>If you received this, the happy path works!</p>",
        contact_id=FAKE_CONTACT_ID,
        company_id=FAKE_COMPANY_ID,
    )

    # Check result
    print_result("API returns success", result.success, f"email_id={result.email_id}")
    print_result("email_id present", bool(result.email_id))
    print_result("external_id present", bool(result.external_id), f"external_id={result.external_id}")

    if not result.success:
        print(f"  ERROR: {result.error}")
        return False

    # Check database - sent_emails
    if db_auth_manager.is_available():
        sent = db_auth_manager.supabase.table('sent_emails')\
            .select('*')\
            .eq('id', result.email_id)\
            .execute()

        if sent.data:
            row = sent.data[0]
            print_result("sent_emails row inserted", True)
            print_result("status = 'sent'", row['status'] == 'sent', f"status={row['status']}")
            print_result("to_email correct", row['to_email'] == TEST_EMAIL)
            print_result("external_id populated", bool(row['external_id']))
            print_result("body_hash present (not body)", bool(row['body_hash']) and 'body' not in row)
            print_result("sent_at present", bool(row['sent_at']))
        else:
            print_result("sent_emails row inserted", False, "Row not found")

        # Check database - activities
        activities = db_auth_manager.supabase.table('activities')\
            .select('*')\
            .eq('user_id', FAKE_USER_ID)\
            .eq('activity_type', 'email_sent')\
            .order('created_at', desc=True)\
            .limit(1)\
            .execute()

        if activities.data:
            act = activities.data[0]
            print_result("activity logged", True, f"activity_type={act['activity_type']}")
            print_result("company_id correct", act.get('company_id') == FAKE_COMPANY_ID)
            print_result("contact_id correct", act.get('contact_id') == FAKE_CONTACT_ID)
        else:
            print_result("activity logged", False, "No activity found")

        # Check company status update
        if FAKE_COMPANY_ID:
            company = db_auth_manager.supabase.table('saved_companies')\
                .select('status, contacted_at')\
                .eq('id', FAKE_COMPANY_ID)\
                .execute()

            if company.data:
                status = company.data[0]['status']
                contacted_at = company.data[0].get('contacted_at')
                # Note: might be 'contacted' or might not change if not 'interested'
                print_result("Company status checked", True, f"status={status}, contacted_at={contacted_at}")

    return result.success


async def test_idempotency():
    """Test 2: Idempotency / Safety Test."""
    print_header("2. IDEMPOTENCY / SAFETY TEST")

    from services.email import email_service
    from utils.db_auth import db_auth_manager

    if not FAKE_USER_ID or not FAKE_COMPANY_ID:
        print_result("Skipped - no test data", False)
        return False

    # Get current state
    before = db_auth_manager.supabase.table('saved_companies')\
        .select('status')\
        .eq('id', FAKE_COMPANY_ID)\
        .execute()
    status_before = before.data[0]['status'] if before.data else None
    print(f"  Status before: {status_before}")

    # Count activities before
    activities_before = db_auth_manager.supabase.table('activities')\
        .select('id')\
        .eq('user_id', FAKE_USER_ID)\
        .eq('company_id', FAKE_COMPANY_ID)\
        .eq('activity_type', 'email_sent')\
        .execute()
    count_before = len(activities_before.data) if activities_before.data else 0
    print(f"  Activities before: {count_before}")

    # Send SECOND email to same company
    result = await email_service.send_email(
        user_id=FAKE_USER_ID,
        user_name="Phase 2A Test (2nd)",
        user_email="test@example.com",
        to_email=TEST_EMAIL,
        subject=f"Phase 2A Idempotency Test - {datetime.now().strftime('%H:%M:%S')}",
        body_html="<p>This is the SECOND email to test idempotency.</p>",
        contact_id=FAKE_CONTACT_ID,
        company_id=FAKE_COMPANY_ID,
    )

    print_result("Second email sent", result.success)

    # Check: second sent_emails row inserted
    sent_after = db_auth_manager.supabase.table('sent_emails')\
        .select('id')\
        .eq('user_id', FAKE_USER_ID)\
        .order('sent_at', desc=True)\
        .limit(2)\
        .execute()
    print_result("Second sent_emails row created", len(sent_after.data or []) >= 2)

    # Check: second activity logged
    activities_after = db_auth_manager.supabase.table('activities')\
        .select('id')\
        .eq('user_id', FAKE_USER_ID)\
        .eq('company_id', FAKE_COMPANY_ID)\
        .eq('activity_type', 'email_sent')\
        .execute()
    count_after = len(activities_after.data) if activities_after.data else 0
    print_result("Second activity logged", count_after > count_before, f"count: {count_before} → {count_after}")

    # CRITICAL: Company status should NOT change
    after = db_auth_manager.supabase.table('saved_companies')\
        .select('status')\
        .eq('id', FAKE_COMPANY_ID)\
        .execute()
    status_after = after.data[0]['status'] if after.data else None
    print(f"  Status after: {status_after}")

    # Status should stay the same (no flip-flopping)
    no_flip = status_after == status_before or (status_before == 'interested' and status_after == 'contacted')
    print_result("Status NOT flip-flopping", no_flip, f"{status_before} → {status_after}")

    return result.success and no_flip


async def test_failure_path():
    """Test 3: Failure Path Test (Config Failure)."""
    print_header("3. FAILURE PATH TEST")

    from services.email.email_service import EmailService

    # Create service with no API key
    service = EmailService()
    service.api_key = None

    result = await service.send_email(
        user_id="fake-user",
        user_name="Test",
        user_email="test@example.com",
        to_email=TEST_EMAIL,
        subject="Should Fail",
        body_html="<p>This should not send</p>",
    )

    print_result("Returns failure", not result.success)
    print_result("Error message present", bool(result.error), f"error={result.error}")
    print_result("No email_id", result.email_id is None)

    return not result.success


async def test_privacy():
    """Test 4: Privacy / Data Minimization."""
    print_header("4. PRIVACY / DATA MINIMIZATION")

    from utils.db_auth import db_auth_manager

    # Check sent_emails table structure
    sent = db_auth_manager.supabase.table('sent_emails')\
        .select('*')\
        .limit(1)\
        .execute()

    if sent.data:
        row = sent.data[0]
        columns = set(row.keys())

        print_result("No 'body' column", 'body' not in columns)
        print_result("body_hash present", 'body_hash' in columns)
        print_result("body_hash is 64 chars (SHA-256)", len(row.get('body_hash', '')) == 64)

        # Check for PII in columns
        sensitive = {'password', 'ssn', 'credit_card'}
        has_sensitive = bool(columns & sensitive)
        print_result("No sensitive PII columns", not has_sensitive)
    else:
        print_result("No sent emails to check", False)

    return True


async def main():
    """Run all acceptance tests."""
    print("\n" + "="*60)
    print("  PHASE 2A ACCEPTANCE TESTS")
    print("  Target: " + TEST_EMAIL)
    print("="*60)

    # Run preconditions
    preconditions_ok = await test_preconditions()
    if not preconditions_ok:
        print("\n❌ PRECONDITIONS FAILED - Cannot continue")
        return

    # Get test data
    print_header("SETUP: Getting test data")
    await get_test_data()

    # Run tests
    results = {}

    results['happy_path'] = await test_happy_path()
    results['idempotency'] = await test_idempotency()
    results['failure_path'] = await test_failure_path()
    results['privacy'] = await test_privacy()

    # Summary
    print_header("SUMMARY")
    all_passed = all(results.values())

    for test, passed in results.items():
        status = "✅" if passed else "❌"
        print(f"  {status} {test}")

    print(f"\n  {'✅ ALL TESTS PASSED' if all_passed else '❌ SOME TESTS FAILED'}")

    # Manual checks reminder
    print_header("MANUAL VERIFICATION REQUIRED")
    print("""
  5. RESEND DASHBOARD:
     - Email appears
     - Status = Sent/Delivered
     - From = noreply@resend.dev
     - Reply-To = test@example.com

  6. GMAIL INBOX (rrsn2006@gmail.com):
     - Email received
     - Subject correct
     - Body renders
     - Reply goes to YOUR inbox

  7. UI TEST:
     - Open EmailDraftPanel
     - Click Send Email
     - Verify success message
     - Verify status badge updates
    """)


if __name__ == "__main__":
    asyncio.run(main())
