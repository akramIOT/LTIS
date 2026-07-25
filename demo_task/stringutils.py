"""
stringutils.py -- the real target repo the LTIS loop operates on.

Three functions ship with real, seeded bugs (see backlog.json for the
ground-truth labels used to score D_t). The other three are correct on day
one, so the demo loop has genuine "already healthy" signal alongside genuine
"still broken" signal -- exactly the mix a real backlog looks like.
"""


def reverse_words(sentence: str) -> str:
    """Reverse the order of words in a sentence. BUG: does not reverse."""
    words = sentence.split(' ')
    return ' '.join(words)  # bug: should be ' '.join(reversed(words))


def count_vowels(text: str) -> int:
    """Count vowels in text, case-insensitively. BUG: misses uppercase vowels."""
    vowels = set('aeiou')
    return sum(1 for c in text if c in vowels)  # bug: doesn't lowercase text first


def title_case(text: str) -> str:
    """Title-case every word. BUG: only capitalizes the first word."""
    return text.capitalize()  # bug: should capitalize each word


def is_palindrome(text: str) -> bool:
    """Check whether text reads the same forwards and backwards (correct)."""
    cleaned = ''.join(c.lower() for c in text if c.isalnum())
    return cleaned == cleaned[::-1]


def truncate(text: str, max_len: int) -> str:
    """Truncate text to max_len characters, adding an ellipsis (correct)."""
    if len(text) <= max_len:
        return text
    return text[: max(max_len - 3, 0)] + "..."


def word_count(text: str) -> int:
    """Count whitespace-separated words (correct)."""
    return len(text.split())
