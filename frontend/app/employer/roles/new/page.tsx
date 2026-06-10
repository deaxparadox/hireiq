'use client';

import React, { useState } from 'react';
import { useRouter } from 'next/navigation';
import Link from 'next/link';
import Image from 'next/image';
import { ArrowLeft, ChevronDown, ChevronUp, FileText, Sparkles, LayoutTemplate } from 'lucide-react';
import { apiClient } from '@/lib/apiClient';
import { Button } from '@/components/ui/button';
import { Input } from '@/components/ui/input';
import { Label } from '@/components/ui/label';
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from '@/components/ui/select';
import { Textarea } from '@/components/ui/textarea';
import { debugError } from '@/lib/debugLog';

interface EmployerRole {
  id: string;
  title: string;
  status: string;
}

interface HiringBrief {
  hiring_reason?: string;
  employment_type?: string;
  priority?: string;
  target_start_date?: string;
  salary_band?: string;
  hiring_urgency_note?: string;
}

export default function NewRolePage() {
  const router = useRouter();
  const [title, setTitle] = useState('');
  const [creating, setCreating] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [briefOpen, setBriefOpen] = useState(false);
  const [brief, setBrief] = useState<HiringBrief>({});
  const [jdOpen, setJdOpen] = useState(false);
  const [rawJd, setRawJd] = useState('');
  const [extracting, setExtracting] = useState(false);

  const briefFilled = Object.values(brief).some((v) => v && v.trim());

  const handleCreate = async (withArika: boolean) => {
    if (!title.trim()) {
      setError('Please enter a role title.');
      return;
    }
    setError(null);
    setCreating(true);
    try {
      const role = await apiClient<EmployerRole>('/api/employer/roles', {
        method: 'POST',
        body: JSON.stringify({ title: title.trim() }),
      });
      if (briefFilled) {
        await apiClient(`/api/employer/roles/${role.id}/brief`, {
          method: 'PATCH',
          body: JSON.stringify(brief),
        }).catch((e) => debugError('brief save failed', e));
      }
      router.push(`/employer/roles/${role.id}`);
    } catch (e) {
      debugError('role create', e);
      setError('Could not create role. Please try again.');
    } finally {
      setCreating(false);
    }
  };

  const handleCreateFromJD = async () => {
    if (!rawJd.trim()) { setError('Please paste your job description.'); return; }
    setError(null);
    setCreating(true);
    try {
      const role = await apiClient<EmployerRole>('/api/employer/roles/from-jd', {
        method: 'POST',
        body: JSON.stringify({ title: title.trim(), raw_jd: rawJd.trim() }),
      });
      if (briefFilled) {
        await apiClient(`/api/employer/roles/${role.id}/brief`, {
          method: 'PATCH',
          body: JSON.stringify(brief),
        }).catch((e) => debugError('brief save failed', e));
      }
      router.push(`/employer/roles/${role.id}`);
    } catch (e) {
      debugError('create from JD failed', e);
      setError('Could not create role. Please try again.');
    } finally {
      setCreating(false);
    }
  };

  const handleExtractAndActivate = async () => {
    if (!rawJd.trim()) { setError('Please paste your job description.'); return; }
    setError(null);
    setExtracting(true);
    try {
      const role = await apiClient<EmployerRole>('/api/employer/roles/from-jd', {
        method: 'POST',
        body: JSON.stringify({ title: title.trim(), raw_jd: rawJd.trim() }),
      });
      if (briefFilled) {
        await apiClient(`/api/employer/roles/${role.id}/brief`, {
          method: 'PATCH',
          body: JSON.stringify(brief),
        }).catch((e) => debugError('brief save failed', e));
      }
      // Auto-extract enriched_jd from the raw JD text
      await apiClient(`/api/employer/roles/${role.id}/extract-jd`, { method: 'POST' });
      router.push(`/employer/roles/${role.id}`);
    } catch (e) {
      debugError('extract and activate failed', e);
      setError('Could not extract role details. Please try again.');
    } finally {
      setExtracting(false);
    }
  };

  const setBriefField = (field: keyof HiringBrief, value: string) =>
    setBrief((prev) => ({ ...prev, [field]: value }));

  return (
    <div className="flex flex-col flex-1 p-6 w-full h-full overflow-y-auto">

      {/* Back */}
      <Link
        href="/employer/roles"
        className="inline-flex items-center gap-2 text-sm text-muted-foreground hover:text-foreground transition-colors mb-8 w-fit"
      >
        <ArrowLeft size={16} />
        Roles
      </Link>

      <div className="flex flex-col gap-6">
        <div>
          <h1 className="text-2xl font-bold text-foreground">Create a new role</h1>
          <p className="text-sm text-muted-foreground mt-1">
            Start from scratch or let Arika help you build the perfect role brief.
          </p>
        </div>

        {/* Title input */}
        <div className="flex flex-col gap-2">
          <Label htmlFor="role_title">Role title</Label>
          <Input
            id="role_title"
            value={title}
            onChange={(e) => setTitle(e.target.value)}
            placeholder="e.g. Senior Product Manager"
            disabled={creating}
            onKeyDown={(e) => { if (e.key === 'Enter') handleCreate(false); }}
            autoFocus
          />
          {error && <p className="text-sm text-destructive">{error}</p>}
        </div>

        {/* Optional hiring context */}
        <div className="border border-border rounded-xl overflow-hidden">
          <button
            type="button"
            onClick={() => setBriefOpen((v) => !v)}
            className="w-full flex items-center justify-between px-4 py-3 text-sm text-muted-foreground hover:text-foreground hover:bg-muted/20 transition-colors"
          >
            <span className="font-medium">
              Add hiring context{briefFilled ? ' ✓' : ' (optional)'}
            </span>
            {briefOpen ? <ChevronUp size={16} /> : <ChevronDown size={16} />}
          </button>

          {briefOpen && (
            <div className="px-4 pb-5 pt-1 flex flex-col gap-4 border-t border-border bg-muted/5">
              <p className="text-xs text-muted-foreground">
                Helps Arika ask smarter questions. All fields optional — skip what doesn't apply.
              </p>

              <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
                <div className="flex flex-col gap-1.5">
                  <Label className="text-xs">Why are you hiring?</Label>
                  <Select onValueChange={(v) => setBriefField('hiring_reason', v)}>
                    <SelectTrigger className="h-9 text-sm">
                      <SelectValue placeholder="Select reason" />
                    </SelectTrigger>
                    <SelectContent>
                      <SelectItem value="new_headcount">New headcount</SelectItem>
                      <SelectItem value="backfill">Backfill</SelectItem>
                      <SelectItem value="contractor_conversion">Contractor conversion</SelectItem>
                      <SelectItem value="team_expansion">Team expansion</SelectItem>
                    </SelectContent>
                  </Select>
                </div>

                <div className="flex flex-col gap-1.5">
                  <Label className="text-xs">Employment type</Label>
                  <Select onValueChange={(v) => setBriefField('employment_type', v)}>
                    <SelectTrigger className="h-9 text-sm">
                      <SelectValue placeholder="Select type" />
                    </SelectTrigger>
                    <SelectContent>
                      <SelectItem value="permanent">Permanent</SelectItem>
                      <SelectItem value="contract">Contract</SelectItem>
                      <SelectItem value="contract_to_hire">Contract to hire</SelectItem>
                    </SelectContent>
                  </Select>
                </div>

                <div className="flex flex-col gap-1.5">
                  <Label className="text-xs">Priority</Label>
                  <Select onValueChange={(v) => setBriefField('priority', v)}>
                    <SelectTrigger className="h-9 text-sm">
                      <SelectValue placeholder="Select priority" />
                    </SelectTrigger>
                    <SelectContent>
                      <SelectItem value="critical">Critical — blocking projects</SelectItem>
                      <SelectItem value="high">High — next quarter</SelectItem>
                      <SelectItem value="normal">Normal — pipeline building</SelectItem>
                    </SelectContent>
                  </Select>
                </div>

                <div className="flex flex-col gap-1.5">
                  <Label htmlFor="salary_band" className="text-xs">Salary band</Label>
                  <Input
                    id="salary_band"
                    placeholder="e.g. EUR 70–90K"
                    className="h-9 text-sm"
                    onChange={(e) => setBriefField('salary_band', e.target.value)}
                  />
                </div>

                <div className="flex flex-col gap-1.5">
                  <Label htmlFor="target_start" className="text-xs">Target start date</Label>
                  <Input
                    id="target_start"
                    type="date"
                    className="h-9 text-sm"
                    onChange={(e) => setBriefField('target_start_date', e.target.value)}
                  />
                </div>
              </div>

              <div className="flex flex-col gap-1.5">
                <Label htmlFor="urgency_note" className="text-xs">Urgency note (optional)</Label>
                <Textarea
                  id="urgency_note"
                  placeholder='e.g. "Lost 2 engineers last month, team is at 60% capacity"'
                  className="text-sm resize-none"
                  rows={2}
                  onChange={(e) => setBriefField('hiring_urgency_note', e.target.value)}
                />
              </div>
            </div>
          )}
        </div>

        {/* Path A — I have a JD */}
        <div className="border border-border rounded-xl overflow-hidden">
          <button
            type="button"
            onClick={() => setJdOpen((v) => !v)}
            className="w-full flex items-center gap-3 px-5 py-4 text-left hover:bg-muted/20 transition-colors"
          >
            <div className="flex items-center justify-center w-9 h-9 rounded-lg bg-muted shrink-0">
              <FileText size={18} className="text-muted-foreground" />
            </div>
            <div className="flex-1 min-w-0">
              <p className="text-sm font-medium text-foreground">I have a JD</p>
              <p className="text-xs text-muted-foreground mt-0.5">Paste an existing job description — Arika will fill the gaps</p>
            </div>
            {jdOpen ? <ChevronUp size={16} className="text-muted-foreground shrink-0" /> : <ChevronDown size={16} className="text-muted-foreground shrink-0" />}
          </button>

          {jdOpen && (
            <div className="px-5 pb-5 pt-1 flex flex-col gap-3 border-t border-border bg-muted/5">
              <Textarea
                placeholder="Paste your job description here…"
                className="text-sm resize-none min-h-[160px]"
                value={rawJd}
                onChange={(e) => setRawJd(e.target.value)}
                disabled={creating}
              />
              <div className="flex items-center gap-3 flex-wrap">
                <Button
                  onClick={handleExtractAndActivate}
                  disabled={extracting || creating || !rawJd.trim()}
                  className="gap-1.5"
                >
                  <Sparkles size={14} />
                  {extracting ? 'Extracting… (~10s)' : 'Extract & activate'}
                </Button>
                <button
                  onClick={handleCreateFromJD}
                  disabled={creating || extracting || !rawJd.trim()}
                  className="text-sm text-muted-foreground hover:text-foreground transition-colors disabled:opacity-50"
                >
                  {creating ? 'Creating…' : "Just create, I'll talk to Arika →"}
                </button>
              </div>
              <p className="text-xs text-muted-foreground">
                Extract & activate uses AI to fill the role brief automatically (~10s). No voice session needed.
              </p>
            </div>
          )}
        </div>

        {/* Path B — Help me figure it out (Arika) */}
        <div className="bg-primary/5 border border-primary/20 rounded-2xl p-7 flex flex-col items-center gap-5 text-center">
          <div className="h-20 w-20 rounded-full overflow-hidden border-2 border-primary/20 ring-4 ring-primary/10 shadow-md shrink-0">
            <Image src="/akira.png" alt="Arika" width={80} height={80} className="object-cover" />
          </div>
          <div className="flex flex-col gap-1">
            <p className="text-base font-semibold text-foreground">Help me figure it out ✦</p>
            <p className="text-sm text-muted-foreground max-w-xs">
              Talk to Arika — she'll guide you through a few questions to build a high-quality role brief.
            </p>
          </div>
          <Button
            onClick={() => handleCreate(true)}
            disabled={creating || !title.trim()}
            className="px-8"
          >
            {creating ? 'Creating…' : 'Start with Arika'}
          </Button>
        </div>

        {/* Divider */}
        <div className="flex items-center gap-3">
          <div className="flex-1 h-px bg-border" />
          <span className="text-xs text-muted-foreground">or</span>
          <div className="flex-1 h-px bg-border" />
        </div>

        {/* Path C — Use a template */}
        <button
          onClick={() => handleCreate(false)}
          disabled={creating || !title.trim()}
          className="flex items-center gap-3 p-4 rounded-xl border border-border bg-card hover:border-primary/40 transition-colors text-left disabled:opacity-50 disabled:cursor-not-allowed"
        >
          <div className="flex items-center justify-center w-9 h-9 rounded-lg bg-muted shrink-0">
            <LayoutTemplate size={18} className="text-muted-foreground" />
          </div>
          <div>
            <p className="text-sm font-medium text-foreground">Use a template</p>
            <p className="text-xs text-muted-foreground mt-0.5">Start from a pre-built role — customise to your needs.</p>
          </div>
        </button>
      </div>
    </div>
  );
}
