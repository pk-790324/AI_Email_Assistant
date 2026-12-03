from app.services.encryption_service import (
    encrypt_token,
    decrypt_token
)

original_token = "my-secret-refresh-token"

encrypted = encrypt_token(original_token)
decrypted = decrypt_token(encrypted)

print("Original:", original_token)
print("Encrypted:", encrypted)
print("Decrypted:", decrypted)

assert original_token == decrypted

print("Encryption test passed!")