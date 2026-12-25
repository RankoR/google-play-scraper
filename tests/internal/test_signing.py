import pytest

from google_play_scraper import SigningCertificate
from google_play_scraper.internal.signing import read_signing_certificates
from tests.fixtures import put, signing_certificate


def read(certificates):
    record = []
    put(record, [71, 0], certificates)
    return read_signing_certificates(record)


def certificate_with(path, digest):
    changed = signing_certificate()
    put(changed, path, digest)
    return changed


def test_reads_fingerprints_as_hexadecimal_text():
    expected = SigningCertificate(sha1="00" * 19 + "ff", sha256="ab" * 32)
    assert read([signing_certificate(), signing_certificate()]) == [expected, expected]


def test_reads_the_url_safe_alphabet():
    digest = "-_" * 13 + "8"
    (certificate,) = read([certificate_with([0, 0, 0], digest)])
    assert certificate.sha1 == "fbf" * 13 + "f"


@pytest.mark.parametrize(
    "certificates",
    [
        None,
        [None],
        ["broken"],
        signing_certificate()[:1],
        [certificate_with([1, 0, 0], "AAAA")],
        [certificate_with([0, 0, 0], "not a digest")],
        [certificate_with([0, 0, 0], "é")],
        [certificate_with([0, 0, 0], 7)],
        [signing_certificate()[:1]],
    ],
)
def test_skips_values_that_are_no_digest(certificates):
    assert read(certificates) == []
