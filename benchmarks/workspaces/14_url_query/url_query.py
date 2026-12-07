def parse_query(url: str) -> dict[str, str]:
    _, query = url.split("?")
    params: dict[str, str] = {}
    for pair in query.split("&"):
        key, val = pair.split("=")
        params[key] = val
    return params
