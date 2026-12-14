from functools import cache

from botocore.loaders import Loader

SOURCE_NUMBER_WORDS = {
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
    "thirteen": "13",
    "fourteen": "14",
    "fifteen": "15",
    "sixteen": "16",
    "seventeen": "17",
    "eighteen": "18",
    "nineteen": "19",
    "twenty": "20",
    "thirty": "30",
    "forty": "40",
    "fifty": "50",
    "sixty": "60",
    "seventy": "70",
    "eighty": "80",
    "ninety": "90",
    "hundred": "100",
    "thousand": "1000",
    "million": "1000000",
    "billion": "1000000000",
    "single": "1",
    "double": "2",
    "twice": "2",
    "both": "2",
    "dual": "2",
    "pair": "2",
    "triple": "3",
    "dozen": "12",
}

OUTPUT_NUMBER_WORDS = {
    "cero": "0",
    "dos": "2",
    "tres": "3",
    "cuatro": "4",
    "cinco": "5",
    "seis": "6",
    "siete": "7",
    "ocho": "8",
    "nueve": "9",
    "diez": "10",
    "once": "11",
    "doce": "12",
    "trece": "13",
    "catorce": "14",
    "quince": "15",
    "dieciseis": "16",
    "diecisiete": "17",
    "dieciocho": "18",
    "diecinueve": "19",
    "veinte": "20",
    "treinta": "30",
    "cuarenta": "40",
    "cincuenta": "50",
    "sesenta": "60",
    "setenta": "70",
    "ochenta": "80",
    "noventa": "90",
    "cien": "100",
    "mil": "1000",
    "millon": "1000000",
    "millones": "1000000",
    "doble": "2",
    "triple": "3",
    "docena": "12",
}

SOURCE_SCALES = {"thousand": 1_000, "million": 1_000_000, "billion": 1_000_000_000}

OUTPUT_SCALES = {"mil": 1_000, "millon": 1_000_000, "millones": 1_000_000}

PLACES = {
    "estados unidos": ("united states", "us", "u.s.", "usa"),
    "canada": ("canada", "calgary"),
    "mexico": ("mexico",),
    "brasil": ("brazil", "sao paulo"),
    "chile": ("chile", "santiago"),
    "irlanda": ("ireland",),
    "reino unido": ("united kingdom", "uk", "london"),
    "francia": ("france", "paris"),
    "alemania": ("germany", "frankfurt"),
    "italia": ("italy", "milan"),
    "espana": ("spain",),
    "suecia": ("sweden", "stockholm"),
    "suiza": ("switzerland", "zurich"),
    "israel": ("israel", "tel aviv"),
    "emiratos arabes unidos": ("united arab emirates", "uae"),
    "barein": ("bahrain",),
    "arabia saudita": ("saudi arabia",),
    "sudafrica": ("south africa", "cape town"),
    "india": ("india", "mumbai", "hyderabad"),
    "japon": ("japan", "tokyo", "osaka"),
    "corea": ("korea", "seoul"),
    "singapur": ("singapore",),
    "australia": ("australia", "sydney", "melbourne"),
    "nueva zelanda": ("new zealand", "auckland"),
    "indonesia": ("indonesia", "jakarta"),
    "malasia": ("malaysia",),
    "tailandia": ("thailand",),
    "taiwan": ("taiwan", "taipei"),
    "hong kong": ("hong kong",),
    "china": ("china", "beijing", "ningxia"),
    "europa": ("europe", "eu"),
    "asia pacifico": ("asia pacific",),
    "oriente medio": ("middle east",),
    "medio oriente": ("middle east",),
    "sudamerica": ("south america",),
    "america del sur": ("south america",),
    "norteamerica": ("north america",),
    "america del norte": ("north america",),
    "africa": ("africa",),
    "bombay": ("mumbai",),
    "francfort": ("frankfurt",),
    "londres": ("london",),
    "tokio": ("tokyo",),
    "seul": ("seoul",),
    "pekin": ("beijing",),
    "estocolmo": ("stockholm",),
    "sidney": ("sydney",),
    "yakarta": ("jakarta",),
    "ciudad del cabo": ("cape town",),
}

ACRONYMS = {
    "ia": ("ai", "artificial intelligence"),
    "ti": ("it",),
    "ue": ("eu", "european union"),
    "ee": ("us", "united states"),
    "uu": ("us", "united states"),
    "ee.uu": ("us", "united states"),
}

BRANDS = frozenset({"amazon", "aws"})

PRODUCTS = frozenset(
    {
        "aurora",
        "cloudwatch",
        "eventbridge",
        "fargate",
        "graviton",
        "inferentia",
        "keyspaces",
        "kiro",
        "nitro",
        "nova",
        "opensearch",
        "sagemaker",
        "timestream",
        "titan",
        "trainium",
    }
)

COMMON_WORDS = frozenset(
    {"control", "data", "detective", "general", "inspector", "media", "portal", "regional", "web"}
)


@cache
def product_words() -> frozenset[str]:
    endpoints = Loader().load_data("endpoints")
    words = {
        word
        for partition in endpoints["partitions"]
        for service in partition.get("services", {})
        for word in service.replace(".", "-").split("-")
        if len(word) > 2 and word.isalpha()
    }
    return frozenset((words | PRODUCTS) - COMMON_WORDS)
