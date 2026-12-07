from url_query import parse_query


def test_no_query_string():
    assert parse_query("https://example.com/items") == {}


def test_values_with_equals():
    assert parse_query("https://example.com/?token=abc=123&page=2") == {
        "token": "abc=123",
        "page": "2",
    }
