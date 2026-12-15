# crypto.py
import os
import base64
from cryptography.fernet import Fernet, InvalidToken
from cryptography.hazmat.primitives import hashes
from cryptography.hazmat.primitives.kdf.pbkdf2 import PBKDF2HMAC

SALT_SIZE = 16
ITERATIONS = 480_000

def generate_salt() -> bytes:
    """Создаёт новую случайную соль."""
    return os.urandom(SALT_SIZE)

def derive_key(master_password: str, salt: bytes) -> bytes:
    """Превращает мастер-пароль + соль в ключ для Fernet."""
    kdf = PBKDF2HMAC(
        algorithm=hashes.SHA256(),
        length=32,
        salt=salt,
        iterations=ITERATIONS,
    )
    return base64.urlsafe_b64encode(kdf.derive(master_password.encode()))

def encrypt(data: bytes, key: bytes) -> bytes:
    """Шифрует байты."""
    return Fernet(key).encrypt(data)

def decrypt(token: bytes, key: bytes) -> bytes:
    """Расшифровывает байты. Бросает InvalidToken при неверном пароле/повреждении."""
    return Fernet(key).decrypt(token)