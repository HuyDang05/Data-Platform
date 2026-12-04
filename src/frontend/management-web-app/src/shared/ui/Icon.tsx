import type {CSSProperties} from 'react';
import {ICON_PATHS, type IconName} from './iconPaths';

interface IconProps {
  name: IconName;
  size?: number;
  strokeWidth?: number;
  className?: string;
  style?: CSSProperties;
  filled?: boolean;
}

/** Inline Lucide icon (no network, no runtime icon fetch); decorative unless labelled by its parent. */
export function Icon({name, size = 16, strokeWidth = 2, className, style, filled = false}: IconProps) {
  return (
    <svg
      viewBox="0 0 24 24"
      width={size}
      height={size}
      aria-hidden="true"
      focusable="false"
      className={className}
      style={{flex: 'none', fill: filled ? 'currentColor' : 'none', stroke: 'currentColor', strokeWidth, strokeLinecap: 'round', strokeLinejoin: 'round', ...style}}
      dangerouslySetInnerHTML={{__html: ICON_PATHS[name]}}
    />
  );
}

export type {IconName};
