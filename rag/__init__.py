"""Phase 2 retrieval-augmented inventory assistant."""
try:
    import truststore

    truststore.inject_into_ssl()  # trust corporate proxy CAs from the OS store
except ImportError:
    pass
