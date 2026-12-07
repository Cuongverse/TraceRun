from csv_line import parse_csv_line


def test_quoted_commas():
    assert parse_csv_line('alice,"new york, ny",30') == ["alice", "new york, ny", "30"]


def test_simple_line():
    assert parse_csv_line("a,b,c") == ["a", "b", "c"]
    assert parse_csv_line("") == []
