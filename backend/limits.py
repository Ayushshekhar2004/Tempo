"""Bound actual bytes even when a server omits the response length."""
MiB = 1024 * 1024


class SizeLimit(ValueError):
    pass


def chunks(response, maximum):
    if response.headers.get("content-encoding", "identity").lower() != "identity":
        raise SizeLimit("Expected an uncompressed response.")
    if int(response.headers.get("content-length", "0")) > maximum:
        raise SizeLimit("Download exceeds the size limit.")
    remaining = maximum
    for block in response.iter_bytes(64 * 1024):
        remaining -= len(block)
        if remaining < 0:
            raise SizeLimit("Download exceeds the size limit.")
        yield block
