import React from "react";

/** Shared slide chrome (header bar) for group consolidated presentations. */
export function GroupPresentationChrome({ title, kind, children }) {
  return (
    <div
      className="border border-border bg-background shadow-sm overflow-hidden"
      data-testid="pres-slide-chrome"
    >
      <div className="bg-[#0c2744] text-white px-4 py-3 flex items-center justify-between">
        <div className="text-sm font-medium">{title}</div>
        {kind ? <div className="text-[10px] mono uppercase opacity-70">{kind}</div> : null}
      </div>
      <div className="p-4 space-y-3 min-h-[12rem]">{children}</div>
    </div>
  );
}
