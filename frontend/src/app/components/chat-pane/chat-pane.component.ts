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
      <!-- Top Bar -->
      <div
        class="px-4 py-3 border-b border-[var(--sp-border)] flex items-center justify-between gap-2 shrink-0"
      >
        <div class="min-w-0">
          <div class="flex items-center gap-2">
            <span class="h-1.5 w-1.5 rounded-full bg-emerald-500"></span>
            <h2 class="text-[11px] font-bold uppercase tracking-[0.09em] text-[var(--sp-text)]">
              Advisory Session
            </h2>
          </div>
          <p class="text-[11px] text-[var(--sp-text-muted)] truncate mt-0.5">
            @if (api.activeProposal()) {
              Ask follow-ups or adjust scope &amp; budget assumptions live.
            } @else {
              Multi-turn discovery with deterministic financial modeling.
            }
          </p>
        </div>

        <div class="flex items-center gap-1.5 shrink-0">
          @if (hasConversation() && !api.activeProposal()) {
            <button
              id="generate-proposal-now-btn"
              type="button"
              class="sp-btn-accent px-2.5 sm:px-3 py-1.5 text-[11px]"
              [disabled]="api.isStreaming()"
              (click)="generateNow()"
            >
              Generate Now
            </button>
          } @else if (api.activeProposal()) {
            <button
              id="regenerate-proposal-btn"
              type="button"
              class="sp-btn-secondary px-2.5 py-1.5 text-[11px]"
              [disabled]="api.isStreaming()"
              (click)="generateNow()"
            >
              Recalculate
            </button>
          }
        </div>
      </div>

      <!-- Recent Sessions Switcher (visible when sessions exist) -->
      @if (api.sessions().length > 0) {
        <div class="px-4 py-2 border-b border-[var(--sp-border)] bg-[var(--sp-surface-2)]/60 shrink-0">
          <select
            aria-label="Recent advisory sessions"
            class="sp-input w-full px-2.5 py-1.5 text-[11px] font-medium"
            [value]="api.sessionId() ?? ''"
            (change)="onSessionSelect($event)"
          >
            <option value="">Recent Sessions ({{ api.sessions().length }})</option>
            @for (sess of api.sessions(); track sess.id) {
              <option [value]="sess.id">{{ sess.title }}</option>
            }
          </select>
        </div>
      }

      <!-- Messages scroll container -->
      <div
        #messagesContainer
        class="flex-1 overflow-y-auto px-4 py-5 space-y-4 min-h-0"
      >
        @if (api.messages().length === 0) {
          <div class="space-y-5">
            <!-- Clean Editorial Welcome -->
            <div class="space-y-1.5 pt-1">
              <h3 class="font-serif text-2xl leading-snug text-[var(--sp-text)]">
                What are we scoping today?
              </h3>
              <p class="text-xs text-[var(--sp-text-muted)] leading-relaxed">
                Describe an idea, ask an architecture question, or pick a starter brief below.
                ScopePilot clarifies gaps before modeling CapEx, ROI, and 5-pillar feasibility.
              </p>
            </div>

            <!-- Subtle Live AI Connect Strip (Only when Built-In mode) -->
            @if (!api.isLiveAiActive()) {
              <div
                class="rounded-xl border border-[var(--sp-border-strong)] bg-[var(--sp-surface-2)] px-3.5 py-2.5 flex items-center justify-between gap-3"
              >
                <div class="text-[11px] text-[var(--sp-text-2)] leading-snug">
                  <span class="font-semibold text-[var(--sp-text)]">Bring your own LLM key</span>
                  <span class="text-[var(--sp-text-muted)]"> — Gemini, OpenAI, or Claude</span>
                </div>
                <button
                  type="button"
                  class="shrink-0 text-[11px] font-semibold text-emerald-600 dark:text-emerald-400 hover:underline"
                  (click)="api.showAiModal.set(true)"
                >
                  Connect →
                </button>
              </div>
            }

            <!-- Sleek Starter Briefs List -->
            <div class="space-y-2">
              <div class="sp-kpi-label">Starter Briefs</div>
              <div class="space-y-2">
                @for (starter of starterPrompts; track starter.label) {
                  <button
                    type="button"
                    class="group w-full text-left rounded-xl border border-[var(--sp-border)] bg-[var(--sp-surface-2)]/70 hover:bg-[var(--sp-surface-hover)] hover:border-[var(--sp-border-strong)] px-3.5 py-3 transition flex items-start justify-between gap-3"
                    [disabled]="api.isStreaming()"
                    (click)="sendStarter(starter.prompt)"
                  >
                    <div class="min-w-0 space-y-1">
                      <div class="flex items-center gap-2">
                        <span class="text-[10px] font-semibold uppercase tracking-wider text-emerald-600 dark:text-emerald-400">
                          {{ starter.tag }}
                        </span>
                        <span class="text-xs font-semibold text-[var(--sp-text)] truncate">
                          {{ starter.label }}
                        </span>
                      </div>
                      <p class="text-[11px] text-[var(--sp-text-muted)] line-clamp-2 leading-relaxed">
                        {{ starter.prompt }}
                      </p>
                    </div>
                    <span
                      class="text-xs text-[var(--sp-text-muted)] group-hover:text-emerald-500 group-hover:translate-x-0.5 transition shrink-0 mt-0.5"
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
          <div
            class="flex flex-col"
            [ngClass]="msg.role === 'user' ? 'items-end' : 'items-start'"
          >
            @if (msg.role === 'assistant') {
              <div class="flex items-center gap-1.5 mb-1">
                <span class="h-4 w-4 rounded-md bg-emerald-600/15 border border-emerald-500/30 text-emerald-600 dark:text-emerald-400 text-[9px] font-bold flex items-center justify-center">
                  SP
                </span>
                <span class="text-[10px] font-semibold uppercase tracking-wider text-[var(--sp-text-muted)]">
                  ScopePilot Principal
                </span>
              </div>
            }

            <div
              class="max-w-[92%] sm:max-w-[90%] rounded-2xl px-3.5 py-2.5 text-[13px] sm:text-xs leading-relaxed"
              [ngClass]="
                msg.role === 'user'
                  ? 'bg-emerald-600 text-white rounded-br-sm shadow-sm'
                  : 'bg-[var(--sp-surface-2)] border border-[var(--sp-border)] text-[var(--sp-text)] rounded-bl-sm'
              "
            >
              <div
                class="space-y-1.5 break-words"
                [innerHTML]="formatRichMarkdown(msg.content)"
              ></div>
            </div>

            <!-- Interactive Clarifying Questions + Clickable Quick-Reply Chips -->
            @if (msg.clarifying_questions && msg.clarifying_questions.length > 0) {
              <div class="w-full mt-3 space-y-2.5">
                @for (q of msg.clarifying_questions; track q.id) {
                  <div
                    class="rounded-xl border border-[var(--sp-border)] bg-[var(--sp-surface-2)]/70 p-3.5"
                  >
                    <span
                      class="text-[10px] font-bold uppercase tracking-[0.08em] text-emerald-600 dark:text-emerald-400"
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
                              ? 'border-emerald-500 bg-emerald-600 text-white shadow-sm'
                              : 'border-[var(--sp-border-strong)] bg-[var(--sp-surface)] text-[var(--sp-text-2)] hover:border-emerald-500/60 hover:text-[var(--sp-text)]'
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
                      {{ selectedChipCount() }} selection(s) ready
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

        <!-- Live Streaming Thinking Indicator -->
        @if (api.isStreaming()) {
          <div class="flex items-start">
            <div
              class="inline-flex items-center gap-2 rounded-2xl rounded-bl-sm border border-[var(--sp-border)] bg-[var(--sp-surface-2)] px-3.5 py-2.5 text-xs text-[var(--sp-text-2)]"
            >
              <span class="h-2 w-2 rounded-full bg-emerald-500 animate-pulse"></span>
              <span>{{ latestAgentStatus() }}</span>
            </div>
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
          class="px-4 py-2 border-t border-[var(--sp-border)] bg-[var(--sp-surface-2)]/50 flex items-center gap-1.5 overflow-x-auto no-scrollbar shrink-0"
        >
          @for (prompt of followupChips; track prompt) {
            <button
              type="button"
              class="shrink-0 rounded-full border border-[var(--sp-border-strong)] bg-[var(--sp-surface)] px-2.5 py-1 text-[11px] font-medium text-[var(--sp-text-2)] hover:border-emerald-500/60 hover:text-[var(--sp-text)] transition"
              (click)="sendStarter(prompt)"
            >
              {{ prompt }}
            </button>
          }
        </div>
      }

      <!-- Collapsible Live SSE Agent Trace -->
      <sp-agent-trace />

      <!-- Unified Floating-Frame Composer -->
      <form
        class="p-3.5 border-t border-[var(--sp-border)] bg-[var(--sp-surface)] shrink-0"
        (ngSubmit)="onSubmit()"
      >
        <div
          class="rounded-2xl border border-[var(--sp-border-strong)] bg-[var(--sp-surface-2)] focus-within:border-emerald-500/80 transition p-2.5 space-y-2"
        >
          <textarea
            id="chat-input"
            name="draftMessage"
            rows="2"
            [(ngModel)]="draftMessage"
            (keydown.enter)="onEnterKey($event)"
            placeholder="Describe your project, ask a question, or request budget changes..."
            class="w-full resize-none bg-transparent border-0 px-1.5 py-0.5 text-sm sm:text-xs text-[var(--sp-text)] placeholder:text-[var(--sp-text-muted)] focus:outline-none focus:ring-0"
            [disabled]="api.isStreaming()"
          ></textarea>

          <div class="flex items-center justify-between gap-2 pt-1 border-t border-[var(--sp-border)]">
            <div class="flex items-center gap-2">
              <select
                id="region-select"
                name="region"
                aria-label="Rate card region"
                [(ngModel)]="selectedRegion"
                class="rounded-lg border border-[var(--sp-border)] bg-[var(--sp-surface)] px-2 py-1 text-[11px] font-medium text-[var(--sp-text-2)] focus:border-emerald-500 focus:outline-none cursor-pointer"
              >
                <option value="">Region: Auto</option>
                <option value="MENA">MENA</option>
                <option value="North America">North America</option>
                <option value="Western Europe">Western Europe</option>
                <option value="APAC">APAC</option>
                <option value="LATAM">LATAM</option>
              </select>
              <span class="text-[10px] text-[var(--sp-text-muted)] hidden xl:inline">
                Enter to send
              </span>
            </div>

            <button
              id="send-message-btn"
              type="submit"
              class="sp-btn-accent rounded-xl px-3.5 py-1.5 text-xs"
              [disabled]="api.isStreaming() || !draftMessage.trim()"
            >
              @if (api.isStreaming()) {
                <span>Working...</span>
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
      tag: 'Logistics',
      label: 'Warehouse & Order Management',
      prompt:
        "I want a system to manage my company's warehouses and orders, not sure where to start.",
    },
    {
      tag: 'HealthTech',
      label: 'Multi-Clinic Telemedicine Platform',
      prompt:
        'We need a HIPAA-compliant telemedicine & patient booking platform for 8 clinics (400 staff, 12,000 patients) in North America, web + mobile app, EHR & Stripe payment integration, balanced budget $220k.',
    },
    {
      tag: 'FinTech',
      label: 'Regulated Digital Wallet (MENA)',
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
        .replace(/`([^`]+)`/g, '<code class="px-1 py-0.5 rounded bg-black/15 font-mono text-[11px]">$1</code>');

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
