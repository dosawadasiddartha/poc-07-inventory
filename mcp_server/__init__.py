"""MCP server and chat interface for inventory operations."""
try:
    import truststore

    truststore.inject_into_ssl()  # trust corporate proxy CAs from the OS store
except ImportError:
    pass
