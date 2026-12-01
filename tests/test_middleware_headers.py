from unifiedsec.middleware.headers import is_host_allowed


def test_is_host_allowed_handles_ports_and_subdomains():
    assert is_host_allowed("example.com:443", ["example.com"])
    assert is_host_allowed("api.example.com", [".example.com"])
    assert not is_host_allowed("evil.example.net", ["example.com"])
    assert not is_host_allowed(None, ["example.com"])
