import { Slot } from "@radix-ui/react-slot";
import { cva } from "class-variance-authority";
import type { ComponentProps } from "react";
import { twMerge } from "tailwind-merge";
const variants = cva(
  "inline-flex shrink-0 items-center justify-center gap-2 rounded-lg font-semibold transition-colors disabled:opacity-50 focus-visible:ring-2",
  {
    variants: {
      variant: {
        default: "bg-indigo-600 text-white hover:bg-indigo-700",
        outline: "border border-slate-200 bg-white hover:bg-slate-50",
        ghost: "hover:bg-slate-100",
      },
    },
    defaultVariants: { variant: "default" },
  },
);
export function Button({
  variant,
  className,
  asChild,
  ...props
}: ComponentProps<"button"> & {
  variant?: "default" | "outline" | "ghost";
  asChild?: boolean;
}) {
  const Comp = asChild ? Slot : "button";
  return (
    <Comp
      className={twMerge(
        variants({ variant }),
        "px-4 h-10 text-[13px]",
        className,
      )}
      {...props}
    />
  );
}
