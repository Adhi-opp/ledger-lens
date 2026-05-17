import { ButtonHTMLAttributes, forwardRef } from "react";

type Variant = "primary" | "secondary" | "ghost" | "danger";
type Size = "sm" | "md";

interface ButtonProps extends ButtonHTMLAttributes<HTMLButtonElement> {
  variant?: Variant;
  size?: Size;
}

export const Button = forwardRef<HTMLButtonElement, ButtonProps>(function Button(
  { variant = "primary", size = "md", className = "", ...rest },
  ref
) {
  const sizeClass = size === "sm" ? "h-7 px-2 text-xs" : "h-9 px-3 text-sm";
  const variantClass = {
    primary:
      "bg-[color:var(--accent)] text-[color:var(--surface)] hover:opacity-90",
    secondary:
      "bg-[color:var(--surface-2)] text-[color:var(--foreground)] border border-[color:var(--border)] hover:bg-[color:var(--border)]/40",
    ghost:
      "bg-transparent text-[color:var(--foreground)] hover:bg-[color:var(--surface-2)]",
    danger: "bg-[color:var(--danger)] text-white hover:opacity-90",
  }[variant];

  return (
    <button
      ref={ref}
      className={`inline-flex items-center justify-center rounded font-medium transition disabled:cursor-not-allowed disabled:opacity-50 ${sizeClass} ${variantClass} ${className}`}
      {...rest}
    />
  );
});
