import React from "react";
import { Link } from "react-router-dom";
import { ArrowRight } from "lucide-react";
import { Card, SecondaryButton } from "@/components/Atoms";
import { cn } from "@/lib/utils";

/** Wayfinding card for workspace hubs. */
export function HubCard({
  title,
  blurb,
  to,
  icon: Icon,
  cta,
  primary = false,
  testId,
  className,
}) {
  return (
    <Card
      className={cn(
        "p-5 border-t-[3px] flex flex-col gap-3",
        primary ? "border-t-warn" : "border-t-border",
        className,
      )}
      data-testid={testId}
    >
      <div className="flex items-start gap-3 flex-1">
        {Icon ? (
          <span
            className={cn(
              "w-10 h-10 border border-border flex items-center justify-center shrink-0",
              primary ? "text-warn" : "text-muted-foreground",
            )}
          >
            <Icon size={18} strokeWidth={1.75} />
          </span>
        ) : null}
        <div className="min-w-0">
          <div className="font-medium text-ink">{title}</div>
          {blurb ? (
            <p className="text-sm text-muted-foreground mt-1 leading-relaxed">{blurb}</p>
          ) : null}
        </div>
      </div>
      {to && cta ? (
        <SecondaryButton as={Link} to={to} className="w-full justify-between mt-auto">
          {cta} <ArrowRight size={12} />
        </SecondaryButton>
      ) : null}
    </Card>
  );
}
