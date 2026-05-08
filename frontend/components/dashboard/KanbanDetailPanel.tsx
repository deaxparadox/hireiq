// frontend/components/dashboard/KanbanDetailPanel.tsx
// Right panel: conditionally shows Connect (networking) or Email draft

import React from 'react';
import { ChevronLeft, PanelLeftClose } from 'lucide-react';
import { EmailDraftPanel } from '../engage';
import KanbanNetworkingPanel from './KanbanNetworkingPanel';
import { matchQualityFromCompanyData } from '@/lib/matchQuality';
import { Button } from '@/components/ui/button';
import type { Contact } from '../contacts';
import type { InlineJob } from './InlineJobCard';
import type { SavedCompany } from '../opportunities/mappers';
import type { NetworkingGuidanceItem, NetworkingContext } from '@/hooks/usePipelineState';

interface KanbanDetailPanelProps {
  selectedContactForEmail: Contact | null;
  currentNetworkingContext: NetworkingContext | null;
  networkingGuidance: NetworkingGuidanceItem[];
  connectEngageLoading: boolean;
  connectEngageError: string | null;
  connectEngageCooldownRemaining: number;
  connectEngageOnCooldown: boolean;
  expandedTips: Set<string>;
  onCloseEmailDraft: () => void;
  onClearNetworkingGuidance: () => void;
  onToggleTips: (jobId: string) => void;
  onRemoveGuidance: (jobId: string) => void;
  onDraftEmail: (contact: Contact) => void;
  onRegenerate: () => void;
  onRetry: () => void;
}

export default function KanbanDetailPanel({
  selectedContactForEmail,
  currentNetworkingContext,
  networkingGuidance,
  connectEngageLoading,
  connectEngageError,
  connectEngageCooldownRemaining,
  connectEngageOnCooldown,
  expandedTips,
  onCloseEmailDraft,
  onClearNetworkingGuidance,
  onToggleTips,
  onRemoveGuidance,
  onDraftEmail,
  onRegenerate,
  onRetry,
}: KanbanDetailPanelProps) {
  const panelTitle = selectedContactForEmail ? 'Email' : 'Connect';
  const panelCount = selectedContactForEmail
    ? 1
    : currentNetworkingContext
      ? networkingGuidance.length
      : undefined;

  const panelAction = selectedContactForEmail ? (
    <Button
      variant="ghost"
      type="button"
      onClick={onCloseEmailDraft}
      className="flex items-center gap-1 text-[12px] cursor-pointer font-medium hover:opacity-80 hover:bg-transparent h-auto p-0 [&_svg]:size-auto text-muted-foreground"
      title="Back to Connect"
    >
      <ChevronLeft className="h-4 w-4" strokeWidth={2} aria-hidden />
      Back
    </Button>
  ) : (
    <Button
      variant="ghost"
      type="button"
      onClick={onClearNetworkingGuidance}
      className="flex items-center gap-1 text-[12px] cursor-pointer font-medium hover:opacity-80 hover:bg-transparent h-auto p-0 [&_svg]:size-auto text-muted-foreground"
      title="Close Connect and return to prospects"
    >
      <PanelLeftClose className="h-4 w-4 shrink-0" strokeWidth={2} aria-hidden />
      Close
    </Button>
  );

  return (
    <div
      className="flex min-h-[280px] min-w-0 flex-[1_1_54%] flex-col border-t pt-4 lg:min-h-0 lg:border-l lg:border-t-0 lg:pl-5 lg:pt-0 border-border"
    >
      {/* Panel toolbar + scroll area */}
      <div className="flex min-h-0 flex-1 flex-col">
        <p className="sr-only">
          {typeof panelCount === 'number' ? `${panelTitle}, ${panelCount} items` : panelTitle}
        </p>
        <div className="flex shrink-0 justify-end pb-1.5">{panelAction}</div>
        <div className="scrollbar-none min-h-0 flex-1 overflow-y-auto py-0">
          {selectedContactForEmail && currentNetworkingContext?.company ? (
            <EmailDraftPanel
              embedded={true}
              contact={{
                id: selectedContactForEmail.id,
                full_name: selectedContactForEmail.full_name,
                current_title: selectedContactForEmail.current_title,
                contact_type: selectedContactForEmail.contact_type,
                email: selectedContactForEmail.email,
                linkedin_url: selectedContactForEmail.linkedin_url,
              }}
              company={{
                company_id: currentNetworkingContext.company.company_id,
                name: currentNetworkingContext.company.company_data.name,
                domain: currentNetworkingContext.company.company_data.domain,
                industry: currentNetworkingContext.company.company_data.industry,
                location: currentNetworkingContext.company.company_data.location,
                match_quality: matchQualityFromCompanyData(
                  currentNetworkingContext.company.company_data
                ),
                signals: currentNetworkingContext.company.company_data.match_reasons || [],
              }}
              job={currentNetworkingContext.job ? {
                job_id: currentNetworkingContext.job.id,
                title: currentNetworkingContext.job.title,
                description: currentNetworkingContext.job.description,
              } : undefined}
            />
          ) : currentNetworkingContext ? (
            <KanbanNetworkingPanel
              hideHeader={true}
              networkingGuidance={networkingGuidance}
              connectEngageLoading={connectEngageLoading}
              connectEngageError={connectEngageError}
              connectEngageCooldownRemaining={connectEngageCooldownRemaining}
              connectEngageOnCooldown={connectEngageOnCooldown}
              expandedTips={expandedTips}
              shortlistedJobsCount={1}
              currentContext={currentNetworkingContext}
              onToggleTips={onToggleTips}
              onRemove={onRemoveGuidance}
              onClearAll={onClearNetworkingGuidance}
              onGenerate={onRegenerate}
              onRetry={onRetry}
              onDraftEmail={onDraftEmail}
            />
          ) : null}
        </div>
      </div>
    </div>
  );
}
