import React from 'react';
import Link from 'next/link';
import { AlertCircle, CheckCircle2, ChevronRight, Clock, XCircle } from 'lucide-react';
import { Badge } from '@/components/ui/badge';

export interface EmployerRole {
  id: string;
  title: string;
  status: 'draft' | 'active' | 'filled' | 'closed';
  intake_branch: string | null;
  enriched_jd: {
    required_skills: string[];
    seniority_level: string;
    location: string;
    remote_policy: string;
  } | null;
}

const STATUS_CONFIG = {
  draft:  { label: 'Draft',  icon: Clock,         className: 'bg-muted text-muted-foreground' },
  active: { label: 'Active', icon: CheckCircle2,   className: 'bg-green-100 text-green-700 border border-green-200' },
  filled: { label: 'Filled', icon: CheckCircle2,   className: 'bg-blue-100 text-blue-700 border border-blue-200' },
  closed: { label: 'Closed', icon: XCircle,        className: 'bg-muted text-muted-foreground' },
};

export default function RoleCard({ role }: { role: EmployerRole }) {
  const status = STATUS_CONFIG[role.status];
  const StatusIcon = status.icon;

  return (
    <Link
      href={`/employer/roles/${role.id}`}
      className="group block bg-card border border-border rounded-xl p-5 hover:border-primary hover:-translate-y-0.5 transition-all duration-200 [box-shadow:0_4px_18px_var(--color-panel-shadow-soft)] hover:[box-shadow:0_14px_34px_var(--color-accent-shadow-soft)]"
    >
      <div className="flex items-start justify-between gap-3">
        <div className="flex flex-col gap-1 min-w-0">
          <h3 className="font-medium text-foreground truncate">{role.title}</h3>

          {role.enriched_jd ? (
            <div className="flex flex-wrap gap-1.5 mt-1">
              <span className="text-xs text-muted-foreground">{role.enriched_jd.seniority_level}</span>
              <span className="text-xs text-muted-foreground">·</span>
              <span className="text-xs text-muted-foreground">{role.enriched_jd.location}</span>
              <span className="text-xs text-muted-foreground">·</span>
              <span className="text-xs text-muted-foreground capitalize">{role.enriched_jd.remote_policy}</span>
            </div>
          ) : (
            <div className="flex items-center gap-1.5 mt-1">
              <AlertCircle size={12} className="text-amber-500 shrink-0" />
              <span className="text-xs text-amber-600">Intake needed — talk to Arika to define this role</span>
            </div>
          )}

          {role.enriched_jd?.required_skills?.length ? (
            <div className="flex flex-wrap gap-1 mt-2">
              {role.enriched_jd.required_skills.slice(0, 4).map((s) => (
                <Badge key={s} variant="secondary" className="text-xs">{s}</Badge>
              ))}
              {role.enriched_jd.required_skills.length > 4 && (
                <Badge variant="secondary" className="text-xs">
                  +{role.enriched_jd.required_skills.length - 4}
                </Badge>
              )}
            </div>
          ) : null}
        </div>

        <div className="flex items-center gap-1.5 shrink-0">
          <span className={`inline-flex items-center gap-1 text-xs font-medium px-2 py-1 rounded-full ${status.className}`}>
            <StatusIcon size={11} />
            {status.label}
          </span>
          <ChevronRight size={16} className="opacity-0 group-hover:opacity-100 transition-opacity text-muted-foreground" />
        </div>
      </div>
    </Link>
  );
}
