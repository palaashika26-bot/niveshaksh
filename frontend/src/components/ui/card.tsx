import type { ComponentProps } from "react";

import { cn } from "@/lib/utils";

export type CardTone = "default" | "inverse";

export type CardProps = ComponentProps<"div"> & {
  tone?: CardTone;
};

export function Card({ tone = "default", className, ...props }: CardProps) {
  return (
    <div
      data-slot="card"
      data-tone={tone}
      className={cn(
        "group rounded-lg border shadow-card",
        tone === "inverse"
          ? "border-brand-900 bg-brand-950 text-white dark:border-border-strong dark:bg-surface-muted dark:text-foreground"
          : "border-border bg-surface text-foreground",
        className,
      )}
      {...props}
    />
  );
}

export function CardHeader({ className, ...props }: ComponentProps<"div">) {
  return (
    <div
      data-slot="card-header"
      className={cn("flex flex-col gap-1.5 p-5 sm:p-6", className)}
      {...props}
    />
  );
}

export function CardTitle({ className, ...props }: ComponentProps<"h2">) {
  return (
    <h2
      data-slot="card-title"
      className={cn(
        "text-base font-semibold tracking-tight text-foreground group-data-[tone=inverse]:text-white",
        className,
      )}
      {...props}
    />
  );
}

export function CardDescription({
  className,
  ...props
}: ComponentProps<"p">) {
  return (
    <p
      data-slot="card-description"
      className={cn(
        "text-sm leading-6 text-muted group-data-[tone=inverse]:text-brand-200",
        className,
      )}
      {...props}
    />
  );
}

export function CardContent({ className, ...props }: ComponentProps<"div">) {
  return (
    <div
      data-slot="card-content"
      className={cn("px-5 pb-5 sm:px-6 sm:pb-6", className)}
      {...props}
    />
  );
}

export function CardFooter({ className, ...props }: ComponentProps<"div">) {
  return (
    <div
      data-slot="card-footer"
      className={cn(
        "flex items-center gap-3 border-t border-border px-5 py-4 sm:px-6 group-data-[tone=inverse]:border-white/10",
        className,
      )}
      {...props}
    />
  );
}
