import { CommonModule, DecimalPipe } from '@angular/common';
import { Component, Input, inject } from '@angular/core';

import { OptionKey, ProposalReport } from '../../models/proposal.model';
import { ApiService } from '../../services/api.service';
import { ThemeService } from '../../services/theme.service';

@Component({
  selector: 'sp-overview-tab',
  standalone: true,
  imports: [CommonModule, DecimalPipe],
  template: `
    <div class="space-y-6">
      <!-- Executive Verdict Hero Banner -->
      <section
        class="sp-card relative overflow-hidden p-5 sm:p-6"
      >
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
            <div class="sp-kpi-label">Recommended Path</div>
            <div class="text-base font-bold text-[var(--sp-text)] mt-1">
              {{ proposal.build_vs_buy.recommended_strategy }}
              <span class="text-emerald-600 dark:text-emerald-400">·</span>
              {{ proposal.recommended_option_key | uppercase }}
            </div>
            <div class="text-[11px] text-[var(--sp-text-muted)] mt-0.5 capitalize">
              {{ proposal.discovery_context.domain.replace('_', ' ') }} · {{ proposal.discovery_context.complexity }} Tier
            </div>
          </div>
        </div>
      </section>

      <!-- Executive KPI Row -->
      <section class="grid grid-cols-2 lg:grid-cols-4 gap-3.5">
        <div class="sp-card p-4">
          <div class="sp-kpi-label">Recommended CapEx</div>
          <div class="mt-2 text-lg sm:text-xl font-bold text-[var(--sp-text)] font-mono sp-tabular">
            {{ theme.formatMoney(proposal.financials.capex_usd) }}
          </div>
          <div class="mt-1 text-[11px] text-[var(--sp-text-muted)] sp-tabular">
            OpEx: {{ theme.formatMoney(proposal.financials.monthly_opex_usd) }}/mo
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
          <div class="sp-kpi-label">Break-Even Payback</div>
          <div class="mt-2 text-lg sm:text-xl font-bold text-[var(--sp-text)] font-mono sp-tabular">
            @if (proposal.financials.payback_months !== null) {
              {{ proposal.financials.payback_months | number: '1.1-1' }} mo
            } @else {
              36+ mo
            }
          </div>
          <div class="mt-1 text-[11px] text-[var(--sp-text-muted)] sp-tabular">
            3-Yr TCO: {{ theme.formatMoney(proposal.financials.three_year_tco_usd) }}
          </div>
        </div>

        <div class="sp-card p-4">
          <div class="sp-kpi-label">Domain &amp; Grounding</div>
          <div class="mt-2 text-sm sm:text-base font-bold text-[var(--sp-text)] capitalize truncate">
            {{ proposal.discovery_context.domain.replace('_', ' ') }}
          </div>
          <div class="mt-1 text-[11px] text-[var(--sp-text-muted)]">
            {{ proposal.discovery_context.complexity }} Complexity ·
            {{ proposal.reference_blueprints.length }} RAG Blueprints
          </div>
        </div>
      </section>

      <!-- 3 Concrete Delivery Options -->
      <section class="space-y-3">
        <div class="flex flex-wrap items-end justify-between gap-2">
          <div>
            <h3 class="sp-section-title">Three Strategic Delivery Options</h3>
            <p class="text-xs text-[var(--sp-text-muted)] mt-0.5">
              Select a tier to inspect its role breakdown, cloud OpEx, and What-If curve in Budget &amp; ROI.
            </p>
          </div>
        </div>

        <div class="grid grid-cols-1 xl:grid-cols-3 gap-4">
          @for (opt of proposal.delivery_options; track opt.option_key) {
            <article
              class="sp-card relative overflow-hidden p-5 flex flex-col justify-between transition cursor-pointer"
              [ngClass]="
                api.selectedOptionKey() === opt.option_key
                  ? 'border-emerald-500/80 bg-[var(--sp-surface)]'
                  : 'hover:border-[var(--sp-border-strong)]'
              "
              (click)="selectOption(opt.option_key)"
            >
              <!-- Subtle top accent bar for recommended or selected tier -->
              @if (opt.recommended || api.selectedOptionKey() === opt.option_key) {
                <div
                  class="absolute inset-x-0 top-0 h-1"
                  [ngClass]="opt.recommended ? 'bg-emerald-500' : 'bg-teal-500/60'"
                ></div>
              }

              <div class="space-y-3.5">
                <div class="flex items-start justify-between gap-2">
                  <div>
                    <h4 class="text-sm font-bold text-[var(--sp-text)]">{{ opt.name }}</h4>
                    <p class="text-xs text-[var(--sp-text-muted)] mt-0.5">{{ opt.tagline }}</p>
                  </div>
                  @if (opt.recommended) {
                    <span
                      class="shrink-0 rounded-md bg-emerald-500/12 border border-emerald-500/30 px-2 py-0.5 text-[10px] font-bold uppercase tracking-wide text-emerald-700 dark:text-emerald-300"
                    >
                      Recommended
                    </span>
                  }
                </div>

                <div
                  class="grid grid-cols-3 gap-2 rounded-xl bg-[var(--sp-surface-2)] border border-[var(--sp-border)] p-2.5 text-center"
                >
                  <div>
                    <div class="text-[10px] font-semibold uppercase text-[var(--sp-text-muted)]">
                      CapEx
                    </div>
                    <div class="text-xs font-bold font-mono text-[var(--sp-text)] mt-0.5 sp-tabular">
                      {{ theme.formatMoney(opt.budget.total_capex_usd) }}
                    </div>
                  </div>
                  <div class="border-x border-[var(--sp-border)]">
                    <div class="text-[10px] font-semibold uppercase text-[var(--sp-text-muted)]">
                      Timeline
                    </div>
                    <div class="text-xs font-bold font-mono text-[var(--sp-text)] mt-0.5 sp-tabular">
                      {{ opt.timeline_weeks }} wks
                    </div>
                  </div>
                  <div>
                    <div class="text-[10px] font-semibold uppercase text-[var(--sp-text-muted)]">
                      3-Yr TCO
                    </div>
                    <div class="text-xs font-bold font-mono text-[var(--sp-text)] mt-0.5 sp-tabular">
                      {{ theme.formatMoney(opt.budget.three_year_tco_usd) }}
                    </div>
                  </div>
                </div>

                <div>
                  <div class="sp-kpi-label mb-1.5">Scope Highlights</div>
                  <ul class="space-y-1.5 text-xs text-[var(--sp-text-2)]">
                    @for (hl of opt.scope_highlights; track hl) {
                      <li class="flex items-start gap-2">
                        <span class="text-emerald-500 font-bold leading-snug">•</span>
                        <span class="leading-snug">{{ hl }}</span>
                      </li>
                    }
                  </ul>
                </div>

                <div class="pt-2.5 border-t border-[var(--sp-border)]">
                  <div class="sp-kpi-label mb-1">Key Tradeoffs</div>
                  <ul class="space-y-1 text-[11px] text-[var(--sp-text-muted)]">
                    @for (tr of opt.tradeoffs; track tr) {
                      <li>— {{ tr }}</li>
                    }
                  </ul>
                </div>
              </div>

              <div class="mt-4 pt-3 border-t border-[var(--sp-border)] flex items-center justify-between text-[11px]">
                <span class="text-[var(--sp-text-muted)]">{{ opt.team_size }} FTE Squad</span>
                <span class="font-mono font-semibold text-[var(--sp-text)] sp-tabular">
                  {{ theme.formatMoney(opt.budget.total_monthly_opex_usd) }}/mo OpEx
                </span>
              </div>
            </article>
          }
        </div>
      </section>

      <!-- Build vs. Buy vs. Hybrid Comparison -->
      <section class="sp-card p-5 space-y-4">
        <div class="flex flex-wrap items-start justify-between gap-2">
          <div>
            <h3 class="sp-section-title">Build vs. Buy vs. Hybrid Strategic Comparison</h3>
            <p class="text-xs text-[var(--sp-text-muted)] mt-1 max-w-3xl leading-relaxed">
              {{ proposal.build_vs_buy.rationale }}
            </p>
          </div>
          <span
            class="rounded-md bg-emerald-500/12 border border-emerald-500/30 px-2.5 py-1 text-[11px] font-semibold text-emerald-700 dark:text-emerald-300"
          >
            Recommended: {{ proposal.build_vs_buy.recommended_strategy }}
          </span>
        </div>

        <div class="overflow-x-auto">
          <table class="w-full text-left border-collapse text-xs">
            <thead>
              <tr class="border-b border-[var(--sp-border-strong)] text-[10.5px] uppercase tracking-wider text-[var(--sp-text-muted)]">
                <th class="py-2.5 pr-4 font-semibold">Strategy</th>
                <th class="py-2.5 px-3 font-semibold">3-Yr Cost</th>
                <th class="py-2.5 px-3 font-semibold">Time-to-Value</th>
                <th class="py-2.5 px-3 font-semibold">Pros</th>
                <th class="py-2.5 pl-3 font-semibold">Cons</th>
              </tr>
            </thead>
            <tbody class="divide-y divide-[var(--sp-border)]">
              @for (item of proposal.build_vs_buy.options; track item.strategy) {
                <tr
                  [ngClass]="
                    item.strategy === proposal.build_vs_buy.recommended_strategy
                      ? 'bg-emerald-500/[0.06]'
                      : ''
                  "
                >
                  <td class="py-3 pr-4 align-top">
                    <div class="font-bold text-[var(--sp-text)] flex items-center gap-1.5">
                      <span>{{ item.strategy }}</span>
                      @if (item.strategy === proposal.build_vs_buy.recommended_strategy) {
                        <span class="h-1.5 w-1.5 rounded-full bg-emerald-500"></span>
                      }
                    </div>
                    <div class="text-[11px] text-[var(--sp-text-muted)] mt-0.5 max-w-[190px] leading-snug">
                      {{ item.best_when }}
                    </div>
                  </td>
                  <td class="py-3 px-3 align-top font-mono font-semibold text-[var(--sp-text)] whitespace-nowrap sp-tabular">
                    {{ theme.formatMoney(item.estimated_3yr_cost_usd) }}
                  </td>
                  <td class="py-3 px-3 align-top font-mono text-[var(--sp-text-2)] whitespace-nowrap sp-tabular">
                    {{ item.time_to_value_weeks }} wks
                  </td>
                  <td class="py-3 px-3 align-top">
                    <ul class="space-y-1">
                      @for (p of item.pros; track p) {
                        <li class="text-emerald-700 dark:text-emerald-300">+ {{ p }}</li>
                      }
                    </ul>
                  </td>
                  <td class="py-3 pl-3 align-top text-[var(--sp-text-muted)]">
                    <ul class="space-y-1">
                      @for (c of item.cons; track c) {
                        <li>− {{ c }}</li>
                      }
                    </ul>
                  </td>
                </tr>
              }
            </tbody>
          </table>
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
              <div class="sp-card-muted p-4 space-y-1.5">
                <div class="flex items-center justify-between gap-2">
                  <span class="text-xs font-bold text-[var(--sp-text)]">{{ bp.title }}</span>
                  <span class="font-mono text-[11px] font-semibold text-emerald-600 dark:text-emerald-400 shrink-0 sp-tabular">
                    {{ bp.relevance_score * 100 | number: '1.0-0' }}% match
                  </span>
                </div>
                <div class="text-[11px] text-[var(--sp-text-muted)] sp-tabular">
                  {{ bp.blueprint_id }} · {{ bp.domain }} · {{ bp.region }} ·
                  {{ bp.typical_duration_weeks }} wks ·
                  {{ theme.formatMoney(bp.typical_budget_usd) }}
                </div>
                <p class="text-[11px] text-[var(--sp-text-2)] leading-relaxed">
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

  selectOption(key: OptionKey): void {
    this.api.selectedOptionKey.set(key);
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
