"use client"

import * as React from "react"
import Link from "next/link"
import { Eye, EyeOff } from "lucide-react"
import { cn } from "@/lib/utils"
import { Spinner } from "@/components/custom-ui/ios-spinner"
import { Button } from "@/components/ui/button"
import {
  Field,
  FieldDescription,
  FieldGroup,
  FieldLabel,
} from "@/components/ui/field"
import { Input } from "@/components/ui/input"

export type LoginFormProps = {
  className?: string
  email: string
  password: string
  showPassword: boolean
  onEmailChange: (value: string) => void
  onPasswordChange: (value: string) => void
  onToggleShowPassword: () => void
  onSubmit: (e: React.FormEvent<HTMLFormElement>) => void
  onOpenForgotPassword: () => void
  isSubmitting: boolean
  formError: string | null
  authError: string | null
  isEmailConfirmed: boolean
  canSubmit?: boolean
  /** Optional eyebrow pill shown above the heading (e.g. "Employer portal"). */
  badge?: string
  heading?: string
  subheading?: string
  emailLabel?: string
  signupPrompt?: string
  signupHref?: string
  signupLabel?: string
}

export function LoginForm({
  className,
  email,
  password,
  showPassword,
  onEmailChange,
  onPasswordChange,
  onToggleShowPassword,
  onSubmit,
  onOpenForgotPassword,
  isSubmitting,
  formError,
  authError,
  isEmailConfirmed,
  canSubmit,
  badge,
  heading = "Welcome back",
  subheading = "Use your Trajectry email and password.",
  emailLabel = "Email",
  signupPrompt = "Don't have an account?",
  signupHref = "/auth/signup",
  signupLabel = "Create profile",
}: LoginFormProps) {
  const allowed =
    canSubmit ??
    !!(email.trim() && password.trim() && !isSubmitting)

  return (
    <div className={cn("w-full flex flex-col gap-6", className)}>
      <div className="auth-card w-full overflow-hidden rounded-[28px] p-0">
        <header className="space-y-1.5 pb-4 pt-7 text-center md:pt-9 px-7 md:px-9">
          {badge && (
            <span className="mb-1 inline-flex items-center rounded-full border border-auth-info-border bg-auth-info-bg px-3 py-1 text-[11px] font-semibold uppercase tracking-wide text-primary">
              {badge}
            </span>
          )}
          <h2 className="font-bold text-xl text-auth-heading md:text-[1.35rem]">
            {heading}
          </h2>
          <p className="text-[15px] font-medium leading-relaxed text-auth-body">
            {subheading}
          </p>
        </header>

        <div className="px-7 pb-7 pt-0 md:px-9 md:pb-9">
          {isEmailConfirmed && (
            <div className="mb-6 rounded-xl border border-emerald-100 bg-emerald-50 p-4 text-center text-sm font-semibold text-emerald-700">
              Email confirmed! Please sign in to continue.
            </div>
          )}

          {authError && (
            <div id="login-auth-error" role="alert" className="auth-error mb-6 text-center">{authError}</div>
          )}

          <form onSubmit={onSubmit}>
            <FieldGroup className="gap-5">
              <Field>
                <FieldLabel htmlFor="login-email">{emailLabel}</FieldLabel>
                <Input
                  id="login-email"
                  type="email"
                  value={email}
                  onChange={(e) => onEmailChange(e.target.value)}
                  placeholder="Enter your email address"
                  autoComplete="email"
                  required
                  aria-invalid={Boolean(authError || formError)}
                  aria-describedby={authError ? 'login-auth-error' : undefined}
                  className="auth-input placeholder:text-muted-foreground"
                />
              </Field>

              <Field>
                <div className="flex items-center gap-2">
                  <FieldLabel htmlFor="login-password" className="flex-1">
                    Password
                  </FieldLabel>
                  <Button
                    type="button"
                    variant="link"
                    className="h-auto shrink-0 p-0 text-[13px] font-bold text-primary"
                    onClick={onOpenForgotPassword}
                  >
                    Forgot password?
                  </Button>
                </div>
                <div className="relative">
                  <Input
                    id="login-password"
                    type={showPassword ? "text" : "password"}
                    value={password}
                    onChange={(e) => onPasswordChange(e.target.value)}
                    placeholder="Enter your password"
                    autoComplete="current-password"
                    required
                    aria-invalid={Boolean(authError || formError)}
                    aria-describedby={authError ? 'login-auth-error' : formError ? 'login-form-error' : undefined}
                    className="auth-input pr-12 placeholder:text-muted-foreground"
                  />
                  <Button
                    type="button"
                    variant="ghost"
                    size="icon"
                    onClick={onToggleShowPassword}
                    className="absolute right-3 top-1/2 h-auto w-auto -translate-y-1/2 cursor-pointer p-2 text-muted-foreground hover:bg-transparent hover:text-secondary-foreground [&_svg]:size-auto"
                    aria-label={showPassword ? "Hide password" : "Show password"}
                  >
                    {showPassword ? <EyeOff size={16} /> : <Eye size={16} />}
                  </Button>
                </div>
              </Field>

              <Field>
                {formError && (
                  <div id="login-form-error" role="alert" className="auth-error mb-4 text-center">{formError}</div>
                )}
                <Button
                  type="submit"
                  disabled={!allowed}
                  className="auth-btn-primary flex items-center justify-center gap-2"
                >
                  {isSubmitting ? <Spinner size="sm" /> : "Sign in"}
                </Button>
                <FieldDescription className="mt-5 text-center text-auth-body">
                  {signupPrompt}{" "}
                  <Link
                    href={signupHref}
                    className="font-bold text-primary hover:underline"
                  >
                    {signupLabel}
                  </Link>
                </FieldDescription>
              </Field>
            </FieldGroup>
          </form>
        </div>
      </div>
    </div>
  )
}
