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
      class="flex flex-col h-full bg-white lg:border-r border-slate-200/90 min-h-0"
    >
      <!-- Top Bar -->
      <div
        class="px-3.5 sm:px-4 py-2.5 sm:py-3 border-b border-slate-200/80 flex items-center justify-between gap-2 shrink-0"
      >
        <div class="min-w-0">
          <h2 class="text-xs font-bold uppercase tracking-[0.06em] text-ink-900">
            AI Consulting Chat
          </h2>
          <p class="text-[11px] text-slate-500 truncate">
            @if (api.activeProposal()) {
              Ask follow-up questions or request scope/budget recalculations.
            } @else {
              Describe your project — ask questions, scope, and model ROI live.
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

      <!-- Mobile Sessions Dropdown (visible only < md when sessions exist) -->
      @if (api.sessions().length > 0) {
        <div class="md:hidden px-3.5 py-2 border-b border-slate-100 bg-slate-50/70 shrink-0">
          <select
            aria-label="Recent advisory sessions mobile"
            class="w-full rounded-lg border border-slate-200 bg-white px-2.5 py-1.5 text-xs text-ink-800 focus:border-brand-600 focus:outline-none"
            [value]="api.sessionId() ?? ''"
            (change)="onSessionSelect($event)"
          >
            <option value="">Switch Recent Session ({{ api.sessions().length }})</option>
            @for (sess of api.sessions(); track sess.id) {
              <option [value]="sess.id">{{ sess.title }}</option>
            }
          </select>
        </div>
      }

      <!-- Messages scroll container -->
      <div
        #messagesContainer
        class="flex-1 overflow-y-auto px-3.5 sm:px-4 py-4 space-y-3.5 min-h-0"
      >
        @if (api.messages().length === 0) {
          <div class="space-y-4 pt-1">
            @if (!api.isLiveAiActive()) {
              <div
                class="rounded-xl border border-brand-200/80 bg-brand-50/50 p-3.5 flex flex-col sm:flex-row sm:items-center justify-between gap-2.5"
              >
                <div class="text-xs text-ink-800 leading-relaxed">
                  <span class="font-bold text-brand-800">Want live frontier AI?</span>
                  Connect your Gemini, OpenAI, or Claude key for unrestricted real-time consulting chat.
                </div>
                <button
                  type="button"
                  class="sp-btn-accent shrink-0 self-start sm:self-center"
                  (click)="api.showAiModal.set(true)"
                >
                  Connect AI Key
                </button>
              </div>
            }

            <div class="rounded-xl border border-slate-200 bg-slate-50 p-3.5 sm:p-4">
              <p class="text-xs font-semibold text-ink-900 mb-1">
                Start chatting with your AI Solutions Architect
              </p>
              <p class="text-xs text-slate-600 leading-relaxed">
                Type any question or project idea below. ScopePilot clarifies missing
                requirements, runs deterministic financial &amp; feasibility math, and
                stays in the chat to answer follow-up questions.
              </p>
            </div>

            <div class="space-y-2">
              <p class="sp-kpi-label">Quick Ideas to Try</p>
              @for (starter of starterPrompts; track starter.label) {
                <button
                  type="button"
                  class="w-full text-left rounded-xl border border-slate-200 bg-white px-3.5 py-2.5 hover:border-brand-600/60 hover:bg-brand-50/30 active:bg-brand-50 transition"
                  [disabled]="api.isStreaming()"
                  (click)="sendStarter(starter.prompt)"
                >
                  <div class="text-xs font-semibold text-ink-900">
                    {{ starter.label }}
                  </div>
                  <div class="text-[11px] text-slate-500 mt-0.5 line-clamp-2">
                    {{ starter.prompt }}
                  </div>
                </button>
              }
            </div>
          </div>
        }

        @for (msg of api.messages(); track msg.id) {
          <div
            class="flex flex-col"
            [ngClass]="msg.role === 'user' ? 'items-end' : 'items-start'"
          >
            <div
              class="max-w-[92%] sm:max-w-[90%] rounded-2xl px-3.5 py-2.5 text-[13px] sm:text-xs leading-relaxed"
              [ngClass]="
                msg.role === 'user'
                  ? 'bg-ink-900 text-white rounded-br-md'
                  : 'bg-slate-50 border border-slate-200/90 text-ink-800 rounded-bl-md'
              "
            >
              <div
                class="space-y-1.5 break-words"
                [innerHTML]="formatRichMarkdown(msg.content)"
              ></div>
            </div>

            <!-- Interactive Clarifying Questions + Clickable Quick-Reply Chips -->
            @if (msg.clarifying_questions && msg.clarifying_questions.length > 0) {
              <div class="w-full mt-2.5 space-y-2.5">
                @for (q of msg.clarifying_questions; track q.id) {
                  <div
                    class="rounded-xl border border-slate-200 bg-white p-3 shadow-[0_1px_2px_rgba(15,23,42,0.03)]"
                  >
                    <span
                      class="text-[10px] font-semibold uppercase tracking-wider text-brand-700"
                    >
                      {{ formatDimension(q.dimension) }}
                    </span>
                    <p class="text-xs font-semibold text-ink-900 mt-0.5">
                      {{ q.question }}
                    </p>
                    <p class="text-[11px] text-slate-500 mt-0.5 mb-2">
                      {{ q.why_it_matters }}
                    </p>
                    <div class="flex flex-wrap gap-1.5">
                      @for (chip of q.quick_replies; track chip) {
                        <button
                          type="button"
                          class="rounded-full border px-3 py-1.5 text-[11px] font-medium transition active:scale-[0.98]"
                          [ngClass]="
                            isChipSelected(q.id, chip)
                              ? 'border-brand-600 bg-brand-600 text-white'
                              : 'border-slate-300 bg-slate-50 text-slate-700 hover:border-brand-600 hover:text-brand-700'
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
                    <span class="text-[11px] text-slate-600">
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
              class="inline-flex items-center gap-2 rounded-2xl rounded-bl-md border border-slate-200 bg-slate-50 px-3.5 py-2.5 text-xs text-slate-600"
            >
              <span class="h-2 w-2 rounded-full bg-brand-600 animate-pulse"></span>
              <span>{{ latestAgentStatus() }}</span>
            </div>
          </div>
        }

        <!-- Mobile CTA to open generated Proposal Dashboard -->
        @if (api.activeProposal() && !api.isStreaming()) {
          <div class="lg:hidden pt-1">
            <button
              type="button"
              class="w-full rounded-xl bg-brand-600 px-4 py-2.5 text-xs font-semibold text-white flex items-center justify-between shadow-sm active:bg-brand-700"
              (click)="api.setMobileView('proposal')"
            >
              <span>Open Full Feasibility &amp; Budget Dashboard</span>
              <span aria-hidden="true">→</span>
            </button>
          </div>
        }

        @if (api.errorMessage(); as err) {
          <div
            class="rounded-lg border border-rose-200 bg-rose-50 px-3 py-2 text-xs text-rose-800 break-words"
          >
            {{ err }}
          </div>
        }
      </div>

      <!-- Post-Proposal Quick Follow-Up Suggestions -->
      @if (api.activeProposal() && !api.isStreaming()) {
        <div
          class="px-3.5 sm:px-4 py-2 border-t border-slate-100 bg-slate-50/70 flex items-center gap-1.5 overflow-x-auto no-scrollbar shrink-0"
        >
          @for (prompt of followupChips; track prompt) {
            <button
              type="button"
              class="shrink-0 rounded-full border border-slate-200 bg-white px-2.5 py-1 text-[11px] font-medium text-slate-700 hover:border-brand-600 hover:text-brand-700 transition"
              (click)="sendStarter(prompt)"
            >
              {{ prompt }}
            </button>
          }
        </div>
      }

      <!-- Collapsible Live SSE Agent Trace -->
      <sp-agent-trace />

      <!-- Composer -->
      <form
        class="p-3 border-t border-slate-200 bg-white shrink-0 space-y-2"
        (ngSubmit)="onSubmit()"
      >
        <div class="flex items-center justify-between gap-2">
          <div class="flex items-center gap-2">
            <label for="region-select" class="text-[11px] font-medium text-slate-500">
              Region:
            </label>
            <select
              id="region-select"
              name="region"
              [(ngModel)]="selectedRegion"
              class="rounded-md border border-slate-200 bg-slate-50 px-2 py-1 text-[11px] font-medium text-ink-800 focus:border-brand-600 focus:outline-none"
            >
              <option value="">Auto-detect</option>
              <option value="MENA">MENA</option>
              <option value="North America">North America</option>
              <option value="Western Europe">Western Europe</option>
              <option value="APAC">APAC</option>
              <option value="LATAM">LATAM</option>
            </select>
          </div>
          <span class="text-[10px] text-slate-400 hidden sm:inline">
            Enter to send · Shift+Enter for new line
          </span>
        </div>

        <div class="flex items-end gap-2">
          <textarea
            id="chat-input"
            name="draftMessage"
            rows="2"
            [(ngModel)]="draftMessage"
            (keydown.enter)="onEnterKey($event)"
            placeholder="Ask a question, describe your project, or request changes..."
            class="flex-1 resize-none rounded-xl border border-slate-300 bg-white px-3 py-2 text-sm sm:text-xs text-ink-900 placeholder:text-slate-400 focus:border-brand-600 focus:outline-none"
            [disabled]="api.isStreaming()"
          ></textarea>
          <button
            id="send-message-btn"
            type="submit"
            class="sp-btn-primary h-[48px] sm:h-[52px] px-4 rounded-xl shrink-0"
            [disabled]="api.isStreaming() || !draftMessage.trim()"
          >
            {{ api.isStreaming() ? '...' : 'Send' }}
          </button>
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
      prompt:
        "I want a system to manage my company's warehouses and orders, not sure where to start.",
    },
    {
      label: 'Multi-Clinic Telemedicine Platform',
      prompt:
        'We need a HIPAA-compliant telemedicine & patient booking platform for 8 clinics (400 staff, 12,000 patients) in North America, web + mobile app, EHR & Stripe payment integration, balanced budget $220k.',
    },
    {
      label: 'Regulated FinTech Digital Wallet (MENA)',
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
      // Trigger smooth scroll whenever messages or streaming status update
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
