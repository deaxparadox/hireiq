// frontend/components/profile/ProfileFormField.tsx
// Renders a single profile form field (header, text, select, segmented, currency, textarea, tags, rating)

import React from 'react';
import { Button } from '@/components/ui/button';
import { Input } from '@/components/ui/input';
import { Textarea } from '@/components/ui/textarea';
import { Label } from '@/components/ui/label';
import {
  Select,
  SelectContent,
  SelectItem,
  SelectTrigger,
  SelectValue,
} from '@/components/ui/select';
import { cn } from '@/lib/utils';
import TagsInput from './TagsInput';
import type { ProfileFieldValue } from '@/types';

export interface ProfileFieldConfig {
  key: string;
  label: string;
  type: string;
  required?: boolean;
  placeholder?: string;
  hint?: string;
  options?: { value: string; label: string }[];
  suffix?: string;
  bold?: boolean;
  ui_type?: string;
}

const INPUT_BASE_CLASS =
  'w-full px-3.5 py-2.5 rounded-xl border border-border bg-card text-foreground shadow-sm placeholder:text-muted-foreground focus:outline-none focus:ring-2 focus:ring-primary/20 focus:border-primary transition-[border-color,box-shadow,background-color]';

const LABEL_CLASS = 'block text-[13px] font-semibold text-secondary-foreground';

interface ProfileFormFieldProps {
  field: ProfileFieldConfig;
  value: ProfileFieldValue;
  onChange: (fieldKey: string, value: ProfileFieldValue) => void;
  highlightRequired: boolean;
  controlClassName?: string;
}

export default function ProfileFormField({
  field,
  value,
  onChange,
  highlightRequired,
  controlClassName,
}: ProfileFormFieldProps) {
  const isFullWidth = field.type === 'header' || field.type === 'textarea' || field.type === 'tags' || field.type === 'rating';
  const colClass = isFullWidth ? 'col-span-1 sm:col-span-2' : '';

  if (field.type === 'header') {
    return (
      <div key={field.key} className={`${colClass} mt-6 first:mt-0`}>
        <h3
          className={`text-[12px] font-semibold tracking-[0.12em] uppercase font-card ${field.bold ? 'text-foreground' : 'text-secondary-foreground'}`}
        >
          {field.label}
        </h3>
        {field.hint && (
          <p className="mt-1 text-[12px] text-muted-foreground leading-relaxed">
            {field.hint}
          </p>
        )}
        <div className="mt-4 h-px w-full bg-border-light" aria-hidden />
      </div>
    );
  }

  const isEmpty = value === undefined || value === null || value === '' || (Array.isArray(value) && value.length === 0);
  const fieldInputClass = (highlightRequired && field.required && isEmpty)
    ? INPUT_BASE_CLASS + ' !border-destructive !ring-2 !ring-destructive-light'
    : INPUT_BASE_CLASS;
  const controlClasses = cn(fieldInputClass, controlClassName);

  if (field.type === 'rating') {
    const numValue = typeof value === 'number' ? value : Number(value) || 3;
    return (
      <div key={field.key} className={`space-y-2 ${colClass}`}>
        <Label className={LABEL_CLASS}>{field.label}</Label>
        <div className="flex flex-wrap gap-2">
          {[1, 2, 3, 4, 5].map((i) => (
            <Button
              key={i}
              type="button"
              variant="outline"
              onClick={() => onChange(field.key, i)}
              className={`min-w-[2.75rem] h-11 rounded-xl text-[13px] font-semibold shadow-sm cursor-pointer ${numValue === i ? 'border-primary bg-accent text-primary ring-1 ring-primary/25' : 'border-border bg-card hover:border-primary/50 hover:bg-border-light'}`}
            >
              {i}
            </Button>
          ))}
        </div>
        {field.hint && <p className="text-xs text-muted-foreground mt-1">{field.hint}</p>}
      </div>
    );
  }

  if (field.type === 'select') {
    if (field.ui_type === 'segmented') {
      const selectedValue = String(value ?? '');
      return (
        <div key={field.key} className={`space-y-2 ${colClass}`}>
          <Label className={LABEL_CLASS}>
            {field.label}{field.required ? ' *' : ''}
          </Label>
          <div className="grid grid-cols-1 sm:grid-cols-3 gap-2.5">
            {(field.options || []).filter(o => o.value).map((o) => {
              const isSelected = selectedValue === o.value;
              return (
                <Button
                  key={o.value}
                  type="button"
                  variant="outline"
                  onClick={() => onChange(field.key, o.value)}
                  className={`px-6 py-3 rounded-xl h-auto text-[13px] font-semibold text-center flex flex-col items-center justify-center gap-1 shadow-sm cursor-pointer ${isSelected
                      ? 'border-primary bg-accent text-primary ring-1 ring-primary/20'
                      : 'border-border bg-card hover:border-primary/50 hover:bg-border-light text-foreground'
                    }`}
                >
                  <span>{o.label.split(' (')[0]}</span>
                  {o.label.includes('(') && (
                    <span className={`text-[11px] font-normal ${isSelected ? 'text-primary/80' : 'text-muted-foreground'}`}>
                      ({o.label.split(' (')[1]}
                    </span>
                  )}
                </Button>
              );
            })}
          </div>
          {field.hint && <p className="text-xs text-muted-foreground mt-1">{field.hint}</p>}
        </div>
      );
    }
    const selectableOptions = (field.options || []).filter(o => o.value);
    return (
      <div key={field.key} className={`space-y-1.5 ${colClass}`}>
        <Label htmlFor={field.key} className={LABEL_CLASS}>
          {field.label}{field.required ? ' *' : ''}
        </Label>
        <Select value={String(value ?? '')} onValueChange={(val) => onChange(field.key, val)}>
          <SelectTrigger id={field.key} className={cn(controlClasses, 'cursor-pointer')}>
            <SelectValue placeholder="Select..." />
          </SelectTrigger>
          <SelectContent>
            {selectableOptions.map((o) => (
              <SelectItem key={o.value} value={o.value}>{o.label}</SelectItem>
            ))}
          </SelectContent>
        </Select>
        {field.hint && <p className="text-xs text-muted-foreground">{field.hint}</p>}
      </div>
    );
  }

  if (field.type === 'number' || field.type === 'currency') {
    const numVal: string | number = (value !== undefined && value !== null && value !== '' && (typeof value === 'string' || typeof value === 'number')) ? value : '';
    return (
      <div key={field.key} className={`space-y-1.5 ${colClass}`}>
        <Label htmlFor={field.key} className={LABEL_CLASS}>
          {field.label}{field.required ? ' *' : ''}
        </Label>
        <div className="flex items-center gap-3">
          <div className="relative flex-1 min-w-0">
            {field.type === 'currency' && (
              <span className="absolute left-3.5 top-1/2 -translate-y-1/2 text-muted-foreground font-medium">
                $
              </span>
            )}
            <Input
              id={field.key}
              type="number"
              placeholder={field.placeholder}
              className={cn(controlClasses, field.type === 'currency' ? 'pl-8' : '')}
              value={numVal}
              onChange={(e) => onChange(field.key, e.target.value === '' ? '' : Number(e.target.value))}
            />
          </div>
          {field.suffix && <span className="text-sm font-medium text-secondary-foreground shrink-0">{field.suffix}</span>}
        </div>
        {field.hint && <p className="text-xs text-muted-foreground">{field.hint}</p>}
      </div>
    );
  }

  if (field.type === 'textarea') {
    const textVal = typeof value === 'string' ? value : '';
    return (
      <div key={field.key} className={`space-y-1.5 ${colClass}`}>
        <Label htmlFor={field.key} className={LABEL_CLASS}>
          {field.label}{field.required ? ' *' : ''}
        </Label>
        <Textarea
          id={field.key}
          value={textVal}
          onChange={(e) => onChange(field.key, e.target.value)}
          placeholder={field.placeholder}
          className={cn(controlClasses, 'min-h-[110px] resize-y')}
          rows={4}
        />
        {field.hint && <p className="text-xs text-muted-foreground">{field.hint}</p>}
      </div>
    );
  }

  if (field.type === 'tags') {
    const arr: string[] = Array.isArray(value) ? value.filter((v): v is string => typeof v === 'string') : (typeof value === 'string' && value ? value.split(/[\n,]+/).map((s: string) => s.trim()).filter(Boolean) : []);
    return (
      <div key={field.key} className={`space-y-1.5 ${colClass}`}>
        <Label htmlFor={field.key} className={LABEL_CLASS}>
          {field.label}{field.required ? ' *' : ''}
        </Label>
        <TagsInput
          id={field.key}
          value={arr}
          onChange={(next) => onChange(field.key, next)}
          placeholder={field.placeholder}
        />
        {field.hint && <p className="text-xs text-muted-foreground">{field.hint}</p>}
      </div>
    );
  }

  // Default: text input
  return (
    <div key={field.key} className={`space-y-1.5 ${colClass}`}>
      <Label htmlFor={field.key} className={LABEL_CLASS}>
        {field.label}{field.required ? ' *' : ''}
      </Label>
      <Input
        id={field.key}
        type="text"
        placeholder={field.placeholder}
        className={controlClasses}
        value={typeof value === 'string' || typeof value === 'number' ? value : ''}
        onChange={(e) => onChange(field.key, e.target.value)}
      />
      {field.hint && <p className="text-xs text-muted-foreground">{field.hint}</p>}
    </div>
  );
}
