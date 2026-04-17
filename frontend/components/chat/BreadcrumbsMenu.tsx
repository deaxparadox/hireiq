"use client";

import React from 'react';
import { AlertTriangle, Trash2, FileText, Bookmark } from 'lucide-react';
import {
  DropdownMenuContent,
  DropdownMenuItem,
  DropdownMenuSeparator,
} from '@/components/ui/dropdown-menu';

interface BreadcrumbsMenuProps {
  onReport: () => void;
  onDelete: () => void;
  isUser: boolean;
  onSources?: () => void;
  onBookmark?: () => void;
}

const BreadcrumbsMenu: React.FC<BreadcrumbsMenuProps> = ({
  onReport,
  onDelete,
  isUser,
  onSources,
  onBookmark,
}) => {
  return (
    <DropdownMenuContent align="end" className="w-48">
      {!isUser && onBookmark && (
        <DropdownMenuItem onClick={onBookmark} className="cursor-pointer">
          <Bookmark className="text-muted-foreground" />
          Bookmark
        </DropdownMenuItem>
      )}

      {!isUser && onSources && (
        <DropdownMenuItem onClick={onSources} className="cursor-pointer">
          <FileText className="text-muted-foreground" />
          Sources
        </DropdownMenuItem>
      )}

      {!isUser && (
        <DropdownMenuItem onClick={onReport} className="cursor-pointer">
          <AlertTriangle className="text-muted-foreground" />
          Report
        </DropdownMenuItem>
      )}

      <DropdownMenuSeparator />

      <DropdownMenuItem onClick={onDelete} className="cursor-pointer text-red-600 focus:text-red-600 focus:bg-red-50">
        <Trash2 />
        Delete
      </DropdownMenuItem>
    </DropdownMenuContent>
  );
};

export default BreadcrumbsMenu;
