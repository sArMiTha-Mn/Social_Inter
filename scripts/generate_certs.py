"""Generate a SAN-enabled self-signed TLS certificate for LAN HTTPS deployment."""

from __future__ import annotations

import datetime
import ipaddress
from pathlib import Path
import sys

from cryptography import x509
from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import rsa
from cryptography.x509.oid import NameOID

PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from scripts.network_info import get_lan_ipv4_addresses


def generate_self_signed_cert(cert_path: Path, key_path: Path) -> None:
    """Create a 2048-bit RSA keypair and self-signed X.509 cert valid for localhost + LAN IPs."""
    cert_path.parent.mkdir(parents=True, exist_ok=True)
    key_path.parent.mkdir(parents=True, exist_ok=True)

    private_key = rsa.generate_private_key(public_exponent=65537, key_size=2048)

    subject = issuer = x509.Name(
        [
            x509.NameAttribute(NameOID.COUNTRY_NAME, "US"),
            x509.NameAttribute(NameOID.ORGANIZATION_NAME, "IntraSocial LAN"),
            x509.NameAttribute(NameOID.COMMON_NAME, "IntraSocial Local Server"),
        ]
    )

    san_entries: list[x509.GeneralName] = [
        x509.DNSName("localhost"),
        x509.IPAddress(ipaddress.ip_address("127.0.0.1")),
    ]
    for ip_str in get_lan_ipv4_addresses():
        san_entries.append(x509.IPAddress(ipaddress.ip_address(ip_str)))

    now = datetime.datetime.now(datetime.timezone.utc)
    cert = (
        x509.CertificateBuilder()
        .subject_name(subject)
        .issuer_name(issuer)
        .public_key(private_key.public_key())
        .serial_number(x509.random_serial_number())
        .not_valid_before(now - datetime.timedelta(minutes=5))
        .not_valid_after(now + datetime.timedelta(days=365))
        .add_extension(
            x509.SubjectAlternativeName(san_entries),
            critical=False,
        )
        .sign(private_key, hashes.SHA256())
    )

    key_path.write_bytes(
        private_key.private_bytes(
            encoding=serialization.Encoding.PEM,
            format=serialization.PrivateFormat.TraditionalOpenSSL,
            encryption_algorithm=serialization.NoEncryption(),
        )
    )
    cert_path.write_bytes(cert.public_bytes(serialization.Encoding.PEM))

    print(f"Generated TLS certificate: {cert_path}")
    print(f"Generated TLS private key: {key_path}")
    print("Included SANs:", ", ".join(str(entry.value) for entry in san_entries))


if __name__ == "__main__":
    generate_self_signed_cert(
        PROJECT_ROOT / "certs" / "cert.pem",
        PROJECT_ROOT / "certs" / "key.pem",
    )
