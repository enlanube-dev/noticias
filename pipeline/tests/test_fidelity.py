from dataclasses import replace

import pytest

from noticias.models import Item, Summary
from noticias.summarize.fidelity import check

CLEAN = Summary(
    title_es=(
        "Amazon RDS for SQL Server y Oracle admiten backups automatizados entre regiones "
        "con volúmenes de almacenamiento adicionales"
    ),
    summary_es=(
        "Amazon RDS for SQL Server y Amazon RDS for Oracle ahora admiten backups automatizados "
        "entre regiones para instancias que usan volúmenes de almacenamiento adicionales."
    ),
    key_points=(
        "Se pueden agregar hasta 3 volúmenes adicionales, con capacidad de hasta 256 TiB.",
        "Disponible en todas las regiones comerciales de AWS y en AWS GovCloud (US).",
        "Incluye us-east-1 y eu-west-1, con 99,95 % de disponibilidad.",
    ),
    services=("Amazon RDS for SQL Server", "Amazon RDS for Oracle"),
    regions=("us-east-1", "eu-west-1"),
)


def test_clean_summary_has_no_issues(rds_item: Item) -> None:
    assert check(CLEAN, rds_item) == []


@pytest.mark.parametrize(
    ("summary", "expected"),
    [
        (
            replace(CLEAN, key_points=("Disponible también en ap-southeast-7.",)),
            "región que no está en la fuente: ap-southeast-7",
        ),
        (
            replace(CLEAN, key_points=("La capacidad máxima es de 512 TiB.",)),
            "cifra que no está en la fuente: 512",
        ),
        (
            replace(CLEAN, summary_es="Se integra con Amazon Aurora para replicar datos."),
            "servicio que no está en la fuente: Amazon Aurora",
        ),
        (
            replace(CLEAN, services=("Amazon DynamoDB",)),
            "servicio listado que no está en la fuente: Amazon DynamoDB",
        ),
        (
            replace(CLEAN, regions=("sa-east-1",)),
            "región listada que no está en la fuente: sa-east-1",
        ),
        (replace(CLEAN, key_points=()), "el resumen no tiene puntos clave"),
    ],
)
def test_invented_facts_are_flagged(rds_item: Item, summary: Summary, expected: str) -> None:
    assert expected in check(summary, rds_item)


def test_number_formats_and_words_match(rds_item: Item) -> None:
    summary = replace(CLEAN, key_points=("Hasta tres volúmenes y 99.95% de disponibilidad.",))
    assert check(summary, rds_item) == []


def test_service_suffix_in_spanish_is_accepted(rds_item: Item) -> None:
    summary = replace(CLEAN, summary_es="Amazon RDS para SQL Server Ahora copia snapshots.")
    assert check(summary, rds_item) == []


def test_digits_inside_names_are_ignored(rds_item: Item) -> None:
    item = replace(rds_item, source_text=rds_item.source_text + "\nWorks with Amazon S3 and EC2.")
    summary = replace(CLEAN, key_points=("Funciona con Amazon S3 y EC2.",))
    assert check(summary, item) == []


@pytest.mark.parametrize(
    ("source_text", "service"),
    [
        ("Clusters are available in preview for Aurora MySQL.", "Amazon Aurora MySQL"),
        ("We introduced the Security Hub Extended plan.", "AWS Security Hub Extended plan"),
        ("Access to the API is controlled with IAM policies.", "AWS IAM"),
        ("It returns your AWS SDK and CLI calls in milliseconds.", "AWS CLI"),
    ],
)
def test_brand_prefix_added_by_the_model_is_accepted(
    rds_item: Item, source_text: str, service: str
) -> None:
    item = replace(rds_item, source_text=f"{rds_item.source_text}\n{source_text}")
    summary = replace(CLEAN, summary_es=f"{CLEAN.summary_es} Usa {service}.", services=(service,))
    assert check(summary, item) == []


def test_brand_prefix_needs_whole_word(rds_item: Item) -> None:
    item = replace(rds_item, source_text=f"{rds_item.source_text}\nThanks to William.")
    summary = replace(CLEAN, services=("AWS IAM",))
    assert "servicio listado que no está en la fuente: AWS IAM" in check(summary, item)


@pytest.fixture(name="tokyo_item")
def fixture_tokyo_item(rds_item: Item) -> Item:
    return replace(
        rds_item,
        source_text=(
            "Customers in Asia Pacific (Tokyo) and Asia Pacific (Osaka) can now use the feature, "
            "which is also available in US East (N. Virginia)."
        ),
    )


def test_region_code_matches_official_name_in_source(tokyo_item: Item) -> None:
    summary = replace(
        CLEAN,
        title_es="Disponible en Japón",
        summary_es="Disponible en ap-northeast-1 y ap-northeast-3.",
        key_points=("También en us-east-1.",),
        services=(),
        regions=("ap-northeast-1", "ap-northeast-3", "us-east-1"),
    )
    assert check(summary, tokyo_item) == []


def test_region_code_without_code_or_name_is_flagged(tokyo_item: Item) -> None:
    summary = replace(
        CLEAN,
        title_es="Disponible en Japón",
        summary_es="Disponible en ap-northeast-2.",
        key_points=("Disponible en Japón.",),
        services=(),
        regions=("eu-west-1",),
    )
    issues = check(summary, tokyo_item)
    assert "región que no está en la fuente: ap-northeast-2" in issues
    assert "región listada que no está en la fuente: eu-west-1" in issues


def test_region_names_grouped_by_area_are_recognized(rds_item: Item) -> None:
    item = replace(
        rds_item,
        source_text=(
            "Available in US East (N. Virginia, Ohio), Europe (Frankfurt, Ireland, and London) "
            "and Asia Pacific (Singapore, Seoul, Tokyo)."
        ),
    )
    summary = replace(
        CLEAN,
        title_es="Disponible en varias regiones",
        summary_es="Disponible en varias regiones.",
        key_points=("Disponible en varias regiones.",),
        services=(),
        regions=("us-east-1", "us-east-2", "eu-west-2", "ap-northeast-1"),
    )
    assert check(summary, item) == []
    assert check(replace(summary, regions=("us-west-2",)), item) == [
        "región listada que no está en la fuente: us-west-2"
    ]


def test_untranslated_title_is_flagged(rds_item: Item) -> None:
    summary = replace(CLEAN, title_es=rds_item.title_en.upper())
    assert "el título no está traducido" in check(summary, rds_item)
