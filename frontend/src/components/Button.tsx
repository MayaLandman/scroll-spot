import { clsx } from "clsx";
import type { ButtonHTMLAttributes, ReactNode } from "react";

type Variant = "primary" | "secondary" | "plain";

const styles: Record<Variant, string> = {
  primary: "bg-action text-action-ink hover:brightness-110 active:brightness-95",
  secondary: "bg-fill text-action hover:brightness-[0.97] active:brightness-95",
  plain: "text-action hover:opacity-80",
};

interface Props extends ButtonHTMLAttributes<HTMLButtonElement> {
  variant?: Variant;
  icon?: ReactNode;
  size?: "md" | "lg";
}

export function Button({
  variant = "primary",
  icon,
  size = "md",
  className,
  children,
  ...rest
}: Props) {
  return (
    <button
      type="button"
      {...rest}
      className={clsx(
        "inline-flex items-center justify-center gap-2 rounded-full font-medium transition-[filter,opacity] disabled:opacity-40 disabled:pointer-events-none",
        size === "lg" ? "h-12 px-6 text-[17px]" : "h-9 px-4 text-[15px]",
        variant === "plain" && "px-1",
        styles[variant],
        className,
      )}
    >
      {icon}
      {children}
    </button>
  );
}

export function LinkButton({
  href,
  icon,
  children,
  variant = "secondary",
  className,
}: {
  href: string;
  icon?: ReactNode;
  children: ReactNode;
  variant?: Variant;
  className?: string;
}) {
  return (
    <a
      href={href}
      target="_blank"
      rel="noreferrer"
      className={clsx(
        "inline-flex h-9 items-center justify-center gap-2 rounded-full px-4 text-[15px] font-medium",
        styles[variant],
        className,
      )}
    >
      {icon}
      {children}
    </a>
  );
}
