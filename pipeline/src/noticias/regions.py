import re
import unicodedata
from collections.abc import Iterable
from functools import cache

from botocore.loaders import Loader

REGION = re.compile(
    r"\b[a-z]{2}(?:-gov|-iso[a-z]?)?"
    r"-(?:north|south|east|west|central|northeast|southeast|northwest|southwest)-\d{1,2}\b"
)
LIST_SEPARATOR = re.compile(r",\s*(?:and\s+)?|\s+and\s+")
DASHES = re.compile(r"[\u2010-\u2015\u2212]")
APOSTROPHES = re.compile(r"[\u2018\u2019\u201b\u2032]")
SPACES = re.compile(r"\s+")
SUFFIXES = (" region", " regions")


def tidy(text: str) -> str:
    text = APOSTROPHES.sub("'", DASHES.sub("-", text.replace("\u00a0", " ")))
    return SPACES.sub(" ", text).strip()


def normalize(text: str) -> str:
    return tidy(text).casefold()


def strip_accents(text: str) -> str:
    decomposed = unicodedata.normalize("NFKD", text)
    return "".join(char for char in decomposed if not unicodedata.combining(char))


def fold(text: str) -> str:
    return strip_accents(normalize(text))


@cache
def region_labels() -> dict[str, str]:
    endpoints = Loader().load_data("endpoints")
    return {
        code: details["description"]
        for partition in endpoints["partitions"]
        for code, details in partition["regions"].items()
        if details.get("description")
    }


@cache
def region_names() -> dict[str, str]:
    return {code: fold(label) for code, label in region_labels().items()}


@cache
def _codes_by_name() -> dict[str, str]:
    return {name: code for code, name in region_names().items()}


@cache
def _codes_by_shared_name() -> dict[str, tuple[str, ...]]:
    grouped: dict[str, list[str]] = {}
    for code, name in region_names().items():
        grouped.setdefault(name, []).append(code)
    return {name: tuple(codes) for name, codes in grouped.items()}


@cache
def label_words() -> frozenset[str]:
    return frozenset(re.findall(r"\w+", " ".join(region_names().values())))


def names_in_text(text: str) -> dict[str, tuple[str, ...]]:
    folded = fold(text)
    return {
        region_labels()[codes[0]]: codes
        for name, codes in _codes_by_shared_name().items()
        if name_in_text(name, folded)
    }


def _expand(value: str) -> list[str]:
    area, separator, places = value.partition(" (")
    if not separator or not places.endswith(")"):
        return [value]
    return [
        f"{area} ({place.strip()})"
        for place in LIST_SEPARATOR.split(places.removesuffix(")"))
        if place.strip()
    ]


def to_codes(values: Iterable[str]) -> tuple[str, ...]:
    codes: dict[str, None] = {}
    for value in values:
        folded = fold(value)
        for suffix in SUFFIXES:
            folded = folded.removesuffix(suffix)
        if REGION.fullmatch(folded):
            codes[folded] = None
            continue
        for name in _expand(folded):
            code = _codes_by_name().get(name)
            if code is not None:
                codes[code] = None
    return tuple(codes)


def name_in_text(name: str, text: str) -> bool:
    if name in text:
        return True
    area, _, place = name.partition(" (")
    place = place.removesuffix(")")
    for group in re.finditer(rf"(?<![\w-]){re.escape(area)} \(([^()]*)\)", text):
        if place in {part.strip() for part in LIST_SEPARATOR.split(group[1])}:
            return True
    return False


def code_in_text(code: str, text: str) -> bool:
    normalized = normalize(code)
    if normalized in text:
        return True
    name = region_names().get(normalized)
    return name is not None and name_in_text(name, fold(text))
