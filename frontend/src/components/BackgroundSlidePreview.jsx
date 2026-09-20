import React from "react";
import { cn } from "@/lib/utils";

const BULLET_RE = /^[•\-\*]\s*/;

function renderLines(text) {
  const raw = String(text || "").trim();
  if (!raw) return <p className="text-[13px] text-muted-foreground">—</p>;

  // Keep content lines; drop blank lines so lists stay tight
  const lines = raw
    .split("\n")
    .map((l) => l.trimEnd())
    .filter((l) => l.trim())
    .map((line) => {
      const trimmed = line.trim();
      const hasBullet = BULLET_RE.test(trimmed);
      const cleaned = trimmed.replace(BULLET_RE, "").trim();
      return { cleaned, hasBullet };
    })
    .filter((x) => x.cleaned);

  // Group consecutive explicit bullets for compact spacing
  const groups = [];
  for (const item of lines) {
    const last = groups[groups.length - 1];
    if (item.hasBullet && last?.type === "bullets") {
      last.items.push(item);
    } else if (item.hasBullet) {
      groups.push({ type: "bullets", items: [item] });
    } else {
      groups.push({ type: "para", item });
    }
  }

  return (
    <div className="space-y-3">
      {groups.map((group, gi) => {
        if (group.type === "bullets") {
          return (
            <ul key={`g-${gi}`} className="list-none pl-0 space-y-0 m-0">
              {group.items.map((item, i) => (
                <li
                  key={`b-${gi}-${i}`}
                  className="text-[13px] leading-snug text-foreground/90 flex gap-2 py-0"
                >
                  <span className="shrink-0 mt-[0.4em] w-1.5 h-1.5 rounded-full bg-foreground/80" />
                  <span>{item.cleaned}</span>
                </li>
              ))}
            </ul>
          );
        }
        return (
          <p key={`g-${gi}`} className="text-[13px] leading-relaxed text-foreground/90 m-0 whitespace-pre-wrap">
            {group.item.cleaned}
          </p>
        );
      })}
    </div>
  );
}

/**
 * Sample-5 style Background slide: Scope | Objectives + Management responsibility.
 * Bullets render only when the source text includes an explicit • / - / * marker.
 */
export default function BackgroundSlidePreview({
  fields,
  auditor = "N.A. Shah Associates LLP",
  slideNo = 3,
  className,
}) {
  const scope = fields?.scope_of_work || "";
  const objectives = fields?.objectives_of_audit || "";
  const management = fields?.management_responsibility || "";

  return (
    <article
      className={cn("aor-bg-slide bg-white border border-border shadow-sm overflow-hidden", className)}
      data-testid="background-slide-preview"
    >
      <header className="px-5 pt-4 pb-3 border-b border-border">
        <h2 className="text-[20px] font-bold text-ink">Background</h2>
      </header>

      <div className="aor-bg-slide-grid">
        <div className="aor-bg-slide-left px-5 py-4">
          <div className="text-[14px] font-bold mb-3">Scope of work</div>
          {renderLines(scope)}
        </div>
        <div className="aor-bg-slide-right px-5 py-4 space-y-8">
          <section>
            <div className="text-[14px] font-bold mb-3">Objectives of audit</div>
            {renderLines(objectives)}
          </section>
          <section>
            <div className="text-[14px] font-bold mb-3">Management responsibility</div>
            {renderLines(management)}
          </section>
        </div>
      </div>

      <footer className="aor-bg-slide-footer flex items-center justify-between gap-3 px-5 py-2.5 border-t-2 border-ink text-[11px] text-muted-foreground">
        <div className="flex items-center gap-2">
          <span className="w-2.5 h-2.5 bg-[#e6b800]" />
          <span>{auditor}</span>
        </div>
        <span>Slide {slideNo}</span>
        <span className="underline decoration-[#e6b800] decoration-2 underline-offset-4">
          For Internal Discussion Only
        </span>
      </footer>
    </article>
  );
}
