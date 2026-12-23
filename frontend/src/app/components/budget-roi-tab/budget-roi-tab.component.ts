import { CommonModule, CurrencyPipe, DecimalPipe } from '@angular/common';
import {
  AfterViewInit,
  Component,
  ElementRef,
  Input,
  OnChanges,
  OnDestroy,
  SimpleChanges,
  ViewChild,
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

@Component({
  selector: 'sp-budget-roi-tab',
  standalone: true,
  imports: [CommonModule, FormsModule, CurrencyPipe, DecimalPipe],
  template: `
    <div class="space-y-6">
      <!-- Option Selector Strip -->
      <section class="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h3 class="sp-section-title">
            Deterministic Financial Model &amp; Budget Breakdown
          </h3>
          <p class="text-xs text-slate-500">
            All CapEx, Cloud OpEx, ROI, Payback, and What-If scenarios are computed by Python/SQL MCP tools.
          </p>
        </div>

        <div class="inline-flex rounded-lg border border-slate-200 bg-white p-1 gap-1">
          @for (opt of proposal.delivery_options; track opt.option_key) {
            <button
              type="button"
              class="rounded-md px-3 py-1 text-xs font-semibold transition"
              [ngClass]="
                activeOption().option_key === opt.option_key
                  ? 'bg-ink-900 text-white'
                  : 'text-slate-600 hover:bg-slate-100'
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
            <p class="text-xs text-slate-500">
              Engineering: {{ activeOption().budget.engineering_capex_usd | currency: 'USD' : 'symbol' : '1.0-0' }}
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
              <p class="text-xs text-slate-500">
                Updates live when What-If sensitivity sliders change
              </p>
            </div>
            @if (customScenario(); as cs) {
              <span
                class="rounded-md bg-brand-50 border border-brand-200 px-2 py-0.5 text-[11px] font-mono font-semibold text-brand-700"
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
            <p class="text-xs text-slate-500">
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

        <div class="grid grid-cols-1 md:grid-cols-3 gap-4 rounded-xl bg-slate-50 border border-slate-200/80 p-4">
          <label class="space-y-1.5 block">
            <div class="flex justify-between text-xs font-semibold text-ink-800">
              <span>CapEx Overrun / Savings</span>
              <span class="font-mono text-brand-700">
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
              class="w-full accent-brand-600"
            />
          </label>

          <label class="space-y-1.5 block">
            <div class="flex justify-between text-xs font-semibold text-ink-800">
              <span>Launch Delay</span>
              <span class="font-mono text-brand-700">+{{ delayMonths }} months</span>
            </div>
            <input
              id="slider-delay"
              type="range"
              min="0"
              max="8"
              step="1"
              [(ngModel)]="delayMonths"
              (change)="runWhatIf()"
              class="w-full accent-brand-600"
            />
          </label>

          <label class="space-y-1.5 block">
            <div class="flex justify-between text-xs font-semibold text-ink-800">
              <span>Annual Benefit Variance</span>
              <span class="font-mono text-brand-700">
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
              class="w-full accent-brand-600"
            />
          </label>
        </div>

        <!-- Scenarios Comparison Table -->
        <div class="overflow-x-auto">
          <table class="w-full text-left border-collapse text-xs">
            <thead>
              <tr class="border-b border-slate-200 text-[11px] uppercase text-slate-500">
                <th class="py-2 pr-3 font-semibold">Scenario</th>
                <th class="py-2 px-3 font-semibold">Assumptions</th>
                <th class="py-2 px-3 font-semibold">Adj. CapEx</th>
                <th class="py-2 px-3 font-semibold">Net 3-Yr Value</th>
                <th class="py-2 px-3 font-semibold">Adj. ROI</th>
                <th class="py-2 px-3 font-semibold">Payback</th>
                <th class="py-2 pl-3 font-semibold">Verdict Impact</th>
              </tr>
            </thead>
            <tbody class="divide-y divide-slate-100">
              @for (sc of displayedScenarios(); track sc.scenario_name) {
                <tr
                  [ngClass]="
                    sc.scenario_name === 'Custom What-If' ? 'bg-brand-50/50 font-medium' : ''
                  "
                >
                  <td class="py-2.5 pr-3 font-bold text-ink-900 whitespace-nowrap">
                    {{ sc.scenario_name }}
                  </td>
                  <td class="py-2.5 px-3 font-mono text-[11px] text-slate-600 whitespace-nowrap">
                    {{ sc.cost_overrun_percent >= 0 ? '+' : '' }}{{ sc.cost_overrun_percent }}% cost ·
                    +{{ sc.launch_delay_months }}m ·
                    {{ sc.benefit_variance_percent >= 0 ? '+' : '' }}{{ sc.benefit_variance_percent }}% ben.
                  </td>
                  <td class="py-2.5 px-3 font-mono whitespace-nowrap">
                    {{ sc.adjusted_capex_usd | currency: 'USD' : 'symbol' : '1.0-0' }}
                  </td>
                  <td
                    class="py-2.5 px-3 font-mono font-semibold whitespace-nowrap"
                    [ngClass]="
                      sc.adjusted_net_three_year_value_usd >= 0
                        ? 'text-emerald-700'
                        : 'text-rose-700'
                    "
                  >
                    {{ sc.adjusted_net_three_year_value_usd | currency: 'USD' : 'symbol' : '1.0-0' }}
                  </td>
                  <td class="py-2.5 px-3 font-mono font-bold whitespace-nowrap">
                    {{ sc.adjusted_roi_percent | number: '1.1-1' }}%
                  </td>
                  <td class="py-2.5 px-3 font-mono whitespace-nowrap">
                    {{
                      sc.adjusted_payback_months !== null
                        ? (sc.adjusted_payback_months | number: '1.1-1') + ' mo'
                        : '36+ mo'
                    }}
                  </td>
                  <td class="py-2.5 pl-3 text-[11px] text-slate-600">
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
                <tr class="border-b border-slate-200 text-[11px] uppercase text-slate-500">
                  <th class="py-2 pr-3 font-semibold">Role</th>
                  <th class="py-2 px-3 font-semibold text-right">Rate/Hr</th>
                  <th class="py-2 px-3 font-semibold text-right">Hours</th>
                  <th class="py-2 pl-3 font-semibold text-right">Subtotal</th>
                </tr>
              </thead>
              <tbody class="divide-y divide-slate-100">
                @for (r of activeOption().budget.roles; track r.role) {
                  <tr>
                    <td class="py-2 pr-3 font-medium text-ink-800">{{ r.role }}</td>
                    <td class="py-2 px-3 text-right font-mono text-slate-600">
                      {{ r.hourly_rate_usd | currency: 'USD' : 'symbol' : '1.0-0' }}
                    </td>
                    <td class="py-2 px-3 text-right font-mono text-slate-600">
                      {{ r.hours }}
                    </td>
                    <td class="py-2 pl-3 text-right font-mono font-semibold text-ink-900">
                      {{ r.subtotal_usd | currency: 'USD' : 'symbol' : '1.0-0' }}
                    </td>
                  </tr>
                }
                <tr class="bg-slate-50">
                  <td colspan="3" class="py-2 pr-3 font-semibold text-slate-700">
                    Contingency ({{ activeOption().budget.contingency_percent }}%)
                  </td>
                  <td class="py-2 pl-3 text-right font-mono font-semibold text-slate-800">
                    {{ activeOption().budget.contingency_usd | currency: 'USD' : 'symbol' : '1.0-0' }}
                  </td>
                </tr>
                <tr class="bg-slate-100/80">
                  <td colspan="3" class="py-2.5 pr-3 font-bold text-ink-900">
                    Total CapEx ({{ activeOption().budget.region }})
                  </td>
                  <td class="py-2.5 pl-3 text-right font-mono font-bold text-ink-900">
                    {{ activeOption().budget.total_capex_usd | currency: 'USD' : 'symbol' : '1.0-0' }}
                  </td>
                </tr>
              </tbody>
            </table>
          </div>
        </div>

        <div class="sp-card p-5 space-y-3">
          <div>
            <h4 class="sp-section-title">Monthly Cloud &amp; Support OpEx</h4>
            <p class="text-[11px] text-slate-500 mt-0.5">
              {{ activeOption().budget.cloud_opex.tier_name }} ·
              {{ activeOption().budget.cloud_opex.provider }}
            </p>
          </div>

          <dl class="space-y-2 text-xs pt-1">
            <div class="flex justify-between">
              <dt class="text-slate-600">Compute &amp; AI Inference</dt>
              <dd class="font-mono font-semibold">
                {{ activeOption().budget.cloud_opex.compute_monthly_usd | currency: 'USD' : 'symbol' : '1.0-0' }}
              </dd>
            </div>
            <div class="flex justify-between">
              <dt class="text-slate-600">Managed PostgreSQL / Vector DB</dt>
              <dd class="font-mono font-semibold">
                {{ activeOption().budget.cloud_opex.database_monthly_usd | currency: 'USD' : 'symbol' : '1.0-0' }}
              </dd>
            </div>
            <div class="flex justify-between">
              <dt class="text-slate-600">Storage &amp; Networking</dt>
              <dd class="font-mono font-semibold">
                {{ activeOption().budget.cloud_opex.storage_network_monthly_usd | currency: 'USD' : 'symbol' : '1.0-0' }}
              </dd>
            </div>
            <div class="flex justify-between">
              <dt class="text-slate-600">Observability &amp; WAF/Vault</dt>
              <dd class="font-mono font-semibold">
                {{ activeOption().budget.cloud_opex.observability_security_monthly_usd | currency: 'USD' : 'symbol' : '1.0-0' }}
              </dd>
            </div>
            <div class="flex justify-between pt-2 border-t border-slate-100">
              <dt class="text-slate-600">Support &amp; Maintenance SLA</dt>
              <dd class="font-mono font-semibold">
                {{ activeOption().budget.support_maintenance_monthly_usd | currency: 'USD' : 'symbol' : '1.0-0' }}
              </dd>
            </div>
            <div class="flex justify-between pt-2 border-t border-slate-200 text-ink-900 font-bold">
              <dt>Total Monthly OpEx</dt>
              <dd class="font-mono">
                {{ activeOption().budget.total_monthly_opex_usd | currency: 'USD' : 'symbol' : '1.0-0' }}/mo
              </dd>
            </div>
          </dl>

          <p class="text-[11px] text-slate-500 leading-relaxed pt-2 border-t border-slate-100">
            {{ activeOption().budget.cloud_opex.sizing_notes }}
          </p>
        </div>
      </section>

      <!-- Cost Optimization Suggestions -->
      <section class="sp-card p-5 space-y-3">
        <h4 class="sp-section-title">Proactive Cost Optimization Suggestions</h4>
        <div class="grid grid-cols-1 md:grid-cols-2 gap-3">
          @for (co of proposal.cost_optimizations; track co.title) {
            <div class="sp-card-muted p-3.5 space-y-1.5">
              <div class="flex items-start justify-between gap-2">
                <span class="text-xs font-bold text-ink-900">{{ co.title }}</span>
                <span
                  class="shrink-0 rounded bg-emerald-50 border border-emerald-200 px-2 py-0.5 font-mono text-[11px] font-bold text-emerald-800"
                >
                  Save {{ co.estimated_savings_usd | currency: 'USD' : 'symbol' : '1.0-0' }}
                </span>
              </div>
              <p class="text-xs text-slate-700 leading-relaxed">{{ co.approach }}</p>
              <p class="text-[11px] text-slate-500">
                <span class="font-semibold">Tradeoff:</span> {{ co.tradeoff_note }}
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
    const roles = this.activeOption().budget.roles;
    const palette = [
      '#0F172A',
      '#1D4ED8',
      '#0284C7',
      '#0D9488',
      '#4F46E5',
      '#475569',
      '#64748B',
      '#94A3B8',
      '#CBD5E1',
    ];

    const isCompactViewport = typeof window !== 'undefined' && window.innerWidth < 640;

    this.budgetChart = new Chart(this.budgetCanvas.nativeElement, {
      type: 'doughnut',
      data: {
        labels: roles.map((r) => r.role),
        datasets: [
          {
            data: roles.map((r) => r.subtotal_usd),
            backgroundColor: roles.map((_, i) => palette[i % palette.length]),
            borderWidth: 1,
            borderColor: '#FFFFFF',
          },
        ],
      },
      options: {
        responsive: true,
        maintainAspectRatio: false,
        cutout: '60%',
        plugins: {
          legend: {
            position: isCompactViewport ? 'bottom' : 'right',
            labels: { boxWidth: 10, font: { size: 10 }, color: '#334155' },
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
            label: 'Cumulative Benefit ($)',
            data: curve.map((p) => p.cumulative_benefit_usd),
            borderColor: '#15803D',
            backgroundColor: 'rgba(21, 128, 61, 0.08)',
            fill: true,
            tension: 0.25,
            pointRadius: 0,
            borderWidth: 2,
          },
          {
            label: 'Cumulative Cost / TCO ($)',
            data: curve.map((p) => p.cumulative_cost_usd),
            borderColor: '#0F172A',
            borderDash: [5, 4],
            fill: false,
            tension: 0.2,
            pointRadius: 0,
            borderWidth: 2,
          },
          {
            label: 'Net Cumulative Value ($)',
            data: curve.map((p) => p.net_cumulative_value_usd),
            borderColor: '#1D4ED8',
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
            ticks: { maxTicksLimit: 12, font: { size: 10 } },
          },
          y: {
            grid: { color: '#F1F5F9' },
            ticks: {
              font: { size: 10 },
              callback: (v) => `$${Math.round(Number(v) / 1000)}k`,
            },
          },
        },
        plugins: {
          legend: {
            position: 'bottom',
            labels: { boxWidth: 12, font: { size: 11 } },
          },
        },
      },
    });
  }
}
