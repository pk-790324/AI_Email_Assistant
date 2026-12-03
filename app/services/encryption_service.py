
from cryptography.fernet import Fernet
from app.config import FERNET_KEY


if not FERNET_KEY:
    raise ValueError("FERNET_KEY is missing from environment variables")


fernet = Fernet(FERNET_KEY.encode())


def encrypt_token(token: str) -> str:
    encrypted_token = fernet.encrypt(token.encode())
    return encrypted_token.decode()


def decrypt_token(encrypted_token: str) -> str:
    decrypted_token = fernet.decrypt(
        encrypted_token.encode()
    )
    return decrypted_token.decode()
