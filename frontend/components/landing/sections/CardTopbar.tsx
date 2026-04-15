import React from 'react';
import { GlobeIcon } from '../icons/LandingIcons';

export default function CardTopbar({ label }: { label: string }) {
  return (
    <div className="card-topbar">
      <div className="card-dot card-dot-r" />
      <div className="card-dot card-dot-y" />
      <div className="card-dot card-dot-g" />
      <div className="card-topbar-url">
        <GlobeIcon />
        {label}
      </div>
    </div>
  );
}
