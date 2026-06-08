'use client';

import React, { useEffect } from 'react';
import { useRouter } from 'next/navigation';
import { Mic, MicOff, X, Loader2 } from 'lucide-react';
import { Button } from '@/components/ui/button';
import { Badge } from '@/components/ui/badge';
import { useEmployerArika } from '@/contexts/EmployerArikaContext';
import { useEmployerLiveKit } from '@/hooks/employer/useEmployerLiveKit';
import { useEmployerPostVoice } from '@/hooks/employer/useEmployerPostVoice';
import { useAuth } from '@/hooks/useAuth';

export function EmployerArikaOverlay() {
  const { isOpen, roleId, close, sessionStatus, setSessionStatus } = useEmployerArika();
  const { session } = useAuth();
  const router = useRouter();
  const { enrichedJD, pollStatus, startPolling, reset } = useEmployerPostVoice();

  const handleSessionEnd = (rid: string) => {
    setSessionStatus('ended');
    startPolling(rid);
  };

  const {
    isConnected, isConnecting, error,
    isMuted, isSpeaking, isAgentSpeaking,
    postVoiceStatus,
    connect, disconnect, toggleMicrophone,
  } = useEmployerLiveKit(handleSessionEnd);

  // Sync connection state → sessionStatus
  useEffect(() => {
    if (isConnecting) setSessionStatus('connecting');
    else if (isConnected) setSessionStatus('active');
  }, [isConnecting, isConnected, setSessionStatus]);

  // Auto-connect when overlay opens
  useEffect(() => {
    if (!isOpen || !roleId || !session?.user) return;

    const orgId = (session.user as { org_id?: string }).org_id ?? '';
    connect(roleId, orgId).catch(() => {});
  }, [isOpen, roleId, session]);

  const handleClose = async () => {
    await disconnect();
    reset();
    close();
  };

  if (!isOpen) return null;

  return (
    <div className="fixed inset-0 z-[100] flex items-end justify-center sm:items-center p-4">
      {/* Backdrop */}
      <div
        className="absolute inset-0 bg-black/40 backdrop-blur-sm"
        onClick={sessionStatus === 'active' ? undefined : handleClose}
      />

      {/* Panel */}
      <div className="relative z-10 w-full max-w-sm bg-card border border-border rounded-2xl shadow-xl p-6 flex flex-col gap-5">

        {/* Header */}
        <div className="flex items-center justify-between">
          <div>
            <p className="font-semibold text-foreground">Talk to Arika</p>
            <p className="text-xs text-muted-foreground">Define this role's requirements</p>
          </div>
          <Button
            variant="ghost"
            size="icon"
            onClick={handleClose}
            className="h-auto w-auto text-muted-foreground hover:text-foreground [&_svg]:size-auto"
            aria-label="Close"
          >
            <X size={18} />
          </Button>
        </div>

        {/* Session ended — show EnrichedJD summary */}
        {sessionStatus === 'ended' && (
          <div className="flex flex-col gap-3">
            {pollStatus === 'polling' && (
              <div className="flex items-center gap-2 text-sm text-muted-foreground">
                <Loader2 size={14} className="animate-spin" />
                Processing role requirements…
              </div>
            )}

            {pollStatus === 'done' && enrichedJD && (
              <div className="flex flex-col gap-2 bg-muted/40 rounded-xl p-4">
                <p className="text-xs font-medium text-muted-foreground uppercase tracking-wide">Role defined</p>
                <p className="font-semibold text-foreground">{enrichedJD.title}</p>
                <div className="flex flex-wrap gap-1.5 text-xs text-muted-foreground">
                  <span>{enrichedJD.seniority_level}</span>
                  <span>·</span>
                  <span>{enrichedJD.location}</span>
                  <span>·</span>
                  <span className="capitalize">{enrichedJD.remote_policy}</span>
                  {enrichedJD.required_experience_years > 0 && (
                    <>
                      <span>·</span>
                      <span>{enrichedJD.required_experience_years}+ yrs</span>
                    </>
                  )}
                </div>
                {enrichedJD.required_skills.length > 0 && (
                  <div className="flex flex-wrap gap-1 mt-1">
                    {enrichedJD.required_skills.slice(0, 5).map((s) => (
                      <Badge key={s} variant="secondary" className="text-xs">{s}</Badge>
                    ))}
                    {enrichedJD.required_skills.length > 5 && (
                      <Badge variant="secondary" className="text-xs">+{enrichedJD.required_skills.length - 5}</Badge>
                    )}
                  </div>
                )}
              </div>
            )}

            {pollStatus === 'timeout' && (
              <p className="text-sm text-muted-foreground">
                Processing is taking longer than usual. Refresh the role page in a moment.
              </p>
            )}

            <div className="flex gap-2">
              {pollStatus === 'done' && roleId && (
                <Button
                  variant="outline"
                  size="sm"
                  className="flex-1"
                  onClick={() => { handleClose(); router.push(`/employer/roles/${roleId}`); }}
                >
                  Edit role
                </Button>
              )}
              <Button size="sm" className="flex-1" onClick={handleClose}>Done</Button>
            </div>
          </div>
        )}

        {/* Active / connecting session */}
        {sessionStatus !== 'ended' && (
          <>
            {/* Speaking indicator */}
            <div className="flex flex-col items-center gap-3 py-4">
              <div className={`w-16 h-16 rounded-full flex items-center justify-center transition-all ${
                isAgentSpeaking
                  ? 'bg-primary/20 ring-4 ring-primary/30 scale-110'
                  : isSpeaking
                  ? 'bg-green-100 ring-4 ring-green-300/50 scale-105'
                  : 'bg-muted'
              }`}>
                <Mic size={24} className={isAgentSpeaking || isSpeaking ? 'text-primary' : 'text-muted-foreground'} />
              </div>
              <p className="text-sm text-muted-foreground">
                {isConnecting ? 'Connecting…' :
                 isAgentSpeaking ? 'Arika is speaking' :
                 isSpeaking ? 'You are speaking' :
                 isConnected ? 'Listening…' : 'Starting…'}
              </p>
              {error && <p className="text-xs text-destructive text-center">{error}</p>}
            </div>

            {/* Controls */}
            <div className="flex gap-2">
              <Button
                variant="outline"
                size="sm"
                className="flex-1 gap-1.5"
                onClick={toggleMicrophone}
                disabled={!isConnected}
              >
                {isMuted ? <MicOff size={14} /> : <Mic size={14} />}
                {isMuted ? 'Unmute' : 'Mute'}
              </Button>
              <Button
                variant="destructive"
                size="sm"
                className="flex-1"
                onClick={handleClose}
              >
                End session
              </Button>
            </div>
          </>
        )}
      </div>
    </div>
  );
}
