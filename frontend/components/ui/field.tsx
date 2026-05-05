"use client"

import * as React from "react"

import { Label } from "@/components/ui/label"
import { cn } from "@/lib/utils"

function FieldGroup({ className, ...props }: React.ComponentProps<"div">) {
  return (
    <div
      data-slot="field-group"
      className={cn("flex flex-col gap-6", className)}
      {...props}
    />
  )
}

function Field({ className, ...props }: React.ComponentProps<"div">) {
  return (
    <div data-slot="field" className={cn("flex flex-col gap-2", className)} {...props} />
  )
}

function FieldLabel({
  className,
  ...props
}: React.ComponentProps<typeof Label>) {
  return (
    <Label
      data-slot="field-label"
      className={cn("auth-field-label", className)}
      {...props}
    />
  )
}

function FieldDescription({
  className,
  ...props
}: React.ComponentProps<"p">) {
  return (
    <p
      data-slot="field-description"
      className={cn("text-[13px] leading-snug text-auth-body", className)}
      {...props}
    />
  )
}

function FieldSeparator({
  className,
  children,
  ...props
}: React.ComponentProps<"div"> & { children?: React.ReactNode }) {
  return (
    <div
      data-slot="field-separator"
      role="presentation"
      className={cn(
        "-my-0.5 flex items-center gap-3 py-2 text-xs font-semibold uppercase tracking-wider text-auth-muted",
        className,
      )}
      {...props}
    >
      <div className="h-px flex-1 bg-black/[0.08]" aria-hidden />
      <span
        data-slot="field-separator-content"
        className="bg-transparent px-1"
      >
        {children}
      </span>
      <div className="h-px flex-1 bg-black/[0.08]" aria-hidden />
    </div>
  )
}

export {
  Field,
  FieldDescription,
  FieldGroup,
  FieldLabel,
  FieldSeparator,
}
