// frontend/components/dashboard/SavedCompaniesKanban.tsx
// Parent component — Prospects (left) + stacked Connect / Email detail (right)

import React from 'react';
import KanbanCompanyList from './KanbanCompanyList';
import KanbanHeader from './KanbanHeader';
import KanbanDetailPanel from './KanbanDetailPanel';
import ApplicationMaterialsModal from './ApplicationMaterialsModal';
import KanbanSkeleton from './KanbanSkeleton';
import { ConfirmModal } from '../custom-ui/ConfirmModal';
import InlineErrorState from '../custom-ui/InlineErrorState';
import MatchesEmptyState from '../custom-ui/MatchesEmptyState';
import { Button } from '@/components/ui/button';
import { getEmbeddableWrapperClass } from '@/lib/embeddableModal';
import { usePipelineState } from '@/hooks/usePipelineState';

function KanbanPanel({
  title,
  count,
  totalCount,
  action,
  children,
  isAuthenticated,
}: {
  title: string;
  count?: number;
  totalCount?: number;
  action?: React.ReactNode;
  children: React.ReactNode;
  isAuthenticated?: boolean;
}) {
  const label =
    typeof count === 'number' ? `${title}, ${count} items` : title;
  const showCount = isAuthenticated && typeof count === 'number';
  const showToolbar = showCount || Boolean(action);
  return (
    <div className="flex min-h-0 flex-1 flex-col">
      <p className="sr-only">{label}</p>
      {showToolbar && (
        <div className="mb-3 flex shrink-0 items-center justify-between">
          {showCount ? (
            <div className="text-[13px] font-semibold text-secondary-foreground font-card tabular-nums">
              {typeof totalCount === 'number' && totalCount !== count
                ? `${count} of ${totalCount} prospects`
                : `${count} ${count === 1 ? 'prospect' : 'prospects'}`}
            </div>
          ) : <span />}
          {action}
        </div>
      )}
      <div className="scrollbar-none min-h-0 flex-1 overflow-y-auto py-0 ">{children}</div>
    </div>
  );
}

interface SavedCompaniesKanbanProps {
  isOpen: boolean;
  onClose: () => void;
  embedInPage?: boolean;
  backRoute?: string;
}

export default function SavedCompaniesKanban({ isOpen, onClose, embedInPage }: SavedCompaniesKanbanProps) {
  const state = usePipelineState({ isOpen, embedInPage, onClose });

  if (!isOpen) return null;

  const wrapperClass = getEmbeddableWrapperClass({
    embedInPage,
    embedExtra: 'overflow-hidden',
  });

  const pageBgClass = embedInPage ? 'bg-landing-bg' : '';

  const interestedCompanies = state.filteredCompanies;

  return (
    <div className={`${wrapperClass} ${pageBgClass}`}>
      <KanbanHeader
        searchQuery={state.searchQuery}
        onSearchChange={state.setSearchQuery}
        selectedIndustry={state.selectedIndustry}
        onIndustryChange={state.setSelectedIndustry}
        industries={state.industries}
        isAuthenticated={Boolean(state.session?.access_token)}
        embedInPage={embedInPage}
        onClose={onClose}
      />

      {/* 2-Panel Layout */}
      <div className="flex-1 overflow-hidden min-h-0 bg-landing-bg">
        {state.shortlistShowsSkeleton ? (
          <KanbanSkeleton />
        ) : !state.session?.access_token ? (
          <div className="h-full w-full flex items-center justify-center p-6 bg-landing-bg">
            <div className="w-full max-w-2xl animate-fade-in-up">
              <MatchesEmptyState
                title="Build your dream career pipeline"
                description="Save companies and jobs you're interested in, then track your progress from initial outreach to the final offer."

                onSignUp={state.handleSignUp}
                onExplore={state.handleExplore}
              />
            </div>
          </div>
        ) : state.error ? (
          <div className="flex h-full w-full items-center justify-center bg-landing-bg p-6">
            <InlineErrorState
              title="Could not load saved companies"
              message={state.error}
              onRetry={state.fetchSavedCompanies}
              className="w-full max-w-xl"
            />
          </div>
        ) : (
          <div className="h-full min-w-0 overflow-hidden px-4 py-3 sm:px-8 md:px-10">
            <div
              className={`scrollbar-none flex h-full min-w-0 flex-col overflow-y-auto lg:overflow-hidden ${state.detailOpen ? 'gap-0 lg:flex-row lg:gap-0' : 'gap-0'
                }`}
            >
              {/* Prospects — full width until a card is selected; then shares row with detail */}
              <div
                className={`flex min-h-0 flex-col ${state.detailOpen
                    ? 'min-h-[220px] lg:min-h-0 lg:flex-[1_1_46%] lg:min-w-0 lg:pr-5'
                    : 'h-full w-full min-h-0 flex-1'
                  }`}
              >
                <KanbanPanel
                  title="Prospects"
                  count={interestedCompanies.length}
                  totalCount={state.companies.length}
                  isAuthenticated={Boolean(state.session?.access_token)}
                  action={
                    interestedCompanies.length > 0 ? (
                      <Button
                        variant="ghost"
                        onClick={state.openClearAllConfirm}
                        className="text-[12px] font-medium hover:opacity-80 hover:bg-transparent h-auto p-0 text-foreground"
                        title="Clear"
                      >
                        Clear
                      </Button>
                    ) : null
                  }
                >
                  <KanbanCompanyList
                    hideHeader={true}
                    companies={interestedCompanies}
                    jobsLoading={state.jobsLoading}
                    companyJobs={state.companyJobs}
                    expandedJobsCompanies={state.expandedJobsCompanies}
                    appliedJobs={state.appliedJobs}
                    onDeleteCompany={state.deleteCompany}
                    onFetchJobs={state.fetchCompanyJobs}
                    onToggleJobs={state.toggleJobsExpansion}
                    onClearAll={state.openClearAllConfirm}
                    onConnectFirst={state.handleConnectFirst}
                    onApplyTrack={state.handleApplyTrack}
                    onConnectAnyway={state.handleConnectAnyway}
                    onSaveForAlerts={state.handleSaveForAlerts}
                    onStatusChange={state.handleStatusChange}
                    openConnectOnCardClick={true}
                    selectedCompanyId={state.currentNetworkingContext?.company?.id ?? null}
                    splitWithDetail={state.detailOpen}
                  />
                </KanbanPanel>
              </div>

              {/* Right stack: Connect / Email */}
              {state.detailOpen && (
                <KanbanDetailPanel
                  selectedContactForEmail={state.selectedContactForEmail}
                  currentNetworkingContext={state.currentNetworkingContext}
                  networkingGuidance={state.networkingGuidance}
                  connectEngageLoading={state.connectEngageLoading}
                  connectEngageError={state.connectEngageError}
                  connectEngageCooldownRemaining={state.connectEngageCooldownRemaining}
                  connectEngageOnCooldown={state.connectEngageOnCooldown}
                  expandedTips={state.expandedTips}
                  onCloseEmailDraft={state.handleCloseEmailDraft}
                  onClearNetworkingGuidance={state.clearNetworkingGuidance}
                  onToggleTips={state.toggleTips}
                  onRemoveGuidance={state.removeNetworkingGuidance}
                  onDraftEmail={state.handleDraftEmail}
                  onRegenerate={() => {
                    if (state.currentNetworkingContext?.company) {
                      if (state.currentNetworkingContext.job) {
                        state.fetchNetworkingGuidanceForJob(
                          state.currentNetworkingContext.company,
                          state.currentNetworkingContext.job
                        );
                      } else {
                        state.fetchSpeculativeNetworkingGuidance(state.currentNetworkingContext.company);
                      }
                    }
                  }}
                  onRetry={() => {
                    if (state.currentNetworkingContext?.company) {
                      if (state.currentNetworkingContext.job) {
                        state.fetchNetworkingGuidanceForJob(
                          state.currentNetworkingContext.company,
                          state.currentNetworkingContext.job
                        );
                      } else {
                        state.fetchSpeculativeNetworkingGuidance(state.currentNetworkingContext.company);
                      }
                    }
                  }}
                />
              )}
            </div>
          </div>
        )}
      </div>

      <ConfirmModal
        isOpen={state.showClearAllConfirm}
        onClose={() => state.setShowClearAllConfirm(false)}
        title="Remove all saved companies?"
        message="Are you sure you want to remove all saved companies? This cannot be undone."
        confirmLabel="Remove all"
        cancelLabel="Cancel"
        variant="danger"
        onConfirm={state.handleConfirmClearAll}
      />

      <ApplicationMaterialsModal
        isOpen={Boolean(state.applicationModalContext)}
        onClose={() => state.setApplicationModalContext(null)}
        companyId={state.applicationModalContext?.companyId ?? null}
        companyName={state.applicationModalContext?.companyName ?? ''}
        jobId={state.applicationModalContext?.jobId ?? null}
        jobTitle={state.applicationModalContext?.jobTitle ?? ''}
      />
    </div>
  );
}
