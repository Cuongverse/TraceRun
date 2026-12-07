def compare_versions(v1: str, v2: str) -> int:
    if v1 < v2:
        return -1
    if v1 > v2:
        return 1
    return 0
