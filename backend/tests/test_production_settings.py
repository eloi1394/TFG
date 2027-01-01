"""CA3 feedback: a production site needs its own secret and a secure cookie (HTTPS)."""
from app.config import DEV_SECRET, production_problems

GOOD = "x7Qm2LpV9rT4kW8nZ3cF6hJ1sD5gB0aY"


def test_own_long_secret_and_secure_cookie_are_fine():
    assert production_problems(GOOD, True) == []


def test_published_or_short_secrets_are_refused():
    assert "published" in production_problems(DEV_SECRET, True)[0]
    assert "published" in production_problems("local-demo-secret-not-for-real-use-0123456789", True)[0]
    assert "too short" in production_problems("short", True)[0]


def test_the_cookie_must_be_secure():
    assert "TFG_COOKIE_SECURE" in production_problems(GOOD, False)[0]
