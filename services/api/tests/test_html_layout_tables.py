from lxml import html

from app.convert import markdown_body, sanitize_html


def test_layout_cells_keep_heading_paragraphs_and_inner_data_grid():
    source = """<table><tr><td><ul><li>Menu</li></ul></td><td><h1>Guide</h1>
        <p>First paragraph.</p><p>Second paragraph.</p>
        <table><tr><th>City</th><th>Area</th></tr><tr><td>East</td><td>4</td></tr></table>
        </td></tr></table>"""
    root = html.fragment_fromstring(sanitize_html(source, table_borders=True), create_parent=True)
    assert root.xpath("//h1/text()") == ["Guide"]
    assert root.xpath("//p/text()") == ["First paragraph.", "Second paragraph."]
    assert root.xpath("//li/text()") == ["Menu"]
    assert len(root.xpath("//table")) == 1
    assert root.xpath("//table[@border='1']//th/text()") == ["City", "Area"]
    assert not root.xpath("//table//p | //table//li")


def test_complex_data_table_keeps_original_markup_without_added_borders():
    source = "<table><tr><th>Title</th><td><ul><li>East</li></ul></td></tr></table>"
    root = html.fragment_fromstring(sanitize_html(source, table_borders=True))
    assert root.tag == "table" and root.get("border") is None


def test_adjacent_markdown_tables_have_separate_printed_frames():
    raw = "<table><tr><th>A</th></tr><tr><td>x</td></tr></table>\n\n|B|\n|---|\n|y|"
    root = html.fragment_fromstring(markdown_body(raw), create_parent=True)
    assert [el.tag for el in root] == ["table", "p", "table"]
    assert len(root.xpath("./table[@border='1']")) == 2
    assert root[2].get("width") == "100%"
