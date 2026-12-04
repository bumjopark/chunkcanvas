import pymupdf
import pytest

from app.models import DocumentBlock
from app.parsers.source_tables import _small_sheet_picture
from app.parsers.base import table_markdown


@pytest.mark.parametrize('case', ['complete', 'hidden-row', 'image', 'misaligned-column', 'lost-sign'])
def test_picture_requires_the_entire_printed_sheet_in_consistent_columns(tmp_path, case):
    rows = [['2', 'Ax'], ['-4', 'By'], ['3', ''], ['State', 'C > 2']]
    path = tmp_path / 'sheet.pdf'
    with pymupdf.open() as doc:
        page = doc.new_page(width=400, height=500)
        for i, row in enumerate(rows):
            x = 160 if case == 'misaligned-column' and i == 0 else 55
            page.insert_text((x, 55 + 17 * i), row[0])
            if row[1]:
                page.insert_text((175 if i == 0 else 125, 55 + 17 * i), row[1])
        if case == 'image':
            pix = pymupdf.Pixmap(pymupdf.csRGB, pymupdf.IRect(0, 0, 12, 12))
            pix.clear_with(128)
            page.insert_image(pymupdf.Rect(35, 120, 55, 145), pixmap=pix)
        doc.save(path)
    text = ' '.join(value for row in rows for value in row if value)
    pic = DocumentBlock(id='b', type='picture', text=text, readingOrder=0, source={'parser': 'test'},
                        regions=[{'pageIndex': 0, 'bbox': dict(x0=.05, y0=.05, x1=.8, y1=.8)}])
    if case == 'hidden-row':
        rows.append(['6', 'Not printed'])
    if case == 'lost-sign':
        rows[1][0] = '4'
    assert _small_sheet_picture(pic, path, rows) == (case == 'complete')
    if case == 'complete':
        assert pic.type == 'table'
        assert pic.text == table_markdown([['Column 1', 'Column 2'], *rows])
    else:
        assert pic.type == 'picture' and pic.text == text
