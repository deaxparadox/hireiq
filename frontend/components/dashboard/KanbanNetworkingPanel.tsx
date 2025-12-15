// frontend/components/dashboard/KanbanNetworkingPanel.tsx
// Child component for the Connect & Engage column in SavedCompaniesKanban

import React from 'react';
import { Users } from 'lucide-react';

interface NetworkingGuidance {
  job_id: string;
  job_title: string;
  company: string;
  industry: string;
  networking_guidance: {
    target_connections: string[];
    target_roles: string[];
    connection_strategies: string[];
    industry_events: string[];
  };
}

interface KanbanNetworkingPanelProps {
  networkingGuidance: NetworkingGuidance[];
  connectEngageLoading: boolean;
  connectEngageError: string | null;
  expandedTips: Set<string>;
  shortlistedJobsCount: number;
  onToggleTips: (jobId: string) => void;
  onRemove: (jobId: string) => void;
  onClearAll: () => void;
  onGenerate: () => void;
  onRetry: () => void;
}

export default function KanbanNetworkingPanel({
  networkingGuidance,
  connectEngageLoading,
  connectEngageError,
  expandedTips,
  shortlistedJobsCount,
  onToggleTips,
  onRemove,
  onClearAll,
  onGenerate,
  onRetry,
}: KanbanNetworkingPanelProps) {
  return (
    <div className="flex-shrink-0 w-80">
      {/* Column Header */}
      <div className="rounded-t-lg border-t border-l border-r p-3 min-h-[56px] bg-purple-50 border-purple-200">
        <div className="flex items-center justify-between">
          <div className="flex items-center gap-2">
            <Users className="w-4 h-4 text-purple-600" />
            <h3 className="font-semibold text-gray-800">Connect & Engage</h3>
          </div>
          <div className="flex items-center gap-2">
            {networkingGuidance.length > 0 && (
              <button
                onClick={onClearAll}
                className="text-xs text-red-600 hover:text-red-700 px-2 py-1 border border-red-300 rounded hover:bg-red-50"
                title="Clear networking guidance"
              >
                Clear All
              </button>
            )}
            <span className="bg-white text-gray-600 text-sm px-2 py-1 rounded">
              {networkingGuidance.length}
            </span>
          </div>
        </div>
      </div>

      {/* Column Content */}
      <div className="border-l border-r border-b rounded-b-lg bg-gray-50 h-[calc(100%-56px)] overflow-y-auto p-2">
        <div className="space-y-3">
          {connectEngageLoading ? (
            <div className="flex items-center justify-center py-8">
              <div className="text-center">
                <div className="w-6 h-6 border-2 border-purple-500 border-t-transparent rounded-full animate-spin mx-auto mb-2" />
                <p className="text-sm text-gray-600">Generating networking guidance...</p>
              </div>
            </div>
          ) : connectEngageError ? (
            <div className="text-center py-8 text-red-500">
              <p className="text-sm">{connectEngageError}</p>
              <button
                onClick={onRetry}
                className="text-xs text-blue-600 hover:text-blue-700 mt-2"
              >
                Retry
              </button>
            </div>
          ) : networkingGuidance.length > 0 ? (
            networkingGuidance.map(guidance => (
              <div
                key={guidance.job_id}
                className="bg-white rounded-lg border border-gray-200 p-4 hover:shadow-md transition-shadow hover:border-purple-300"
              >
                {/* Job Header */}
                <div className="flex items-start justify-between mb-3">
                  <div className="flex-1 mr-2">
                    <h4 className="font-bold text-gray-900 text-sm mb-1 leading-tight">
                      {guidance.job_title}
                    </h4>
                    <p className="text-xs text-gray-500 font-medium">
                      {guidance.company} • {guidance.industry}
                    </p>
                  </div>
                  <button
                    onClick={() => onRemove(guidance.job_id)}
                    className="text-xs text-red-600 hover:text-red-700 px-2 py-1 rounded hover:bg-red-50 flex-shrink-0"
                    title="Remove from networking guidance"
                  >
                    ✕ Remove
                  </button>
                </div>

                {/* Networking Guidance Content */}
                <div className="border-t border-gray-100 pt-3 space-y-3">
                  {/* Target Connections Section */}
                  {guidance.networking_guidance.target_connections && guidance.networking_guidance.target_connections.length > 0 && (
                    <div>
                      <div className="text-xs font-medium text-green-700 mb-1">🎯 Target Connections:</div>
                      <div className="space-y-1">
                        {guidance.networking_guidance.target_connections.map((connection, index) => (
                          <div key={index} className="text-xs text-gray-700 bg-green-50 px-2 py-1 rounded leading-relaxed">
                            {connection}
                          </div>
                        ))}
                      </div>
                    </div>
                  )}

                  {/* Dutch Recruiters Section */}
                  {guidance.networking_guidance.target_roles.length > 0 && (
                    <div>
                      <div className="text-xs font-medium text-purple-700 mb-1">🇳🇱 Dutch Recruiters:</div>
                      <div className="space-y-1">
                        {guidance.networking_guidance.target_roles.map((recruiter, index) => (
                          <div key={index} className="text-xs text-gray-700 bg-purple-50 px-2 py-1 rounded leading-relaxed">
                            {recruiter}
                          </div>
                        ))}
                      </div>
                    </div>
                  )}

                  {/* Upcoming Events Section - Concise Format */}
                  {guidance.networking_guidance.industry_events.length > 0 && (
                    <div>
                      <div className="text-xs font-medium text-blue-700 mb-1">📅 Upcoming Events:</div>
                      <div className="space-y-1">
                        {guidance.networking_guidance.industry_events.map((event, index) => (
                          <div key={index} className="text-xs text-gray-700 bg-blue-50 px-2 py-1 rounded leading-relaxed">
                            {event}
                          </div>
                        ))}
                      </div>
                    </div>
                  )}

                  {/* Collapsible Tips Section */}
                  {guidance.networking_guidance.connection_strategies.length > 0 && (
                    <div>
                      <button
                        onClick={() => onToggleTips(guidance.job_id)}
                        className="flex items-center justify-between w-full text-xs font-medium text-gray-700 hover:text-purple-700 py-1"
                      >
                        <span>💡 Tips</span>
                        <span className="text-xs">
                          {expandedTips.has(guidance.job_id) ? '▼' : '▶'}
                        </span>
                      </button>
                      {expandedTips.has(guidance.job_id) && (
                        <div className="space-y-1 mt-1">
                          {guidance.networking_guidance.connection_strategies.map((tip, index) => (
                            <div key={index} className="text-xs text-gray-600 bg-gray-50 px-2 py-1 rounded leading-relaxed">
                              • {tip}
                            </div>
                          ))}
                        </div>
                      )}
                    </div>
                  )}
                </div>
              </div>
            ))
          ) : shortlistedJobsCount > 0 ? (
            <div className="pt-20">
              <div className="text-center text-gray-500">
                <div className="text-4xl mb-4">🔗</div>
                <p className="text-lg font-medium mb-2">Ready to Connect</p>
                <p className="text-sm mb-4">Click "Generate" to get networking guidance for your {shortlistedJobsCount} shortlisted job{shortlistedJobsCount !== 1 ? 's' : ''}</p>
                <button
                  onClick={onGenerate}
                  disabled={connectEngageLoading}
                  className="text-sm bg-purple-100 text-purple-700 px-4 py-2 rounded-md hover:bg-purple-200 disabled:opacity-50 font-medium transition-colors"
                >
                  {connectEngageLoading ? 'Generating...' : 'Generate Networking Guidance'}
                </button>
              </div>
            </div>
          ) : (
            <div className="pt-20">
              <div className="text-center text-gray-500">
                <div className="text-4xl mb-4">🔗</div>
                <h4 className="font-bold text-gray-900 text-sm mb-1 leading-tight">Connect & Engage</h4>
                <p className="text-xs text-gray-500 font-medium">Shortlist some jobs first to get networking guidance</p>
              </div>
            </div>
          )}
        </div>
      </div>
    </div>
  );
}
