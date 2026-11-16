import React from "react";
import { cn } from "@/lib/utils";

export const inputClassName =
  "w-full border border-border bg-background px-2.5 py-2 text-body-sm text-foreground disabled:opacity-60 disabled:bg-secondary/30 outline-none focus-visible:border-primary focus-visible:ring-1 focus-visible:ring-ring";

export const areaClassName = `${inputClassName} resize-y min-h-[6rem]`;

/** Labeled form control wrapper — use for all product forms. */
export function Field({ label, children, required, className, hint }) {
  return (
    <label className={cn("block text-eyebrow mono uppercase text-muted-foreground", className)}>
      {label}
      {required ? " *" : ""}
      <div className="mt-1 normal-case tracking-normal font-sans text-foreground">{children}</div>
      {hint ? <div className="mt-1 text-[11px] normal-case tracking-normal text-muted-foreground font-sans">{hint}</div> : null}
    </label>
  );
}

export function TextInput({ className, ...rest }) {
  return <input className={cn(inputClassName, className)} {...rest} />;
}

export function TextArea({ className, ...rest }) {
  return <textarea className={cn(areaClassName, className)} {...rest} />;
}

export function SelectField({ className, children, ...rest }) {
  return (
    <select className={cn(inputClassName, className)} {...rest}>
      {children}
    </select>
  );
}
