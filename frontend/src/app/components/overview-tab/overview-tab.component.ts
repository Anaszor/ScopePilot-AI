import { CommonModule, DecimalPipe } from '@angular/common';
import { Component, Input, inject } from '@angular/core';

import {
  DeliveryOption,
  OptionKey,
  ProposalReport,
} from '../../models/proposal.model';
import { ApiService } from '../../services/api.service';
import { ThemeService } from '../../services/theme.service';

@Component({
  selector: 'sp-overview-tab',
  standalone: true,
  imports: [CommonModule, DecimalPipe],
  template: `
    <div class="space-y-6">
      <!-- Executive Verdict Hero Banner -->
      <section class="sp-card relative overflow-hidden p-5 sm:p-6">
        <div
          class="absolute inset-y-0 left-0 w-1"
          [ngClass]="verdictStripeClass(proposal.feasibility.verdict)"
        ></div>

        <div class="flex flex-col md:flex-row md:items-start justify-between gap-4 pl-2">
          <div class="space-y-2 max-w-3xl">
            <div class="flex flex-wrap items-center gap-2.5">
              <span
                class="inline-flex items-center rounded-md px-2.5 py-1 text-[11px] font-bold uppercase tracking-wider"
                [ngClass]="verdictBadgeClass(proposal.feasibility.verdict)"
              >
                {{ proposal.feasibility.verdict }}
              </span>
              <span class="font-mono text-xs font-bold text-[var(--sp-text)] sp-tabular">
                {{ proposal.feasibility.overall_score | number: '1.1-1' }} / 100
              </span>
              <span class="text-[var(--sp-border-strong)]">·</span>
              <span class="text-xs font-medium text-[var(--sp-text-muted)]">
                {{ proposal.discovery_context.region }} Rate Card
              </span>
            </div>
            <p class="text-xs sm:text-sm text-[var(--sp-text-2)] leading-relaxed">
              {{ proposal.feasibility.verdict_justification }}
            </p>
          </div>

          <div class="md:text-right shrink-0 md:border-l border-[var(--sp-border)] md:pl-5">
            <div class="sp-kpi-label">Active Selection</div>
            <div class="text-base font-bold text-[var(--sp-text)] mt-1">
              {{ activeStrategy() }}
              <span class="text-emerald-600 dark:text-emerald-400">·</span>
              {{ activeOption().option_key | uppercase }}
            </div>
            <div class="text-[11px] text-[var(--sp-text-muted)] mt-0.5 capitalize">
              {{ proposal.discovery_context.domain.replace('_', ' ') }} · {{ proposal.discovery_context.complexity }} Tier
            </div>
          </div>
        </div>
      </section>

      <!-- Live Executive KPI Row (updates dynamically when user selects MVP / Balanced / Enterprise) -->
      <section class="grid grid-cols-2 lg:grid-cols-4 gap-3.5">
        <div class="sp-card p-4">
          <div class="sp-kpi-label">CapEx ({{ activeOption().option_key | uppercase }})</div>
          <div class="mt-2 text-lg sm:text-xl font-bold text-[var(--sp-text)] font-mono sp-tabular">
            {{ theme.formatMoney(activeOption().budget.total_capex_usd) }}
          </div>
          <div class="mt-1 text-[11px] text-[var(--sp-text-muted)] sp-tabular">
            OpEx: {{ theme.formatMoney(activeOption().budget.total_monthly_opex_usd) }}/mo
          </div>
        </div>

        <div class="sp-card p-4">
          <div class="sp-kpi-label">3-Year Projected ROI</div>
          <div
            class="mt-2 text-lg sm:text-xl font-bold font-mono sp-tabular"
            [ngClass]="
              proposal.financials.roi_percent >= 0
                ? 'text-emerald-600 dark:text-emerald-400'
                : 'text-rose-600 dark:text-rose-400'
            "
          >
            {{ proposal.financials.roi_percent | number: '1.1-1' }}%
          </div>
          <div class="mt-1 text-[11px] text-[var(--sp-text-muted)] sp-tabular">
            Net Value: {{ theme.formatMoney(proposal.financials.net_three_year_value_usd) }}
          </div>
        </div>

        <div class="sp-card p-4">
          <div class="sp-kpi-label">3-Year TCO ({{ activeOption().option_key | uppercase }})</div>
          <div class="mt-2 text-lg sm:text-xl font-bold text-[var(--sp-text)] font-mono sp-tabular">
            {{ theme.formatMoney(activeOption().budget.three_year_tco_usd) }}
          </div>
          <div class="mt-1 text-[11px] text-[var(--sp-text-muted)] sp-tabular">
            Payback:
            @if (proposal.financials.payback_months !== null) {
              {{ proposal.financials.payback_months | number: '1.1-1' }} mo
            } @else {
              36+ mo
            }
          </div>
        </div>

        <div class="sp-card p-4">
          <div class="sp-kpi-label">Timeline &amp; Squad</div>
          <div class="mt-2 text-lg sm:text-xl font-bold text-[var(--sp-text)] font-mono sp-tabular">
            {{ activeOption().timeline_weeks }} wks
          </div>
          <div class="mt-1 text-[11px] text-[var(--sp-text-muted)]">
            {{ activeOption().team_size }} FTE · {{ proposal.reference_blueprints.length }} RAG Blueprints
          </div>
        </div>
      </section>

      <!-- 3 Concrete Delivery Options (Fully Selectable with Immediate Visual & KPI Feedback) -->
      <section class="space-y-3">
        <div class="flex flex-wrap items-end justify-between gap-2">
          <div>
            <h3 class="sp-section-title">Three Strategic Delivery Options</h3>
            <p class="text-xs text-[var(--sp-text-muted)] mt-0.5">
              Click any tier to select it and update KPIs, or inspect its full breakdown in Budget &amp; ROI.
            </p>
          </div>
        </div>

        <div class="grid grid-cols-1 xl:grid-cols-3 gap-4">
          @for (opt of proposal.delivery_options; track opt.option_key) {
            <article
              role="button"
              tabindex="0"
              class="sp-card relative overflow-hidden p-5 flex flex-col justify-between transition cursor-pointer min-w-0 text-left"
              [ngClass]="
                api.selectedOptionKey() === opt.option_key
                  ? 'border-emerald-600 ring-2 ring-emerald-600/20 bg-emerald-500/[0.02]'
                  : 'hover:border-[var(--sp-border-strong)]'
              "
              (click)="selectOption(opt.option_key)"
              (keydown.enter)="selectOption(opt.option_key)"
              (keydown.space)="selectOption(opt.option_key)"
            >
              @if (api.selectedOptionKey() === opt.option_key) {
                <div class="absolute inset-x-0 top-0 h-1 bg-emerald-600"></div>
              } @else if (opt.recommended) {
                <div class="absolute inset-x-0 top-0 h-1 bg-emerald-500/35"></div>
              }

              <div class="space-y-3.5 min-w-0">
                <div class="flex items-start justify-between gap-2">
                  <div class="min-w-0">
                    <h4 class="text-sm font-bold text-[var(--sp-text)] break-words">{{ opt.name }}</h4>
                    <p class="text-xs text-[var(--sp-text-muted)] mt-0.5 leading-snug break-words">{{ opt.tagline }}</p>
                  </div>
                  @if (api.selectedOptionKey() === opt.option_key) {
                    <span
                      class="shrink-0 rounded-md bg-emerald-600 text-white px-2 py-0.5 text-[10px] font-bold uppercase tracking-wide"
                    >
                      ✓ Selected
                    </span>
                  } @else if (opt.recommended) {
                    <span
                      class="shrink-0 rounded-md bg-emerald-500/12 border border-emerald-500/30 px-2 py-0.5 text-[10px] font-bold uppercase tracking-wide text-emerald-700 dark:text-emerald-300"
                    >
                      Recommended
                    </span>
                  }
                </div>

                <div
                  class="grid grid-cols-3 gap-1.5 rounded-xl bg-[var(--sp-surface-2)] border border-[var(--sp-border)] p-2.5 text-center"
                >
                  <div class="min-w-0">
                    <div class="text-[9.5px] font-semibold uppercase text-[var(--sp-text-muted)]">
                      CapEx
                    </div>
                    <div class="text-[11.5px] font-bold font-mono text-[var(--sp-text)] mt-0.5 sp-tabular break-words">
                      {{ theme.formatMoney(opt.budget.total_capex_usd) }}
                    </div>
                  </div>
                  <div class="border-x border-[var(--sp-border)] min-w-0">
                    <div class="text-[9.5px] font-semibold uppercase text-[var(--sp-text-muted)]">
                      Timeline
                    </div>
                    <div class="text-[11.5px] font-bold font-mono text-[var(--sp-text)] mt-0.5 sp-tabular">
                      {{ opt.timeline_weeks }} wks
                    </div>
                  </div>
                  <div class="min-w-0">
                    <div class="text-[9.5px] font-semibold uppercase text-[var(--sp-text-muted)]">
                      3-Yr TCO
                    </div>
                    <div class="text-[11.5px] font-bold font-mono text-[var(--sp-text)] mt-0.5 sp-tabular break-words">
                      {{ theme.formatMoney(opt.budget.three_year_tco_usd) }}
                    </div>
                  </div>
                </div>

                <div class="min-w-0">
                  <div class="sp-kpi-label mb-1.5">Scope Highlights</div>
                  <ul class="space-y-1.5 text-xs text-[var(--sp-text-2)]">
                    @for (hl of opt.scope_highlights; track hl) {
                      <li class="flex items-start gap-2 min-w-0">
                        <span class="text-emerald-600 dark:text-emerald-400 font-bold leading-snug shrink-0">•</span>
                        <span class="leading-snug break-words">{{ hl }}</span>
                      </li>
                    }
                  </ul>
                </div>

                <div class="pt-2.5 border-t border-[var(--sp-border)] min-w-0">
                  <div class="sp-kpi-label mb-1">Key Tradeoffs</div>
                  <ul class="space-y-1 text-[11px] text-[var(--sp-text-muted)]">
                    @for (tr of opt.tradeoffs; track tr) {
                      <li class="break-words">— {{ tr }}</li>
                    }
                  </ul>
                </div>
              </div>

              <div class="mt-4 pt-3 border-t border-[var(--sp-border)] space-y-2.5">
                <div class="flex items-center justify-between text-[11px]">
                  <span class="text-[var(--sp-text-muted)]">{{ opt.team_size }} FTE Squad</span>
                  <span class="font-mono font-semibold text-[var(--sp-text)] sp-tabular">
                    {{ theme.formatMoney(opt.budget.total_monthly_opex_usd) }}/mo OpEx
                  </span>
                </div>
                <div class="flex items-center gap-2">
                  <button
                    type="button"
                    class="flex-1 rounded-lg py-1.5 text-[11px] font-semibold transition"
                    [ngClass]="
                      api.selectedOptionKey() === opt.option_key
                        ? 'bg-emerald-600 text-white'
                        : 'bg-[var(--sp-surface-2)] text-[var(--sp-text)] border border-[var(--sp-border-strong)] hover:bg-[var(--sp-surface-hover)]'
                    "
                    (click)="selectOption(opt.option_key); $event.stopPropagation()"
                  >
                    {{ api.selectedOptionKey() === opt.option_key ? '✓ Active Tier' : 'Select Tier' }}
                  </button>
                  <button
                    type="button"
                    class="rounded-lg px-2.5 py-1.5 text-[11px] font-semibold text-emerald-700 dark:text-emerald-300 bg-emerald-500/10 hover:bg-emerald-500/20 border border-emerald-500/25 transition whitespace-nowrap"
                    (click)="inspectInBudget(opt.option_key); $event.stopPropagation()"
                  >
                    Budget →
                  </button>
                </div>
              </div>
            </article>
          }
        </div>
      </section>

      <!-- Build vs. Buy vs. Hybrid Selectable Comparison Cards (Zero Clipping!) -->
      <section class="sp-card p-5 space-y-4">
        <div class="flex flex-wrap items-start justify-between gap-2">
          <div>
            <h3 class="sp-section-title">Build vs. Buy vs. Hybrid Strategic Comparison</h3>
            <p class="text-xs text-[var(--sp-text-muted)] mt-1 max-w-3xl leading-relaxed">
              {{ proposal.build_vs_buy.rationale }}
            </p>
          </div>
          <span
            class="rounded-md bg-emerald-500/12 border border-emerald-500/30 px-2.5 py-1 text-[11px] font-semibold text-emerald-700 dark:text-emerald-300 shrink-0"
          >
            Selected: {{ activeStrategy() }}
          </span>
        </div>

        <div class="grid grid-cols-1 xl:grid-cols-3 gap-3.5">
          @for (item of proposal.build_vs_buy.options; track item.strategy) {
            <button
              type="button"
              class="text-left rounded-xl border p-4 flex flex-col justify-between gap-3 transition min-w-0"
              [ngClass]="
                activeStrategy() === item.strategy
                  ? 'border-emerald-600 ring-2 ring-emerald-600/20 bg-emerald-500/[0.04]'
                  : 'border-[var(--sp-border)] bg-[var(--sp-surface-2)]/50 hover:border-[var(--sp-border-strong)] hover:bg-[var(--sp-surface-2)]'
              "
              (click)="selectStrategy(item.strategy)"
            >
              <div class="space-y-3 min-w-0">
                <div class="flex items-start justify-between gap-2">
                  <div class="min-w-0">
                    <div class="flex items-center gap-1.5">
                      <span class="text-sm font-bold text-[var(--sp-text)]">{{ item.strategy }}</span>
                      @if (item.strategy === proposal.build_vs_buy.recommended_strategy) {
                        <span class="text-[9.5px] font-bold uppercase px-1.5 py-0.5 rounded bg-emerald-500/12 text-emerald-700 dark:text-emerald-300">
                          Recommended
                        </span>
                      }
                    </div>
                    <p class="text-[11px] text-[var(--sp-text-muted)] mt-0.5 leading-snug break-words">
                      {{ item.best_when }}
                    </p>
                  </div>
                  @if (activeStrategy() === item.strategy) {
                    <span class="shrink-0 rounded-md bg-emerald-600 text-white px-2 py-0.5 text-[10px] font-bold">
                      ✓ Selected
                    </span>
                  }
                </div>

                <div class="flex items-center justify-between gap-2 rounded-lg bg-[var(--sp-surface)] border border-[var(--sp-border)] px-3 py-2">
                  <div>
                    <div class="text-[9.5px] uppercase font-semibold text-[var(--sp-text-muted)]">3-Yr Cost</div>
                    <div class="text-xs font-mono font-bold text-[var(--sp-text)] sp-tabular">
                      {{ theme.formatMoney(item.estimated_3yr_cost_usd) }}
                    </div>
                  </div>
                  <div class="text-right">
                    <div class="text-[9.5px] uppercase font-semibold text-[var(--sp-text-muted)]">Time-to-Value</div>
                    <div class="text-xs font-mono font-semibold text-[var(--sp-text-2)] sp-tabular">
                      {{ item.time_to_value_weeks }} wks
                    </div>
                  </div>
                </div>

                <div class="space-y-1.5">
                  <div class="text-[10px] font-bold uppercase tracking-wider text-emerald-700 dark:text-emerald-400">
                    Pros
                  </div>
                  <ul class="space-y-1 text-[11.5px] text-emerald-800 dark:text-emerald-300">
                    @for (p of item.pros; track p) {
                      <li class="leading-snug break-words">+ {{ p }}</li>
                    }
                  </ul>
                </div>

                <div class="space-y-1.5 pt-2 border-t border-[var(--sp-border)]">
                  <div class="text-[10px] font-bold uppercase tracking-wider text-[var(--sp-text-muted)]">
                    Cons
                  </div>
                  <ul class="space-y-1 text-[11.5px] text-[var(--sp-text-muted)]">
                    @for (c of item.cons; track c) {
                      <li class="leading-snug break-words">− {{ c }}</li>
                    }
                  </ul>
                </div>
              </div>
            </button>
          }
        </div>
      </section>

      <!-- Hybrid RAG Reference Blueprints -->
      @if (proposal.reference_blueprints.length > 0) {
        <section class="sp-card p-5 space-y-3">
          <div>
            <h3 class="sp-section-title">
              Reference Past Blueprints (Qdrant Hybrid RAG)
            </h3>
            <p class="text-xs text-[var(--sp-text-muted)] mt-0.5">
              Retrieved via dense + BM25 sparse fusion filtered by domain, complexity, and region.
            </p>
          </div>
          <div class="grid grid-cols-1 md:grid-cols-2 gap-3">
            @for (bp of proposal.reference_blueprints; track bp.blueprint_id) {
              <div class="sp-card-muted p-4 space-y-1.5 min-w-0">
                <div class="flex items-center justify-between gap-2">
                  <span class="text-xs font-bold text-[var(--sp-text)] break-words">{{ bp.title }}</span>
                  <span class="font-mono text-[11px] font-semibold text-emerald-600 dark:text-emerald-400 shrink-0 sp-tabular">
                    {{ bp.relevance_score * 100 | number: '1.0-0' }}% match
                  </span>
                </div>
                <div class="text-[11px] text-[var(--sp-text-muted)] sp-tabular break-words">
                  {{ bp.blueprint_id }} · {{ bp.domain }} · {{ bp.region }} ·
                  {{ bp.typical_duration_weeks }} wks ·
                  {{ theme.formatMoney(bp.typical_budget_usd) }}
                </div>
                <p class="text-[11px] text-[var(--sp-text-2)] leading-relaxed break-words">
                  <span class="font-semibold text-[var(--sp-text)]">Lesson learned:</span>
                  {{ bp.lessons_learned }}
                </p>
              </div>
            }
          </div>
        </section>
      }
    </div>
  `,
})
export class OverviewTabComponent {
  readonly api = inject(ApiService);
  readonly theme = inject(ThemeService);
  @Input({ required: true }) proposal!: ProposalReport;

  activeOption(): DeliveryOption {
    const key = this.api.selectedOptionKey();
    return (
      this.proposal.delivery_options.find((o) => o.option_key === key) ??
      this.proposal.delivery_options[0]
    );
  }

  activeStrategy(): 'Build' | 'Buy' | 'Hybrid' {
    return this.api.selectedStrategy() ?? this.proposal.build_vs_buy.recommended_strategy;
  }

  selectOption(key: OptionKey): void {
    this.api.selectedOptionKey.set(key);
  }

  inspectInBudget(key: OptionKey): void {
    this.api.selectedOptionKey.set(key);
    this.api.activeDashboardTab.set('budget');
  }

  selectStrategy(strategy: 'Build' | 'Buy' | 'Hybrid'): void {
    this.api.selectedStrategy.set(strategy);
  }

  verdictStripeClass(verdict: string): string {
    if (verdict === 'Go') {
      return 'bg-emerald-500';
    }
    if (verdict === 'Conditional Go') {
      return 'bg-amber-500';
    }
    return 'bg-rose-500';
  }

  verdictBadgeClass(verdict: string): string {
    if (verdict === 'Go') {
      return 'bg-emerald-600 text-white';
    }
    if (verdict === 'Conditional Go') {
      return 'bg-amber-600 text-white';
    }
    return 'bg-rose-600 text-white';
  }
}
