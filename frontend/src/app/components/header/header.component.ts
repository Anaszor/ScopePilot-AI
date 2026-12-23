import { CommonModule } from '@angular/common';
import { Component, inject } from '@angular/core';

import { ApiService } from '../../services/api.service';

@Component({
  selector: 'sp-header',
  standalone: true,
  imports: [CommonModule],
  template: `
    <header
      class="h-14 shrink-0 border-b border-slate-200/90 bg-white px-4 lg:px-6 flex items-center justify-between gap-4"
    >
      <div class="flex items-center gap-3 min-w-0">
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
            <span
              class="hidden sm:inline-block text-[11px] font-medium text-slate-400"
            >
              Advisory &amp; Feasibility Studio
            </span>
          </div>
        </div>
      </div>

      <div class="flex items-center gap-2.5 shrink-0">
        @if (api.health(); as h) {
          <div
            class="hidden md:flex items-center gap-2 rounded-lg border border-slate-200 bg-slate-50 px-2.5 py-1 text-[11px] font-medium text-slate-700"
            [title]="'LLM: ' + h.llm_provider + ' | Embeddings: ' + h.embedding_provider"
          >
            <span
              class="h-2 w-2 rounded-full"
              [ngClass]="h.status === 'healthy' ? 'bg-emerald-500' : 'bg-amber-500'"
            ></span>
            @if (h.demo_mode) {
              <span class="font-semibold text-ink-900">DEMO MODE</span>
              <span class="text-slate-400">·</span>
            }
            <span class="font-mono text-[10px] uppercase text-slate-600">{{
              h.llm_provider
            }}</span>
          </div>
        }

        @if (api.sessions().length > 0) {
          <select
            id="session-history-select"
            aria-label="Recent advisory sessions"
            class="hidden sm:block max-w-[200px] truncate rounded-lg border border-slate-200 bg-white px-2.5 py-1.5 text-xs text-ink-800 focus:border-brand-600 focus:outline-none"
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
          class="sp-btn-secondary"
          [disabled]="api.isStreaming()"
          (click)="api.startNewSession()"
        >
          + New Session
        </button>
      </div>
    </header>
  `,
})
export class HeaderComponent {
  readonly api = inject(ApiService);

  onSessionSelect(event: Event): void {
    const value = (event.target as HTMLSelectElement).value;
    if (value) {
      void this.api.selectSession(value);
    }
  }
}
