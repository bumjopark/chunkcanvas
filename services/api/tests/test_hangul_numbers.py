import zipfile

from lxml import html

from app.hangul_numbers import number_shape
from app.hwp import Node, Renderer
from app.hwpx import hwpx_to_html


def test_binary_auto_number_is_emitted_at_the_control_position():
    para = Node("Paragraph", {})
    para.children = [Node("ParaText", {"chunks": [
        ((0, 2), "표 "), ((2, 10), {"chid": "atno", "code": 18}), ((10, 13), " 위쪽")]}),
        Node("AutoNumbering", {"chid": "atno", "number": 8, "flags": 4})]
    assert Renderer([], {}, None, 0).paragraph(para) == "<p>표 8 위쪽</p>"
    assert number_shape(3, "UNKNOWN") == "3"


def test_xml_list_hierarchy_caption_and_note_pair(tmp_path):
    file = tmp_path / "test.hwpx"
    header = """<header><numbering id="1" start="1">
      <paraHead level="1" numFormat="ROMAN_CAPITAL">^1.</paraHead>
      <paraHead level="2" numFormat="HANGUL_SYLLABLE">^1.^2)</paraHead></numbering>
      <paraPr id="a"><heading type="NUMBER" idRef="1" level="0"/></paraPr>
      <paraPr id="b"><heading type="NUMBER" idRef="1" level="1"/></paraPr></header>"""
    section = """<sec><p paraPrIDRef="a"><run><t>top</t></run></p>
      <p paraPrIDRef="b"><run><t>first</t></run></p><p paraPrIDRef="b"><run><t>second</t></run></p>
      <p paraPrIDRef="a"><run><t>next</t></run></p><p paraPrIDRef="b"><run><t>reset</t></run></p>
      <p><run><t>before</t><ctrl><endNote number="4"><subList><p><run><ctrl>
      <autoNum num="4"><autoNumFormat type="DIGIT" suffixChar=")"/></autoNum></ctrl><t> note</t>
      </run></p></subList></endNote></ctrl><t>after</t></run></p>
      <p><run><tbl><caption><subList><p><run><t>표 </t><ctrl><autoNum num="2" numType="TABLE"/></ctrl>
      </run></p></subList></caption></tbl></run></p></sec>"""
    with zipfile.ZipFile(file, "w") as z:
        z.writestr("Contents/header.xml", header)
        z.writestr("Contents/section0.xml", section)
    page = hwpx_to_html(file, tmp_path, lambda body: "<html><body>" + body + "</body></html>")
    root = html.parse(str(page), parser=html.HTMLParser(encoding="utf-8"))
    assert [p.text_content() for p in root.iter("p")] == [
        "I. top", "I.가) first", "I.나) second", "II. next", "II.가) reset", "before4)after", "표 2", "4) note"]
