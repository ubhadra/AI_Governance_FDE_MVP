from __future__ import annotations


def use_system_certificates() -> None:
    """Prefer the OS certificate store (helps behind corporate TLS inspection)."""
    try:
        import truststore

        truststore.inject_into_ssl()
    except Exception:
        return
