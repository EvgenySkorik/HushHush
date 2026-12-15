import pytest
from cryptography.fernet import InvalidToken

from jenpass import crypto


def test_derive_key_is_deterministic():
    """Один пароль + одна соль → всегда один ключ."""
    salt = crypto.generate_salt()
    key1 = crypto.derive_key("master123", salt)
    key2 = crypto.derive_key("master123", salt)
    assert key1 == key2


def test_different_salts_give_different_keys():
    """Разные соли → разные ключи для одного пароля."""
    key1 = crypto.derive_key("master123", crypto.generate_salt())
    key2 = crypto.derive_key("master123", crypto.generate_salt())
    assert key1 != key2


def test_different_passwords_give_different_keys():
    salt = crypto.generate_salt()
    key1 = crypto.derive_key("master123", salt)
    key2 = crypto.derive_key("master456", salt)
    assert key1 != key2


def test_encrypt_decrypt_roundtrip():
    """Что зашифровали — то и расшифровали."""
    salt = crypto.generate_salt()
    key = crypto.derive_key("master123", salt)
    data = "секретные данные".encode("utf-8")

    token = crypto.encrypt(data, key)
    assert token != data  # действительно зашифровано
    assert crypto.decrypt(token, key) == data


def test_decrypt_with_wrong_key_raises():
    """Неверный ключ → InvalidToken."""
    salt = crypto.generate_salt()
    key1 = crypto.derive_key("master123", salt)
    key2 = crypto.derive_key("wrong", salt)

    token = crypto.encrypt(b"data", key1)
    with pytest.raises(InvalidToken):
        crypto.decrypt(token, key2)


def test_decrypt_corrupted_token_raises():
    """Повреждённый токен → InvalidToken."""
    salt = crypto.generate_salt()
    key = crypto.derive_key("master123", salt)
    token = crypto.encrypt(b"data", key)
    corrupted = token[:-5] + b"XXXXX"
    with pytest.raises(InvalidToken):
        crypto.decrypt(corrupted, key)