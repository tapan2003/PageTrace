"""A separate retrieval benchmark on Python 3.12.11 documentation."""
from pathlib import Path
from urllib.request import urlretrieve
from zipfile import ZipFile

URL = "https://docs.python.org/3.12/archives/python-3.12-docs-pdf-a4.zip"
ARCHIVE = Path(__file__).resolve().parent / "models" / "python-docs.zip"
QUESTIONS = [
    ("What severity does the logging module use by default?", "howto-logging", 2),
    ("How do I overwrite a log file instead of appending to it?", "howto-logging", 4),
    ("What placeholder includes the time of an event in a log message?", "howto-logging", 5),
    ("Which logger method should only be called inside an exception handler?", "howto-logging", 8),
    ("What happens to the relative order of equal keys when sorting?", "howto-sorting", 3),
    ("How do I sort a list from highest to lowest?", "howto-sorting", 3),
    ("Which helper from operator can sort tuples by their second element?", "howto-sorting", 3),
    ("How do I use a key function to sort strings ignoring case?", "howto-sorting", 2),
    ("How do I turn a command line flag into a boolean with argparse?", "howto-argparse", 5),
    ("How can argparse restrict a verbosity option to a fixed set of values?", "howto-argparse", 7),
    ("How can I make argparse read an argument as an integer?", "howto-argparse", 4),
    ("Why does a function keep accumulating items in a default list?", "tutorial", 31),
    ("What is the concise syntax for constructing a list of squares?", "tutorial", 41),
    ("Can a tuple be used as a dictionary key?", "tutorial", 45),
    ("How do I create an isolated environment using venv?", "tutorial", 105),
]


def documents():
    if not ARCHIVE.exists():
        ARCHIVE.parent.mkdir(exist_ok=True)
        temp = ARCHIVE.with_suffix(".part")
        urlretrieve(URL, temp)
        temp.replace(ARCHIVE)
    with ZipFile(ARCHIVE) as archive:
        names = sorted({name for _, name, _ in QUESTIONS})
        return {name + ".pdf": archive.read(f"docs-pdf/{name}.pdf") for name in names}
