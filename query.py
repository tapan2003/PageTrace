"""Conservative repairs for weak searches, using the active PDF collection."""
import re
from string import ascii_lowercase

QUESTION_WORDS = set("what when where which who why how does did can will should the its for and are".split())


def split_joined(word, vocabulary):
    """Find a complete split, preferring fewer words over short fragments."""
    if len(word) > 80:
        return None
    paths = {0: []}
    for end in range(2, len(word) + 1):
        options = []
        for start, parts in paths.items():
            part = word[start:end]
            if len(part) >= 2 and (part in vocabulary or part in QUESTION_WORDS):
                options.append(parts + [part])
        if options:
            paths[end] = min(options, key=len)
    return paths.get(len(word))


def correct_typo(word, vocabulary):
    """Accept only a unique one-edit match, including swapped letters."""
    if not 4 <= len(word) <= 40:
        return word
    # A doubled keystroke is stronger evidence than an arbitrary substitution.
    doubled = {word[:i] + word[i + 1:] for i in range(1, len(word)) if word[i] == word[i - 1]}
    doubled.intersection_update(vocabulary)
    if len(doubled) == 1:
        return doubled.pop()
    matches = set()
    for i in range(len(word) + 1):
        left, right = word[:i], word[i:]
        if right:
            matches.add(left + right[1:])
        if len(right) >= 2:
            matches.add(left + right[1] + right[0] + right[2:])
        for letter in ascii_lowercase:
            matches.add(left + letter + right)
            if right:
                matches.add(left + letter + right[1:])
    matches.intersection_update(vocabulary)
    return matches.pop() if len(matches) == 1 else word


def repair(question, vocabulary):
    def replace(match):
        original = match.group()
        word = original.lower()
        if word in vocabulary or word in QUESTION_WORDS:
            return original
        parts = split_joined(word, vocabulary)
        if parts:
            return " ".join(parts)
        if original.isupper():
            return original
        corrected = correct_typo(word, vocabulary)
        if corrected != word:
            return corrected
        # A joined term can also contain a typo, for example "fullbackupp".
        for end in range(3, min(len(word) - 3, 40)):
            if word[:end] in vocabulary:
                suffix = correct_typo(word[end:], vocabulary)
                if suffix != word[end:]:
                    return word[:end] + " " + suffix
        return original

    return re.sub(r"\b[A-Za-z]+\b", replace, question)
