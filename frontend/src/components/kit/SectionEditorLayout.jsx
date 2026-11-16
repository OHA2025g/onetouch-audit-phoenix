import React from "react";
import { Eye } from "lucide-react";
import { Card, SectionHeader } from "@/components/Atoms";
import NewAuditReportSectionNav from "@/components/NewAuditReportSectionNav";
import { SplitPane } from "@/components/kit/SplitPane";
import { Toolbar } from "@/components/kit/Toolbar";
import { SkeletonBlock } from "@/components/kit/Skeleton";
import { StatusBanner } from "@/components/kit/StatusBanner";
import { cn } from "@/lib/utils";

/**
 * Shared chrome for Create/Edit audit report section pages.
 */
export function SectionEditorLayout({
  testId,
  eyebrow,
  title,
  subtitle,
  headerRight,
  loading = false,
  error = null,
  editor,
  preview,
  toolbar,
  previewLabel = "Live preview",
  ratio = "balanced",
  showSectionNav = true,
  className,
}) {
  return (
    <div className={cn("space-y-4", className)} data-testid={testId}>
      <SectionHeader
        eyebrow={eyebrow}
        title={title}
        subtitle={subtitle}
        right={headerRight}
      />

      {showSectionNav ? <NewAuditReportSectionNav /> : null}

      {error ? (
        <StatusBanner tone="error" title="Could not load section">
          {error}
        </StatusBanner>
      ) : null}

      {loading ? (
        <Card>
          <SkeletonBlock lines={8} />
        </Card>
      ) : (
        <SplitPane
          ratio={ratio}
          previewLabel={
            <span className="inline-flex items-center gap-1.5">
              <Eye size={12} aria-hidden /> {previewLabel}
            </span>
          }
          editor={
            <Card className="p-4 space-y-4">
              {editor}
              {toolbar ? <Toolbar busy={loading}>{toolbar}</Toolbar> : null}
            </Card>
          }
          preview={preview}
        />
      )}
    </div>
  );
}
