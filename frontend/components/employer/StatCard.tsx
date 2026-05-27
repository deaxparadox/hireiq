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
    <div className="flex items-start justify-between p-5 bg-card rounded-lg border border-border-light hover:border-primary/30 transition-colors">
      <div>
        <p className="text-xs font-medium text-muted-foreground uppercase tracking-wide mb-1">{label}</p>
        <p className="text-2xl font-semibold text-foreground">{value}</p>
      </div>
      <div className="text-muted-foreground mt-0.5">{icon}</div>
    </div>
  );
  return href ? <Link href={href} className="block">{inner}</Link> : inner;
}
