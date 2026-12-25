"""The signing certificates in the record of an application."""

import base64
import binascii
from typing import Any, List, Optional

from .extractor import at, items, text
from ..models import SigningCertificate


def read_signing_certificates(record: Any) -> List[SigningCertificate]:
    certificates = []
    for entry in items(record, 71, 0):
        sha1 = _fingerprint(at(entry, 0, 0, 0), 20)
        sha256 = _fingerprint(at(entry, 1, 0, 0), 32)
        if sha1 and sha256:
            certificates.append(SigningCertificate(sha1=sha1, sha256=sha256))
    return certificates


def _fingerprint(encoded: Any, length: int) -> Optional[str]:
    """Turns a digest from URL-safe Base64 without padding into hexadecimal text."""
    encoded = text(encoded) or ""
    try:
        padded = encoded + "=" * (-len(encoded) % 4)
        digest = base64.b64decode(padded, altchars="-_", validate=True)
    except (binascii.Error, ValueError):
        return None
    return digest.hex() if len(digest) == length else None
