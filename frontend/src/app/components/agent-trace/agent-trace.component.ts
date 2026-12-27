import { CommonModule } from '@angular/common';
import { Component, computed, inject, signal } from '@angular/core';

import { ApiService } from '../../services/api.service';

@Component({
  selector: 'sp-agent-trace',
  standalone: true,
  imports: [CommonModule],
  template: `
    @if (api.traceEvents().length > 0 || api.isStreaming()) {
      <section class="border-t border-[var(--sp-border)] bg-[var(--sp-surface-2)]/85">
        <button
          id="toggle-agent-trace-btn"
          type="button"
          class="w-full px-4 py-2 flex items-center justify-between text-left hover:bg-[var(--sp-surface-hover)] transition"
          (click)="expanded.set(!expanded())"
        >
          <div class="flex items-center gap-2 min-w-0">
            <span
              class="h-2 w-2 rounded-full shrink-0"
              [ngClass]="
                api.isStreaming()
                  ? 'bg-emerald-500 animate-pulse'
                  : 'bg-emerald-500/80'
              "
            ></span>
            <span class="text-[11px] font-semibold text-[var(--sp-text)] shrink-0">
              Agent Trace
            </span>
            <span class="text-[11px] font-mono text-[var(--sp-text-muted)] truncate">
              {{ latestSummary() }}
            </span>
          </div>
          <span class="text-[10.5px] font-medium text-[var(--sp-text-muted)] shrink-0 ml-2">
            {{ api.traceEvents().length }} · {{ expanded() ? 'Hide' : 'Show' }}
          </span>
        </button>

        @if (expanded()) {
          <div
            class="max-h-44 overflow-y-auto px-3.5 pb-2.5 space-y-1.5 font-mono text-[11px]"
          >
            @for (ev of api.traceEvents(); track $index) {
              <div
                class="flex items-start gap-2 rounded-lg border border-[var(--sp-border)] bg-[var(--sp-surface)] px-2.5 py-1.5"
              >
                <span
                  class="shrink-0 rounded px-1.5 py-0.5 text-[10px] font-semibold uppercase"
                  [ngClass]="badgeClass(ev.status)"
                >
                  {{ ev.agent }}
                </span>
                <div class="min-w-0 flex-1 text-[var(--sp-text-2)] leading-snug">
                  {{ ev.message }}
                </div>
                @if (ev.duration_ms !== null && ev.duration_ms !== undefined) {
                  <span class="shrink-0 text-[10px] text-[var(--sp-text-muted)] sp-tabular">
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
        return 'bg-emerald-500/12 text-emerald-700 dark:text-emerald-300 border border-emerald-500/25';
      case 'tool_call':
        return 'bg-teal-500/12 text-teal-700 dark:text-teal-300 border border-teal-500/25';
      case 'retrying':
      case 'warning':
        return 'bg-amber-500/12 text-amber-700 dark:text-amber-300 border border-amber-500/25';
      case 'error':
        return 'bg-rose-500/12 text-rose-700 dark:text-rose-300 border border-rose-500/25';
      default:
        return 'bg-[var(--sp-surface-2)] text-[var(--sp-text-2)] border border-[var(--sp-border)]';
    }
  }
}
