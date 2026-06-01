'use client';

import React, { useEffect, useState } from 'react';
import { ShieldCheck, AlertCircle, UserPlus, Building2, Bell } from 'lucide-react';
import { apiClient } from '@/lib/apiClient';
import { debugError } from '@/lib/debugLog';
import { Tabs, TabsContent, TabsList, TabsTrigger } from '@/components/ui/tabs';
import { Button } from '@/components/ui/button';
import { Input } from '@/components/ui/input';
import { Label } from '@/components/ui/label';
import { Badge } from '@/components/ui/badge';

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

type NotifPrefs = Record<string, { email: boolean; in_app: boolean }>;

const NOTIF_EVENT_LABELS: Record<string, { label: string; description: string }> = {
  candidate_accepted:  { label: 'Candidate accepted',  description: 'A candidate consented to your introduction.' },
  candidate_declined:  { label: 'Candidate declined',  description: 'A candidate declined your introduction.' },
  pipeline_stale:      { label: 'Pipeline stale',      description: 'Candidates have not moved stage in 14+ days.' },
  role_matches_ready:  { label: 'New matches ready',   description: 'Fresh candidates matched for one of your roles.' },
};

interface TeamMember {
  id: string;
  user_id: string;
  email?: string;
  role: 'owner' | 'admin' | 'member';
}

const ROLE_BADGE: Record<string, string> = {
  owner:  'bg-primary/10 text-primary',
  admin:  'bg-blue-100 text-blue-700',
  member: 'bg-muted text-muted-foreground',
};

function getInitials(name: string): string {
  return name.slice(0, 2).toUpperCase();
}

export default function SettingsPage() {
  const [org, setOrg] = useState<OrgProfile>({});
  const [team, setTeam] = useState<TeamMember[]>([]);
  const [loading, setLoading] = useState(true);
  const [editing, setEditing] = useState(false);
  const [draft, setDraft] = useState<OrgProfile>({});
  const [saving, setSaving] = useState(false);
  const [saved, setSaved] = useState(false);
  const [saveError, setSaveError] = useState<string | null>(null);
  const [inviteEmail, setInviteEmail] = useState('');
  const [showInviteForm, setShowInviteForm] = useState(false);
  const [inviting, setInviting] = useState(false);
  const [inviteMsg, setInviteMsg] = useState<string | null>(null);
  const [notifPrefs, setNotifPrefs] = useState<NotifPrefs>({});
  const [savingNotif, setSavingNotif] = useState<string | null>(null);

  useEffect(() => {
    async function load() {
      try {
        const [orgData, teamData, notifData] = await Promise.all([
          apiClient<OrgProfile>('/api/employer/org/profile'),
          apiClient<TeamMember[]>('/api/employer/team').catch(() => []),
          apiClient<NotifPrefs>('/api/employer/notification-preferences').catch(() => ({})),
        ]);
        setOrg(orgData);
        setDraft(orgData);
        setTeam(Array.isArray(teamData) ? teamData as TeamMember[] : []);
        setNotifPrefs(notifData ?? {});
      } catch (e) {
        debugError('Settings: load failed', e);
      } finally {
        setLoading(false);
      }
    }
    load();
  }, []);

  async function save() {
    setSaving(true);
    setSaveError(null);
    try {
      const updated = await apiClient<OrgProfile>('/api/employer/org/profile', {
        method: 'PUT',
        body: JSON.stringify({
          name: draft.name,
          domain: draft.domain,
          industry: draft.industry,
          company_size: draft.company_size,
          website: draft.website,
          location: draft.location,
          contact_email: draft.contact_email,
        }),
      });
      setOrg(updated);
      setDraft(updated);
      setEditing(false);
      setSaved(true);
      setTimeout(() => setSaved(false), 2500);
    } catch (e) {
      setSaveError('Failed to save. Please try again.');
      debugError('Settings: save failed', e);
    } finally {
      setSaving(false);
    }
  }

  async function sendInvite(e: React.FormEvent) {
    e.preventDefault();
    if (!inviteEmail.trim()) return;
    setInviting(true);
    setInviteMsg(null);
    try {
      await apiClient('/api/employer/team/invite', {
        method: 'POST',
        body: JSON.stringify({ email: inviteEmail.trim(), role: 'member' }),
      });
      setInviteMsg(`Invite sent to ${inviteEmail.trim()}`);
      setInviteEmail('');
      setShowInviteForm(false);
    } catch {
      setInviteMsg('Could not send invite. Please try again.');
    } finally {
      setInviting(false);
    }
  }

  async function toggleNotif(event: string, channel: 'email' | 'in_app', value: boolean) {
    const key = `${event}:${channel}`;
    setSavingNotif(key);
    const optimistic = { ...notifPrefs, [event]: { ...(notifPrefs[event] ?? { email: true, in_app: true }), [channel]: value } };
    setNotifPrefs(optimistic);
    try {
      await apiClient('/api/employer/notification-preferences', {
        method: 'PATCH',
        body: JSON.stringify({ [event]: { [channel]: value } }),
      });
    } catch (e) {
      setNotifPrefs(notifPrefs); // revert on error
      debugError('Settings: notif pref save failed', e);
    } finally {
      setSavingNotif(null);
    }
  }

  if (loading) {
    return (
      <div className="flex flex-1 items-center justify-center p-8">
        <div className="auth-spinner w-6 h-6" />
      </div>
    );
  }

  const isVerified = org.verification_status === 'verified';
  const orgInitials = getInitials(org.name ?? 'OR');

  return (
    <div className="flex flex-col gap-6 p-6 w-full h-full overflow-y-auto">
      <h1 className="text-lg font-semibold text-foreground">Settings</h1>

      <Tabs defaultValue="organization" className="w-full">
        <TabsList className="mb-6">
          <TabsTrigger value="organization">Organization</TabsTrigger>
          <TabsTrigger value="team">Team</TabsTrigger>
          <TabsTrigger value="notifications">Notifications</TabsTrigger>
          <TabsTrigger value="verification">Verification</TabsTrigger>
        </TabsList>

        {/* ── Organization tab ── */}
        <TabsContent value="organization" className="flex flex-col gap-5">
          {/* Org identity */}
          <div className="bg-card border border-border rounded-xl p-5 flex items-center gap-4">
            <div className="flex items-center justify-center w-14 h-14 rounded-xl bg-primary/10 text-primary text-lg font-bold shrink-0">
              {orgInitials}
            </div>
            <div className="flex-1 min-w-0">
              <p className="font-semibold text-foreground">{org.name || '—'}</p>
              {org.domain && <p className="text-sm text-muted-foreground">{org.domain}</p>}
              {org.location && <p className="text-xs text-muted-foreground mt-0.5">{org.location}</p>}
            </div>
            {!editing && (
              <Button variant="outline" size="sm" onClick={() => { setEditing(true); setDraft(org); }}>
                Edit
              </Button>
            )}
          </div>

          {/* Edit form */}
          {editing && (
            <div className="bg-card border border-border rounded-xl p-5 flex flex-col gap-4">
              <h2 className="text-sm font-semibold text-foreground">Edit organisation</h2>
              {([
                ['Organisation name', 'name'],
                ['Domain', 'domain'],
                ['Industry', 'industry'],
                ['Company size', 'company_size'],
                ['Website', 'website'],
                ['Location', 'location'],
                ['Contact email', 'contact_email'],
              ] as [string, keyof OrgProfile][]).map(([label, key]) => (
                <div key={key} className="flex flex-col gap-1.5">
                  <Label htmlFor={key}>{label}</Label>
                  <Input
                    id={key}
                    value={(draft[key] as string) ?? ''}
                    onChange={(e) => setDraft((p) => ({ ...p, [key]: e.target.value }))}
                  />
                </div>
              ))}
              {saveError && <p className="text-xs text-destructive">{saveError}</p>}
              <div className="flex items-center gap-3 pt-1">
                <Button onClick={save} disabled={saving} size="sm">
                  {saving ? 'Saving…' : 'Save changes'}
                </Button>
                <Button variant="ghost" size="sm" onClick={() => { setEditing(false); setDraft(org); }}>
                  Cancel
                </Button>
                {saved && <span className="text-xs text-green-600">✓ Saved</span>}
              </div>
            </div>
          )}
        </TabsContent>

        {/* ── Team tab ── */}
        <TabsContent value="team" className="flex flex-col gap-4">
          <div className="flex items-center justify-between">
            <div>
              <h2 className="text-sm font-semibold text-foreground">Teammates</h2>
              <p className="text-xs text-muted-foreground mt-0.5">{team.length} member{team.length !== 1 ? 's' : ''}</p>
            </div>
            <Button size="sm" onClick={() => setShowInviteForm((v) => !v)} className="gap-1.5">
              <UserPlus size={14} />
              Invite teammate
            </Button>
          </div>

          {showInviteForm && (
            <form onSubmit={sendInvite} className="flex gap-2">
              <Input
                autoFocus
                type="email"
                placeholder="colleague@company.com"
                value={inviteEmail}
                onChange={(e) => setInviteEmail(e.target.value)}
                disabled={inviting}
                className="flex-1"
              />
              <Button type="submit" size="sm" disabled={inviting || !inviteEmail.trim()}>
                {inviting ? 'Sending…' : 'Send invite'}
              </Button>
              <Button type="button" variant="ghost" size="sm" onClick={() => setShowInviteForm(false)}>
                Cancel
              </Button>
            </form>
          )}

          {inviteMsg && (
            <p className={`text-xs ${inviteMsg.startsWith('Could') ? 'text-destructive' : 'text-green-600'}`}>
              {inviteMsg}
            </p>
          )}

          <div className="bg-card border border-border rounded-xl overflow-hidden">
            {team.length === 0 ? (
              <div className="flex flex-col items-center gap-2 py-10 text-center">
                <Building2 size={24} className="text-muted-foreground" />
                <p className="text-sm text-muted-foreground">No teammates yet. Invite someone to get started.</p>
              </div>
            ) : (
              <ul className="divide-y divide-border">
                {team.map((member) => {
                  const email = member.email ?? 'Unknown';
                  const initial = email[0]?.toUpperCase() ?? '?';
                  return (
                    <li key={member.id} className="flex items-center gap-3 px-5 py-3.5">
                      <div className="flex items-center justify-center w-8 h-8 rounded-full bg-muted text-sm font-semibold text-muted-foreground shrink-0">
                        {initial}
                      </div>
                      <span className="text-sm text-foreground flex-1 min-w-0 truncate">{email}</span>
                      <Badge className={`text-xs capitalize ${ROLE_BADGE[member.role] ?? ROLE_BADGE.member}`}>
                        {member.role}
                      </Badge>
                    </li>
                  );
                })}
              </ul>
            )}
          </div>
        </TabsContent>

        {/* ── Notifications tab ── */}
        <TabsContent value="notifications" className="flex flex-col gap-4">
          <div>
            <h2 className="text-sm font-semibold text-foreground flex items-center gap-2">
              <Bell size={15} className="text-muted-foreground" />
              Notification preferences
            </h2>
            <p className="text-xs text-muted-foreground mt-1">
              Choose how you want to be notified for each event.
            </p>
          </div>

          <div className="bg-card border border-border rounded-xl overflow-hidden">
            <table className="w-full">
              <thead>
                <tr className="border-b border-border bg-muted/30">
                  <th className="text-left text-xs font-medium text-muted-foreground uppercase tracking-wide py-3 px-5">Event</th>
                  <th className="text-center text-xs font-medium text-muted-foreground uppercase tracking-wide py-3 px-5 w-24">Email</th>
                  <th className="text-center text-xs font-medium text-muted-foreground uppercase tracking-wide py-3 px-5 w-24">In-app</th>
                </tr>
              </thead>
              <tbody>
                {Object.entries(NOTIF_EVENT_LABELS).map(([event, { label, description }], idx, arr) => {
                  const prefs = notifPrefs[event] ?? { email: true, in_app: true };
                  return (
                    <tr key={event} className={idx < arr.length - 1 ? 'border-b border-border' : ''}>
                      <td className="py-4 px-5">
                        <p className="text-sm font-medium text-foreground">{label}</p>
                        <p className="text-xs text-muted-foreground mt-0.5">{description}</p>
                      </td>
                      {(['email', 'in_app'] as const).map((channel) => (
                        <td key={channel} className="py-4 px-5 text-center">
                          <input
                            type="checkbox"
                            checked={prefs[channel]}
                            disabled={savingNotif === `${event}:${channel}`}
                            onChange={(e) => toggleNotif(event, channel, e.target.checked)}
                            className="w-4 h-4 accent-primary cursor-pointer disabled:cursor-wait"
                          />
                        </td>
                      ))}
                    </tr>
                  );
                })}
              </tbody>
            </table>
          </div>
        </TabsContent>

        {/* ── Verification tab ── */}
        <TabsContent value="verification">
          <div className="bg-card border border-border rounded-xl p-5 flex items-start gap-4">
            {isVerified ? (
              <>
                <ShieldCheck size={22} className="text-green-600 shrink-0 mt-0.5" />
                <div className="flex-1">
                  <p className="font-semibold text-foreground">Your organization is verified.</p>
                  <p className="text-sm text-muted-foreground mt-1">
                    All employer features are unlocked. Candidates can be introduced to your roles.
                  </p>
                </div>
                <Button variant="outline" size="sm" disabled>Manage</Button>
              </>
            ) : (
              <>
                <AlertCircle size={22} className="text-amber-500 shrink-0 mt-0.5" />
                <div className="flex-1">
                  <p className="font-semibold text-foreground">Verification pending</p>
                  <p className="text-sm text-muted-foreground mt-1">
                    Candidate introductions are locked until your account is verified.
                    Contact us to complete verification.
                  </p>
                  <a
                    href="mailto:hello@trajectry.com"
                    className="inline-block mt-3 text-sm text-primary hover:underline font-medium"
                  >
                    Contact us →
                  </a>
                </div>
              </>
            )}
          </div>
        </TabsContent>
      </Tabs>
    </div>
  );
}
