import { renderToStaticMarkup } from 'react-dom/server';
import { expect, it } from 'vitest';
import { Markdown } from '../src/lib/markdown';

it('preserves the printed number after interruptions, skips and restarts', () => {
  const html = renderToStaticMarkup(<Markdown text={'1. First\n\nExplanation\n\n2. Next\n\n4. Skipped\n\n1. Restart'} />);
  expect(html).toContain('<ol start="2"><li value="2">Next</li><li value="4">Skipped</li><li value="1">Restart</li></ol>');
});

it('renders nested items and a continued paragraph under their own parent', () => {
  const text = '- Parent\n\n    a. Child\n\n        - Grandchild\n\n            A continuation.\n\n- Sibling';
  const html = renderToStaticMarkup(<Markdown text={text} />);
  expect(html).toContain('<li>Parent<ol start="1" style="list-style-type:lower-alpha"><li value="1">Child<ul><li>Grandchild<p>A continuation.</p></li></ul></li></ol></li><li>Sibling</li>');
});
