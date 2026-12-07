import { cn } from "@/lib/utils";

export function Card({ className, ...p }) {
  return <div className={cn("rounded-lg border border-border bg-surface shadow-sm", className)} {...p} />;
}
export function CardHeader({ className, ...p }) {
  return <div className={cn("flex flex-col gap-1 p-4 pb-2", className)} {...p} />;
}
export function CardTitle({ className, ...p }) {
  return <h3 className={cn("text-sm font-semibold text-text", className)} {...p} />;
}
export function CardDescription({ className, ...p }) {
  return <p className={cn("text-xs text-text-3", className)} {...p} />;
}
export function CardContent({ className, ...p }) {
  return <div className={cn("p-4 pt-2", className)} {...p} />;
}
