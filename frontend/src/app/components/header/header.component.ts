import { CommonModule } from '@angular/common';
import { Component, inject, signal } from '@angular/core';
import { FormsModule } from '@angular/forms';

import {
  AdminUserItem,
  ApiService,
  AuditEventItem,
  DatasetSample,
  DatasetSummary,
  LlmProviderOption,
  RateCardItem,
  WorkspaceDefaults,
} from '../../services/api.service';
import { FirebaseService, RbacRole } from '../../services/firebase.service';
import { CURRENCIES, CurrencyCode, ThemeService } from '../../services/theme.service';

const PROVIDER_MODELS: Record<Exclude<LlmProviderOption, 'builtin'>, string[]> = {
  gemini: ['gemini-2.0-flash', 'gemini-2.5-flash', 'gemini-2.5-pro'],
  openai: ['gpt-4o-mini', 'gpt-4o', 'gpt-4.1-mini'],
  anthropic: ['claude-3-5-sonnet-latest', 'claude-3-5-haiku-latest'],
};

@Component({
  selector: 'sp-header',
  standalone: true,
  imports: [CommonModule, FormsModule],
  template: `
    <header
      class="h-14 shrink-0 border-b border-[var(--sp-border)] bg-[var(--sp-surface)]/95 backdrop-blur-md px-3 sm:px-4 lg:px-5 flex items-center justify-between gap-2 z-20 overflow-hidden"
    >
      <!-- Brand Identity -->
      <div class="flex items-center gap-2 min-w-0 shrink">
        <div
          class="h-8 w-8 rounded-xl bg-gradient-to-br from-emerald-600 to-emerald-700 text-white flex items-center justify-center shrink-0 shadow-[0_2px_8px_rgba(4,120,87,0.22)]"
          aria-hidden="true"
        >
          <svg class="w-4 h-4" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2">
            <circle cx="12" cy="12" r="9" class="opacity-45" />
            <polygon points="15.5,8.5 13.4,13.4 8.5,15.5 10.6,10.6" fill="currentColor" stroke="none" />
          </svg>
        </div>
        <div class="min-w-0 flex items-center gap-2">
          <h1 class="text-[14.5px] font-bold tracking-[-0.02em] text-[var(--sp-text)] truncate">
            ScopePilot<span class="text-emerald-600 dark:text-emerald-400 font-semibold ml-1">AI</span>
          </h1>
          <span class="hidden 2xl:inline-block h-3.5 w-px bg-[var(--sp-border-strong)]"></span>
          <span class="hidden 2xl:inline-block text-[11px] font-medium text-[var(--sp-text-muted)] tracking-wide truncate">
            Executive Advisory &amp; Feasibility Studio
          </span>
        </div>
      </div>

      <!-- Utility & Action Controls -->
      <div class="flex items-center gap-1.5 shrink-0">
        <!-- Dataset Explorer Button -->
        <button
          id="dataset-explorer-btn"
          type="button"
          class="hidden md:inline-flex items-center gap-1 rounded-lg border border-[var(--sp-border-strong)] bg-[var(--sp-surface-2)] hover:bg-[var(--sp-surface-hover)] px-2.5 py-1.5 text-[11px] font-semibold text-[var(--sp-text-2)] hover:text-[var(--sp-text)] transition whitespace-nowrap"
          title="Explore & download the 1,200-row Go / Conditional Go / No-Go dataset"
          (click)="openDatasetModal()"
        >
          <span>Dataset</span>
        </button>

        <!-- Currency Switcher -->
        <select
          id="currency-select"
          aria-label="Display currency"
          class="hidden sm:block rounded-lg border border-[var(--sp-border-strong)] bg-[var(--sp-surface-2)] px-2 py-1.5 text-[11px] font-semibold text-[var(--sp-text-2)] focus:border-emerald-600 focus:outline-none cursor-pointer"
          [ngModel]="theme.currency()"
          (ngModelChange)="onCurrencyChange($event)"
        >
          @for (c of currencyCodes; track c) {
            <option [value]="c">{{ c }}</option>
          }
        </select>

        <!-- Light (Primary) / Dark (Sub-Theme) Toggle -->
        <button
          id="theme-toggle-btn"
          type="button"
          class="h-8 w-8 rounded-lg border border-[var(--sp-border-strong)] bg-[var(--sp-surface-2)] hover:bg-[var(--sp-surface-hover)] text-[var(--sp-text-2)] hover:text-[var(--sp-text)] flex items-center justify-center transition"
          [title]="theme.isDark() ? 'Switch to Light Theme' : 'Switch to Dark Theme'"
          [attr.aria-label]="theme.isDark() ? 'Switch to light theme' : 'Switch to dark theme'"
          (click)="toggleTheme()"
        >
          @if (theme.isDark()) {
            <svg class="w-3.5 h-3.5" fill="none" viewBox="0 0 24 24" stroke="currentColor" stroke-width="2">
              <circle cx="12" cy="12" r="4" />
              <path stroke-linecap="round" d="M12 2v2m0 16v2M4.93 4.93l1.41 1.41m11.32 11.32l1.41 1.41M2 12h2m16 0h2M4.93 19.07l1.41-1.41m11.32-11.32l1.41-1.41" />
            </svg>
          } @else {
            <svg class="w-3.5 h-3.5" fill="none" viewBox="0 0 24 24" stroke="currentColor" stroke-width="2">
              <path stroke-linecap="round" stroke-linejoin="round" d="M21 12.79A9 9 0 1111.21 3 7 7 0 0021 12.79z" />
            </svg>
          }
        </button>

        <!-- Live AI Model Connection Pill -->
        <button
          id="ai-settings-btn"
          type="button"
          class="inline-flex items-center gap-1.5 rounded-lg border px-2.5 py-1.5 text-[11px] font-semibold transition"
          [ngClass]="
            api.isLiveAiActive()
              ? 'border-emerald-500/35 bg-emerald-500/12 text-emerald-700 dark:text-emerald-300 hover:bg-emerald-500/20'
              : 'border-[var(--sp-border-strong)] bg-[var(--sp-surface-2)] text-[var(--sp-text-2)] hover:text-[var(--sp-text)] hover:bg-[var(--sp-surface-hover)]'
          "
          (click)="openAiModal()"
        >
          <span
            class="h-1.5 w-1.5 rounded-full shrink-0"
            [ngClass]="api.isLiveAiActive() ? 'bg-emerald-500' : 'bg-amber-500'"
          ></span>
          <span class="max-w-[84px] sm:max-w-[130px] truncate">
            {{ api.activeModelLabel() }}
          </span>
        </button>

        <!-- Admin Panel Button (Admin RBAC Only) -->
        @if (firebase.isAdmin()) {
          <button
            id="admin-panel-btn"
            type="button"
            class="rounded-lg border border-amber-500/35 bg-amber-500/12 px-2.5 py-1.5 text-[11px] font-semibold text-amber-700 dark:text-amber-300 hover:bg-amber-500/20 transition"
            (click)="openAdminModal()"
          >
            Admin
          </button>
        }

        <!-- Firebase Auth Sign-In / RBAC Identity -->
        @if (firebase.user(); as u) {
          <div class="flex items-center gap-1.5">
            <span
              class="hidden md:inline-flex items-center gap-1 rounded-md border border-[var(--sp-border-strong)] bg-[var(--sp-surface-2)] px-2 py-1 text-[10px] font-bold uppercase tracking-wider text-emerald-700 dark:text-emerald-300"
              [title]="u.email || u.displayName || 'Signed in'"
            >
              {{ firebase.role() }}
            </span>
            <button
              id="signout-btn"
              type="button"
              class="sp-btn-secondary px-2.5 py-1.5 text-[11px]"
              (click)="firebase.signOutUser()"
            >
              Sign out
            </button>
          </div>
        } @else {
          <button
            id="google-signin-btn"
            type="button"
            class="sp-btn-primary px-2.5 py-1.5 text-[11px] whitespace-nowrap"
            (click)="firebase.openLoginPage()"
          >
            Sign in
          </button>
        }

        <button
          id="new-session-btn"
          type="button"
          class="sp-btn-secondary px-2.5 py-1.5 text-[11px] whitespace-nowrap"
          [disabled]="api.isStreaming()"
          (click)="api.startNewSession()"
        >
          + New
        </button>
      </div>
    </header>

    <!-- Popup Blocked / Embedded Preview Sign-In Fallback Banner -->
    @if (firebase.needsExternalBrowser() && !firebase.isAuthenticated()) {
      <div
        class="bg-amber-500/12 border-b border-amber-500/30 px-4 py-2 text-xs text-amber-800 dark:text-amber-200 flex flex-wrap items-center justify-between gap-2"
      >
        <span>{{ firebase.authError() || 'Google Sign-In requires a top-level browser tab.' }}</span>
        <a
          [href]="firebase.getStandaloneUrl()"
          target="_blank"
          rel="noopener noreferrer"
          class="underline font-semibold"
        >
          Open in Browser to Sign In
        </a>
      </div>
    }

    <!-- Live AI Provider Modal -->
    @if (api.showAiModal()) {
      <div
        class="fixed inset-0 z-50 flex items-end sm:items-center justify-center bg-black/65 backdrop-blur-[3px] p-0 sm:p-4"
        (click)="closeAiModal()"
      >
        <div
          class="w-full sm:max-w-md rounded-t-2xl sm:rounded-2xl bg-[var(--sp-surface)] border border-[var(--sp-border-strong)] shadow-2xl p-5 space-y-4 max-h-[90dvh] overflow-y-auto"
          (click)="$event.stopPropagation()"
        >
          <div class="flex items-start justify-between gap-3">
            <div>
              <h2 class="text-sm font-bold text-[var(--sp-text)]">Connect Live AI Model</h2>
              <p class="text-xs text-[var(--sp-text-muted)] mt-0.5 leading-relaxed">
                Use Gemini, OpenAI, or Claude for unrestricted real-time consulting chat. Your API key stays only in your browser and is sent over HTTPS headers.
              </p>
            </div>
            <button
              type="button"
              aria-label="Close modal"
              class="rounded-lg p-1.5 text-[var(--sp-text-muted)] hover:bg-[var(--sp-surface-hover)] hover:text-[var(--sp-text)] transition"
              (click)="closeAiModal()"
            >
              ✕
            </button>
          </div>

          <div class="space-y-3">
            <label class="block space-y-1">
              <span class="text-xs font-semibold text-[var(--sp-text-2)]">AI Provider</span>
              <select
                id="llm-provider-select"
                [(ngModel)]="draftProvider"
                (ngModelChange)="onProviderChange($event)"
                class="sp-input w-full px-3 py-2 text-sm sm:text-xs"
              >
                <option value="gemini">Google Gemini (Free key via Google AI Studio)</option>
                <option value="openai">OpenAI (GPT-4o / GPT-4o-mini)</option>
                <option value="anthropic">Anthropic Claude (Sonnet / Haiku)</option>
                <option value="builtin">Built-In Advisory Engine (No API Key)</option>
              </select>
            </label>

            @if (draftProvider !== 'builtin') {
              <label class="block space-y-1">
                <span class="text-xs font-semibold text-[var(--sp-text-2)]">Model</span>
                <select
                  id="llm-model-select"
                  [(ngModel)]="draftModel"
                  class="sp-input w-full px-3 py-2 text-sm sm:text-xs"
                >
                  @for (m of availableModels(); track m) {
                    <option [value]="m">{{ m }}</option>
                  }
                </select>
              </label>

              <label class="block space-y-1">
                <span class="text-xs font-semibold text-[var(--sp-text-2)]">API Key</span>
                <input
                  id="llm-api-key-input"
                  type="password"
                  [(ngModel)]="draftApiKey"
                  autocomplete="off"
                  placeholder="Paste your API key..."
                  class="sp-input w-full px-3 py-2 text-sm sm:text-xs font-mono"
                />
              </label>
            }

            @if (testStatus(); as st) {
              <div
                class="rounded-lg border px-3 py-2 text-xs"
                [ngClass]="
                  st.ok
                    ? 'border-emerald-500/35 bg-emerald-500/12 text-emerald-700 dark:text-emerald-300'
                    : 'border-rose-500/35 bg-rose-500/12 text-rose-700 dark:text-rose-300'
                "
              >
                {{ st.message }}
              </div>
            }
          </div>

          <div class="flex flex-wrap items-center justify-end gap-2 pt-3 border-t border-[var(--sp-border)]">
            @if (api.isLiveAiActive()) {
              <button
                type="button"
                class="sp-btn-secondary mr-auto text-rose-600 dark:text-rose-400"
                (click)="disconnectAi()"
              >
                Disconnect Key
              </button>
            }
            <button type="button" class="sp-btn-secondary" (click)="closeAiModal()">
              Cancel
            </button>
            <button
              id="save-ai-settings-btn"
              type="button"
              class="sp-btn-accent"
              [disabled]="testing()"
              (click)="testAndSave()"
            >
              @if (testing()) {
                Testing...
              } @else if (draftProvider === 'builtin') {
                Use Built-In Mode
              } @else {
                Test &amp; Connect Live AI
              }
            </button>
          </div>
        </div>
      </div>
    }

    <!-- Admin RBAC, Defaults & Rate Card Modal -->
    @if (api.showAdminModal() && firebase.isAdmin()) {
      <div
        class="fixed inset-0 z-50 flex items-end sm:items-center justify-center bg-black/65 backdrop-blur-[3px] p-0 sm:p-4"
        (click)="api.showAdminModal.set(false)"
      >
        <div
          class="w-full sm:max-w-2xl rounded-t-2xl sm:rounded-2xl bg-[var(--sp-surface)] border border-[var(--sp-border-strong)] shadow-2xl p-5 space-y-4 max-h-[90dvh] overflow-y-auto"
          (click)="$event.stopPropagation()"
        >
          <div class="flex items-start justify-between gap-3">
            <div>
              <h2 class="text-sm font-bold text-[var(--sp-text)]">Admin Console (RBAC &amp; Pricing)</h2>
              <p class="text-xs text-[var(--sp-text-muted)] mt-0.5">
                Configure organization defaults, regional SQL rate cards, and user roles.
              </p>
            </div>
            <button
              type="button"
              class="rounded-lg p-1.5 text-[var(--sp-text-muted)] hover:bg-[var(--sp-surface-hover)] hover:text-[var(--sp-text)] transition"
              (click)="api.showAdminModal.set(false)"
            >
              ✕
            </button>
          </div>

          <!-- Admin Segmented Tabs -->
          <div class="inline-flex gap-1 rounded-xl bg-[var(--sp-surface-2)] border border-[var(--sp-border)] p-1">
            <button
              type="button"
              class="rounded-lg px-3 py-1.5 text-xs font-semibold transition"
              [ngClass]="
                adminTab() === 'defaults'
                  ? 'bg-emerald-600 text-white shadow-sm'
                  : 'text-[var(--sp-text-muted)] hover:text-[var(--sp-text)]'
              "
              (click)="adminTab.set('defaults')"
            >
              Defaults
            </button>
            <button
              type="button"
              class="rounded-lg px-3 py-1.5 text-xs font-semibold transition"
              [ngClass]="
                adminTab() === 'rates'
                  ? 'bg-emerald-600 text-white shadow-sm'
                  : 'text-[var(--sp-text-muted)] hover:text-[var(--sp-text)]'
              "
              (click)="loadAdminRates()"
            >
              Rate Cards
            </button>
            <button
              type="button"
              class="rounded-lg px-3 py-1.5 text-xs font-semibold transition"
              [ngClass]="
                adminTab() === 'users'
                  ? 'bg-emerald-600 text-white shadow-sm'
                  : 'text-[var(--sp-text-muted)] hover:text-[var(--sp-text)]'
              "
              (click)="loadAdminUsers()"
            >
              RBAC Users
            </button>
            <button
              type="button"
              class="rounded-lg px-3 py-1.5 text-xs font-semibold transition"
              [ngClass]="
                adminTab() === 'audit'
                  ? 'bg-emerald-600 text-white shadow-sm'
                  : 'text-[var(--sp-text-muted)] hover:text-[var(--sp-text)]'
              "
              (click)="loadAdminAudit()"
            >
              Security Audit
            </button>
          </div>

          @if (adminNotice(); as msg) {
            <div class="rounded-lg border border-emerald-500/35 bg-emerald-500/12 px-3 py-2 text-xs text-emerald-700 dark:text-emerald-300">
              {{ msg }}
            </div>
          }

          @if (adminTab() === 'defaults') {
            <div class="grid grid-cols-1 sm:grid-cols-2 gap-3">
              <label class="block space-y-1">
                <span class="text-xs font-semibold text-[var(--sp-text-2)]">Default Region</span>
                <select [(ngModel)]="draftDefaults.default_region" class="sp-input w-full px-3 py-2 text-xs">
                  <option value="MENA">MENA</option>
                  <option value="North America">North America</option>
                  <option value="Western Europe">Western Europe</option>
                  <option value="APAC">APAC</option>
                  <option value="LATAM">LATAM</option>
                </select>
              </label>

              <label class="block space-y-1">
                <span class="text-xs font-semibold text-[var(--sp-text-2)]">Default Currency</span>
                <select [(ngModel)]="draftDefaults.default_currency" class="sp-input w-full px-3 py-2 text-xs">
                  @for (c of currencyCodes; track c) {
                    <option [value]="c">{{ c }}</option>
                  }
                </select>
              </label>

              <label class="block space-y-1">
                <span class="text-xs font-semibold text-[var(--sp-text-2)]">Default Contingency (%)</span>
                <input
                  type="number"
                  min="0"
                  max="40"
                  [(ngModel)]="draftDefaults.default_contingency_percent"
                  class="sp-input w-full px-3 py-2 text-xs font-mono"
                />
              </label>

              <label class="block space-y-1">
                <span class="text-xs font-semibold text-[var(--sp-text-2)]">Preferred Strategy</span>
                <select [(ngModel)]="draftDefaults.default_strategy" class="sp-input w-full px-3 py-2 text-xs">
                  <option value="Hybrid">Hybrid</option>
                  <option value="Build">Build</option>
                  <option value="Buy">Buy</option>
                </select>
              </label>
            </div>
            <div class="flex justify-end pt-2">
              <button type="button" class="sp-btn-accent" (click)="saveDefaults()">
                Save Workspace Defaults
              </button>
            </div>
          }

          @if (adminTab() === 'rates') {
            <div class="space-y-3">
              <div class="flex items-center gap-2">
                <span class="text-xs font-semibold text-[var(--sp-text-2)]">Region:</span>
                <select
                  [(ngModel)]="adminRateRegion"
                  (ngModelChange)="loadAdminRates()"
                  class="sp-input px-2.5 py-1.5 text-xs"
                >
                  <option value="MENA">MENA</option>
                  <option value="North America">North America</option>
                  <option value="Western Europe">Western Europe</option>
                  <option value="APAC">APAC</option>
                  <option value="LATAM">LATAM</option>
                </select>
              </div>
              <div class="space-y-2 max-h-64 overflow-y-auto">
                @for (r of adminRates(); track r.id) {
                  <div class="flex items-center justify-between gap-2 rounded-lg border border-[var(--sp-border)] bg-[var(--sp-surface-2)] px-3 py-2">
                    <span class="text-xs font-medium text-[var(--sp-text)]">{{ r.role }}</span>
                    <div class="flex items-center gap-2">
                      <input
                        type="number"
                        min="20"
                        max="500"
                        [(ngModel)]="r.hourly_rate_usd"
                        class="sp-input w-24 px-2 py-1 text-xs font-mono text-right"
                      />
                      <button
                        type="button"
                        class="sp-btn-secondary px-2.5 py-1 text-[11px]"
                        (click)="saveRate(r)"
                      >
                        Save
                      </button>
                    </div>
                  </div>
                }
              </div>
            </div>
          }

          @if (adminTab() === 'users') {
            <div class="space-y-2 max-h-64 overflow-y-auto">
              @if (adminUsers().length === 0) {
                <p class="text-xs text-[var(--sp-text-muted)]">
                  Signed-in users appear here automatically once they authenticate with Google.
                </p>
              }
              @for (u of adminUsers(); track u.uid) {
                <div class="flex items-center justify-between gap-2 rounded-lg border border-[var(--sp-border)] bg-[var(--sp-surface-2)] px-3 py-2">
                  <div class="min-w-0">
                    <div class="text-xs font-semibold text-[var(--sp-text)] truncate">{{ u.display_name }}</div>
                    <div class="text-[11px] text-[var(--sp-text-muted)] truncate">{{ u.email }}</div>
                  </div>
                  <select
                    [ngModel]="u.role"
                    (ngModelChange)="changeUserRole(u.uid, $event)"
                    class="sp-input px-2 py-1 text-xs font-semibold"
                  >
                    <option value="client">Client</option>
                    <option value="consultant">Consultant</option>
                    <option value="admin">Admin</option>
                  </select>
                </div>
              }
            </div>
          }

          @if (adminTab() === 'audit') {
            <div class="space-y-2 max-h-64 overflow-y-auto">
              @if (adminAudit().length === 0) {
                <p class="text-xs text-[var(--sp-text-muted)]">
                  No security events logged yet in this instance.
                </p>
              }
              @for (ev of adminAudit(); track ev.id) {
                <div class="rounded-lg border border-[var(--sp-border)] bg-[var(--sp-surface-2)] px-3 py-2 text-[11px] space-y-0.5">
                  <div class="flex items-center justify-between gap-2">
                    <span class="font-mono font-bold text-[var(--sp-text)]">{{ ev.action }}</span>
                    <span
                      class="rounded px-1.5 py-0.5 text-[9.5px] font-bold uppercase"
                      [ngClass]="
                        ev.outcome === 'allowed'
                          ? 'bg-emerald-500/12 text-emerald-700 dark:text-emerald-300'
                          : 'bg-rose-500/12 text-rose-700 dark:text-rose-300'
                      "
                    >
                      {{ ev.outcome }}
                    </span>
                  </div>
                  <div class="text-[var(--sp-text-2)] truncate">
                    Actor: <span class="font-mono">{{ ev.actor }}</span>
                    @if (ev.resource) {
                      · Resource: <span class="font-mono">{{ ev.resource }}</span>
                    }
                  </div>
                  @if (ev.detail) {
                    <div class="text-[var(--sp-text-muted)] truncate">{{ ev.detail }}</div>
                  }
                </div>
              }
            </div>
          }
        </div>
      </div>
    }

    <!-- Feasibility Dataset Explorer & Download Modal -->
    @if (api.showDatasetModal()) {
      <div
        class="fixed inset-0 z-50 flex items-end sm:items-center justify-center bg-black/65 backdrop-blur-[3px] p-0 sm:p-4"
        (click)="api.showDatasetModal.set(false)"
      >
        <div
          class="w-full sm:max-w-4xl rounded-t-2xl sm:rounded-2xl bg-[var(--sp-surface)] border border-[var(--sp-border-strong)] shadow-2xl p-5 space-y-4 max-h-[90dvh] flex flex-col overflow-hidden"
          (click)="$event.stopPropagation()"
        >
          <div class="flex items-start justify-between gap-3 shrink-0">
            <div>
              <h2 class="text-sm font-bold text-[var(--sp-text)]">
                ScopePilot Feasibility Dataset (1,200 Ground-Truth Cases)
              </h2>
              <p class="text-xs text-[var(--sp-text-muted)] mt-0.5">
                Deterministic Go, Conditional Go, and No-Go project briefs across 12 industries &amp; 5 regions—ready for ML fine-tuning, evaluation, or one-click testing in chat.
              </p>
            </div>
            <button
              type="button"
              aria-label="Close dataset modal"
              class="rounded-lg p-1.5 text-[var(--sp-text-muted)] hover:bg-[var(--sp-surface-hover)] hover:text-[var(--sp-text)] transition"
              (click)="api.showDatasetModal.set(false)"
            >
              ✕
            </button>
          </div>

          @if (datasetSummary(); as ds) {
            <!-- Verdict Breakdown & Download Bar -->
            <div class="flex flex-wrap items-center justify-between gap-3 shrink-0">
              <div class="flex flex-wrap items-center gap-1.5">
                <button
                  type="button"
                  class="rounded-lg px-2.5 py-1 text-[11px] font-semibold border transition"
                  [ngClass]="
                    datasetVerdictFilter === 'all'
                      ? 'bg-ink-900 text-white border-ink-900 dark:bg-emerald-600 dark:border-emerald-600'
                      : 'bg-[var(--sp-surface-2)] text-[var(--sp-text-2)] border-[var(--sp-border)]'
                  "
                  (click)="filterDataset('all')"
                >
                  All ({{ ds.total_records }})
                </button>
                <button
                  type="button"
                  class="rounded-lg px-2.5 py-1 text-[11px] font-semibold border transition"
                  [ngClass]="
                    datasetVerdictFilter === 'Go'
                      ? 'bg-emerald-600 text-white border-emerald-600'
                      : 'bg-emerald-500/10 text-emerald-700 dark:text-emerald-300 border-emerald-500/25'
                  "
                  (click)="filterDataset('Go')"
                >
                  Go ({{ ds.verdict_distribution['Go'] || 0 }})
                </button>
                <button
                  type="button"
                  class="rounded-lg px-2.5 py-1 text-[11px] font-semibold border transition"
                  [ngClass]="
                    datasetVerdictFilter === 'Conditional Go'
                      ? 'bg-amber-600 text-white border-amber-600'
                      : 'bg-amber-500/10 text-amber-700 dark:text-amber-300 border-amber-500/25'
                  "
                  (click)="filterDataset('Conditional Go')"
                >
                  Conditional Go ({{ ds.verdict_distribution['Conditional Go'] || 0 }})
                </button>
                <button
                  type="button"
                  class="rounded-lg px-2.5 py-1 text-[11px] font-semibold border transition"
                  [ngClass]="
                    datasetVerdictFilter === 'No-Go'
                      ? 'bg-rose-600 text-white border-rose-600'
                      : 'bg-rose-500/10 text-rose-700 dark:text-rose-300 border-rose-500/25'
                  "
                  (click)="filterDataset('No-Go')"
                >
                  No-Go ({{ ds.verdict_distribution['No-Go'] || 0 }})
                </button>
              </div>

              <div class="flex items-center gap-2">
                <a
                  [href]="api.getDatasetDownloadUrl('csv')"
                  download="scopepilot_feasibility_dataset.csv"
                  class="sp-btn-accent px-3 py-1.5 text-[11px]"
                >
                  Download CSV
                </a>
                <a
                  [href]="api.getDatasetDownloadUrl('jsonl')"
                  download="scopepilot_feasibility_dataset.jsonl"
                  class="sp-btn-secondary px-3 py-1.5 text-[11px]"
                >
                  Download JSONL
                </a>
              </div>
            </div>

            <!-- Preview Table -->
            <div class="flex-1 overflow-y-auto border border-[var(--sp-border)] rounded-xl">
              <table class="w-full text-left border-collapse text-xs">
                <thead class="sticky top-0 bg-[var(--sp-surface-2)] border-b border-[var(--sp-border)] text-[10.5px] uppercase tracking-wider text-[var(--sp-text-muted)]">
                  <tr>
                    <th class="py-2 px-3 font-semibold">ID / Domain</th>
                    <th class="py-2 px-3 font-semibold">Project Brief</th>
                    <th class="py-2 px-3 font-semibold text-right">Budget vs CapEx</th>
                    <th class="py-2 px-3 font-semibold text-right">ROI / Score</th>
                    <th class="py-2 px-3 font-semibold">Verdict</th>
                    <th class="py-2 px-3 font-semibold text-right">Test</th>
                  </tr>
                </thead>
                <tbody class="divide-y divide-[var(--sp-border)]">
                  @for (row of ds.samples; track row.id) {
                    <tr class="hover:bg-[var(--sp-surface-2)]/60 transition">
                      <td class="py-2.5 px-3 align-top whitespace-nowrap">
                        <div class="font-mono font-bold text-[var(--sp-text)]">{{ row.id }}</div>
                        <div class="text-[10.5px] text-[var(--sp-text-muted)] capitalize">
                          {{ row.domain.replace('_', ' ') }} · {{ row.region }}
                        </div>
                      </td>
                      <td class="py-2.5 px-3 align-top text-[11px] text-[var(--sp-text-2)] max-w-sm">
                        <p class="line-clamp-2 leading-snug">{{ row.text }}</p>
                      </td>
                      <td class="py-2.5 px-3 align-top text-right font-mono text-[11px] whitespace-nowrap sp-tabular">
                        <div class="text-[var(--sp-text)]">{{ theme.formatMoney(row.stated_budget_usd) }}</div>
                        <div class="text-[10px] text-[var(--sp-text-muted)]">vs {{ theme.formatMoney(row.estimated_capex_usd) }}</div>
                      </td>
                      <td class="py-2.5 px-3 align-top text-right font-mono text-[11px] whitespace-nowrap sp-tabular">
                        <div [ngClass]="row.roi_percent >= 0 ? 'text-emerald-600 dark:text-emerald-400' : 'text-rose-600 dark:text-rose-400'">
                          {{ row.roi_percent }}%
                        </div>
                        <div class="text-[10px] text-[var(--sp-text-muted)]">{{ row.overall_score }}/100</div>
                      </td>
                      <td class="py-2.5 px-3 align-top whitespace-nowrap">
                        <span
                          class="rounded-md px-2 py-0.5 text-[10px] font-bold uppercase"
                          [ngClass]="
                            row.verdict === 'Go'
                              ? 'bg-emerald-500/12 text-emerald-700 dark:text-emerald-300 border border-emerald-500/25'
                              : row.verdict === 'Conditional Go'
                                ? 'bg-amber-500/12 text-amber-700 dark:text-amber-300 border border-amber-500/25'
                                : 'bg-rose-500/12 text-rose-700 dark:text-rose-300 border border-rose-500/25'
                          "
                        >
                          {{ row.verdict }}
                        </span>
                      </td>
                      <td class="py-2.5 px-3 align-top text-right whitespace-nowrap">
                        <button
                          type="button"
                          class="text-[11px] font-semibold text-emerald-600 dark:text-emerald-400 hover:underline"
                          (click)="runDatasetSample(row)"
                        >
                          Run →
                        </button>
                      </td>
                    </tr>
                  }
                </tbody>
              </table>
            </div>
          } @else {
            <div class="py-10 text-center text-xs text-[var(--sp-text-muted)]">
              Loading feasibility dataset...
            </div>
          }
        </div>
      </div>
    }
  `,
})
export class HeaderComponent {
  readonly api = inject(ApiService);
  readonly firebase = inject(FirebaseService);
  readonly theme = inject(ThemeService);

  readonly currencyCodes = Object.keys(CURRENCIES) as CurrencyCode[];

  draftProvider: LlmProviderOption = 'gemini';
  draftModel = 'gemini-2.0-flash';
  draftApiKey = '';

  readonly testing = signal<boolean>(false);
  readonly testStatus = signal<{ ok: boolean; message: string } | null>(null);

  // Dataset modal state
  readonly datasetSummary = signal<DatasetSummary | null>(null);
  datasetVerdictFilter = 'all';

  // Admin modal state
  readonly adminTab = signal<'defaults' | 'rates' | 'users' | 'audit'>('defaults');
  readonly adminNotice = signal<string | null>(null);
  readonly adminRates = signal<RateCardItem[]>([]);
  readonly adminUsers = signal<AdminUserItem[]>([]);
  readonly adminAudit = signal<AuditEventItem[]>([]);
  adminRateRegion = 'MENA';
  draftDefaults: WorkspaceDefaults = {
    default_region: 'MENA',
    default_currency: 'USD',
    default_contingency_percent: 15,
    default_strategy: 'Hybrid',
  };

  async loadAdminAudit(): Promise<void> {
    this.adminTab.set('audit');
    this.adminNotice.set(null);
    try {
      const events = await this.api.getSecurityAuditLog();
      this.adminAudit.set(events);
    } catch {
      this.adminNotice.set('Unable to load security audit log. Verify Admin sign-in.');
    }
  }

  async openDatasetModal(): Promise<void> {
    this.api.showDatasetModal.set(true);
    await this.filterDataset(this.datasetVerdictFilter);
  }

  async filterDataset(verdict: string): Promise<void> {
    this.datasetVerdictFilter = verdict;
    try {
      const summary = await this.api.getDatasetSummary(verdict, undefined, 40);
      this.datasetSummary.set(summary);
    } catch {
      this.datasetSummary.set(null);
    }
  }

  runDatasetSample(row: DatasetSample): void {
    this.api.showDatasetModal.set(false);
    this.api.startNewSession();
    void this.api.sendMessage(row.text, true, row.region);
  }

  availableModels(): string[] {
    if (this.draftProvider === 'builtin') {
      return [];
    }
    return PROVIDER_MODELS[this.draftProvider];
  }

  toggleTheme(): void {
    this.theme.toggleTheme();
    void this.firebase.saveUserPreferences(
      this.api.defaults().default_region,
      this.theme.currency(),
      this.theme.theme(),
    );
  }

  onCurrencyChange(code: CurrencyCode): void {
    this.theme.setCurrency(code);
    void this.firebase.saveUserPreferences(
      this.api.defaults().default_region,
      code,
      this.theme.theme(),
    );
  }

  openAiModal(): void {
    const curr = this.api.llmConfig();
    this.draftProvider = curr.provider === 'builtin' ? 'gemini' : curr.provider;
    this.draftModel = curr.model || PROVIDER_MODELS.gemini[0];
    this.draftApiKey = curr.apiKey;
    this.testStatus.set(null);
    this.api.showAiModal.set(true);
  }

  closeAiModal(): void {
    this.api.showAiModal.set(false);
  }

  onProviderChange(provider: LlmProviderOption): void {
    this.testStatus.set(null);
    if (provider !== 'builtin') {
      this.draftModel = PROVIDER_MODELS[provider][0];
    }
  }

  disconnectAi(): void {
    this.api.saveLlmConfig({
      provider: 'builtin',
      model: 'gemini-2.0-flash',
      apiKey: '',
      verified: false,
    });
    this.draftApiKey = '';
    this.api.showAiModal.set(false);
  }

  async testAndSave(): Promise<void> {
    if (this.draftProvider === 'builtin') {
      this.disconnectAi();
      return;
    }
    if (!this.draftApiKey.trim()) {
      this.testStatus.set({ ok: false, message: 'Please enter an API key first.' });
      return;
    }

    this.testing.set(true);
    this.testStatus.set(null);
    try {
      const res = await this.api.testLlmConnection(
        this.draftProvider,
        this.draftModel,
        this.draftApiKey,
      );
      this.api.saveLlmConfig({
        provider: this.draftProvider,
        model: res.model,
        apiKey: this.draftApiKey.trim(),
        verified: true,
      });
      this.testStatus.set({
        ok: true,
        message: `Connected to ${res.provider} (${res.model})! Live AI chat is active.`,
      });
      setTimeout(() => this.api.showAiModal.set(false), 650);
    } catch (err) {
      const detail =
        (err as { error?: { detail?: string }; message?: string })?.error?.detail ??
        (err instanceof Error ? err.message : 'Connection test failed.');
      this.testStatus.set({ ok: false, message: detail });
    } finally {
      this.testing.set(false);
    }
  }

  openAdminModal(): void {
    this.draftDefaults = { ...this.api.defaults() };
    this.adminNotice.set(null);
    this.adminTab.set('defaults');
    this.api.showAdminModal.set(true);
  }

  async saveDefaults(): Promise<void> {
    this.adminNotice.set(null);
    await this.api.updateWorkspaceDefaults(this.draftDefaults);
    this.adminNotice.set('Workspace defaults saved to backend & Firestore.');
  }

  async loadAdminRates(): Promise<void> {
    this.adminTab.set('rates');
    this.adminNotice.set(null);
    try {
      const rates = await this.api.getRateCards(this.adminRateRegion);
      this.adminRates.set(rates);
    } catch {
      this.adminNotice.set('Unable to load rate cards. Verify Admin sign-in.');
    }
  }

  async saveRate(item: RateCardItem): Promise<void> {
    await this.api.updateRateCard(item.region, item.role, Number(item.hourly_rate_usd));
    this.adminNotice.set(`Updated ${item.role} (${item.region}) to $${item.hourly_rate_usd}/hr.`);
  }

  async loadAdminUsers(): Promise<void> {
    this.adminTab.set('users');
    this.adminNotice.set(null);
    try {
      const users = await this.api.getAdminUsers();
      this.adminUsers.set(users);
    } catch {
      this.adminNotice.set('Unable to load users.');
    }
  }

  async changeUserRole(uid: string, role: RbacRole): Promise<void> {
    await this.api.updateAdminUserRole(uid, role);
    this.adminNotice.set(`Updated user role to ${role}.`);
    await this.loadAdminUsers();
  }
}
