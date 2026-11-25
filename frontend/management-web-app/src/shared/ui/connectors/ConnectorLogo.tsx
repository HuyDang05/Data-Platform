import {Icon, type IconifyIcon} from '@iconify/react';
import type {CSSProperties} from 'react';
import {connectorIconData} from './connectorIconData';

const brandPalette: Record<string, {accent: string; surface: string}> = {
  mongodb: {accent: '#00684a', surface: '#e8f7ef'},
  dynamodb: {accent: '#4053d6', surface: '#eef0ff'},
  cassandra: {accent: '#1287b1', surface: '#eaf7fb'},
  's3-compatible': {accent: '#e05243', surface: '#fff0ed'},
  'google-drive': {accent: '#4285f4', surface: '#eef4ff'},
  sharepoint: {accent: '#038387', surface: '#e9f7f6'},
  postgresql: {accent: '#4169e1', surface: '#edf1fc'},
  mysql: {accent: '#4479a1', surface: '#edf4f8'},
  snowflake: {accent: '#29b5e8', surface: '#eaf9fd'},
  bigquery: {accent: '#669df6', surface: '#edf3ff'},
  kafka: {accent: '#231f20', surface: '#f2f2f2'},
  salesforce: {accent: '#00a1e0', surface: '#e9f8fd'},
  'rest-api': {accent: '#2d3e50', surface: '#eef2f5'},
  tableau: {accent: '#e97627', surface: '#fff3eb'},
  'power-bi': {accent: '#d7ad00', surface: '#fff8d6'},
};

type ConnectorLogoProps = {
  connectorKey: string;
  connectorName: string;
  large?: boolean;
};

export function ConnectorLogo({connectorKey, connectorName, large = false}: ConnectorLogoProps) {
  const icon = connectorIconData[connectorKey as keyof typeof connectorIconData];
  const palette = brandPalette[connectorKey] ?? {accent: '#075f9e', surface: '#e3f4ff'};
  const style = {
    '--connector-accent': palette.accent,
    '--connector-surface': palette.surface,
  } as CSSProperties;

  return <span
    aria-label={`${connectorName} logo`}
    className={`connector-logo${large ? ' large' : ''}`}
    data-connector-key={connectorKey}
    data-testid="connector-logo"
    role="img"
    style={style}
  >
    {icon
      ? <Icon aria-hidden="true" height={large ? 42 : 30} icon={icon as IconifyIcon} width={large ? 42 : 30} />
      : <span aria-hidden="true" className="connector-logo-fallback">{connectorName.slice(0, 2).toUpperCase()}</span>}
  </span>;
}
