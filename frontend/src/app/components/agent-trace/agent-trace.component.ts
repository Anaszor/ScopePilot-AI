import { CommonModule } from '@angular/common';
import { Component, computed, inject, signal } from '@angular/core';

import { ApiService } from '../../services/api.service';

@Component({
  selector: 'sp-agent-trace',
  standalone: true,
  imports: [CommonModule],
  template: `
    @if (api.traceEvents().length > 0 || api.isStreaming()) {
      <section class="border-t border-slate-200 bg-slate-50/95">
        <button
          id="toggle-agent-trace-btn"
          type="button"
          class="w-full px-4 py-2 flex items-center justify-between text-left hover:bg-slate-100/80 transition"
          (click)="expanded.set(!expanded())"
        >
          <div class="flex items-center gap-2 min-w-0">
            <span
              class="h-2 w-2 rounded-full shrink-0"
              [ngClass]="
                api.isStreaming()
                  ? 'bg-brand-600 animate-pulse'
                  : 'bg-emerald-600'
              "
            ></span>
            <span class="text-xs font-semibold text-ink-900">
              Multi-Agent Trace
            </span>
            <span class="text-[11px] font-mono text-slate-500 truncate">
              {{ latestSummary() }}
            </span>
          </div>
          <span class="text-[11px] font-medium text-slate-500 shrink-0 ml-2">
            {{ api.traceEvents().length }} events ·
            {{ expanded() ? 'Hide' : 'Show' }}
          </span>
        </button>

        @if (expanded()) {
          <div
            class="max-h-48 overflow-y-auto px-4 pb-3 space-y-1.5 font-mono text-[11px]"
          >
            @for (ev of api.traceEvents(); track $index) {
              <div
                class="flex items-start gap-2 rounded-md border border-slate-200/80 bg-white px-2.5 py-1.5"
              >
                <span
                  class="shrink-0 rounded px-1.5 py-0.5 text-[10px] font-semibold uppercase"
                  [ngClass]="badgeClass(ev.status)"
                >
                  {{ ev.agent }}
                </span>
                <div class="min-w-0 flex-1 text-slate-700 leading-snug">
                  {{ ev.message }}
                </div>
                @if (ev.duration_ms !== null && ev.duration_ms !== undefined) {
                  <span class="shrink-0 text-[10px] text-slate-400">
                    {{ ev.duration_ms }}ms
                  </span>
                }
              </div>
            }
          </div>
        }
      </section>
    }
  `,
})
export class AgentTraceComponent {
  readonly api = inject(ApiService);
  readonly expanded = signal<boolean>(true);

  readonly latestSummary = computed(() => {
    const events = this.api.traceEvents();
    if (events.length === 0) {
      return 'Initializing LangGraph StateGraph...';
    }
    const last = events[events.length - 1];
    return `${last.agent}: ${last.message}`;
  });

  badgeClass(status: string): string {
    switch (status) {
      case 'completed':
        return 'bg-emerald-50 text-emerald-800 border border-emerald-200';
      case 'tool_call':
        return 'bg-blue-50 text-blue-800 border border-blue-200';
      case 'retrying':
      case 'warning':
        return 'bg-amber-50 text-amber-800 border border-amber-200';
      case 'error':
        return 'bg-rose-50 text-rose-800 border border-rose-200';
      default:
        return 'bg-slate-100 text-slate-700 border border-slate-200';
    }
  }
}
