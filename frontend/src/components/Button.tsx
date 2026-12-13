import { clsx } from "clsx";
import type { ButtonHTMLAttributes, ReactNode } from "react";

type Variant = "primary" | "secondary" | "plain" | "quiet";

const styles: Record<Variant, string> = {
  primary:
    "bg-accent text-accent-ink font-semibold shadow-[0_6px_16px_-6px_var(--accent)] hover:brightness-105 active:brightness-95",
  secondary: "bg-surface text-ink font-semibold ring-1 ring-hairline hover:bg-soft active:bg-fill",
  plain: "text-accent font-semibold hover:opacity-80",
  // An action allowed but not advised ("save anyway"): no container, the quietest text, so
  // the advised one beside it is what the eye and the thumb find first.
  quiet: "text-secondary font-medium underline-offset-4 hover:text-ink hover:underline",
};

interface Props extends ButtonHTMLAttributes<HTMLButtonElement> {
  variant?: Variant;
  icon?: ReactNode;
  size?: "md" | "lg";
  /** Finished state: disabled, but shown as a quiet green confirmation rather than faded. */
  done?: boolean;
}

export function Button({
  variant = "primary",
  icon,
  size = "md",
  done = false,
  className,
  children,
  disabled,
  ...rest
}: Props) {
  return (
    <button
      type="button"
      {...rest}
      disabled={disabled || done}
      className={clsx(
        "inline-flex items-center justify-center gap-2 rounded-full transition-[filter,opacity,background-color] disabled:opacity-40 disabled:pointer-events-none",
        size === "lg" ? "h-12 px-6 text-[17px]" : "h-10 px-4 text-[15px]",
        variant === "plain" && "px-1",
        done
          ? "text-success font-semibold disabled:opacity-100 " +
              (variant === "plain" ? "" : "bg-transparent ring-1 ring-success/30")
          : styles[variant],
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
  onClick,
  newTab = true,
}: {
  href: string;
  icon?: ReactNode;
  children: ReactNode;
  variant?: Variant;
  className?: string;
  onClick?: () => void;
  /** Off for a link that opens an app, which would leave an empty tab behind. */
  newTab?: boolean;
}) {
  return (
    <a
      href={href}
      target={newTab ? "_blank" : undefined}
      rel="noreferrer"
      onClick={onClick}
      className={clsx(
        "inline-flex h-10 items-center justify-center gap-2 rounded-full px-4 text-[15px]",
        styles[variant],
        className,
      )}
    >
      {icon}
      {children}
    </a>
  );
}
