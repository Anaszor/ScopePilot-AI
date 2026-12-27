import { CommonModule } from '@angular/common';
import {
  Component,
  ElementRef,
  ViewChild,
  computed,
  effect,
  inject,
  signal,
} from '@angular/core';
import { FormsModule } from '@angular/forms';

import { ApiService } from '../../services/api.service';
import { AgentTraceComponent } from '../agent-trace/agent-trace.component';

@Component({
  selector: 'sp-chat-pane',
  standalone: true,
  imports: [CommonModule, FormsModule, AgentTraceComponent],
  template: `
    <aside
      class="flex flex-col h-full bg-[var(--sp-surface)] lg:border-r border-[var(--sp-border)] min-h-0"
    >
      <!-- Minimal Top Bar -->
      <div
        class="h-11 px-4 border-b border-[var(--sp-border)] flex items-center justify-between gap-2 shrink-0"
      >
        <div class="flex items-center gap-2 min-w-0">
          <span class="text-[11px] font-semibold uppercase tracking-[0.08em] text-[var(--sp-text-muted)]">
            Conversation
          </span>
          @if (api.sessions().length > 0) {
            <span class="text-[var(--sp-border-strong)]">/</span>
            <select
              aria-label="Recent advisory sessions"
              class="max-w-[165px] truncate bg-transparent border-0 text-[11px] font-medium text-[var(--sp-text)] focus:outline-none cursor-pointer"
              [value]="api.sessionId() ?? ''"
              (change)="onSessionSelect($event)"
            >
              <option value="">Recent ({{ api.sessions().length }})</option>
              @for (sess of api.sessions(); track sess.id) {
                <option [value]="sess.id">{{ sess.title }}</option>
              }
            </select>
          }
        </div>

        <div class="flex items-center gap-1.5 shrink-0">
          @if (hasConversation() && !api.activeProposal()) {
            <button
              id="generate-proposal-now-btn"
              type="button"
              class="sp-btn-accent px-2.5 py-1 text-[11px]"
              [disabled]="api.isStreaming()"
              (click)="generateNow()"
            >
              Generate Now
            </button>
          } @else if (api.activeProposal()) {
            <button
              id="regenerate-proposal-btn"
              type="button"
              class="sp-btn-secondary px-2.5 py-1 text-[11px]"
              [disabled]="api.isStreaming()"
              (click)="generateNow()"
            >
              Recalculate
            </button>
          }
        </div>
      </div>

      <!-- Messages scroll container -->
      <div
        #messagesContainer
        class="flex-1 overflow-y-auto px-5 py-6 space-y-5 min-h-0"
      >
        @if (api.messages().length === 0) {
          <div class="h-full flex flex-col justify-center max-w-md mx-auto space-y-7 py-4">
            <div class="space-y-2">
              <h3 class="text-[17px] font-semibold tracking-[-0.02em] text-[var(--sp-text)]">
                What are we scoping today?
              </h3>
              <p class="text-xs text-[var(--sp-text-muted)] leading-relaxed">
                Describe your project idea, target users, or constraints below—or start from a template.
              </p>
            </div>

            <!-- Unslopped Clean Prompt List (Hairline Rows, Zero Card Clutter) -->
            <div class="space-y-1.5">
              <div class="text-[10px] font-semibold uppercase tracking-[0.09em] text-[var(--sp-text-muted)] px-1">
                Examples
              </div>
              <div class="divide-y divide-[var(--sp-border)] border-y border-[var(--sp-border)]">
                @for (starter of starterPrompts; track starter.label) {
                  <button
                    type="button"
                    class="group w-full text-left py-3 px-2 -mx-2 rounded-lg hover:bg-[var(--sp-surface-2)] transition flex items-center justify-between gap-3"
                    [disabled]="api.isStreaming()"
                    (click)="sendStarter(starter.prompt)"
                  >
                    <div class="min-w-0">
                      <div class="text-[12.5px] font-medium text-[var(--sp-text)] truncate">
                        {{ starter.label }}
                      </div>
                      <div class="text-[11px] text-[var(--sp-text-muted)] truncate mt-0.5">
                        {{ starter.meta }}
                      </div>
                    </div>
                    <span
                      class="text-xs text-[var(--sp-text-muted)] opacity-60 group-hover:opacity-100 group-hover:text-emerald-600 dark:group-hover:text-emerald-400 group-hover:translate-x-0.5 transition shrink-0"
                      aria-hidden="true"
                    >
                      →
                    </span>
                  </button>
                }
              </div>
            </div>
          </div>
        }

        @for (msg of api.messages(); track msg.id) {
          @if (msg.role === 'user') {
            <div class="flex justify-end">
              <div
                class="max-w-[88%] rounded-2xl rounded-br-sm bg-ink-900 dark:bg-emerald-600 text-white px-4 py-2.5 text-[13px] sm:text-xs leading-relaxed shadow-xs"
              >
                <div
                  class="space-y-1.5 break-words"
                  [innerHTML]="formatRichMarkdown(msg.content)"
                ></div>
              </div>
            </div>
          } @else {
            <div class="space-y-1.5">
              <div class="flex items-center gap-1.5">
                <span class="h-1.5 w-1.5 rounded-full bg-emerald-600 dark:bg-emerald-400"></span>
                <span class="text-[10.5px] font-semibold text-[var(--sp-text-muted)]">
                  ScopePilot
                </span>
              </div>

              <div
                class="text-[13px] sm:text-[12.5px] leading-relaxed text-[var(--sp-text)] space-y-1.5 break-words pl-3 border-l-2 border-[var(--sp-border)]"
                [innerHTML]="formatRichMarkdown(msg.content)"
              ></div>

              <!-- Interactive Clarifying Questions + Clickable Quick-Reply Chips -->
              @if (msg.clarifying_questions && msg.clarifying_questions.length > 0) {
                <div class="w-full pt-2 space-y-2.5">
                  @for (q of msg.clarifying_questions; track q.id) {
                    <div
                      class="rounded-xl border border-[var(--sp-border)] bg-[var(--sp-surface-2)]/55 p-3.5"
                    >
                      <span
                        class="text-[10px] font-semibold uppercase tracking-[0.08em] text-emerald-700 dark:text-emerald-400"
                      >
                        {{ formatDimension(q.dimension) }}
                      </span>
                      <p class="text-xs font-semibold text-[var(--sp-text)] mt-0.5">
                        {{ q.question }}
                      </p>
                      <p class="text-[11px] text-[var(--sp-text-muted)] mt-0.5 mb-2.5 leading-snug">
                        {{ q.why_it_matters }}
                      </p>
                      <div class="flex flex-wrap gap-1.5">
                        @for (chip of q.quick_replies; track chip) {
                          <button
                            type="button"
                            class="rounded-full border px-3 py-1 text-[11px] font-medium transition active:scale-[0.98]"
                            [ngClass]="
                              isChipSelected(q.id, chip)
                                ? 'border-emerald-600 bg-emerald-600 text-white'
                                : 'border-[var(--sp-border-strong)] bg-[var(--sp-surface)] text-[var(--sp-text-2)] hover:border-emerald-600/60 hover:text-[var(--sp-text)]'
                            "
                            (click)="toggleChip(q.id, q.dimension, chip)"
                          >
                            {{ chip }}
                          </button>
                        }
                      </div>
                    </div>
                  }

                  @if (selectedChipCount() > 0) {
                    <div class="flex flex-wrap items-center justify-between gap-2 pt-1">
                      <span class="text-[11px] text-[var(--sp-text-muted)]">
                        {{ selectedChipCount() }} selected
                      </span>
                      <button
                        id="submit-quick-replies-btn"
                        type="button"
                        class="sp-btn-accent w-full sm:w-auto"
                        [disabled]="api.isStreaming()"
                        (click)="submitSelectedChips()"
                      >
                        Submit Answers &amp; Build Proposal
                      </button>
                    </div>
                  }
                </div>
              }
            </div>
          }
        }

        <!-- Live Streaming Thinking Indicator -->
        @if (api.isStreaming()) {
          <div class="flex items-center gap-2 text-xs text-[var(--sp-text-muted)] py-1">
            <span class="h-2 w-2 rounded-full bg-emerald-500 animate-pulse"></span>
            <span>{{ latestAgentStatus() }}</span>
          </div>
        }

        <!-- Mobile CTA to open generated Proposal Dashboard -->
        @if (api.activeProposal() && !api.isStreaming()) {
          <div class="lg:hidden pt-1">
            <button
              type="button"
              class="sp-btn-accent w-full py-2.5 justify-between px-4"
              (click)="api.setMobileView('proposal')"
            >
              <span>Open Full Feasibility &amp; Budget Dashboard</span>
              <span aria-hidden="true">→</span>
            </button>
          </div>
        }

        @if (api.errorMessage(); as err) {
          <div
            class="rounded-xl border border-rose-500/35 bg-rose-500/10 px-3.5 py-2.5 text-xs text-rose-700 dark:text-rose-300 break-words"
          >
            {{ err }}
          </div>
        }
      </div>

      <!-- Post-Proposal Quick Follow-Up Suggestions -->
      @if (api.activeProposal() && !api.isStreaming()) {
        <div
          class="px-4 py-2 border-t border-[var(--sp-border)] flex items-center gap-1.5 overflow-x-auto no-scrollbar shrink-0"
        >
          @for (prompt of followupChips; track prompt) {
            <button
              type="button"
              class="shrink-0 rounded-full border border-[var(--sp-border-strong)] bg-[var(--sp-surface)] px-2.5 py-1 text-[11px] font-medium text-[var(--sp-text-2)] hover:border-emerald-600/60 hover:text-[var(--sp-text)] transition"
              (click)="sendStarter(prompt)"
            >
              {{ prompt }}
            </button>
          }
        </div>
      }

      <!-- Collapsible Live SSE Agent Trace -->
      <sp-agent-trace />

      <!-- Clean Elevated Composer (No Muddy Double-Box) -->
      <form
        class="px-4 pb-4 pt-2 bg-[var(--sp-surface)] shrink-0"
        (ngSubmit)="onSubmit()"
      >
        <div
          class="rounded-2xl border border-[var(--sp-border-strong)] bg-[var(--sp-surface)] shadow-[0_2px_10px_-4px_rgba(15,23,42,0.08)] focus-within:border-emerald-600 focus-within:shadow-[0_0_0_3px_rgba(4,120,87,0.08)] transition px-3.5 pt-2.5 pb-2 space-y-2"
        >
          <textarea
            id="chat-input"
            name="draftMessage"
            rows="2"
            [(ngModel)]="draftMessage"
            (keydown.enter)="onEnterKey($event)"
            placeholder="Describe your project or ask a question..."
            class="w-full resize-none bg-transparent border-0 p-0 text-sm sm:text-[12.5px] text-[var(--sp-text)] placeholder:text-[var(--sp-text-muted)] focus:outline-none focus:ring-0"
            [disabled]="api.isStreaming()"
          ></textarea>

          <div class="flex items-center justify-between gap-2">
            <select
              id="region-select"
              name="region"
              aria-label="Rate card region"
              [(ngModel)]="selectedRegion"
              class="rounded-lg border border-transparent hover:border-[var(--sp-border)] bg-[var(--sp-surface-2)] px-2 py-1 text-[11px] font-medium text-[var(--sp-text-2)] focus:border-emerald-600 focus:outline-none cursor-pointer"
            >
              <option value="">Region: Auto</option>
              <option value="MENA">MENA</option>
              <option value="North America">North America</option>
              <option value="Western Europe">Western Europe</option>
              <option value="APAC">APAC</option>
              <option value="LATAM">LATAM</option>
            </select>

            <button
              id="send-message-btn"
              type="submit"
              aria-label="Send message"
              class="h-8 px-3 rounded-xl inline-flex items-center justify-center gap-1.5 text-xs font-semibold transition active:scale-[0.98]"
              [ngClass]="
                !api.isStreaming() && draftMessage.trim()
                  ? 'bg-ink-900 dark:bg-emerald-600 text-white hover:opacity-90'
                  : 'bg-[var(--sp-surface-2)] text-[var(--sp-text-muted)] cursor-not-allowed'
              "
              [disabled]="api.isStreaming() || !draftMessage.trim()"
            >
              @if (api.isStreaming()) {
                <span>...</span>
              } @else {
                <span>Send</span>
                <svg class="w-3.5 h-3.5" fill="none" viewBox="0 0 24 24" stroke="currentColor" stroke-width="2.2">
                  <path stroke-linecap="round" stroke-linejoin="round" d="M5 12h14m-6-6l6 6-6 6" />
                </svg>
              }
            </button>
          </div>
        </div>
      </form>
    </aside>
  `,
})
export class ChatPaneComponent {
  readonly api = inject(ApiService);
  @ViewChild('messagesContainer') messagesContainer?: ElementRef<HTMLDivElement>;

  draftMessage = '';
  selectedRegion = '';

  private readonly selectedChips = signal<Record<string, string>>({});

  readonly hasConversation = computed(() => this.api.messages().length > 0);
  readonly selectedChipCount = computed(
    () => Object.keys(this.selectedChips()).length,
  );

  readonly latestAgentStatus = computed(() => {
    const events = this.api.traceEvents();
    if (events.length === 0) {
      return 'Consulting agents thinking...';
    }
    const last = events[events.length - 1];
    return `${last.agent}: ${last.message}`;
  });

  readonly starterPrompts = [
    {
      label: 'Warehouse & Order Management',
      meta: 'Logistics · Multi-site inventory, orders & ERP sync',
      prompt:
        "I want a system to manage my company's warehouses and orders, not sure where to start.",
    },
    {
      label: 'Multi-Clinic Telemedicine Platform',
      meta: 'HealthTech · HIPAA booking, EHR & Stripe payments',
      prompt:
        'We need a HIPAA-compliant telemedicine & patient booking platform for 8 clinics (400 staff, 12,000 patients) in North America, web + mobile app, EHR & Stripe payment integration, balanced budget $220k.',
    },
    {
      label: 'Regulated Digital Wallet (MENA)',
      meta: 'FinTech · QR settlement, PDPL & PCI-DSS compliance',
      prompt:
        'Scoping a cross-border digital wallet and merchant QR settlement platform for 5,000+ users in MENA with PDPL & PCI-DSS compliance, ERP accounting sync, web + mobile app.',
    },
  ];

  readonly followupChips = [
    'How can we cut CapEx cost?',
    'Compare MVP vs Balanced',
    'What are the top compliance risks?',
    'Walk me through Phase 1 timeline',
    'Recalculate for Western Europe',
  ];

  constructor() {
    effect(() => {
      this.api.messages();
      this.api.isStreaming();
      setTimeout(() => {
        const el = this.messagesContainer?.nativeElement;
        if (el) {
          el.scrollTop = el.scrollHeight;
        }
      }, 30);
    });
  }

  onSessionSelect(event: Event): void {
    const value = (event.target as HTMLSelectElement).value;
    if (value) {
      void this.api.selectSession(value);
    }
  }

  sendStarter(prompt: string): void {
    void this.api.sendMessage(
      prompt,
      false,
      this.selectedRegion || undefined,
    );
  }

  onEnterKey(event: Event): void {
    const keyEvent = event as KeyboardEvent;
    if (!keyEvent.shiftKey) {
      keyEvent.preventDefault();
      this.onSubmit();
    }
  }

  onSubmit(): void {
    const text = this.draftMessage.trim();
    if (!text) {
      return;
    }
    this.draftMessage = '';
    this.selectedChips.set({});
    void this.api.sendMessage(text, false, this.selectedRegion || undefined);
  }

  generateNow(): void {
    const text =
      this.draftMessage.trim() ||
      'Recalculate and generate the complete executive advisory proposal with current scope and best-practice assumptions.';
    this.draftMessage = '';
    this.selectedChips.set({});
    void this.api.sendMessage(text, true, this.selectedRegion || undefined);
  }

  toggleChip(questionId: string, dimension: string, chip: string): void {
    this.selectedChips.update((curr) => {
      const next = { ...curr };
      const key = `${questionId}|${dimension}`;
      if (next[key] === chip) {
        delete next[key];
      } else {
        next[key] = chip;
      }
      return next;
    });
  }

  isChipSelected(questionId: string, chip: string): boolean {
    const map = this.selectedChips();
    return Object.entries(map).some(
      ([k, v]) => k.startsWith(`${questionId}|`) && v === chip,
    );
  }

  submitSelectedChips(): void {
    const entries = Object.entries(this.selectedChips());
    if (entries.length === 0) {
      return;
    }
    const summary = entries
      .map(([k, val]) => `${this.formatDimension(k.split('|')[1])}: ${val}`)
      .join('. ');
    this.selectedChips.set({});
    void this.api.sendMessage(summary, false, this.selectedRegion || undefined);
  }

  formatDimension(dim: string): string {
    return dim.replace(/_/g, ' & ');
  }

  formatRichMarkdown(text: string): string {
    const escaped = text
      .replace(/&/g, '&amp;')
      .replace(/</g, '&lt;')
      .replace(/>/g, '&gt;');
    const lines = escaped.split('\n');
    const htmlParts: string[] = [];
    let inList = false;

    for (const rawLine of lines) {
      const line = rawLine.trim();
      const formatted = line
        .replace(/\*\*(.+?)\*\*/g, '<strong class="font-semibold">$1</strong>')
        .replace(/\*(.+?)\*/g, '<em>$1</em>')
        .replace(/`([^`]+)`/g, '<code class="px-1 py-0.5 rounded bg-black/10 font-mono text-[11px]">$1</code>');

      if (line.startsWith('- ') || line.startsWith('• ')) {
        if (!inList) {
          htmlParts.push('<ul class="list-disc pl-4 space-y-1">');
          inList = true;
        }
        htmlParts.push(`<li>${formatted.slice(2)}</li>`);
      } else {
        if (inList) {
          htmlParts.push('</ul>');
          inList = false;
        }
        if (formatted) {
          htmlParts.push(`<p>${formatted}</p>`);
        }
      }
    }
    if (inList) {
      htmlParts.push('</ul>');
    }
    return htmlParts.join('');
  }
}
