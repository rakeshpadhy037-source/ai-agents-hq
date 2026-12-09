import pytest

from app.security import (
    create_session_token,
    digest_session_token,
    hash_password,
    verify_password,
)


def test_password_hash_verifies_without_storing_plaintext():
    password = "correct horse battery staple 42"
    hashed = hash_password(password)
    assert hashed != password
    assert verify_password(password, hashed)
    assert not verify_password("wrong password value", hashed)


def test_password_policy_rejects_short_passwords():
    with pytest.raises(ValueError):
        hash_password("short")


def test_session_tokens_are_random_and_only_digest_is_stored():
    first = create_session_token()
    second = create_session_token()
    assert first != second
    assert len(digest_session_token(first)) == 64
    assert digest_session_token(first) != first
