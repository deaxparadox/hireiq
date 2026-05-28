'use client';

import React, { useState } from 'react';
import { useRouter } from 'next/navigation';
import Link from 'next/link';
import Image from 'next/image';
import { ArrowLeft, FileText } from 'lucide-react';
import { apiClient } from '@/lib/apiClient';
import { Button } from '@/components/ui/button';
import { Input } from '@/components/ui/input';
import { Label } from '@/components/ui/label';
import { debugError } from '@/lib/debugLog';

interface EmployerRole {
  id: string;
  title: string;
  status: string;
}

export default function NewRolePage() {
  const router = useRouter();
  const [title, setTitle] = useState('');
  const [creating, setCreating] = useState(false);
  const [error, setError] = useState<string | null>(null);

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
      router.push(`/employer/roles/${role.id}`);
    } catch (e) {
      debugError('role create', e);
      setError('Could not create role. Please try again.');
    } finally {
      setCreating(false);
    }
  };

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

        {/* Start with Arika */}
        <div className="bg-card border border-border rounded-xl p-5 flex flex-col gap-4">
          <div className="flex items-start gap-4">
            <div className="h-12 w-12 rounded-full overflow-hidden border border-border shrink-0">
              <Image src="/akira.png" alt="Arika" width={48} height={48} className="object-cover" />
            </div>
            <div className="flex-1 min-w-0">
              <p className="text-sm font-semibold text-foreground">Start with Arika ✦</p>
              <p className="text-xs text-muted-foreground mt-0.5">
                Our AI hiring partner will guide you through a few questions to build a high-quality role brief.
              </p>
            </div>
          </div>
          <Button
            onClick={() => handleCreate(true)}
            disabled={creating || !title.trim()}
            className="w-full"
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

        {/* Manual start */}
        <button
          onClick={() => handleCreate(false)}
          disabled={creating || !title.trim()}
          className="flex items-center gap-3 p-4 rounded-xl border border-border bg-card hover:border-primary/40 transition-colors text-left disabled:opacity-50 disabled:cursor-not-allowed"
        >
          <div className="flex items-center justify-center w-9 h-9 rounded-lg bg-muted shrink-0">
            <FileText size={18} className="text-muted-foreground" />
          </div>
          <div>
            <p className="text-sm font-medium text-foreground">Start from a template</p>
            <p className="text-xs text-muted-foreground mt-0.5">Create the role manually and fill in requirements yourself.</p>
          </div>
        </button>
      </div>
    </div>
  );
}
