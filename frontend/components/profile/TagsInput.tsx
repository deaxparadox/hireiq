// frontend/components/profile/TagsInput.tsx
// Reusable tags input — add/remove tags via Enter, comma, or blur

import React, { useState } from 'react';
import { X } from 'lucide-react';
import { Button } from '@/components/ui/button';
import { Input } from '@/components/ui/input';

interface TagsInputProps {
  id: string;
  value: string[];
  onChange: (v: string[]) => void;
  placeholder?: string;
  className?: string;
}

export default function TagsInput({
  id,
  value,
  onChange,
  placeholder,
  className = '',
}: TagsInputProps) {
  const [inputValue, setInputValue] = useState('');

  const handleKeyDown = (e: React.KeyboardEvent<HTMLInputElement>) => {
    if (e.key === 'Enter' || e.key === ',') {
      e.preventDefault();
      const val = inputValue.trim();
      if (val && !value.includes(val)) {
        onChange([...value, val]);
      }
      setInputValue('');
    } else if (e.key === 'Backspace' && !inputValue && value.length > 0) {
      onChange(value.slice(0, -1));
    }
  };

  const removeTag = (indexToRemove: number) => {
    onChange(value.filter((_, i) => i !== indexToRemove));
  };

  return (
    <div className={`flex flex-wrap items-center gap-2 px-3 py-2 rounded-xl border border-border bg-card focus-within:border-primary focus-within:ring-2 focus-within:ring-primary/40 transition-colors min-h-[46px] ${className}`}>
      {value.map((tag, index) => (
        <span key={index} className="inline-flex items-center gap-1.5 px-3 py-1 bg-primary/10 text-primary rounded-full text-[13px] font-semibold tracking-wide">
          {tag}
          <Button type="button" variant="ghost" size="icon" onClick={() => removeTag(index)} className="hover:text-red-500 hover:bg-white/50 rounded-full p-0.5 transition-colors h-auto w-auto [&_svg]:size-auto">
            <X className="w-3.5 h-3.5" />
          </Button>
        </span>
      ))}
      <Input
        id={id}
        type="text"
        value={inputValue}
        onChange={(e) => setInputValue(e.target.value)}
        onKeyDown={handleKeyDown}
        onBlur={() => {
          if (inputValue.trim()) {
            if (!value.includes(inputValue.trim())) {
              onChange([...value, inputValue.trim()]);
            }
            setInputValue('');
          }
        }}
        placeholder={value.length === 0 ? placeholder : ''}
        className="flex-1 min-w-[120px] bg-transparent outline-none text-foreground placeholder:text-muted-foreground text-[14px] border-0 shadow-none focus-visible:ring-0 h-auto p-0"
      />
    </div>
  );
}
