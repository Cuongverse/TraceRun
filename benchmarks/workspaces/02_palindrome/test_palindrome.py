from palindrome import is_palindrome


def test_palindromes():
    assert is_palindrome("malayalam") is True
    assert is_palindrome("racecar") is True
    assert is_palindrome("abba") is True
    assert is_palindrome("") is True


def test_non_palindromes():
    assert is_palindrome("hello") is False
    assert is_palindrome("abca") is False
