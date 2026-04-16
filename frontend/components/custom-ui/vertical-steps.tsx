'use client';

import React from 'react';
import { motion, useScroll, useTransform, MotionValue, useSpring } from 'framer-motion';

interface Step {
  number: string;
  title: string;
  tag?: string;
  description: string;
}

interface VerticalStepsProps {
  steps: readonly Step[];
  connectorStyle?: 'curved' | 'straight';
}

function StepConnector({
  index,
  totalSteps,
  scrollYProgress,
  connectorStyle = 'curved',
}: {
  index: number;
  totalSteps: number;
  scrollYProgress: MotionValue<number>;
  connectorStyle?: 'curved' | 'straight';
}) {
  // Each segment takes up exactly 1/(totalSteps-1) portion of the scroll
  const stepSize = 1 / (totalSteps - 1);
  const start = index * stepSize;
  const end = (index + 1) * stepSize;
  
  const pathLength = useTransform(scrollYProgress, [start, end], [0, 1]);
  const scaleY = useTransform(scrollYProgress, [start, end], [0, 1]);
  const opacity = useTransform(scrollYProgress, [start, start + 0.05], [0, 1]);

  if (connectorStyle === 'straight') {
    return (
      <div className="absolute top-8 bottom-[-46px] pointer-events-none left-1/2 -translate-x-1/2 w-[4px]">
        <div className="absolute inset-0 rounded-full bg-[#1A1A1A] opacity-5" />
        <motion.div
          style={{ scaleY, opacity, transformOrigin: 'top' }}
          className="absolute inset-0 rounded-full bg-[#1A1A1A]"
        />
      </div>
    );
  }

  return (
    <div className="absolute top-8 bottom-[-46px] w-[28px] pointer-events-none left-1/2 -translate-x-1/2">
      <svg
        width="31"
        height="100%"
        viewBox="0 0 31 299"
        preserveAspectRatio="none"
        className="h-full overflow-visible"
      >
        <path
          d="M 7.5 0 C 7.5 0 31 40.192 31 79.633 C 31 119.074 13.928 157.764 13.928 157.764 C 13.928 157.764 0 192.572 0 227.881 C 0 263.19 18.5 299 18.5 299"
          stroke="#1A1A1A"
          strokeWidth="3.5"
          fill="none"
          strokeLinecap="round"
          className="opacity-5"
        />
        <motion.path
          style={{ pathLength, opacity }}
          d="M 7.5 0 C 7.5 0 31 40.192 31 79.633 C 31 119.074 13.928 157.764 13.928 157.764 C 13.928 157.764 0 192.572 0 227.881 C 0 263.19 18.5 299 18.5 299"
          stroke="#1A1A1A"
          strokeWidth="3.5"
          fill="none"
          strokeLinecap="round"
        />
      </svg>
    </div>
  );
}

export function VerticalSteps({ steps, connectorStyle = 'curved' }: VerticalStepsProps) {
  const containerRef = React.useRef<HTMLDivElement>(null);
  const { scrollYProgress } = useScroll({
    target: containerRef,
    offset: ["start 85%", "end 87%"]
  });

  // Add spring physics to make the line "glide" smoothly
  const smoothProgress = useSpring(scrollYProgress, {
    stiffness: 45,  // Significantly lowered for fluid movement
    damping: 25,
    mass: 0.8,
    restDelta: 0.001
  });

  return (
    <div ref={containerRef} className="flex flex-col gap-12 max-w-xl relative">
      {steps.map((step, index) => (
        <div key={index} className="flex gap-8 group relative z-10">
          {/* Timeline Node */}
          <div className="flex flex-col items-center relative py-1 shrink-0 w-8">
            <span className="text-[14px] font-bold text-gray-300 transition-colors group-hover:text-black">
              {step.number}
            </span>
            
            {/* Curved Connector Line - only show between steps */}
            {index !== steps.length - 1 && (
              <StepConnector 
                index={index} 
                totalSteps={steps.length} 
                scrollYProgress={smoothProgress}
                connectorStyle={connectorStyle}
              />
            )}
          </div>
          ...

          {/* Content */}
          <div className="flex flex-col gap-2 pt-0.5">
            <div className="flex items-center gap-3">
              <h3 className="text-[20px] font-bold text-[var(--color-text-primary)]">
                {step.title}
              </h3>
              {step.tag && (
                <span className="bg-[#F6F4ED] text-[var(--color-text-primary)] text-[10px] font-bold px-2 py-0.5 rounded-md uppercase tracking-wider opacity-60">
                  {step.tag}
                </span>
              )}
            </div>
            <p className="text-[15px] text-gray-500 leading-relaxed font-medium">
              {step.description}
            </p>
          </div>
        </div>
      ))}
    </div>
  );
}
