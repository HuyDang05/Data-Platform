import {getPreferences, subscribePreferences, type Density} from '../preferences/preferences';
import {ConfigProvider, theme as antdTheme, type ThemeConfig} from 'antd';
import {createContext, useCallback, useContext, useEffect, useMemo, useState, useSyncExternalStore, type PropsWithChildren} from 'react';

export type ThemePreference = 'light' | 'dark' | 'system';
export type ResolvedTheme = 'light' | 'dark';

const STORAGE_KEY = 'dp.control-plane.theme.v1';

function readPreference(): ThemePreference {
  try {
    const value = globalThis.localStorage?.getItem(STORAGE_KEY);
    return value === 'light' || value === 'dark' || value === 'system' ? value : 'light';
  } catch {
    return 'light';
  }
}

function subscribeSystem(listener: () => void) {
  const query = globalThis.matchMedia?.('(prefers-color-scheme: dark)');
  query?.addEventListener?.('change', listener);
  return () => query?.removeEventListener?.('change', listener);
}

function systemPrefersDark() {
  return globalThis.matchMedia?.('(prefers-color-scheme: dark)').matches ?? false;
}

/** Design-token values mirrored into Ant Design tokens so antd components match the CSS variables. */
function antdConfig(resolved: ResolvedTheme, density: Density): ThemeConfig {
  const dark = resolved === 'dark';
  // Row height 36 px (compact) / 44 px (comfortable) with a 20 px line + 1 px border.
  const cellPadding = density === 'compact' ? 8 : 12;
  return {
    algorithm: dark ? antdTheme.darkAlgorithm : antdTheme.defaultAlgorithm,
    token: {
      colorPrimary: dark ? '#6366F1' : '#4F46E5',
      colorInfo: dark ? '#6366F1' : '#4F46E5',
      colorSuccess: dark ? '#34D399' : '#12805C',
      colorWarning: dark ? '#FBBF24' : '#B45309',
      colorError: dark ? '#F87171' : '#C8323D',
      colorLink: dark ? '#818CF8' : '#4F46E5',
      colorBgLayout: dark ? '#0B0D12' : '#F7F8FA',
      colorBgContainer: dark ? '#12151C' : '#FFFFFF',
      colorBgElevated: dark ? '#181C25' : '#FFFFFF',
      colorBorder: dark ? '#343B49' : '#CDD2DA',
      colorBorderSecondary: dark ? '#262B36' : '#E3E6EB',
      colorText: dark ? '#E6E8EE' : '#0F172A',
      colorTextSecondary: dark ? '#A1A8B8' : '#475569',
      colorTextTertiary: dark ? '#7D8597' : '#64748B',
      fontFamily: "Inter, ui-sans-serif, system-ui, -apple-system, 'Segoe UI', sans-serif",
      fontFamilyCode: "'JetBrains Mono', ui-monospace, SFMono-Regular, Menlo, monospace",
      fontSize: 14,
      borderRadius: 6,
      borderRadiusLG: 10,
      controlHeight: 32,
      controlHeightSM: 28,
    },
    components: {
      Card: {borderRadiusLG: 10, boxShadowTertiary: 'none'},
      Table: {headerBg: dark ? '#181C25' : '#F1F3F6', cellPaddingBlock: cellPadding, cellPaddingBlockSM: cellPadding},
      Modal: {borderRadiusLG: 12},
      Drawer: {borderRadiusLG: 12},
    },
  };
}

interface ThemeContextValue {
  preference: ThemePreference;
  resolved: ResolvedTheme;
  setPreference: (value: ThemePreference) => void;
  toggle: () => void;
}

const ThemeContext = createContext<ThemeContextValue | null>(null);

export function ThemeProvider({children}: PropsWithChildren) {
  const [preference, setPreferenceState] = useState<ThemePreference>(readPreference);
  const systemDark = useSyncExternalStore(subscribeSystem, systemPrefersDark, () => false);
  const resolved: ResolvedTheme = preference === 'system' ? (systemDark ? 'dark' : 'light') : preference;

  const density = useSyncExternalStore(subscribePreferences, () => getPreferences().density, () => getPreferences().density);

  useEffect(() => {
    document.documentElement.dataset.theme = resolved;
  }, [resolved]);
  useEffect(() => {
    document.documentElement.dataset.density = density;
  }, [density]);

  const setPreference = useCallback((value: ThemePreference) => {
    setPreferenceState(value);
    try {
      globalThis.localStorage?.setItem(STORAGE_KEY, value);
    } catch {
      // Blocked storage: the choice still applies to this tab.
    }
  }, []);
  const toggle = useCallback(() => setPreference(resolved === 'dark' ? 'light' : 'dark'), [resolved, setPreference]);
  const value = useMemo(() => ({preference, resolved, setPreference, toggle}), [preference, resolved, setPreference, toggle]);
  const config = useMemo(() => antdConfig(resolved, density), [resolved, density]);

  return (
    <ThemeContext.Provider value={value}>
      <ConfigProvider theme={config}>{children}</ConfigProvider>
    </ThemeContext.Provider>
  );
}

export function useTheme(): ThemeContextValue {
  const value = useContext(ThemeContext);
  if (!value) throw new Error('useTheme must be used inside <ThemeProvider>');
  return value;
}
