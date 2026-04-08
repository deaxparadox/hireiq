from services.user.stripe_billing_service import StripeBillingService


def test_map_stripe_status_maps_trialing_to_trial():
    service = StripeBillingService()
    assert service.map_stripe_status("trialing") == "trial"


def test_map_stripe_status_maps_past_due_to_active():
    service = StripeBillingService()
    assert service.map_stripe_status("past_due") == "active"


def test_map_stripe_status_maps_canceled_to_cancelled():
    service = StripeBillingService()
    assert service.map_stripe_status("canceled") == "cancelled"
