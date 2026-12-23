import { CommonModule } from '@angular/common';
import { Component, inject, signal } from '@angular/core';
import { FormsModule } from '@angular/forms';

import { ApiService, LlmProviderOption } from '../../services/api.service';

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
      class="h-14 shrink-0 border-b border-slate-200/90 bg-white px-3 sm:px-5 lg:px-6 flex items-center justify-between gap-2"
    >
      <div class="flex items-center gap-2.5 min-w-0">
        <div
          class="h-8 w-8 rounded-lg bg-ink-900 text-white flex items-center justify-center font-bold text-xs tracking-tight shrink-0"
          aria-hidden="true"
        >
          SP
        </div>
        <div class="min-w-0">
          <div class="flex items-center gap-2">
            <h1 class="text-sm font-bold tracking-[-0.02em] text-ink-900 truncate">
              ScopePilot AI
            </h1>
            <span class="hidden md:inline-block text-[11px] font-medium text-slate-400">
              Advisory &amp; Feasibility Studio
            </span>
          </div>
        </div>
      </div>

      <div class="flex items-center gap-1.5 sm:gap-2.5 shrink-0">
        <!-- Live AI Model Connection Button (visible on mobile & desktop) -->
        <button
          id="ai-settings-btn"
          type="button"
          class="inline-flex items-center gap-1.5 rounded-lg border px-2.5 py-1.5 text-[11px] font-semibold transition"
          [ngClass]="
            api.isLiveAiActive()
              ? 'border-emerald-200 bg-emerald-50 text-emerald-900 hover:bg-emerald-100'
              : 'border-brand-200 bg-brand-50 text-brand-800 hover:bg-brand-100'
          "
          (click)="openAiModal()"
        >
          <span
            class="h-2 w-2 rounded-full shrink-0"
            [ngClass]="api.isLiveAiActive() ? 'bg-emerald-500' : 'bg-brand-600'"
          ></span>
          <span class="max-w-[115px] sm:max-w-[180px] truncate">
            {{ api.activeModelLabel() }}
          </span>
        </button>

        @if (api.sessions().length > 0) {
          <select
            id="session-history-select"
            aria-label="Recent advisory sessions"
            class="hidden md:block max-w-[190px] truncate rounded-lg border border-slate-200 bg-white px-2.5 py-1.5 text-xs text-ink-800 focus:border-brand-600 focus:outline-none"
            [value]="api.sessionId() ?? ''"
            (change)="onSessionSelect($event)"
          >
            <option value="">Recent Sessions ({{ api.sessions().length }})</option>
            @for (sess of api.sessions(); track sess.id) {
              <option [value]="sess.id">{{ sess.title }}</option>
            }
          </select>
        }

        <button
          id="new-session-btn"
          type="button"
          class="sp-btn-secondary px-2.5 sm:px-3.5 py-1.5"
          [disabled]="api.isStreaming()"
          (click)="api.startNewSession()"
        >
          <span>+ New</span>
          <span class="hidden sm:inline">Session</span>
        </button>
      </div>
    </header>

    <!-- Live AI Provider Modal -->
    @if (api.showAiModal()) {
      <div
        class="fixed inset-0 z-50 flex items-end sm:items-center justify-center bg-slate-900/50 backdrop-blur-[1px] p-0 sm:p-4"
        (click)="closeAiModal()"
      >
        <div
          class="w-full sm:max-w-md rounded-t-2xl sm:rounded-2xl bg-white border border-slate-200 shadow-xl p-5 space-y-4 max-h-[90dvh] overflow-y-auto"
          (click)="$event.stopPropagation()"
        >
          <div class="flex items-start justify-between gap-3">
            <div>
              <h2 class="text-sm font-bold text-ink-900">Connect Live AI Model</h2>
              <p class="text-xs text-slate-500 mt-0.5">
                Use a real frontier LLM (Gemini, OpenAI, or Claude) for live consulting conversations. Your key stays in your browser and is sent only over HTTPS headers—never stored on the server.
              </p>
            </div>
            <button
              type="button"
              aria-label="Close modal"
              class="rounded-md p-1 text-slate-400 hover:bg-slate-100 hover:text-ink-900"
              (click)="closeAiModal()"
            >
              ✕
            </button>
          </div>

          <div class="space-y-3">
            <label class="block space-y-1">
              <span class="text-xs font-semibold text-ink-800">AI Provider</span>
              <select
                id="llm-provider-select"
                [(ngModel)]="draftProvider"
                (ngModelChange)="onProviderChange($event)"
                class="w-full rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm sm:text-xs text-ink-900 focus:border-brand-600 focus:outline-none"
              >
                <option value="gemini">Google Gemini (Free key via Google AI Studio)</option>
                <option value="openai">OpenAI (GPT-4o / GPT-4o-mini)</option>
                <option value="anthropic">Anthropic Claude (Sonnet / Haiku)</option>
                <option value="builtin">Built-In Advisory Engine (No API Key)</option>
              </select>
            </label>

            @if (draftProvider !== 'builtin') {
              <label class="block space-y-1">
                <span class="text-xs font-semibold text-ink-800">Model</span>
                <select
                  id="llm-model-select"
                  [(ngModel)]="draftModel"
                  class="w-full rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm sm:text-xs text-ink-900 focus:border-brand-600 focus:outline-none"
                >
                  @for (m of availableModels(); track m) {
                    <option [value]="m">{{ m }}</option>
                  }
                </select>
              </label>

              <label class="block space-y-1">
                <span class="text-xs font-semibold text-ink-800">API Key</span>
                <input
                  id="llm-api-key-input"
                  type="password"
                  [(ngModel)]="draftApiKey"
                  autocomplete="off"
                  placeholder="Paste your API key..."
                  class="w-full rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm sm:text-xs font-mono text-ink-900 focus:border-brand-600 focus:outline-none"
                />
              </label>
            }

            @if (testStatus(); as st) {
              <div
                class="rounded-lg border px-3 py-2 text-xs"
                [ngClass]="
                  st.ok
                    ? 'border-emerald-200 bg-emerald-50 text-emerald-900'
                    : 'border-rose-200 bg-rose-50 text-rose-800'
                "
              >
                {{ st.message }}
              </div>
            }
          </div>

          <div class="flex flex-wrap items-center justify-end gap-2 pt-2 border-t border-slate-100">
            @if (api.isLiveAiActive()) {
              <button
                type="button"
                class="sp-btn-secondary mr-auto text-rose-700 border-rose-200 hover:bg-rose-50"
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
  `,
})
export class HeaderComponent {
  readonly api = inject(ApiService);

  draftProvider: LlmProviderOption = 'gemini';
  draftModel = 'gemini-2.0-flash';
  draftApiKey = '';

  readonly testing = signal<boolean>(false);
  readonly testStatus = signal<{ ok: boolean; message: string } | null>(null);

  availableModels(): string[] {
    if (this.draftProvider === 'builtin') {
      return [];
    }
    return PROVIDER_MODELS[this.draftProvider];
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
        message: `Connected to ${res.provider} (${res.model})! Live AI chat is now active.`,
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

  onSessionSelect(event: Event): void {
    const value = (event.target as HTMLSelectElement).value;
    if (value) {
      void this.api.selectSession(value);
    }
  }
}
