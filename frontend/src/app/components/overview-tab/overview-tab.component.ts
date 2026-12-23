import { CommonModule, CurrencyPipe, DecimalPipe } from '@angular/common';
import { Component, Input, inject } from '@angular/core';

import { OptionKey, ProposalReport } from '../../models/proposal.model';
import { ApiService } from '../../services/api.service';

@Component({
  selector: 'sp-overview-tab',
  standalone: true,
  imports: [CommonModule, CurrencyPipe, DecimalPipe],
  template: `
    <div class="space-y-6">
      <!-- Executive Verdict Banner -->
      <section
        class="rounded-xl border p-5"
        [ngClass]="verdictBannerClass(proposal.feasibility.verdict)"
      >
        <div class="flex flex-wrap items-start justify-between gap-4">
          <div class="space-y-1.5 max-w-3xl">
            <div class="flex items-center gap-2.5">
              <span
                class="inline-flex items-center rounded-md px-2.5 py-1 text-xs font-bold uppercase tracking-wider"
                [ngClass]="verdictBadgeClass(proposal.feasibility.verdict)"
              >
                {{ proposal.feasibility.verdict }}
              </span>
              <span class="text-xs font-semibold text-slate-600">
                Overall Feasibility: {{ proposal.feasibility.overall_score | number: '1.1-1' }} / 100
              </span>
              <span class="text-xs text-slate-400">·</span>
              <span class="text-xs font-medium text-slate-600">
                {{ proposal.discovery_context.region }} Rate Card
              </span>
            </div>
            <p class="text-sm text-ink-800 leading-relaxed">
              {{ proposal.feasibility.verdict_justification }}
            </p>
          </div>

          <div class="text-right shrink-0">
            <div class="sp-kpi-label">Recommended Strategy</div>
            <div class="text-base font-bold text-ink-900 mt-0.5">
              {{ proposal.build_vs_buy.recommended_strategy }} ·
              {{ proposal.recommended_option_key | uppercase }}
            </div>
          </div>
        </div>
      </section>

      <!-- Executive KPI Row -->
      <section class="grid grid-cols-2 lg:grid-cols-4 gap-3.5">
        <div class="sp-card p-4">
          <div class="sp-kpi-label">Recommended CapEx</div>
          <div class="mt-1.5 text-xl font-bold text-ink-900 font-mono">
            {{ proposal.financials.capex_usd | currency: 'USD' : 'symbol' : '1.0-0' }}
          </div>
          <div class="mt-1 text-[11px] text-slate-500">
            OpEx: {{ proposal.financials.monthly_opex_usd | currency: 'USD' : 'symbol' : '1.0-0' }}/mo
          </div>
        </div>

        <div class="sp-card p-4">
          <div class="sp-kpi-label">3-Year Projected ROI</div>
          <div
            class="mt-1.5 text-xl font-bold font-mono"
            [ngClass]="
              proposal.financials.roi_percent >= 0
                ? 'text-emerald-700'
                : 'text-rose-700'
            "
          >
            {{ proposal.financials.roi_percent | number: '1.1-1' }}%
          </div>
          <div class="mt-1 text-[11px] text-slate-500">
            Net Value:
            {{
              proposal.financials.net_three_year_value_usd
                | currency: 'USD' : 'symbol' : '1.0-0'
            }}
          </div>
        </div>

        <div class="sp-card p-4">
          <div class="sp-kpi-label">Break-Even Payback</div>
          <div class="mt-1.5 text-xl font-bold text-ink-900 font-mono">
            @if (proposal.financials.payback_months !== null) {
              {{ proposal.financials.payback_months | number: '1.1-1' }} mo
            } @else {
              36+ mo
            }
          </div>
          <div class="mt-1 text-[11px] text-slate-500">
            3-Yr TCO:
            {{ proposal.financials.three_year_tco_usd | currency: 'USD' : 'symbol' : '1.0-0' }}
          </div>
        </div>

        <div class="sp-card p-4">
          <div class="sp-kpi-label">Domain &amp; Complexity</div>
          <div class="mt-1.5 text-base font-bold text-ink-900 capitalize truncate">
            {{ proposal.discovery_context.domain.replace('_', ' ') }}
          </div>
          <div class="mt-1 text-[11px] text-slate-500">
            Tier: {{ proposal.discovery_context.complexity }} ·
            {{ proposal.reference_blueprints.length }} RAG Blueprints
          </div>
        </div>
      </section>

      <!-- 3 Concrete Delivery Options -->
      <section class="space-y-3">
        <div class="flex items-center justify-between">
          <div>
            <h3 class="sp-section-title">Three Strategic Delivery Options</h3>
            <p class="text-xs text-slate-500">
              Select an option to inspect its CapEx/OpEx breakdown in Budget &amp; ROI.
            </p>
          </div>
        </div>

        <div class="grid grid-cols-1 xl:grid-cols-3 gap-4">
          @for (opt of proposal.delivery_options; track opt.option_key) {
            <article
              class="sp-card p-5 flex flex-col justify-between transition cursor-pointer"
              [ngClass]="
                api.selectedOptionKey() === opt.option_key
                  ? 'ring-2 ring-brand-600 border-brand-600'
                  : 'hover:border-slate-300'
              "
              (click)="selectOption(opt.option_key)"
            >
              <div class="space-y-3">
                <div class="flex items-start justify-between gap-2">
                  <div>
                    <h4 class="text-sm font-bold text-ink-900">{{ opt.name }}</h4>
                    <p class="text-xs text-slate-500 mt-0.5">{{ opt.tagline }}</p>
                  </div>
                  @if (opt.recommended) {
                    <span
                      class="shrink-0 rounded-md bg-brand-50 border border-brand-200 px-2 py-0.5 text-[10px] font-bold uppercase text-brand-700"
                    >
                      Recommended
                    </span>
                  }
                </div>

                <div
                  class="grid grid-cols-3 gap-2 rounded-lg bg-slate-50 border border-slate-200/80 p-2.5 text-center"
                >
                  <div>
                    <div class="text-[10px] font-semibold uppercase text-slate-500">
                      CapEx
                    </div>
                    <div class="text-xs font-bold font-mono text-ink-900 mt-0.5">
                      {{
                        opt.budget.total_capex_usd
                          | currency: 'USD' : 'symbol' : '1.0-0'
                      }}
                    </div>
                  </div>
                  <div>
                    <div class="text-[10px] font-semibold uppercase text-slate-500">
                      Timeline
                    </div>
                    <div class="text-xs font-bold font-mono text-ink-900 mt-0.5">
                      {{ opt.timeline_weeks }} wks
                    </div>
                  </div>
                  <div>
                    <div class="text-[10px] font-semibold uppercase text-slate-500">
                      3-Yr TCO
                    </div>
                    <div class="text-xs font-bold font-mono text-ink-900 mt-0.5">
                      {{
                        opt.budget.three_year_tco_usd
                          | currency: 'USD' : 'symbol' : '1.0-0'
                      }}
                    </div>
                  </div>
                </div>

                <div>
                  <div class="sp-kpi-label mb-1.5">Scope Highlights</div>
                  <ul class="space-y-1 text-xs text-slate-700">
                    @for (hl of opt.scope_highlights; track hl) {
                      <li class="flex items-start gap-1.5">
                        <span class="text-brand-600 font-bold">•</span>
                        <span>{{ hl }}</span>
                      </li>
                    }
                  </ul>
                </div>

                <div class="pt-2 border-t border-slate-100">
                  <div class="sp-kpi-label mb-1">Key Tradeoffs</div>
                  <ul class="space-y-1 text-[11px] text-slate-500">
                    @for (tr of opt.tradeoffs; track tr) {
                      <li>— {{ tr }}</li>
                    }
                  </ul>
                </div>
              </div>

              <div class="mt-4 pt-3 border-t border-slate-100 flex items-center justify-between text-[11px]">
                <span class="text-slate-500">{{ opt.team_size }} FTE Squad</span>
                <span class="font-mono font-semibold text-ink-800">
                  {{
                    opt.budget.total_monthly_opex_usd
                      | currency: 'USD' : 'symbol' : '1.0-0'
                  }}/mo OpEx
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
            <p class="text-xs text-slate-600 mt-1 max-w-3xl">
              {{ proposal.build_vs_buy.rationale }}
            </p>
          </div>
          <span
            class="rounded-md bg-ink-900 px-2.5 py-1 text-[11px] font-semibold text-white"
          >
            Recommended: {{ proposal.build_vs_buy.recommended_strategy }}
          </span>
        </div>

        <div class="overflow-x-auto">
          <table class="w-full text-left border-collapse text-xs">
            <thead>
              <tr class="border-b border-slate-200 text-[11px] uppercase text-slate-500">
                <th class="py-2.5 pr-4 font-semibold">Strategy</th>
                <th class="py-2.5 px-3 font-semibold">3-Yr Cost</th>
                <th class="py-2.5 px-3 font-semibold">Time-to-Value</th>
                <th class="py-2.5 px-3 font-semibold">Pros</th>
                <th class="py-2.5 pl-3 font-semibold">Cons</th>
              </tr>
            </thead>
            <tbody class="divide-y divide-slate-100">
              @for (item of proposal.build_vs_buy.options; track item.strategy) {
                <tr
                  [ngClass]="
                    item.strategy === proposal.build_vs_buy.recommended_strategy
                      ? 'bg-brand-50/40'
                      : ''
                  "
                >
                  <td class="py-3 pr-4 align-top">
                    <div class="font-bold text-ink-900">{{ item.strategy }}</div>
                    <div class="text-[11px] text-slate-500 mt-0.5 max-w-[180px]">
                      {{ item.best_when }}
                    </div>
                  </td>
                  <td class="py-3 px-3 align-top font-mono font-semibold text-ink-900 whitespace-nowrap">
                    {{
                      item.estimated_3yr_cost_usd
                        | currency: 'USD' : 'symbol' : '1.0-0'
                    }}
                  </td>
                  <td class="py-3 px-3 align-top font-mono text-slate-700 whitespace-nowrap">
                    {{ item.time_to_value_weeks }} wks
                  </td>
                  <td class="py-3 px-3 align-top text-slate-700">
                    <ul class="space-y-1">
                      @for (p of item.pros; track p) {
                        <li class="text-emerald-800">+ {{ p }}</li>
                      }
                    </ul>
                  </td>
                  <td class="py-3 pl-3 align-top text-slate-600">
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
            <p class="text-xs text-slate-500">
              Retrieved via dense + BM25 sparse fusion filtered by domain, complexity, and region.
            </p>
          </div>
          <div class="grid grid-cols-1 md:grid-cols-2 gap-3">
            @for (bp of proposal.reference_blueprints; track bp.blueprint_id) {
              <div class="sp-card-muted p-3.5 space-y-1.5">
                <div class="flex items-center justify-between gap-2">
                  <span class="text-xs font-bold text-ink-900">{{ bp.title }}</span>
                  <span class="font-mono text-[11px] font-semibold text-brand-700">
                    {{ bp.relevance_score * 100 | number: '1.0-0' }}% match
                  </span>
                </div>
                <div class="text-[11px] text-slate-500">
                  {{ bp.blueprint_id }} · {{ bp.domain }} · {{ bp.region }} ·
                  {{ bp.typical_duration_weeks }} wks ·
                  {{ bp.typical_budget_usd | currency: 'USD' : 'symbol' : '1.0-0' }}
                </div>
                <p class="text-[11px] text-slate-700">
                  <span class="font-semibold">Lesson learned:</span>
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
  @Input({ required: true }) proposal!: ProposalReport;

  selectOption(key: OptionKey): void {
    this.api.selectedOptionKey.set(key);
  }

  verdictBannerClass(verdict: string): string {
    if (verdict === 'Go') {
      return 'border-emerald-200 bg-emerald-50/70';
    }
    if (verdict === 'Conditional Go') {
      return 'border-amber-200 bg-amber-50/70';
    }
    return 'border-rose-200 bg-rose-50/70';
  }

  verdictBadgeClass(verdict: string): string {
    if (verdict === 'Go') {
      return 'bg-emerald-700 text-white';
    }
    if (verdict === 'Conditional Go') {
      return 'bg-amber-700 text-white';
    }
    return 'bg-rose-700 text-white';
  }
}
