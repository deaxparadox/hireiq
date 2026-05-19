'use client';

import React from 'react';
import { Briefcase } from 'lucide-react';

export default function EmployerDashboard() {
  return (
    <div className="flex flex-1 flex-col items-center justify-center gap-4 p-8 text-center">
      <div className="flex items-center justify-center w-16 h-16 rounded-full bg-muted">
        <Briefcase size={28} className="text-muted-foreground" />
      </div>
      <h1 className="text-xl font-semibold text-foreground">Employer Dashboard</h1>
      <p className="text-sm text-muted-foreground max-w-xs">
        Your workspace is being set up. Roles, candidate recommendations, and pipeline tools will appear here.
      </p>
    </div>
  );
}
