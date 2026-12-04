from lxml import html

from app.convert import markdown_body


def test_front_matter_and_attributed_table_remain_separate_from_code():
    source = '---\ntitle: <ol>\nflags: [a, b]\n---\n\n' + (
        '~~~html\n<table>literal</table>\n~~~\n\n<table class="properties"><tr><td>value</td></tr></table>')
    root = html.fragment_fromstring(markdown_body(source), create_parent=True)
    assert root[0].tag == "pre"
    assert root[0].text == source.split("\n\n", 1)[0]
    assert root[1].text_content().strip() == "<table>literal</table>"
    assert root[2].tag == "table" and root[2].get("border") == "1"
    assert root[2].get("class") == "properties"


def test_delimiters_without_front_matter_keep_markdown_semantics():
    assert "<hr" in markdown_body("---\n\nParagraph\n\n---")
    assert "<h2>" in markdown_body("Heading\n---")
