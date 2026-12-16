"""Standalone SAST fixture: a file fingerprint for a fixed public string."""

import hashlib


def demo_fingerprint() -> str:
    sample = b"public calculator lab sample"
    # MD5 is unsuitable when the fingerprint needs collision resistance.
    return hashlib.md5(sample).hexdigest()


if __name__ == "__main__":
    print(demo_fingerprint())
