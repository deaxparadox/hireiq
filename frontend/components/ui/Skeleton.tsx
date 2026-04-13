'use client';

import React from 'react';

/**
 * Reusable skeleton placeholder primitive.
 *
 * Renders a pulsing grey block. Compose these to build page-shaped skeletons
 * instead of using a centered spinner — gives users a sense of what is about
 * to appear and perceives as faster than a spinner on the same data.
 */
interface SkeletonProps {
  /** Tailwind width class, e.g. "w-32" or "w-full". Default: "w-full". */
  width?: string;
  /** Tailwind height class, e.g. "h-4". Default: "h-4". */
  height?: string;
  /** Tailwind rounding class. Default: "rounded". */
  rounded?: string;
  /** Extra classes. */
  className?: string;
}

export default function Skeleton({
  width = 'w-full',
  height = 'h-4',
  rounded = 'rounded',
  className = '',
}: SkeletonProps) {
  return (
    <div
      aria-hidden="true"
      className={`bg-gray-200/70 animate-pulse ${width} ${height} ${rounded} ${className}`}
    />
  );
}
