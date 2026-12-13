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
          className="rounded bg-subtle px-1.5 py-0.5 font-mono text-[12px] text-ink"
        >
          {token.slice(1, -1)}
        </code>
      );
    }
    return <Fragment key={idx}>{token}</Fragment>;
  });
}

// Format plain natural-language assistant messages with paragraphs and bullet lists.
export function MessageText({ text }: MessageTextProps) {
  const blocks = text.trim().split(/\n\s*\n/);

  return (
    <div className="space-y-3 text-sm leading-relaxed text-ink-secondary">
      {blocks.map((block, bIdx) => {
        const lines = block
          .split("\n")
          .map((line) => line.trim())
          .filter(Boolean);
        const isBulletList = lines.length > 0 && lines.every((l) => /^[-*•]\s+/.test(l));

        if (isBulletList) {
          return (
            <ul key={bIdx} className="space-y-1.5 pl-4 list-disc marker:text-muted">
              {lines.map((line, lIdx) => (
                <li key={lIdx}>{renderInline(line.replace(/^[-*•]\s+/, ""))}</li>
              ))}
            </ul>
          );
        }

        return (
          <div key={bIdx} className="space-y-1">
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
