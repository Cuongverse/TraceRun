from parens import is_valid_parens


def test_valid():
    assert is_valid_parens("()[]{}") is True
    assert is_valid_parens("{[()]}") is True
    assert is_valid_parens("") is True


def test_invalid():
    assert is_valid_parens("(]") is False
    assert is_valid_parens("(") is False
    assert is_valid_parens("((()") is False
