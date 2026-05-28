'use client';

import React, { useEffect, useState } from 'react';
import { apiClient } from '@/lib/apiClient';
import { debugError } from '@/lib/debugLog';

interface OrgProfile {
  id?: string;
  name?: string;
  domain?: string;
  industry?: string;
  company_size?: string;
  website?: string;
  location?: string;
  contact_email?: string;
  verification_status?: string;
}

export default function SettingsPage() {
  const [org, setOrg] = useState<OrgProfile>({});
  const [loading, setLoading] = useState(true);
  const [saving, setSaving] = useState(false);
  const [saved, setSaved] = useState(false);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    apiClient<OrgProfile>('/api/employer/org/profile')
      .then(setOrg)
      .catch((e) => debugError('Settings: load failed', e))
      .finally(() => setLoading(false));
  }, []);

  async function save(e: React.FormEvent) {
    e.preventDefault();
    setSaving(true);
    setError(null);
    try {
      const updated = await apiClient<OrgProfile>('/api/employer/org/profile', {
        method: 'PUT',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          name: org.name,
          domain: org.domain,
          industry: org.industry,
          company_size: org.company_size,
          website: org.website,
          location: org.location,
          contact_email: org.contact_email,
        }),
      });
      setOrg(updated);
      setSaved(true);
      setTimeout(() => setSaved(false), 2500);
    } catch (e: unknown) {
      setError('Failed to save. Please try again.');
      debugError('Settings: save failed', e);
    } finally {
      setSaving(false);
    }
  }

  function field(label: string, key: keyof OrgProfile, type = 'text') {
    return (
      <div className="grid grid-cols-1 gap-1 sm:grid-cols-[220px_minmax(0,1fr)]">
        <label className="text-xs font-medium text-muted-foreground pt-2">{label}</label>
        <input
          type={type}
          value={(org[key] as string) || ''}
          onChange={(e) => setOrg((prev) => ({ ...prev, [key]: e.target.value }))}
          className="bg-card border border-border-light rounded-lg px-3 py-2 text-sm text-foreground focus:outline-none focus:border-primary"
        />
      </div>
    );
  }

  if (loading) {
    return (
      <div className="flex flex-1 items-center justify-center p-8">
        <div className="auth-spinner w-6 h-6" />
      </div>
    );
  }

  return (
    <div className="flex flex-col gap-6 p-6 w-full h-full overflow-y-auto">
      <div>
        <h1 className="text-base font-semibold text-foreground">Settings</h1>
        {org.verification_status && (
          <p className="text-xs text-muted-foreground mt-1">
            Verification status:{' '}
            <span className={
              org.verification_status === 'verified' ? 'text-green-600' :
              org.verification_status === 'flagged' ? 'text-destructive' :
              'text-amber-600'
            }>
              {org.verification_status}
            </span>
          </p>
        )}
      </div>

      <form onSubmit={save} className="flex flex-col gap-4">
        <h2 className="text-sm font-semibold text-foreground">Organisation profile</h2>
        <div className="bg-card border border-border-light rounded-xl p-4 flex flex-col gap-4">
          {field('Organisation name', 'name')}
          {field('Domain', 'domain')}
          {field('Industry', 'industry')}
          {field('Company size', 'company_size')}
          {field('Website', 'website', 'url')}
          {field('Location', 'location')}
          {field('Contact email', 'contact_email', 'email')}
        </div>

        {error && <p className="text-xs text-destructive">{error}</p>}

        <div className="flex items-center gap-3">
          <button
            type="submit"
            disabled={saving}
            className="px-4 py-2 bg-primary text-primary-foreground text-sm font-medium rounded-lg hover:bg-primary/90 transition-colors disabled:opacity-60"
          >
            {saving ? 'Saving…' : 'Save changes'}
          </button>
          {saved && <span className="text-xs text-green-600">✓ Saved</span>}
        </div>
      </form>
    </div>
  );
}
