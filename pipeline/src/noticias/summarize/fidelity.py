import re
from collections.abc import Iterable, Iterator
from decimal import Decimal, InvalidOperation

from noticias.models import Item, Summary
from noticias.regions import (
    REGION,
    code_in_text,
    fold,
    label_words,
    names_in_text,
    normalize,
    region_names,
    strip_accents,
    tidy,
)
from noticias.summarize.lexicon import (
    ACRONYMS,
    BRANDS,
    OUTPUT_NUMBER_WORDS,
    OUTPUT_SCALES,
    PLACES,
    SOURCE_NUMBER_WORDS,
    SOURCE_SCALES,
    product_words,
)

OUTPUT_NUMBER = re.compile(r"(?<![\w.,])\d+(?:[.,]\d+)*")
SOURCE_NUMBER = re.compile(r"\d+(?:[.,]\d+)*")
SEPARATOR = re.compile(r"[.,]")
SERVICE = re.compile(r"\b(?:Amazon|AWS)(?:[ \t]+[A-Z0-9][\w\-]*)+")
WORD = re.compile(r"[a-z]+")
NAME = re.compile(r"\w+(?:[-.'\u2019]\w+)*")
AFTER_NUMBER = re.compile(r"\d\s*$")
SOURCE_SCALE = re.compile(rf"\s*({'|'.join(SOURCE_SCALES)})\b")
OUTPUT_SCALE = re.compile(rf"\s*({'|'.join(OUTPUT_SCALES)})\b")
BRAND_PREFIXES = ("amazon ", "aws ")
PLACE_WORDS = frozenset(word for place in PLACES for word in place.split())


def _readings(token: str) -> set[str]:
    head, *tail = SEPARATOR.split(token)
    readings = {".".join([head, *tail])}
    if tail and all(len(group) == 3 for group in tail):
        readings.add(head + "".join(tail))
    if len(tail) > 1 and all(len(group) == 3 for group in tail[:-1]):
        readings.add(f"{head}{''.join(tail[:-1])}.{tail[-1]}")
    return readings


def _scaled(token: str, factor: int) -> set[str]:
    values: set[str] = set()
    for reading in _readings(token):
        try:
            value = Decimal(reading) * factor
        except InvalidOperation:
            continue
        values.add(format(value.normalize(), "f"))
    return values


def _source_numbers(source: str) -> set[str]:
    numbers: set[str] = set()
    for match in SOURCE_NUMBER.finditer(source):
        numbers |= _readings(match.group())
        scale = SOURCE_SCALE.match(source, match.end())
        if scale:
            numbers |= _scaled(match.group(), SOURCE_SCALES[scale.group(1)])
    numbers |= {
        SOURCE_NUMBER_WORDS[word] for word in WORD.findall(source) if word in SOURCE_NUMBER_WORDS
    }
    return numbers


def _output_numbers(text: str) -> dict[str, set[str]]:
    numbers: dict[str, set[str]] = {}
    for match in OUTPUT_NUMBER.finditer(text):
        token = match.group()
        scale = OUTPUT_SCALE.match(text, match.end())
        if scale:
            numbers[f"{token} {scale.group(1)}"] = _scaled(token, OUTPUT_SCALES[scale.group(1)])
        else:
            numbers[token] = _readings(token)
    return numbers


def _number_words(folded: str) -> Iterator[str]:
    for match in WORD.finditer(folded):
        word = match.group()
        if word not in OUTPUT_NUMBER_WORDS:
            continue
        if word in OUTPUT_SCALES and AFTER_NUMBER.search(folded, 0, match.start()):
            continue
        yield word


def _has_term(term: str, text: str) -> bool:
    return re.search(rf"(?<!\w){re.escape(term)}(?!\w)", text) is not None


def _contains_term(term: str, text: str, edge: str = r"[\w-]") -> bool:
    pattern = rf"(?<!{edge})(?i:{re.escape(term)})(?:e?s)?(?!{edge})"
    return re.search(pattern, text) is not None


def _name_present(name: str, text: str) -> bool:
    folded = fold(name)
    if _contains_term(folded, text):
        return True
    for brand in BRAND_PREFIXES:
        if folded.startswith(brand):
            return _contains_term(folded.removeprefix(brand), text)
    return False


def _service_present(name: str, text: str) -> bool:
    words = name.split()
    for size in range(len(words), 1, -1):
        if _name_present(" ".join(words[:size]), text):
            return all(_word_present(word, text) for word in words[size:])
    return False


def _place_present(place: str, folded_source: str, source: str) -> bool:
    aliases = PLACES[place]
    if any(_has_term(term, folded_source) for term in (place, *aliases)):
        return True
    return any(
        code_in_text(code, source)
        for code, name in region_names().items()
        if any(_has_term(alias, name) for alias in aliases)
    )


def _is_name(word: str) -> bool:
    if len(word) < 2 or not any(char.isupper() for char in word):
        return False
    if any(char.isupper() or char.isdigit() for char in word[1:]):
        return True
    return fold(word) in product_words()


def _names(text: str) -> Iterator[str]:
    return (match.group() for match in NAME.finditer(text) if _is_name(match.group()))


def _word_present(word: str, text: str) -> bool:
    folded = fold(word)
    if folded in BRANDS or folded in PLACE_WORDS or folded in label_words():
        return True
    candidates = {folded, folded.replace("-", " "), *ACRONYMS.get(folded, ())}
    if word.endswith("s"):
        candidates.add(folded.removesuffix("s"))
    return any(_contains_term(candidate, text, edge=r"\w") for candidate in candidates)


def _texts(summary: Summary) -> list[str]:
    return [summary.title_es, summary.summary_es, *summary.key_points]


def _unique(values: Iterable[str]) -> list[str]:
    return list(dict.fromkeys(values))


def check(summary: Summary, item: Item) -> list[str]:
    raw_source = f"{item.title_en}\n{item.source_text}"
    source = normalize(raw_source)
    folded_source = fold(raw_source)
    cased = strip_accents(tidy(raw_source))
    issues: list[str] = []
    texts = _texts(summary)
    output = "\n".join(texts)
    lowered = normalize(output)
    folded = fold(output)

    regions = _unique(REGION.findall(lowered))
    issues += [
        f"región que no está en la fuente: {code}"
        for code in regions
        if not code_in_text(code, source)
    ]
    issues += [
        f"región que no está en la fuente: {label}"
        for label, codes in names_in_text(output).items()
        if not any(code_in_text(code, source) for code in codes)
    ]
    issues += [
        f"lugar que no está en la fuente: {place}"
        for place in PLACES
        if _has_term(place, folded) and not _place_present(place, folded_source, source)
    ]

    numbers = _source_numbers(source)
    issues += [
        f"cifra que no está en la fuente: {token}"
        for token, readings in _output_numbers(REGION.sub(" ", folded)).items()
        if readings.isdisjoint(numbers)
    ]
    issues += [
        f"cifra que no está en la fuente: {word}"
        for word in _unique(_number_words(folded))
        if OUTPUT_NUMBER_WORDS[word] not in numbers
    ]

    issues += [
        f"servicio que no está en la fuente: {name}"
        for name in _unique(SERVICE.findall(output))
        if not _service_present(name, cased)
    ]
    issues += [
        f"nombre que no está en la fuente: {word}"
        for word in _unique(word for text in texts for word in _names(text))
        if not _word_present(word, cased)
    ]

    issues += [
        f"servicio listado que no está en la fuente: {name}"
        for name in summary.services
        if not _name_present(name, cased)
    ]
    issues += [
        f"región listada que no está en la fuente: {code}"
        for code in summary.regions
        if not code_in_text(code, source)
    ]
    if normalize(summary.title_es) == normalize(item.title_en):
        issues.append("el título no está traducido")
    if not summary.key_points:
        issues.append("el resumen no tiene puntos clave")
    return issues
