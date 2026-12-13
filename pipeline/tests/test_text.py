from noticias.text import html_to_text, truncate


def test_html_to_text_keeps_structure() -> None:
    html = (
        "<p>Hola&nbsp;<b>mundo</b></p><script>alert(1)</script>"
        "<ul><li>uno</li><li>dos</li></ul><style>p{}</style><p>  fin  </p>"
    )
    assert html_to_text(html) == "Hola mundo\n- uno\n- dos\nfin"


def test_html_to_text_handles_plain_text() -> None:
    assert html_to_text("  solo   texto ") == "solo texto"


def test_truncate_cuts_at_line_break() -> None:
    text = "primera linea\nsegunda linea\ntercera"
    assert truncate(text, 20) == "primera linea"
    assert truncate(text, 100) == text


def test_truncate_hard_cut_without_break() -> None:
    assert truncate("a" * 50, 10) == "a" * 10
