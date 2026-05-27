'use client';

import React, { useEffect, useState } from 'react';
import { useParams, useSearchParams } from 'next/navigation';
import { CheckCircle, XCircle, Briefcase, MapPin, Laptop } from 'lucide-react';

interface InterestDetails {
  id: string;
  status: string;
  role_title: string;
  role_location: string;
  role_work_mode: string;
  already_responded: boolean;
}

const DECLINE_REASONS = [
  { value: 'compensation_mismatch',      label: 'Compensation doesn\'t match my expectations' },
  { value: 'not_interested_role_type',   label: 'Not interested in this type of role' },
  { value: 'not_actively_looking',       label: 'Not actively looking right now' },
  { value: 'location_doesnt_work',       label: 'Location doesn\'t work for me' },
  { value: 'prefer_not_to_say',          label: 'Prefer not to say' },
];

export default function InterestConsentPage() {
  const params = useParams();
  const searchParams = useSearchParams();
  const token = searchParams.get('token') ?? '';
  const interestId = params?.id as string;

  const [details, setDetails] = useState<InterestDetails | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [responded, setResponded] = useState<'consented' | 'declined' | null>(null);
  const [showDeclineReasons, setShowDeclineReasons] = useState(false);
  const [responding, setResponding] = useState(false);

  const API_BASE = process.env.NEXT_PUBLIC_API_URL || 'http://localhost:8000/apiv1';

  useEffect(() => {
    async function load() {
      try {
        const res = await fetch(
          `${API_BASE}/api/candidate/interest/${interestId}?token=${encodeURIComponent(token)}`
        );
        if (!res.ok) {
          if (res.status === 403) setError('This link is invalid or has expired.');
          else if (res.status === 404) setError('This opportunity was not found.');
          else setError('Something went wrong. Please try again.');
          return;
        }
        const data = await res.json();
        setDetails(data);
      } catch {
        setError('Could not load opportunity. Please check your connection.');
      } finally {
        setLoading(false);
      }
    }
    if (token) load();
    else { setError('Missing token. Please use the link from your email.'); setLoading(false); }
  }, [interestId, token, API_BASE]);

  async function respond(response: 'consented' | 'declined', declineReason?: string) {
    setResponding(true);
    try {
      const res = await fetch(
        `${API_BASE}/api/candidate/interest/${interestId}/respond?token=${encodeURIComponent(token)}`,
        {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify({ response, decline_reason: declineReason || null }),
        }
      );
      if (!res.ok) {
        const err = await res.json().catch(() => ({}));
        setError((err as { detail?: string }).detail || 'Could not save your response. Please try again.');
        return;
      }
      setResponded(response);
    } catch {
      setError('Could not save your response. Please check your connection.');
    } finally {
      setResponding(false);
    }
  }

  if (loading) {
    return (
      <div className="min-h-screen flex items-center justify-center bg-background">
        <div className="auth-spinner w-6 h-6" />
      </div>
    );
  }

  if (error) {
    return (
      <div className="min-h-screen flex flex-col items-center justify-center bg-background p-6 text-center">
        <XCircle size={40} className="text-destructive mb-4" />
        <p className="text-foreground font-medium mb-1">Something went wrong</p>
        <p className="text-sm text-muted-foreground max-w-xs">{error}</p>
      </div>
    );
  }

  if (!details) return null;

  if (details.already_responded || responded) {
    const isConsented = details.status === 'consented' || responded === 'consented';
    return (
      <div className="min-h-screen flex flex-col items-center justify-center bg-background p-6 text-center">
        {isConsented ? (
          <>
            <CheckCircle size={40} className="text-green-500 mb-4" />
            <p className="text-foreground font-semibold text-lg mb-1">You&apos;re connected</p>
            <p className="text-sm text-muted-foreground max-w-xs">
              The company will be in touch soon. Good luck!
            </p>
          </>
        ) : (
          <>
            <XCircle size={40} className="text-muted-foreground mb-4" />
            <p className="text-foreground font-semibold text-lg mb-1">No problem</p>
            <p className="text-sm text-muted-foreground max-w-xs">
              Your choice has been recorded. You won&apos;t hear from this company.
            </p>
          </>
        )}
      </div>
    );
  }

  return (
    <div className="min-h-screen flex flex-col items-center justify-center bg-background p-6">
      <div className="w-full max-w-md bg-card border border-border rounded-xl shadow-sm p-6">

        <div className="flex items-center justify-center w-12 h-12 rounded-full bg-primary/10 mb-4 mx-auto">
          <Briefcase size={22} className="text-primary" />
        </div>

        <h1 className="text-lg font-semibold text-foreground text-center mb-1">
          A company is interested in you
        </h1>
        <p className="text-sm text-muted-foreground text-center mb-5">
          They reviewed your anonymous profile and want to introduce themselves.
          Your name and contact details are not shared until you say yes.
        </p>

        {/* Role details */}
        <div className="bg-muted/50 rounded-lg p-4 mb-5 flex flex-col gap-2">
          <p className="text-sm font-medium text-foreground">{details.role_title}</p>
          <div className="flex flex-wrap gap-3 text-xs text-muted-foreground">
            {details.role_location && (
              <span className="flex items-center gap-1">
                <MapPin size={12} /> {details.role_location}
              </span>
            )}
            {details.role_work_mode && (
              <span className="flex items-center gap-1">
                <Laptop size={12} /> {details.role_work_mode}
              </span>
            )}
          </div>
        </div>

        {/* Actions */}
        {!showDeclineReasons ? (
          <div className="flex flex-col gap-2">
            <button
              onClick={() => respond('consented')}
              disabled={responding}
              className="w-full py-2.5 bg-primary text-primary-foreground text-sm font-medium rounded-lg hover:bg-primary/90 transition-colors disabled:opacity-60"
            >
              {responding ? 'Saving…' : "Yes, I'm interested — share my details"}
            </button>
            <button
              onClick={() => setShowDeclineReasons(true)}
              disabled={responding}
              className="w-full py-2.5 text-sm text-muted-foreground hover:text-foreground transition-colors"
            >
              No thanks
            </button>
          </div>
        ) : (
          <div className="flex flex-col gap-2">
            <p className="text-xs font-medium text-muted-foreground mb-1">
              Mind telling us why? (optional)
            </p>
            {DECLINE_REASONS.map((r) => (
              <button
                key={r.value}
                onClick={() => respond('declined', r.value)}
                disabled={responding}
                className="w-full text-left px-3 py-2 text-sm text-foreground bg-muted/50 hover:bg-muted rounded-lg transition-colors disabled:opacity-60"
              >
                {r.label}
              </button>
            ))}
            <button
              onClick={() => respond('declined')}
              disabled={responding}
              className="text-xs text-muted-foreground hover:text-foreground mt-1 transition-colors"
            >
              Skip — just decline
            </button>
          </div>
        )}

        <p className="text-xs text-muted-foreground text-center mt-5">
          Powered by Trajectry · Your data stays private unless you consent
        </p>
      </div>
    </div>
  );
}
