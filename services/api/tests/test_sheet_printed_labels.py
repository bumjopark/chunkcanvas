import pytest

from app.models import DocumentBlock
from app.parsers.base import table_markdown
from app.parsers.sheet_grids import _use_printed_header


@pytest.mark.parametrize(('name', 'centers', 'gap', 'merge'), [
    ('Rate', [.27, .52, .78], .006, True),
    ('Note', [.27, .52, .78], .006, False),
    ('Rate', [.27, .78, .82], .006, False),
    ('Rate', [.27, .52, .78], .1, False),
])
def test_complete_printed_row_above_projected_grid(name, centers, gap, merge):
    labels = ['Zone', 'Units', 'Rate']
    words = f'Zone Units {name}'
    box = dict(x0=.1, y0=.1, x1=.75, y1=.12)
    region = dict(pageIndex=0, bbox=box)
    xs = [.1] * 5 + [.35] * 6 + [.65] * len(name)
    line = dict(pageIndex=0, bbox=box, start=0, end=len(words), xs=xs)
    header = DocumentBlock(id='label', readingOrder=0, type='paragraph', text=words,
                           lines=[line], regions=[region], source={'parser': 'test'})
    previous = table_markdown([['Zone', 'Units', 'Column 3'], ['A', '2', '13']])
    table = DocumentBlock(id='grid', readingOrder=1, type='table', text=previous, markdown=previous,
                          regions=[dict(pageIndex=0, bbox=dict(x0=.22, y0=.12+gap, x1=.8, y1=.3))],
                          source={'parser': 'test'})
    blocks = [header, table]
    _use_printed_header(blocks, {'grid': (labels, centers)})
    if merge:
        assert blocks == [table]
        assert table.text == table.markdown == table_markdown([labels, ['A', '2', '13']])
        assert table.regions[0].bbox.y0 == .1
    else:
        assert blocks == [header, table] and table.text == previous
