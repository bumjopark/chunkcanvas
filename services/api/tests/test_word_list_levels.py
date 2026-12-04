from zipfile import ZipFile

from app.parsers.source_paragraphs import WORD, apply_word_lists, nested_word_lists


def test_explicit_word_levels_and_continuations_require_matching_source_text(tmp_path):
    path = tmp_path / "list.docx"
    def paragraph(text, properties):
        return f"<w:p><w:pPr>{properties}</w:pPr><w:r><w:t>{text}</w:t></w:r></w:p>"
    nested = '<w:numPr><w:numId w:val="2"/><w:ilvl w:val="2"/></w:numPr>'
    content = ''.join([paragraph('Leaf', nested), paragraph('More information', '<w:ind w:left="2160"/>'),
                       paragraph('Repeated', nested), paragraph('Repeated', ''), paragraph('o Literal', nested)])
    with ZipFile(path, 'w') as out:
        out.writestr('word/document.xml', f'<w:document xmlns:w="{WORD[1:-1]}"><w:body>{content}</w:body></w:document>')
    hints = nested_word_lists(path)
    assert 'Repeated' not in hints
    line = {'pageIndex': 0, 'bbox': {'x0': .3}, 'start': 0, 'end': 4, 'xs': [.3]*4}
    blocks = [{'type': 'list_item', 'text': text, 'lines': [dict(line)]} for text in
              ('Leaf', 'More information', 'o Literal', 'o Leaf', 'Printed elsewhere')]
    # The parent's line box includes its bullet, but the text starts at x=.3.
    blocks[0]['lines'][0]['bbox'] = {'x0': .26}
    apply_word_lists(blocks, hints)
    assert [b.get('_listDepth') for b in blocks] == [2, 3, 2, 2, None]
    assert blocks[1]['type'] == 'paragraph'
    assert [b['text'] for b in blocks[2:4]] == ['o Literal', 'Leaf']
    assert blocks[3]['lines'][0]['start'] == 0
