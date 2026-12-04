import type { ReactNode } from 'react';

/**
 * Renders the small Markdown subset that chunk text uses (headings, lists, tables, code,
 * paragraphs) as React elements. No HTML is ever injected, so document text cannot run script.
 */
export function Markdown({ text }: { text: string }) {
  const parts = splitBlocks(text);
  const out: ReactNode[] = [];
  const lists: ListGroup[] = [];
  const stack: ListGroup[] = [];
  const flush = () => {
    for (const group of lists) out.push(renderList(group, out.length));
    lists.length = stack.length = 0;
  };

  for (const raw of parts) {
    const part = raw.trimStart();
    const indent = raw.length - part.length;
    const mark = /^(?:([-*•])|\(?(\d{1,9})[.)]|([a-z])\.)\s+(.*)$/s.exec(part);
    if (mark && (!mark[3] || indent > 0)) {
      const kind = mark[1] ? 'bullet' : mark[3] ? 'alpha' : 'number';
      const value = mark[2] ? Number(mark[2]) : mark[3] ? mark[3].charCodeAt(0) - 96 : undefined;
      while (stack.length && stack.at(-1)!.indent > indent) stack.pop();
      if (stack.at(-1)?.indent === indent && stack.at(-1)!.kind !== kind) stack.pop();
      let group = stack.at(-1);
      if (!group || group.indent < indent) {
        const next: ListGroup = { indent, kind, items: [] };
        if (group) group.items.at(-1)!.children.push(next);
        else lists.push(next);
        stack.push(next);
        group = next;
      }
      group.items.push({ text: mark[4]!, value, children: [] });
      continue;
    }
    while (stack.length && stack.at(-1)!.indent >= indent) stack.pop();
    if (stack.length && indent > 0) {
      stack.at(-1)!.items.at(-1)!.children.push(part);
      continue;
    }
    flush();
    const key = out.length;
    const heading = /^(#{1,6})\s+(.*)$/s.exec(part);
    if (heading) {
      const level = heading[1]!.length;
      const Tag = `h${level}` as 'h1';
      out.push(<Tag key={key}>{heading[2]}</Tag>);
    } else if (part.startsWith('```')) {
      out.push(<pre key={key}>{part.replace(/^```\w*\n?/, '').replace(/\n?```$/, '')}</pre>);
    } else if (part.startsWith('$$')) {
      out.push(<pre key={key}>{part}</pre>);
    } else if (part.split('\n').every((l) => l.trim().startsWith('|'))) {
      out.push(<Table key={key} source={part} />);
    } else {
      const lines = part.split('\n');
      out.push(
        <p key={key}>
          {lines.map((l, i) => (
            <span key={i}>
              {i > 0 && <br />}
              {l}
            </span>
          ))}
        </p>,
      );
    }
  }
  flush();
  return <div className="md">{out}</div>;
}

type ListGroup = {
  indent: number;
  kind: 'bullet' | 'alpha' | 'number';
  items: { text: string; value?: number; children: (ListGroup | string)[] }[];
};

function renderList(group: ListGroup, key: number): ReactNode {
  const items = group.items.map((item, i) => (
    <li key={i} value={item.value}>{item.text}{item.children.map((child, j) =>
      typeof child === 'string' ? <p key={j}>{child}</p> : renderList(child, j))}</li>
  ));
  if (group.kind === 'bullet') return <ul key={key}>{items}</ul>;
  return <ol key={key} start={group.items[0]?.value}
    style={group.kind === 'alpha' ? { listStyleType: 'lower-alpha' } : undefined}>{items}</ol>;
}

function splitBlocks(text: string): string[] {
  const parts: string[] = [];
  let fence: string[] | null = null;
  for (const raw of text.split(/\n{2,}/)) {
    if (fence) {
      fence.push(raw);
      if (raw.trimEnd().endsWith('```')) {
        parts.push(fence.join('\n\n'));
        fence = null;
      }
      continue;
    }
    if (raw.startsWith('```') && !(raw.length > 3 && raw.trimEnd().endsWith('```'))) fence = [raw];
    else if (raw.trim()) parts.push(raw.trimEnd());
  }
  if (fence) parts.push(fence.join('\n\n'));
  return parts;
}

function cells(line: string): string[] {
  return line
    .trim()
    .replace(/^\||\|$/g, '')
    .split(/(?<!\\)\|/)
    .map((c) => c.trim().replace(/\\\|/g, '|'));
}

function Table({ source }: { source: string }) {
  const lines = source.split('\n').filter((l) => !/^\s*\|?\s*:?-{3,}/.test(l));
  const [head, ...body] = lines.map(cells);
  return (
    <table>
      {head && (
        <thead>
          <tr>
            {head.map((c, i) => (
              <th key={i}>{c}</th>
            ))}
          </tr>
        </thead>
      )}
      <tbody>
        {body.map((row, r) => (
          <tr key={r}>
            {row.map((c, i) => (
              <td key={i}>{c}</td>
            ))}
          </tr>
        ))}
      </tbody>
    </table>
  );
}
