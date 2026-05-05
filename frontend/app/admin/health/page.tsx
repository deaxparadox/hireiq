"use client";

import React, { useEffect, useState } from 'react';
import { Activity, AlertTriangle, Database, RefreshCw, Shield } from 'lucide-react';
import { useApiQuery } from '@/hooks/useApiQuery';
import { useAuth } from '@/hooks/useAuth';
import { Button } from '@/components/ui/button';

interface HealthAnalytics {
  system: {
    debug_mode: boolean;
    database_configured: boolean;
  };
}

export default function AdminHealthPage() {
  const { session, loading: authLoading } = useAuth();
  const [analytics, setAnalytics] = useState<HealthAnalytics | null>(null);
  const [error, setError] = useState<string | null>(null);
  const {
    data: analyticsResponse,
    error: analyticsError,
    isLoading,
    isValidating,
    mutate,
  } = useApiQuery<{ analytics: HealthAnalytics }>(
    !authLoading && session?.access_token ? '/admin/analytics' : null,
  );
  const loading = isLoading || isValidating;

  const fetchHealth = async () => {
    if (!session?.access_token) return;

    setError(null);

    try {
      const data = await mutate();
      if (data) {
        setAnalytics(data.analytics);
      }
    } catch (err) {
      setError('Failed to connect to server');
    }
  };

  useEffect(() => {
    if (analyticsResponse) {
      setAnalytics(analyticsResponse.analytics);
    }
  }, [analyticsResponse]);

  useEffect(() => {
    if (analyticsError) {
      setError('Failed to connect to server');
    }
  }, [analyticsError]);

  const databaseOnline = Boolean(analytics?.system.database_configured);
  const productionMode = analytics ? !analytics.system.debug_mode : false;

  return (
    <div className="flex-1 bg-[linear-gradient(180deg,hsl(var(--muted))_0%,hsl(var(--card))_300px)]">
      <main className="mx-auto w-full max-w-full px-6 py-8 lg:px-10">
        {error && (
          <div className="mb-8 flex items-center gap-3 rounded-sm border border-red-200 bg-red-50 p-4 shadow-sm">
            <AlertTriangle className="h-5 w-5 text-red-600" />
            <span className="text-sm text-red-800">{error}</span>
          </div>
        )}

        <section className="rounded-sm border border-border bg-card shadow-sm">
          <div className="border-b border-border p-6">
            <div className="flex items-center gap-3">
              <div className="flex h-10 w-10 items-center justify-center rounded-full border border-border bg-muted/60 text-primary">
                <Activity className="h-5 w-5" />
              </div>
              <div>
                <p className="text-[12px] font-bold uppercase tracking-[0.16em] text-muted-foreground">
                  Infrastructure
                </p>
                <h2 className="mt-1 text-2xl font-semibold tracking-tight text-foreground">
                  System checks
                </h2>
              </div>
            </div>
          </div>

          {loading ? (
            <div className="p-12 text-center text-muted-foreground">
              <RefreshCw className="mx-auto mb-3 h-8 w-8 animate-spin text-primary" />
              <div className="text-sm font-medium">Syncing health status...</div>
            </div>
          ) : (
            <div className="divide-y divide-border">
              <div className="grid gap-4 p-6 md:grid-cols-[1fr_auto_auto] md:items-center">
                <div className="flex items-center gap-3">
                  <div className="flex h-9 w-9 items-center justify-center rounded-full border border-border bg-muted/60">
                    <Database className="h-4 w-4 text-primary" />
                  </div>
                  <div>
                    <p className="text-sm font-semibold text-foreground">Database Link</p>
                    <p className="mt-1 text-xs text-muted-foreground">
                      {databaseOnline ? 'Operational' : 'Disconnected'}
                    </p>
                  </div>
                </div>
                <span className={`w-fit rounded-full border px-3 py-1 text-[10px] font-bold uppercase tracking-[0.12em] ${databaseOnline ? 'border-green-200 bg-green-50 text-green-700' : 'border-red-200 bg-red-50 text-red-700'}`}>
                  {databaseOnline ? 'Operational' : 'Disconnected'}
                </span>
                <span className={`w-fit rounded-full border px-3 py-1 text-[10px] font-bold uppercase tracking-[0.12em] ${databaseOnline ? 'border-green-200 bg-green-50 text-green-700' : 'border-red-200 bg-red-50 text-red-700'}`}>
                  {databaseOnline ? 'Online' : 'Fault'}
                </span>
              </div>

              <div className="grid gap-4 p-6 md:grid-cols-[1fr_auto_auto] md:items-center">
                <div className="flex items-center gap-3">
                  <div className="flex h-9 w-9 items-center justify-center rounded-full border border-border bg-muted/60">
                    <Shield className="h-4 w-4 text-primary" />
                  </div>
                  <div>
                    <p className="text-sm font-semibold text-foreground">Environment</p>
                    <p className="mt-1 text-xs text-muted-foreground">
                      {productionMode ? 'Production' : 'Debug Mode'}
                    </p>
                  </div>
                </div>
                <span className={`w-fit rounded-full border px-3 py-1 text-[10px] font-bold uppercase tracking-[0.12em] ${productionMode ? 'border-green-200 bg-green-50 text-green-700' : 'border-amber-200 bg-amber-50 text-amber-700'}`}>
                  {productionMode ? 'Production' : 'Debug Mode'}
                </span>
                <span className={`w-fit rounded-full border px-3 py-1 text-[10px] font-bold uppercase tracking-[0.12em] ${productionMode ? 'border-green-200 bg-green-50 text-green-700' : 'border-amber-200 bg-amber-50 text-amber-700'}`}>
                  {productionMode ? 'Secure' : 'Warn'}
                </span>
              </div>
            </div>
          )}
        </section>
      </main>
    </div>
  );
}
