import { Injectable, computed, signal } from '@angular/core';

export type ThemeMode = 'light' | 'dark';
export type CurrencyCode = 'USD' | 'JOD' | 'SAR' | 'AED' | 'EUR';

export interface CurrencySpec {
  code: CurrencyCode;
  symbol: string;
  rate: number;
  label: string;
}

export const CURRENCIES: Record<CurrencyCode, CurrencySpec> = {
  USD: { code: 'USD', symbol: '$', rate: 1.0, label: 'USD ($)' },
  JOD: { code: 'JOD', symbol: 'JOD ', rate: 0.709, label: 'JOD (JD)' },
  SAR: { code: 'SAR', symbol: 'SAR ', rate: 3.75, label: 'SAR' },
  AED: { code: 'AED', symbol: 'AED ', rate: 3.6725, label: 'AED' },
  EUR: { code: 'EUR', symbol: '€', rate: 0.92, label: 'EUR (€)' },
};

const THEME_STORAGE_KEY = 'scopepilot_theme_v1';
const CURRENCY_STORAGE_KEY = 'scopepilot_currency_v1';

@Injectable({ providedIn: 'root' })
export class ThemeService {
  readonly theme = signal<ThemeMode>(this.loadInitialTheme());
  readonly currency = signal<CurrencyCode>(this.loadInitialCurrency());

  readonly isDark = computed(() => this.theme() === 'dark');
  readonly currencySpec = computed(() => CURRENCIES[this.currency()]);

  constructor() {
    this.applyTheme(this.theme());
  }

  private loadInitialTheme(): ThemeMode {
    try {
      const saved = localStorage.getItem(THEME_STORAGE_KEY);
      if (saved === 'dark' || saved === 'light') {
        return saved;
      }
      if (
        typeof window !== 'undefined' &&
        window.matchMedia?.('(prefers-color-scheme: dark)').matches
      ) {
        return 'dark';
      }
    } catch {
      // Fallback to light
    }
    return 'dark';
  }

  private loadInitialCurrency(): CurrencyCode {
    try {
      const saved = localStorage.getItem(CURRENCY_STORAGE_KEY) as CurrencyCode | null;
      if (saved && saved in CURRENCIES) {
        return saved;
      }
    } catch {
      // Fallback
    }
    return 'USD';
  }

  toggleTheme(): void {
    const next: ThemeMode = this.theme() === 'dark' ? 'light' : 'dark';
    this.setTheme(next);
  }

  setTheme(mode: ThemeMode): void {
    this.theme.set(mode);
    this.applyTheme(mode);
    try {
      localStorage.setItem(THEME_STORAGE_KEY, mode);
    } catch {
      // Ignore
    }
  }

  setCurrency(code: CurrencyCode): void {
    if (!(code in CURRENCIES)) {
      return;
    }
    this.currency.set(code);
    try {
      localStorage.setItem(CURRENCY_STORAGE_KEY, code);
    } catch {
      // Ignore
    }
  }

  formatMoney(usdAmount: number | null | undefined): string {
    const value = Number(usdAmount ?? 0);
    const spec = this.currencySpec();
    const converted = Math.round(value * spec.rate);
    const sign = converted < 0 ? '-' : '';
    return `${sign}${spec.symbol}${Math.abs(converted).toLocaleString('en-US')}`;
  }

  private applyTheme(mode: ThemeMode): void {
    if (typeof document !== 'undefined') {
      document.documentElement.classList.toggle('dark', mode === 'dark');
    }
  }
}
