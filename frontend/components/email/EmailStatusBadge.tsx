/**
 * EmailStatusBadge component for Phase 2B.
 *
 * Displays the current state of an email using derived display logic.
 *
 * Design decisions (from GPT5.2 review):
 * - status is DELIVERY-ONLY from DB: sent | delivered | bounced | failed
 * - "Opened" and "Clicked" are DERIVED from counters, not stored as status
 * - This allows rules like "delivered but not opened after X days"
 *
 * Display priority (highest to lowest):
 * 1. clicked (if clickCount > 0)
 * 2. opened (if openCount > 0)
 * 3. delivered
 * 4. sent
 * 5. bounced/failed (error states)
 */

import React from "react";

// Delivery status from database (DELIVERY-ONLY)
export type DeliveryStatus = "sent" | "delivered" | "bounced" | "failed";

// Display state (derived from status + engagement counters)
export type DisplayState =
  | "sent"
  | "delivered"
  | "opened"
  | "clicked"
  | "bounced"
  | "failed";

export interface EmailStatusBadgeProps {
  /** Delivery status from database */
  status: DeliveryStatus;
  /** Number of times email was opened (engagement counter) */
  openCount?: number;
  /** Number of times links were clicked (engagement counter) */
  clickCount?: number;
  /** Optional size variant */
  size?: "sm" | "md";
  /** Show engagement count next to label */
  showCount?: boolean;
}

interface StatusConfig {
  label: string;
  bgColor: string;
  textColor: string;
  icon?: string;
}

const STATUS_CONFIG: Record<DisplayState, StatusConfig> = {
  sent: {
    label: "Sent",
    bgColor: "bg-gray-100",
    textColor: "text-gray-700",
  },
  delivered: {
    label: "Delivered",
    bgColor: "bg-blue-100",
    textColor: "text-blue-700",
    icon: "✓",
  },
  opened: {
    label: "Opened",
    bgColor: "bg-green-100",
    textColor: "text-green-700",
    icon: "👁",
  },
  clicked: {
    label: "Clicked",
    bgColor: "bg-emerald-100",
    textColor: "text-emerald-700",
    icon: "🔗",
  },
  bounced: {
    label: "Bounced",
    bgColor: "bg-red-100",
    textColor: "text-red-700",
    icon: "⚠",
  },
  failed: {
    label: "Failed",
    bgColor: "bg-red-100",
    textColor: "text-red-700",
    icon: "✗",
  },
};

/**
 * Derive display state from delivery status and engagement counters.
 *
 * This is the core logic that separates delivery tracking from engagement tracking.
 * The database stores delivery status (sent/delivered/bounced/failed) and engagement
 * counters (openCount/clickCount) separately. This function combines them for display.
 */
function deriveDisplayState(
  status: DeliveryStatus,
  openCount: number = 0,
  clickCount: number = 0
): DisplayState {
  // Error states take precedence
  if (status === "bounced" || status === "failed") {
    return status;
  }

  // For delivered emails, show engagement state if available
  if (status === "delivered") {
    if (clickCount > 0) {
      return "clicked";
    }
    if (openCount > 0) {
      return "opened";
    }
    return "delivered";
  }

  // Default to delivery status
  return status;
}

export default function EmailStatusBadge({
  status,
  openCount = 0,
  clickCount = 0,
  size = "sm",
  showCount = true,
}: EmailStatusBadgeProps) {
  const displayState = deriveDisplayState(status, openCount, clickCount);
  const config = STATUS_CONFIG[displayState];

  const sizeClasses = {
    sm: "px-2 py-0.5 text-xs",
    md: "px-2.5 py-1 text-sm",
  };

  // Determine which count to show (if any)
  let countDisplay = null;
  if (showCount) {
    if (displayState === "opened" && openCount > 1) {
      countDisplay = `(${openCount}x)`;
    } else if (displayState === "clicked" && clickCount > 1) {
      countDisplay = `(${clickCount}x)`;
    }
  }

  return (
    <span
      className={`
        inline-flex items-center gap-1 rounded font-medium
        ${config.bgColor} ${config.textColor} ${sizeClasses[size]}
      `}
    >
      {config.icon && <span className="opacity-80">{config.icon}</span>}
      <span>{config.label}</span>
      {countDisplay && (
        <span className="opacity-70 font-normal">{countDisplay}</span>
      )}
    </span>
  );
}

/**
 * Hook for deriving display state from email data.
 * Useful when you need the state logic without rendering the badge.
 */
export function useEmailDisplayState(
  status: DeliveryStatus,
  openCount: number = 0,
  clickCount: number = 0
): {
  displayState: DisplayState;
  config: StatusConfig;
  isEngaged: boolean;
  isError: boolean;
} {
  const displayState = deriveDisplayState(status, openCount, clickCount);
  const config = STATUS_CONFIG[displayState];

  return {
    displayState,
    config,
    isEngaged: displayState === "opened" || displayState === "clicked",
    isError: displayState === "bounced" || displayState === "failed",
  };
}
