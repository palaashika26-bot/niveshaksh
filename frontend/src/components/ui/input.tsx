import type { ComponentProps } from "react";

import { cn } from "@/lib/utils";

/**
 * Shared text input. Theme-aware via semantic tokens; visible focus ring;
 * `aria-invalid` styling. Matches the existing field styling used in search.
 */
export const fieldBaseClasses =
  "w-full rounded-md border border-border-strong bg-surface text-sm text-foreground shadow-card placeholder:text-subtle transition-colors focus-visible:border-brand-500 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-brand-500/30 aria-invalid:border-danger-600 aria-invalid:ring-danger-600/30 disabled:cursor-not-allowed disabled:opacity-60";

export type InputProps = ComponentProps<"input">;

export function Input({ className, type = "text", ...props }: InputProps) {
  return (
    <input
      type={type}
      className={cn(fieldBaseClasses, "h-10 px-3", className)}
      {...props}
    />
  );
}

export type TextareaProps = ComponentProps<"textarea">;

export function Textarea({ className, ...props }: TextareaProps) {
  return (
    <textarea
      className={cn(fieldBaseClasses, "min-h-[7rem] resize-y px-3 py-2.5 leading-6", className)}
      {...props}
    />
  );
}

/** Select shares the input surface tokens; chevron handled natively. */
export type SelectProps = ComponentProps<"select">;

export function Select({ className, children, ...props }: SelectProps) {
  return (
    <select className={cn(fieldBaseClasses, "h-10 px-3", className)} {...props}>
      {children}
    </select>
  );
}
