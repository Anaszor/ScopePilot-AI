import { CommonModule } from '@angular/common';
import { Component, computed, inject, signal } from '@angular/core';
import { FormsModule } from '@angular/forms';

import { ApiService } from '../../services/api.service';
import { AgentTraceComponent } from '../agent-trace/agent-trace.component';

@Component({
  selector: 'sp-chat-pane',
  standalone: true,
  imports: [CommonModule, FormsModule, AgentTraceComponent],
  template: `
    <aside
      class="flex flex-col h-full bg-white border-r border-slate-200/90 min-h-0"
    >
      <div
        class="px-4 py-3 border-b border-slate-200/80 flex items-center justify-between gap-2 shrink-0"
      >
        <div>
          <h2 class="text-xs font-bold uppercase tracking-[0.06em] text-ink-900">
            Discovery Interview
          </h2>
          <p class="text-[11px] text-slate-500">
            Describe your initiative — our 6-agent consulting team will scope &amp; model it.
          </p>
        </div>
        @if (hasConversation() && !api.activeProposal()) {
          <button
            id="generate-proposal-now-btn"
            type="button"
            class="sp-btn-accent shrink-0"
            [disabled]="api.isStreaming()"
            (click)="generateNow()"
          >
            Generate Proposal Now
          </button>
        }
      </div>

      <!-- Messages scroll container -->
      <div class="flex-1 overflow-y-auto px-4 py-4 space-y-4 min-h-0">
        @if (api.messages().length === 0) {
          <div class="space-y-4 pt-2">
            <div class="rounded-xl border border-slate-200 bg-slate-50 p-4">
              <p class="text-xs font-semibold text-ink-900 mb-1">
                Start with a rough project idea
              </p>
              <p class="text-xs text-slate-600 leading-relaxed">
                Our Interviewer Agent will ask 3–5 focused clarifying questions
                (with one-click quick replies) or launch the full feasibility
                &amp; financial pipeline immediately.
              </p>
            </div>

            <div class="space-y-2">
              <p class="sp-kpi-label">Example Consulting Briefs</p>
              @for (starter of starterPrompts; track starter.label) {
                <button
                  type="button"
                  class="w-full text-left rounded-lg border border-slate-200 bg-white px-3.5 py-2.5 hover:border-brand-600/60 hover:bg-brand-50/30 transition"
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
              class="max-w-[92%] rounded-xl px-3.5 py-2.5 text-xs leading-relaxed"
              [ngClass]="
                msg.role === 'user'
                  ? 'bg-ink-900 text-white'
                  : 'bg-slate-50 border border-slate-200 text-ink-800'
              "
            >
              <div
                class="whitespace-pre-line"
                [innerHTML]="formatBasicMarkdown(msg.content)"
              ></div>
            </div>

            <!-- Interactive Clarifying Questions + Clickable Quick-Reply Chips -->
            @if (msg.clarifying_questions && msg.clarifying_questions.length > 0) {
              <div class="w-full mt-2.5 space-y-2.5">
                @for (q of msg.clarifying_questions; track q.id) {
                  <div
                    class="rounded-xl border border-slate-200 bg-white p-3 shadow-[0_1px_2px_rgba(15,23,42,0.03)]"
                  >
                    <div class="flex items-center justify-between gap-2 mb-1">
                      <span
                        class="text-[10px] font-semibold uppercase tracking-wider text-brand-700"
                      >
                        {{ formatDimension(q.dimension) }}
                      </span>
                    </div>
                    <p class="text-xs font-semibold text-ink-900">
                      {{ q.question }}
                    </p>
                    <p class="text-[11px] text-slate-500 mt-0.5 mb-2">
                      {{ q.why_it_matters }}
                    </p>
                    <div class="flex flex-wrap gap-1.5">
                      @for (chip of q.quick_replies; track chip) {
                        <button
                          type="button"
                          class="rounded-full border px-2.5 py-1 text-[11px] font-medium transition"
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
                  <div class="flex items-center justify-between gap-2 pt-1">
                    <span class="text-[11px] text-slate-600">
                      {{ selectedChipCount() }} selection(s) ready to submit
                    </span>
                    <button
                      id="submit-quick-replies-btn"
                      type="button"
                      class="sp-btn-accent"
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

        @if (api.errorMessage(); as err) {
          <div
            class="rounded-lg border border-rose-200 bg-rose-50 px-3 py-2 text-xs text-rose-800"
          >
            {{ err }}
          </div>
        }
      </div>

      <!-- Collapsible Live SSE Agent Trace -->
      <sp-agent-trace />

      <!-- Composer -->
      <form
        class="p-3 border-t border-slate-200 bg-white shrink-0 space-y-2"
        (ngSubmit)="onSubmit()"
      >
        <div class="flex items-center gap-2">
          <label for="region-select" class="text-[11px] font-medium text-slate-500">
            Rate Region:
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

        <div class="flex items-end gap-2">
          <textarea
            id="chat-input"
            name="draftMessage"
            rows="2"
            [(ngModel)]="draftMessage"
            (keydown.enter)="onEnterKey($event)"
            placeholder="Describe your project idea, constraints, or answer clarifying questions..."
            class="flex-1 resize-none rounded-lg border border-slate-300 bg-white px-3 py-2 text-xs text-ink-900 placeholder:text-slate-400 focus:border-brand-600 focus:outline-none"
            [disabled]="api.isStreaming()"
          ></textarea>
          <button
            id="send-message-btn"
            type="submit"
            class="sp-btn-primary h-[54px] px-4"
            [disabled]="api.isStreaming() || !draftMessage.trim()"
          >
            {{ api.isStreaming() ? 'Running...' : 'Send' }}
          </button>
        </div>
      </form>
    </aside>
  `,
})
export class ChatPaneComponent {
  readonly api = inject(ApiService);
  draftMessage = '';
  selectedRegion = '';

  private readonly selectedChips = signal<Record<string, string>>({});

  readonly hasConversation = computed(() => this.api.messages().length > 0);
  readonly selectedChipCount = computed(
    () => Object.keys(this.selectedChips()).length,
  );

  readonly starterPrompts = [
    {
      label: 'Warehouse & Order Management (Discovery Demo)',
      prompt:
        "I want a system to manage my company's warehouses and orders, not sure where to start.",
    },
    {
      label: 'Multi-Clinic Telemedicine Platform (Full Context)',
      prompt:
        'We need a HIPAA-compliant telemedicine & patient booking platform for 8 clinics (400 staff, 12,000 patients) in North America, web + mobile app, EHR & Stripe payment integration, balanced budget $220k.',
    },
    {
      label: 'Regulated FinTech Digital Wallet (MENA)',
      prompt:
        'Scoping a cross-border digital wallet and merchant QR settlement platform for 5,000+ users in MENA with PDPL & PCI-DSS compliance, ERP accounting sync, web + mobile app.',
    },
  ];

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
      'Proceed with best-practice benchmark assumptions and generate the complete executive advisory proposal now.';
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

  formatBasicMarkdown(text: string): string {
    const escaped = text
      .replace(/&/g, '&amp;')
      .replace(/</g, '&lt;')
      .replace(/>/g, '&gt;');
    return escaped.replace(/\*\*(.+?)\*\*/g, '<strong class="font-semibold">$1</strong>');
  }
}
