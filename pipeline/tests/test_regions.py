import pytest

from noticias.regions import code_in_text, normalize, to_codes


@pytest.mark.parametrize(
    ("values", "expected"),
    [
        (["us-east-1", "US-EAST-1"], ("us-east-1",)),
        (["South America (São Paulo)"], ("sa-east-1",)),
        (["Asia Pacific (Mumbai) Region"], ("ap-south-1",)),
        (["US East (N. Virginia, Ohio)"], ("us-east-1", "us-east-2")),
        (["Europe (Frankfurt, Ireland, and London)"], ("eu-central-1", "eu-west-1", "eu-west-2")),
        (["AWS GovCloud (US-East)", "AWS GovCloud (US)"], ("us-gov-east-1",)),
        (["Asia Pacífico (Bombay)", "todas las regiones"], ()),
    ],
)
def test_to_codes(values: list[str], expected: tuple[str, ...]) -> None:
    assert to_codes(values) == expected


@pytest.mark.parametrize(
    ("code", "text", "expected"),
    [
        ("sa-east-1", "available in the South America (São Paulo) Region", True),
        ("us-east-2", "US East (N. Virginia, Ohio) and US West (Oregon)", True),
        ("us-west-1", "US East (N. Virginia, Ohio) and US West (Oregon)", False),
        ("eu-west-1", "replicates to eu-west-1", True),
    ],
)
def test_code_in_text(code: str, text: str, expected: bool) -> None:
    assert code_in_text(code, normalize(text)) is expected
