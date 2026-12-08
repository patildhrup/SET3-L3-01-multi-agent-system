export default function MarkdownRenderer({ content = '' }) {
  if (!content) {
    return <p className="text-sm text-[#8a96aa]">No content available.</p>;
  }

  const lines = content.replace(/\r\n/g, '\n').split('\n');
  const blocks = [];
  let i = 0;

  const flushParagraph = (paraLines) => {
    if (paraLines.length === 0) return;
    const text = paraLines.join(' ').trim();
    if (text) blocks.push({ type: 'p', text });
  };

  while (i < lines.length) {
    const raw = lines[i];
    const line = raw.trimEnd();
    const trimmed = line.trim();

    if (!trimmed) {
      i += 1;
      continue;
    }

    // Code block
    if (trimmed.startsWith('```')) {
      i += 1;
      const codeLines = [];
      while (i < lines.length && !lines[i].trim().startsWith('```')) {
        codeLines.push(lines[i]);
        i += 1;
      }
      if (i < lines.length) i += 1; // closing ```
      blocks.push({ type: 'code', text: codeLines.join('\n') });
      continue;
    }

    // Headings
    if (/^# /.test(trimmed)) {
      blocks.push({ type: 'h1', text: trimmed.slice(2).trim() });
      i += 1;
      continue;
    }
    if (/^## /.test(trimmed)) {
      blocks.push({ type: 'h2', text: trimmed.slice(3).trim() });
      i += 1;
      continue;
    }
    if (/^### /.test(trimmed)) {
      blocks.push({ type: 'h3', text: trimmed.slice(4).trim() });
      i += 1;
      continue;
    }
    if (/^#### /.test(trimmed)) {
      blocks.push({ type: 'h4', text: trimmed.slice(5).trim() });
      i += 1;
      continue;
    }

    // Blockquote
    if (/^>\s?/.test(trimmed)) {
      const quoteLines = [];
      while (i < lines.length && /^>\s?/.test(lines[i].trim())) {
        quoteLines.push(lines[i].trim().replace(/^>\s?/, ''));
        i += 1;
      }
      blocks.push({ type: 'blockquote', text: quoteLines.join(' ') });
      continue;
    }

    // Unordered list
    if (/^[-*]\s+/.test(trimmed)) {
      const items = [];
      while (i < lines.length && /^[-*]\s+/.test(lines[i].trim())) {
        items.push(lines[i].trim().replace(/^[-*]\s+/, ''));
        i += 1;
      }
      blocks.push({ type: 'ul', items });
      continue;
    }

    // Ordered list
    if (/^\d+\.\s+/.test(trimmed)) {
      const items = [];
      while (i < lines.length && /^\d+\.\s+/.test(lines[i].trim())) {
        items.push(lines[i].trim().replace(/^\d+\.\s+/, ''));
        i += 1;
      }
      blocks.push({ type: 'ol', items });
      continue;
    }

    // Paragraph (collect consecutive non-empty, non-special lines)
    const paraLines = [];
    while (i < lines.length) {
      const t = lines[i].trim();
      if (!t) break;
      if (/^(#{1,4})\s/.test(t) || /^[-*]\s+/.test(t) || /^\d+\.\s+/.test(t) || /^>\s?/.test(t) || /^```/.test(t)) break;
      paraLines.push(t);
      i += 1;
    }
    flushParagraph(paraLines);
  }

  return (
    <div className="space-y-4 text-[#c9d5e7] leading-relaxed text-[15px]">
      {blocks.map((block, idx) => {
        if (block.type === 'h1') {
          return (
            <h1 key={idx} className="text-2xl sm:text-3xl font-semibold text-[#f5f7fb] tracking-tight pt-2 pb-2 border-b border-[#22304a]">
              {renderInline(block.text)}
            </h1>
          );
        }
        if (block.type === 'h2') {
          return (
            <h2 key={idx} className="text-xl font-semibold text-[#f0f4fa] tracking-tight pt-6 pb-1">
              {renderInline(block.text)}
            </h2>
          );
        }
        if (block.type === 'h3') {
          return (
            <h3 key={idx} className="text-base font-semibold text-[#eaf0f8] pt-3">
              {renderInline(block.text)}
            </h3>
          );
        }
        if (block.type === 'h4') {
          return (
            <h4 key={idx} className="text-sm font-semibold text-[#eaf0f8] pt-2 uppercase tracking-wide">
              {renderInline(block.text)}
            </h4>
          );
        }
        if (block.type === 'blockquote') {
          return (
            <blockquote key={idx} className="border-l-2 border-[#6d8cff]/50 pl-4 py-1 text-[#aebbd2] italic">
              {renderInline(block.text)}
            </blockquote>
          );
        }
        if (block.type === 'ul') {
          return (
            <ul key={idx} className="space-y-2 pl-1">
              {block.items.map((item, i) => (
                <li key={i} className="flex gap-3">
                  <span className="mt-[0.6em] h-1.5 w-1.5 rounded-full bg-[#6d8cff] shrink-0" />
                  <span className="flex-1">{renderInline(item)}</span>
                </li>
              ))}
            </ul>
          );
        }
        if (block.type === 'ol') {
          return (
            <ol key={idx} className="space-y-2 pl-1">
              {block.items.map((item, i) => (
                <li key={i} className="flex gap-3">
                  <span className="font-mono text-xs text-[#8da2ff] mt-0.5 w-5 shrink-0">{i + 1}.</span>
                  <span className="flex-1">{renderInline(item)}</span>
                </li>
              ))}
            </ol>
          );
        }
        if (block.type === 'code') {
          return (
            <pre key={idx} className="rounded-xl border border-[#22304a] bg-[#0b111c] p-4 overflow-x-auto text-xs text-[#d7e1f3] leading-relaxed">
              <code>{block.text}</code>
            </pre>
          );
        }
        return (
          <p key={idx} className="text-[#c9d5e7]">
            {renderInline(block.text)}
          </p>
        );
      })}
    </div>
  );
}

function renderInline(text) {
  // Handle inline code, bold, italic, and links
  const parts = text.split(/(`[^`]+`|\*\*[^*]+\*\*|\*[^*]+\*|\[[^\]]+\]\([^)]+\)|https?:\/\/[^\s)]+)/g);
  return parts.map((part, i) => {
    if (!part) return null;
    if (part.startsWith('`') && part.endsWith('`')) {
      return (
        <code key={i} className="font-mono text-[0.9em] px-1.5 py-0.5 rounded bg-[#182235] text-[#dbe6ff] border border-[#24324a]">
          {part.slice(1, -1)}
        </code>
      );
    }
    if (part.startsWith('**') && part.endsWith('**')) {
      return <strong key={i} className="font-semibold text-[#f0f4fa]">{part.slice(2, -2)}</strong>;
    }
    if (part.startsWith('*') && part.endsWith('*') && part.length > 2) {
      return <em key={i} className="italic text-[#d7e1f3]">{part.slice(1, -1)}</em>;
    }
    const mdLink = part.match(/^\[([^\]]+)\]\(([^)]+)\)$/);
    if (mdLink) {
      return (
        <a key={i} href={mdLink[2]} target="_blank" rel="noreferrer" className="text-[#9bb0ff] hover:text-[#c0ceff] underline underline-offset-2 decoration-[#6d8cff]/40">
          {mdLink[1]}
        </a>
      );
    }
    if (/^https?:\/\//.test(part)) {
      return (
        <a key={i} href={part} target="_blank" rel="noreferrer" className="text-[#9bb0ff] hover:text-[#c0ceff] underline underline-offset-2 decoration-[#6d8cff]/40 break-all">
          {part}
        </a>
      );
    }
    return <span key={i}>{part}</span>;
  });
}
