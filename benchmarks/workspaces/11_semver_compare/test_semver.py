from semver import compare_versions


def test_numeric_versions():
    assert compare_versions("1.2.0", "1.10.0") == -1
    assert compare_versions("2.0.0", "1.99.9") == 1
    assert compare_versions("1.0", "1.0.0") == 0
