// frontend/components/ui/CircularProgress.tsx

import React from 'react';

interface CircularProgressProps {
  percentage: number; // 0-100
  size?: number; // diameter in pixels
  strokeWidth?: number;
  showPercentage?: boolean;
  className?: string;
}

const CircularProgress: React.FC<CircularProgressProps> = ({
  percentage,
  size = 60,
  strokeWidth = 4,
  showPercentage = true,
  className = ''
}) => {
  // Ensure percentage is between 0 and 100
  const normalizedPercentage = Math.min(100, Math.max(0, percentage));
  
  // Calculate radius and circumference
  const radius = (size - strokeWidth) / 2;
  const circumference = radius * 2 * Math.PI;
  const strokeDashoffset = circumference - (normalizedPercentage / 100) * circumference;
  
  // Determine color based on percentage
  const getColor = (percent: number) => {
    if (percent >= 80) return '#10b981'; // green-500
    if (percent >= 60) return '#f59e0b'; // amber-500
    if (percent >= 40) return '#f97316'; // orange-500
    return '#ef4444'; // red-500
  };
  
  const color = getColor(normalizedPercentage);
  
  return (
    <div className={`relative inline-flex items-center justify-center ${className}`}>
      <svg
        width={size}
        height={size}
        className="transform -rotate-90"
      >
        {/* Background circle */}
        <circle
          cx={size / 2}
          cy={size / 2}
          r={radius}
          stroke="#e5e7eb" // gray-200
          strokeWidth={strokeWidth}
          fill="none"
        />
        {/* Progress circle */}
        <circle
          cx={size / 2}
          cy={size / 2}
          r={radius}
          stroke={color}
          strokeWidth={strokeWidth}
          fill="none"
          strokeLinecap="round"
          strokeDasharray={circumference}
          strokeDashoffset={strokeDashoffset}
          className="transition-all duration-300 ease-in-out"
        />
      </svg>
      {showPercentage && (
        <div 
          className="absolute inset-0 flex items-center justify-center"
          style={{ fontSize: `${size * 0.25}px` }}
        >
          <span className="font-semibold text-gray-700">
            {Math.round(normalizedPercentage)}%
          </span>
        </div>
      )}
    </div>
  );
};

export default CircularProgress;