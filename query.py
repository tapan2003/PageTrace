"""Conservative repairs for weak searches, using the active PDF collection."""
import re
from string import ascii_lowercase

QUESTION_WORDS = set("what when where which who why how does did can will should the its for and are "
                     "most least total sum average mean highest lowest more less many much count".split())

ROMAN = ("i", "ii", "iii", "iv", "v", "vi", "vii", "viii", "ix", "x", "xi", "xii")


def canonical(text):
    """Normalize numbered sections and common alternatives for keyword matching."""
    def numbered(match):
        kind, value = match.groups()
        number = ROMAN.index(value) + 1 if value in ROMAN else int(value)
        kind = {"grade": "class", "std": "class", "standard": "class", "sem": "semester"}.get(kind, kind)
        return f"{kind} {number}"

    text = text.lower().replace("%", " percentage ")
    text = re.sub(r"\b(grade|class|std|standard|semester|sem|chapter|section|unit|part)\s*"
                  r"(\d{1,3}|xii|xi|x|ix|viii|vii|vi|v|iv|iii|ii|i)(?:st|nd|rd|th)?\b", numbered, text)
    text = re.sub(r"\b(10|12)(?:th|th grade)\b", r"class \1", text)
    text = re.sub(r"\bxii\b", "class 12", text)
    text = re.sub(r"\b(?:scores?|marks?|grades?)\b", "marks", text)
    text = re.sub(r"\b(?:percentage|percent|pct)\b", "percentage", text)
    text = re.sub(r"\b(?:costs?|spent|spend|spending|expenditure)\b", "cost", text)
    text = re.sub(r"\b(?:hour|hrs?)\b", "hours", text)
    text = re.sub(r"\b(?:minute|mins?)\b", "minutes", text)
    text = re.sub(r"\bmaths?\b", "mathematics", text)
    text = re.sub(r"\broll\s+(?:no\.?|number)\b", "roll number", text)
    text = re.sub(r"\b(?:first|second|third|fourth|fifth|sixth|seventh|eighth)\s+semester\b",
                  lambda m: "semester " + str(("first", "second", "third", "fourth", "fifth",
                                                "sixth", "seventh", "eighth").index(m.group().split()[0]) + 1), text)
    return text


def alternate_query(question):
    """Keep the user's topic when looking up a differently worded field."""
    aliases = (
        (r"\b(?:deadline date|due date)\b", "delivery date"),
        (r"\b(?:due|deadline)\b", "delivery date"),
        (r"\b(?:duration|time taken)\b", "how long"),
        (r"\b(?:expiry|expiration)\b", "expires"),
        (r"\b(?:frequency)\b", "how often"),
        (r"\b(?:salary|pay)\b", "compensation"),
    )
    for pattern, replacement in aliases:
        if re.search(pattern, question, re.I):
            return re.sub(pattern, replacement, question, flags=re.I)
    return question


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
