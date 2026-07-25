"""
Real pytest suite -- run for real by evaluator.py, never self-reported.
Test names deliberately contain the backlog.json bug identifiers
(reverse_words, count_vowels, title_case) so the discovery step in loop.py
can parse pytest's own failure output to find them, mirroring how a real
CI-integrated discovery step would grep test names or file paths.
"""

from stringutils import (
    reverse_words, count_vowels, title_case,
    is_palindrome, truncate, word_count,
)


def test_reverse_words():
    assert reverse_words("the quick brown fox") == "fox brown quick the"


def test_count_vowels():
    # "Apple" has vowels A, e (2), but the seeded bug only counts lowercase
    # vowels, so a buggy implementation returns 1 here, not 2.
    assert count_vowels("Apple") == 2


def test_title_case():
    assert title_case("the great gatsby") == "The Great Gatsby"


def test_is_palindrome():
    assert is_palindrome("A man a plan a canal Panama") is True
    assert is_palindrome("not a palindrome") is False


def test_truncate():
    assert truncate("hello world", 8) == "hello..."
    assert truncate("short", 20) == "short"


def test_word_count():
    assert word_count("the quick brown fox") == 4
