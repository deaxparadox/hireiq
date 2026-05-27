import React from 'react';
import Link from 'next/link';

interface StatCardProps {
  label: string;
  value: number;
  icon: React.ReactNode;
  href?: string;
}

export default function StatCard({ label, value, icon, href }: StatCardProps) {
  const inner = (
    <div className="flex items-start justify-between p-5 bg-card rounded-lg border border-border-light hover:border-primary hover:-translate-y-0.5 transition-all duration-200 [box-shadow:0_4px_18px_var(--color-panel-shadow-soft)] hover:[box-shadow:0_14px_34px_var(--color-accent-shadow-soft)]">
      <div>
        <p className="text-xs font-medium text-muted-foreground uppercase tracking-wide mb-1">{label}</p>
        <p className="text-2xl font-semibold text-foreground">{value}</p>
      </div>
      <div className="w-9 h-9 rounded-lg bg-muted/60 flex items-center justify-center text-muted-foreground">{icon}</div>
    </div>
  );
  return href ? <Link href={href} className="block">{inner}</Link> : inner;
}
