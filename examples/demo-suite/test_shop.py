import random

def test_cart_total():
    assert 2 + 2 == 4

def test_checkout_race_condition():
    # simulates a timing-dependent test: fails ~40% of the time
    assert random.random() > 0.4

def test_legacy_coupon():
    assert "COUPON".lower() == "COUPON"   # genuinely broken
