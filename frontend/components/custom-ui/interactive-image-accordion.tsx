'use client';

import React, { useState } from 'react';

// --- Data for the Trajectry image accordion ---
const accordionItems = [
  {
    id: 1,
    title: 'Career Intelligence',
    description: 'Deep insights into market trends and company culture.',
    imageUrl: 'https://images.unsplash.com/photo-1460925895917-afdab827c52f?q=80&w=2015&auto=format&fit=crop',
  },
  {
    id: 2,
    title: 'AI Agent Akira',
    description: 'Your personal voice-guided career coach and strategist.',
    imageUrl: 'https://images.unsplash.com/photo-1677442136019-21780ecad995?q=80&w=2070&auto=format&fit=crop',
  },
  {
    id: 3,
    title: 'Match Ranking',
    description: 'Precision-engineered scores for every opportunity.',
    imageUrl: 'https://images.unsplash.com/photo-1510511459019-5dda7724fd87?q=80&w=2070&auto=format&fit=crop',
  },
  {
    id: 4,
    title: 'Targeted Search',
    description: 'Find roles that actually align with your long-term goals.',
    imageUrl: 'https://images.unsplash.com/photo-1507206130118-b5907f817163?q=80&w=1974&auto=format&fit=crop',
  },
  {
    id: 5,
    title: 'Direct Results',
    description: 'Actionable steps to land your next big move.',
    imageUrl: 'https://images.unsplash.com/photo-1543286386-713bdd548da4?q=80&w=2070&auto=format&fit=crop',
  },
];

interface AccordionItemProps {
  item: typeof accordionItems[0];
  isActive: boolean;
  onMouseEnter: () => void;
}

// --- Accordion Item Component ---
const AccordionItem: React.FC<AccordionItemProps> = ({ item, isActive, onMouseEnter }) => {
  return (
    <div
      className={`
        relative h-[450px] rounded-2xl overflow-hidden cursor-pointer
        transition-all duration-700 ease-in-out
        ${isActive ? 'w-[400px]' : 'w-[60px]'}
      `}
      onMouseEnter={onMouseEnter}
    >
      {/* Background Image */}
      <img
        src={item.imageUrl}
        alt={item.title}
        className="absolute inset-0 w-full h-full object-cover"
        onError={(e: React.SyntheticEvent<HTMLImageElement>) => { e.currentTarget.onerror = null; e.currentTarget.src = 'https://placehold.co/400x450/2d3748/ffffff?text=Image+Error'; }}
      />
      {/* Dark overlay for better text readability */}
      <div className={`absolute inset-0 transition-opacity duration-700 ${isActive ? 'bg-black/40' : 'bg-black/60'}`} />

      {/* Content Container (Title + Description) */}
      <div
        className={`
          absolute left-0 right-0 p-8 flex flex-col items-center text-center
          transition-all duration-500 ease-in-out
          ${
            isActive
              ? 'bottom-0 translate-y-0 opacity-100'
              : 'bottom-20 translate-y-4'
          }
        `}
      >
        <span
          className={`
            text-white text-lg font-bold whitespace-nowrap
            transition-all duration-500
            ${isActive ? 'rotate-0 mb-2 opacity-100' : 'rotate-90 origin-center opacity-70'}
          `}
          style={{ textShadow: '0 2px 4px rgba(0,0,0,0.5)' }}
        >
          {item.title}
        </span>
        
        {isActive && (
          <p 
            className="!text-white text-sm max-w-[280px] animate-fade-in-up font-medium"
            style={{ textShadow: '0 1px 4px rgba(0,0,0,0.4)' }}
          >
            {item.description}
          </p>
        )}
      </div>
    </div>
  );
};


// --- Main Accordion Component ---
export function LandingAccordionItem() {
  const [activeIndex, setActiveIndex] = useState(0);

  const handleItemHover = (index: number) => {
    setActiveIndex(index);
  };

  return (
    <div className="flex flex-row items-center justify-center gap-4 py-8">
      {accordionItems.map((item, index) => (
        <AccordionItem
          key={item.id}
          item={item}
          isActive={index === activeIndex}
          onMouseEnter={() => handleItemHover(index)}
        />
      ))}
    </div>
  );
}
