import re
from collections.abc import Iterable
from functools import cache

from botocore.loaders import Loader

from noticias.models import Item, Summary

REGION = re.compile(
    r"\b[a-z]{2}(?:-gov|-iso[a-z]?)?"
    r"-(?:north|south|east|west|central|northeast|southeast|northwest|southwest)-\d{1,2}\b"
)
OUTPUT_NUMBER = re.compile(r"(?<![\w.,])\d+(?:[.,]\d+)*")
SOURCE_NUMBER = re.compile(r"\d+(?:[.,]\d+)*")
SERVICE = re.compile(r"\b(?:Amazon|AWS)(?:[ \t]+[A-Z0-9][\w\-]*)+")
DASHES = re.compile(r"[\u2010-\u2015\u2212]")
SPACES = re.compile(r"\s+")
LIST_SEPARATOR = re.compile(r",\s*(?:and\s+)?|\s+and\s+")
NUMBER_WORDS = {
    "zero": "0",
    "one": "1",
    "two": "2",
    "three": "3",
    "four": "4",
    "five": "5",
    "six": "6",
    "seven": "7",
    "eight": "8",
    "nine": "9",
    "ten": "10",
    "eleven": "11",
    "twelve": "12",
    "fifteen": "15",
    "twenty": "20",
    "thirty": "30",
    "fifty": "50",
    "hundred": "100",
    "thousand": "1000",
    "single": "1",
    "double": "2",
    "twice": "2",
    "dozen": "12",
}
WORD = re.compile(r"[a-z]+")
BRANDS = ("amazon ", "aws ")


def normalize(text: str) -> str:
    return SPACES.sub(" ", DASHES.sub("-", text.replace("\u00a0", " "))).casefold().strip()


def _digits(token: str) -> str:
    return token.replace(".", "").replace(",", "")


def _source_numbers(source: str) -> set[str]:
    numbers = {_digits(token) for token in SOURCE_NUMBER.findall(source)}
    numbers |= {run for token in SOURCE_NUMBER.findall(source) for run in re.findall(r"\d+", token)}
    numbers |= {NUMBER_WORDS[word] for word in WORD.findall(source) if word in NUMBER_WORDS}
    return numbers


def _contains_term(term: str, source: str) -> bool:
    pattern = rf"(?<![\w-]){re.escape(term)}(?![\w-])"
    return re.search(pattern, source) is not None


def _name_present(name: str, source: str) -> bool:
    normalized = normalize(name)
    if normalized in source:
        return True
    for brand in BRANDS:
        if normalized.startswith(brand):
            return _contains_term(normalized.removeprefix(brand), source)
    return False


def _service_present(name: str, source: str) -> bool:
    words = name.split()
    return any(_name_present(" ".join(words[:size]), source) for size in range(len(words), 1, -1))


@cache
def region_names() -> dict[str, str]:
    endpoints = Loader().load_data("endpoints")
    return {
        code: normalize(details["description"])
        for partition in endpoints["partitions"]
        for code, details in partition["regions"].items()
        if details.get("description")
    }


def _region_present(code: str, source: str) -> bool:
    normalized = normalize(code)
    if normalized in source:
        return True
    name = region_names().get(normalized)
    return name is not None and _region_name_present(name, source)


def _region_name_present(name: str, source: str) -> bool:
    if name in source:
        return True
    area, _, place = name.partition(" (")
    place = place.removesuffix(")")
    for group in re.finditer(rf"(?<![\w-]){re.escape(area)} \(([^()]*)\)", source):
        if place in {part.strip() for part in LIST_SEPARATOR.split(group[1])}:
            return True
    return False


def _texts(summary: Summary) -> list[str]:
    return [summary.title_es, summary.summary_es, *summary.key_points]


def _unique(values: Iterable[str]) -> list[str]:
    return list(dict.fromkeys(values))


def check(summary: Summary, item: Item) -> list[str]:
    source = normalize(f"{item.title_en}\n{item.source_text}")
    issues: list[str] = []
    output = "\n".join(_texts(summary))
    lowered = normalize(output)

    regions = _unique(REGION.findall(lowered))
    issues += [
        f"región que no está en la fuente: {code}"
        for code in regions
        if not _region_present(code, source)
    ]

    without_regions = REGION.sub(" ", lowered)
    numbers = _source_numbers(source)
    issues += [
        f"cifra que no está en la fuente: {token}"
        for token in _unique(OUTPUT_NUMBER.findall(without_regions))
        if _digits(token) not in numbers
    ]

    issues += [
        f"servicio que no está en la fuente: {name}"
        for name in _unique(SERVICE.findall(output))
        if not _service_present(name, source)
    ]

    issues += [
        f"servicio listado que no está en la fuente: {name}"
        for name in summary.services
        if not _name_present(name, source)
    ]
    issues += [
        f"región listada que no está en la fuente: {code}"
        for code in summary.regions
        if not _region_present(code, source)
    ]
    if not summary.key_points:
        issues.append("el resumen no tiene puntos clave")
    return issues
