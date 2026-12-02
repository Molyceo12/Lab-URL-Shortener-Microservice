"""Print a new RS256 key pair as one-line .env entries for service-to-service JWTs."""

from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric import rsa


def _one_line(pem: bytes) -> str:
    """PEM with its newlines written as ``\\n``, so it fits on one .env line."""
    return pem.decode().strip().replace("\n", "\\n")


key = rsa.generate_private_key(public_exponent=65537, key_size=2048)
private = key.private_bytes(
    serialization.Encoding.PEM,
    serialization.PrivateFormat.PKCS8,
    serialization.NoEncryption(),
)
public = key.public_key().public_bytes(
    serialization.Encoding.PEM, serialization.PublicFormat.SubjectPublicKeyInfo
)
print("# urlshortener-main-app/.env")
print(f"SERVICE_JWT_PRIVATE_KEY={_one_line(private)}")
print()
print("# url-preview/.env")
print(f"SERVICE_JWT_PUBLIC_KEY={_one_line(public)}")
