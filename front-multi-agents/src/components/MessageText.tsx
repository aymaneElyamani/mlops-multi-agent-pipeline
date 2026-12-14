import { Fragment } from "react";

interface MessageTextProps {
  text: string;
}

// Render inline **bold** and `code` spans safely without raw HTML injection.
function renderInline(line: string) {
  const tokens = line.split(/(\*\*[^*]+\*\*|`[^`]+`)/g);
  return tokens.map((token, idx) => {
    if (token.startsWith("**") && token.endsWith("**")) {
      return (
        <strong key={idx} className="font-semibold text-ink">
          {token.slice(2, -2)}
        </strong>
      );
    }
    if (token.startsWith("`") && token.endsWith("`")) {
      return (
        <code
          key={idx}
          className="rounded-md bg-subtle px-1.5 py-0.5 font-mono text-[12px] text-ink"
        >
          {token.slice(1, -1)}
        </code>
      );
    }
    return <Fragment key={idx}>{token}</Fragment>;
  });
}

// Format natural-language assistant messages with paragraphs, bullet lists, and numbered lists.
export function MessageText({ text }: MessageTextProps) {
  const blocks = text.trim().split(/\n\s*\n/);

  return (
    <div className="space-y-3 text-[14px] leading-6 text-ink-secondary">
      {blocks.map((block, bIdx) => {
        const lines = block
          .split("\n")
          .map((line) => line.trim())
          .filter(Boolean);
        const isBulletList = lines.length > 0 && lines.every((l) => /^[-*•]\s+/.test(l));
        const isNumberedList = lines.length > 0 && lines.every((l) => /^\d+\.\s+/.test(l));

        if (isBulletList) {
          return (
            <ul key={bIdx} className="list-disc space-y-1.5 pl-5 marker:text-muted">
              {lines.map((line, lIdx) => (
                <li key={lIdx}>{renderInline(line.replace(/^[-*•]\s+/, ""))}</li>
              ))}
            </ul>
          );
        }

        if (isNumberedList) {
          return (
            <ol key={bIdx} className="list-decimal space-y-1.5 pl-5 marker:font-medium marker:text-muted">
              {lines.map((line, lIdx) => (
                <li key={lIdx}>{renderInline(line.replace(/^\d+\.\s+/, ""))}</li>
              ))}
            </ol>
          );
        }

        return (
          <div key={bIdx} className="space-y-1.5">
            {lines.map((line, lIdx) => {
              if (/^[-*•]\s+/.test(line)) {
                return (
                  <div key={lIdx} className="flex gap-2 pl-1">
                    <span className="text-muted" aria-hidden="true">
                      •
                    </span>
                    <span>{renderInline(line.replace(/^[-*•]\s+/, ""))}</span>
                  </div>
                );
              }
              return <p key={lIdx}>{renderInline(line)}</p>;
            })}
          </div>
        );
      })}
    </div>
  );
}
