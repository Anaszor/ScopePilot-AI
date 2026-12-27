import { CommonModule, DecimalPipe } from '@angular/common';
import {
  AfterViewInit,
  Component,
  ElementRef,
  Input,
  OnChanges,
  OnDestroy,
  SimpleChanges,
  ViewChild,
  effect,
  inject,
  signal,
} from '@angular/core';
import { FormsModule } from '@angular/forms';
import Chart from 'chart.js/auto';

import {
  DeliveryOption,
  OptionKey,
  PaybackPoint,
  ProposalReport,
  SensitivityScenario,
} from '../../models/proposal.model';
import { ApiService } from '../../services/api.service';
import { ThemeService } from '../../services/theme.service';

@Component({
  selector: 'sp-budget-roi-tab',
  standalone: true,
  imports: [CommonModule, FormsModule, DecimalPipe],
  template: `
    <div class="space-y-6">
      <!-- Option Selector Strip -->
      <section class="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h3 class="sp-section-title">
            Deterministic Financial Model &amp; Budget Breakdown
          </h3>
          <p class="text-xs text-[var(--sp-text-muted)]">
            All CapEx, Cloud OpEx, ROI, Payback, and What-If scenarios execute via Python/SQL MCP tools.
          </p>
        </div>

        <div class="inline-flex rounded-xl border border-[var(--sp-border)] bg-[var(--sp-surface-2)] p-1 gap-1">
          @for (opt of proposal.delivery_options; track opt.option_key) {
            <button
              type="button"
              class="rounded-lg px-3 py-1 text-xs font-semibold transition"
              [ngClass]="
                activeOption().option_key === opt.option_key
                  ? 'bg-emerald-600 text-white shadow-sm'
                  : 'text-[var(--sp-text-muted)] hover:text-[var(--sp-text)]'
              "
              (click)="switchOption(opt.option_key)"
            >
              {{ opt.option_key | uppercase }}
            </button>
          }
        </div>
      </section>

      <!-- Charts Row: Role CapEx Doughnut + 36-Month ROI Payback Curve -->
      <section class="grid grid-cols-1 xl:grid-cols-5 gap-4">
        <div class="sp-card p-5 xl:col-span-2">
          <div class="mb-3">
            <h4 class="sp-section-title">
              Role CapEx Distribution ({{ activeOption().budget.region }})
            </h4>
            <p class="text-xs text-[var(--sp-text-muted)] sp-tabular">
              Engineering: {{ theme.formatMoney(activeOption().budget.engineering_capex_usd) }}
              + {{ activeOption().budget.contingency_percent }}% Contingency
            </p>
          </div>
          <div class="relative h-64">
            <canvas #budgetCanvas></canvas>
          </div>
        </div>

        <div class="sp-card p-5 xl:col-span-3">
          <div class="flex items-center justify-between mb-3 gap-2">
            <div>
              <h4 class="sp-section-title">36-Month Cumulative Cost vs. Benefit Curve</h4>
              <p class="text-xs text-[var(--sp-text-muted)]">
                Updates live when What-If sensitivity sliders change
              </p>
            </div>
            @if (customScenario(); as cs) {
              <span
                class="rounded-md bg-emerald-500/12 border border-emerald-500/30 px-2.5 py-0.5 text-[11px] font-mono font-semibold text-emerald-700 dark:text-emerald-300 sp-tabular"
              >
                Live ROI: {{ cs.adjusted_roi_percent | number: '1.1-1' }}%
              </span>
            }
          </div>
          <div class="relative h-64">
            <canvas #roiCanvas></canvas>
          </div>
        </div>
      </section>

      <!-- Interactive What-If Sensitivity Simulator -->
      <section class="sp-card p-5 space-y-4">
        <div class="flex flex-wrap items-center justify-between gap-2">
          <div>
            <h4 class="sp-section-title">Interactive Sensitivity Analysis (What-If Simulator)</h4>
            <p class="text-xs text-[var(--sp-text-muted)]">
              Stress-test cost overruns, schedule delays, and benefit realization against deterministic MCP math.
            </p>
          </div>
          <div class="flex items-center gap-2">
            <button
              type="button"
              class="sp-btn-secondary"
              (click)="resetSliders()"
            >
              Reset Base
            </button>
            <button
              id="run-whatif-btn"
              type="button"
              class="sp-btn-accent"
              [disabled]="simulating()"
              (click)="runWhatIf()"
            >
              {{ simulating() ? 'Recalculating...' : 'Recalculate via MCP' }}
            </button>
          </div>
        </div>

        <div class="grid grid-cols-1 md:grid-cols-3 gap-4 rounded-xl bg-[var(--sp-surface-2)] border border-[var(--sp-border)] p-4">
          <label class="space-y-1.5 block">
            <div class="flex justify-between text-xs font-semibold text-[var(--sp-text)]">
              <span>CapEx Overrun / Savings</span>
              <span class="font-mono text-emerald-600 dark:text-emerald-400 sp-tabular">
                {{ overrunPercent >= 0 ? '+' : '' }}{{ overrunPercent }}%
              </span>
            </div>
            <input
              id="slider-overrun"
              type="range"
              min="-20"
              max="50"
              step="5"
              [(ngModel)]="overrunPercent"
              (change)="runWhatIf()"
              class="w-full accent-emerald-500 cursor-pointer"
            />
          </label>

          <label class="space-y-1.5 block">
            <div class="flex justify-between text-xs font-semibold text-[var(--sp-text)]">
              <span>Launch Delay</span>
              <span class="font-mono text-emerald-600 dark:text-emerald-400 sp-tabular">+{{ delayMonths }} months</span>
            </div>
            <input
              id="slider-delay"
              type="range"
              min="0"
              max="8"
              step="1"
              [(ngModel)]="delayMonths"
              (change)="runWhatIf()"
              class="w-full accent-emerald-500 cursor-pointer"
            />
          </label>

          <label class="space-y-1.5 block">
            <div class="flex justify-between text-xs font-semibold text-[var(--sp-text)]">
              <span>Annual Benefit Variance</span>
              <span class="font-mono text-emerald-600 dark:text-emerald-400 sp-tabular">
                {{ benefitVariance >= 0 ? '+' : '' }}{{ benefitVariance }}%
              </span>
            </div>
            <input
              id="slider-benefit"
              type="range"
              min="-40"
              max="40"
              step="5"
              [(ngModel)]="benefitVariance"
              (change)="runWhatIf()"
              class="w-full accent-emerald-500 cursor-pointer"
            />
          </label>
        </div>

        <!-- Scenarios Comparison Table -->
        <div class="overflow-x-auto">
          <table class="w-full text-left border-collapse text-xs">
            <thead>
              <tr class="border-b border-[var(--sp-border-strong)] text-[10.5px] uppercase tracking-wider text-[var(--sp-text-muted)]">
                <th class="py-2 pr-3 font-semibold">Scenario</th>
                <th class="py-2 px-3 font-semibold">Assumptions</th>
                <th class="py-2 px-3 font-semibold">Adj. CapEx</th>
                <th class="py-2 px-3 font-semibold">Net 3-Yr Value</th>
                <th class="py-2 px-3 font-semibold">Adj. ROI</th>
                <th class="py-2 px-3 font-semibold">Payback</th>
                <th class="py-2 pl-3 font-semibold">Verdict Impact</th>
              </tr>
            </thead>
            <tbody class="divide-y divide-[var(--sp-border)]">
              @for (sc of displayedScenarios(); track sc.scenario_name) {
                <tr
                  [ngClass]="
                    sc.scenario_name === 'Custom What-If' ? 'bg-emerald-500/[0.08] font-medium' : ''
                  "
                >
                  <td class="py-2.5 pr-3 font-bold text-[var(--sp-text)] whitespace-nowrap">
                    {{ sc.scenario_name }}
                  </td>
                  <td class="py-2.5 px-3 font-mono text-[11px] text-[var(--sp-text-muted)] whitespace-nowrap sp-tabular">
                    {{ sc.cost_overrun_percent >= 0 ? '+' : '' }}{{ sc.cost_overrun_percent }}% cost ·
                    +{{ sc.launch_delay_months }}m ·
                    {{ sc.benefit_variance_percent >= 0 ? '+' : '' }}{{ sc.benefit_variance_percent }}% ben.
                  </td>
                  <td class="py-2.5 px-3 font-mono text-[var(--sp-text)] whitespace-nowrap sp-tabular">
                    {{ theme.formatMoney(sc.adjusted_capex_usd) }}
                  </td>
                  <td
                    class="py-2.5 px-3 font-mono font-semibold whitespace-nowrap sp-tabular"
                    [ngClass]="
                      sc.adjusted_net_three_year_value_usd >= 0
                        ? 'text-emerald-600 dark:text-emerald-400'
                        : 'text-rose-600 dark:text-rose-400'
                    "
                  >
                    {{ theme.formatMoney(sc.adjusted_net_three_year_value_usd) }}
                  </td>
                  <td class="py-2.5 px-3 font-mono font-bold text-[var(--sp-text)] whitespace-nowrap sp-tabular">
                    {{ sc.adjusted_roi_percent | number: '1.1-1' }}%
                  </td>
                  <td class="py-2.5 px-3 font-mono text-[var(--sp-text-2)] whitespace-nowrap sp-tabular">
                    {{
                      sc.adjusted_payback_months !== null
                        ? (sc.adjusted_payback_months | number: '1.1-1') + ' mo'
                        : '36+ mo'
                    }}
                  </td>
                  <td class="py-2.5 pl-3 text-[11px] text-[var(--sp-text-muted)]">
                    {{ sc.verdict_impact }}
                  </td>
                </tr>
              }
            </tbody>
          </table>
        </div>
      </section>

      <!-- Role Breakdown Table + Cloud OpEx Card -->
      <section class="grid grid-cols-1 lg:grid-cols-3 gap-4">
        <div class="sp-card p-5 lg:col-span-2">
          <h4 class="sp-section-title mb-3">
            SQL Rate Card Labor Breakdown — {{ activeOption().name }}
          </h4>
          <div class="overflow-x-auto">
            <table class="w-full text-left border-collapse text-xs">
              <thead>
                <tr class="border-b border-[var(--sp-border-strong)] text-[10.5px] uppercase tracking-wider text-[var(--sp-text-muted)]">
                  <th class="py-2 pr-3 font-semibold">Role</th>
                  <th class="py-2 px-3 font-semibold text-right">Rate/Hr</th>
                  <th class="py-2 px-3 font-semibold text-right">Hours</th>
                  <th class="py-2 pl-3 font-semibold text-right">Subtotal</th>
                </tr>
              </thead>
              <tbody class="divide-y divide-[var(--sp-border)]">
                @for (r of activeOption().budget.roles; track r.role) {
                  <tr>
                    <td class="py-2.5 pr-3 font-medium text-[var(--sp-text)]">{{ r.role }}</td>
                    <td class="py-2.5 px-3 text-right font-mono text-[var(--sp-text-muted)] sp-tabular">
                      {{ theme.formatMoney(r.hourly_rate_usd) }}
                    </td>
                    <td class="py-2.5 px-3 text-right font-mono text-[var(--sp-text-muted)] sp-tabular">
                      {{ r.hours }}
                    </td>
                    <td class="py-2.5 pl-3 text-right font-mono font-semibold text-[var(--sp-text)] sp-tabular">
                      {{ theme.formatMoney(r.subtotal_usd) }}
                    </td>
                  </tr>
                }
                <tr class="bg-[var(--sp-surface-2)]/60">
                  <td colspan="3" class="py-2.5 pr-3 font-semibold text-[var(--sp-text-2)]">
                    Contingency ({{ activeOption().budget.contingency_percent }}%)
                  </td>
                  <td class="py-2.5 pl-3 text-right font-mono font-semibold text-[var(--sp-text)] sp-tabular">
                    {{ theme.formatMoney(activeOption().budget.contingency_usd) }}
                  </td>
                </tr>
                <tr class="bg-emerald-500/[0.08]">
                  <td colspan="3" class="py-2.5 pr-3 font-bold text-[var(--sp-text)]">
                    Total CapEx ({{ activeOption().budget.region }})
                  </td>
                  <td class="py-2.5 pl-3 text-right font-mono font-bold text-emerald-700 dark:text-emerald-300 sp-tabular">
                    {{ theme.formatMoney(activeOption().budget.total_capex_usd) }}
                  </td>
                </tr>
              </tbody>
            </table>
          </div>
        </div>

        <div class="sp-card p-5 space-y-3">
          <div>
            <h4 class="sp-section-title">Monthly Cloud &amp; Support OpEx</h4>
            <p class="text-[11px] text-[var(--sp-text-muted)] mt-0.5">
              {{ activeOption().budget.cloud_opex.tier_name }} ·
              {{ activeOption().budget.cloud_opex.provider }}
            </p>
          </div>

          <dl class="space-y-2.5 text-xs pt-1">
            <div class="flex justify-between">
              <dt class="text-[var(--sp-text-muted)]">Compute &amp; AI Inference</dt>
              <dd class="font-mono font-semibold text-[var(--sp-text)] sp-tabular">
                {{ theme.formatMoney(activeOption().budget.cloud_opex.compute_monthly_usd) }}
              </dd>
            </div>
            <div class="flex justify-between">
              <dt class="text-[var(--sp-text-muted)]">Managed PostgreSQL / Vector DB</dt>
              <dd class="font-mono font-semibold text-[var(--sp-text)] sp-tabular">
                {{ theme.formatMoney(activeOption().budget.cloud_opex.database_monthly_usd) }}
              </dd>
            </div>
            <div class="flex justify-between">
              <dt class="text-[var(--sp-text-muted)]">Storage &amp; Networking</dt>
              <dd class="font-mono font-semibold text-[var(--sp-text)] sp-tabular">
                {{ theme.formatMoney(activeOption().budget.cloud_opex.storage_network_monthly_usd) }}
              </dd>
            </div>
            <div class="flex justify-between">
              <dt class="text-[var(--sp-text-muted)]">Observability &amp; WAF/Vault</dt>
              <dd class="font-mono font-semibold text-[var(--sp-text)] sp-tabular">
                {{ theme.formatMoney(activeOption().budget.cloud_opex.observability_security_monthly_usd) }}
              </dd>
            </div>
            <div class="flex justify-between pt-2 border-t border-[var(--sp-border)]">
              <dt class="text-[var(--sp-text-muted)]">Support &amp; Maintenance SLA</dt>
              <dd class="font-mono font-semibold text-[var(--sp-text)] sp-tabular">
                {{ theme.formatMoney(activeOption().budget.support_maintenance_monthly_usd) }}
              </dd>
            </div>
            <div class="flex justify-between pt-2.5 border-t border-[var(--sp-border-strong)] text-[var(--sp-text)] font-bold">
              <dt>Total Monthly OpEx</dt>
              <dd class="font-mono text-emerald-600 dark:text-emerald-400 sp-tabular">
                {{ theme.formatMoney(activeOption().budget.total_monthly_opex_usd) }}/mo
              </dd>
            </div>
          </dl>

          <p class="text-[11px] text-[var(--sp-text-muted)] leading-relaxed pt-2 border-t border-[var(--sp-border)]">
            {{ activeOption().budget.cloud_opex.sizing_notes }}
          </p>
        </div>
      </section>

      <!-- Cost Optimization Suggestions -->
      <section class="sp-card p-5 space-y-3">
        <h4 class="sp-section-title">Proactive Cost Optimization Suggestions</h4>
        <div class="grid grid-cols-1 md:grid-cols-2 gap-3">
          @for (co of proposal.cost_optimizations; track co.title) {
            <div class="sp-card-muted p-4 space-y-1.5">
              <div class="flex items-start justify-between gap-2">
                <span class="text-xs font-bold text-[var(--sp-text)]">{{ co.title }}</span>
                <span
                  class="shrink-0 rounded-md bg-emerald-500/12 border border-emerald-500/30 px-2 py-0.5 font-mono text-[11px] font-bold text-emerald-700 dark:text-emerald-300 sp-tabular"
                >
                  Save {{ theme.formatMoney(co.estimated_savings_usd) }}
                </span>
              </div>
              <p class="text-xs text-[var(--sp-text-2)] leading-relaxed">{{ co.approach }}</p>
              <p class="text-[11px] text-[var(--sp-text-muted)]">
                <span class="font-semibold text-[var(--sp-text-2)]">Tradeoff:</span> {{ co.tradeoff_note }}
              </p>
            </div>
          }
        </div>
      </section>
    </div>
  `,
})
export class BudgetRoiTabComponent implements AfterViewInit, OnChanges, OnDestroy {
  readonly api = inject(ApiService);
  readonly theme = inject(ThemeService);
  @Input({ required: true }) proposal!: ProposalReport;

  @ViewChild('budgetCanvas') budgetCanvas?: ElementRef<HTMLCanvasElement>;
  @ViewChild('roiCanvas') roiCanvas?: ElementRef<HTMLCanvasElement>;

  overrunPercent = 0;
  delayMonths = 0;
  benefitVariance = 0;

  readonly simulating = signal<boolean>(false);
  readonly customScenario = signal<SensitivityScenario | null>(null);
  readonly liveScenarios = signal<SensitivityScenario[]>([]);
  readonly liveCurve = signal<PaybackPoint[]>([]);

  private budgetChart: Chart | null = null;
  private roiChart: Chart | null = null;

  constructor() {
    effect(() => {
      this.theme.isDark();
      this.theme.currency();
      if (this.budgetCanvas && this.roiCanvas && this.proposal) {
        this.renderCharts();
      }
    });
  }

  activeOption(): DeliveryOption {
    const key = this.api.selectedOptionKey();
    return (
      this.proposal.delivery_options.find((o) => o.option_key === key) ??
      this.proposal.delivery_options[0]
    );
  }

  displayedScenarios(): SensitivityScenario[] {
    const base =
      this.liveScenarios().length > 0
        ? this.liveScenarios()
        : this.proposal.sensitivity_scenarios;
    const custom = this.customScenario();
    return custom ? [...base, custom] : base;
  }

  ngAfterViewInit(): void {
    this.syncFromProposal();
    this.renderCharts();
  }

  ngOnChanges(changes: SimpleChanges): void {
    if (changes['proposal']) {
      this.syncFromProposal();
      if (this.budgetCanvas && this.roiCanvas) {
        this.renderCharts();
      }
    }
  }

  ngOnDestroy(): void {
    this.budgetChart?.destroy();
    this.roiChart?.destroy();
  }

  switchOption(key: OptionKey): void {
    this.api.selectedOptionKey.set(key);
    this.renderBudgetChart();
    void this.runWhatIf();
  }

  resetSliders(): void {
    this.overrunPercent = 0;
    this.delayMonths = 0;
    this.benefitVariance = 0;
    this.customScenario.set(null);
    this.liveCurve.set(this.proposal.financials.cashflow_curve);
    this.liveScenarios.set(this.proposal.sensitivity_scenarios);
    this.renderRoiChart();
  }

  async runWhatIf(): Promise<void> {
    if (!this.proposal) {
      return;
    }
    this.simulating.set(true);
    try {
      const res = await this.api.runSensitivity(this.proposal.proposal_id, {
        cost_overrun_percent: this.overrunPercent,
        launch_delay_months: this.delayMonths,
        benefit_variance_percent: this.benefitVariance,
        option_key: this.activeOption().option_key,
      });
      this.customScenario.set(res.custom_scenario);
      this.liveScenarios.set(res.standard_scenarios);
      this.liveCurve.set(res.updated_cashflow_curve);
      this.renderRoiChart();
    } finally {
      this.simulating.set(false);
    }
  }

  private syncFromProposal(): void {
    this.overrunPercent = 0;
    this.delayMonths = 0;
    this.benefitVariance = 0;
    this.customScenario.set(null);
    this.liveScenarios.set(this.proposal.sensitivity_scenarios);
    this.liveCurve.set(this.proposal.financials.cashflow_curve);
  }

  private renderCharts(): void {
    this.renderBudgetChart();
    this.renderRoiChart();
  }

  private renderBudgetChart(): void {
    if (!this.budgetCanvas) {
      return;
    }
    this.budgetChart?.destroy();

    const dark = this.theme.isDark();
    const spec = this.theme.currencySpec();
    const roles = this.activeOption().budget.roles;
    const palette = dark
      ? ['#10b981', '#14b8a6', '#f59e0b', '#38bdf8', '#84cc16', '#94a3b8', '#64748b', '#475569']
      : ['#047857', '#0f766e', '#d97706', '#0369a1', '#4d7c0f', '#475569', '#64748b', '#94a3b8'];

    const isCompactViewport = typeof window !== 'undefined' && window.innerWidth < 640;

    this.budgetChart = new Chart(this.budgetCanvas.nativeElement, {
      type: 'doughnut',
      data: {
        labels: roles.map((r) => r.role),
        datasets: [
          {
            data: roles.map((r) => Math.round(r.subtotal_usd * spec.rate)),
            backgroundColor: roles.map((_, i) => palette[i % palette.length]),
            borderWidth: 2,
            borderColor: dark ? '#10161f' : '#ffffff',
          },
        ],
      },
      options: {
        responsive: true,
        maintainAspectRatio: false,
        cutout: '62%',
        plugins: {
          legend: {
            position: isCompactViewport ? 'bottom' : 'right',
            labels: {
              boxWidth: 10,
              font: { size: 10 },
              color: dark ? '#cbd5e1' : '#334155',
            },
          },
        },
      },
    });
  }

  private renderRoiChart(): void {
    if (!this.roiCanvas) {
      return;
    }
    this.roiChart?.destroy();

    const dark = this.theme.isDark();
    const spec = this.theme.currencySpec();
    const gridColor = dark ? 'rgba(255, 255, 255, 0.08)' : 'rgba(15, 23, 42, 0.08)';
    const tickColor = dark ? '#8696ab' : '#64748b';
    const legendColor = dark ? '#cbd5e1' : '#334155';

    const curve =
      this.liveCurve().length > 0
        ? this.liveCurve()
        : this.proposal.financials.cashflow_curve;

    this.roiChart = new Chart(this.roiCanvas.nativeElement, {
      type: 'line',
      data: {
        labels: curve.map((p) => `M${p.month}`),
        datasets: [
          {
            label: `Cumulative Benefit (${spec.code})`,
            data: curve.map((p) => Math.round(p.cumulative_benefit_usd * spec.rate)),
            borderColor: dark ? '#10b981' : '#047857',
            backgroundColor: dark ? 'rgba(16, 185, 129, 0.14)' : 'rgba(4, 120, 87, 0.10)',
            fill: true,
            tension: 0.25,
            pointRadius: 0,
            borderWidth: 2,
          },
          {
            label: `Cumulative Cost / TCO (${spec.code})`,
            data: curve.map((p) => Math.round(p.cumulative_cost_usd * spec.rate)),
            borderColor: dark ? '#94a3b8' : '#334155',
            borderDash: [5, 4],
            fill: false,
            tension: 0.2,
            pointRadius: 0,
            borderWidth: 2,
          },
          {
            label: `Net Cumulative Value (${spec.code})`,
            data: curve.map((p) => Math.round(p.net_cumulative_value_usd * spec.rate)),
            borderColor: dark ? '#f59e0b' : '#d97706',
            fill: false,
            tension: 0.25,
            pointRadius: 0,
            borderWidth: 2,
          },
        ],
      },
      options: {
        responsive: true,
        maintainAspectRatio: false,
        interaction: { mode: 'index', intersect: false },
        scales: {
          x: {
            grid: { display: false },
            ticks: { maxTicksLimit: 12, font: { size: 10 }, color: tickColor },
          },
          y: {
            grid: { color: gridColor },
            ticks: {
              font: { size: 10 },
              color: tickColor,
              callback: (v) => `${spec.symbol}${Math.round(Number(v) / 1000)}k`,
            },
          },
        },
        plugins: {
          legend: {
            position: 'bottom',
            labels: { boxWidth: 12, font: { size: 11 }, color: legendColor },
          },
        },
      },
    });
  }
}
