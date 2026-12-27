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
} from '@angular/core';
import Chart from 'chart.js/auto';

import { ProposalReport } from '../../models/proposal.model';
import { ThemeService } from '../../services/theme.service';

@Component({
  selector: 'sp-feasibility-tab',
  standalone: true,
  imports: [CommonModule, DecimalPipe],
  template: `
    <div class="space-y-6">
      <!-- Charts Row -->
      <section class="grid grid-cols-1 lg:grid-cols-2 gap-4">
        <div class="sp-card p-5">
          <div class="flex items-center justify-between mb-3">
            <div>
              <h3 class="sp-section-title">5-Pillar Feasibility Radar</h3>
              <p class="text-xs text-[var(--sp-text-muted)]">
                Deterministic MCP scoring across all five consulting dimensions
              </p>
            </div>
            <span class="font-mono text-sm font-bold text-emerald-600 dark:text-emerald-400 sp-tabular">
              {{ proposal.feasibility.overall_score | number: '1.1-1' }}/100
            </span>
          </div>
          <div class="relative h-64">
            <canvas #radarCanvas></canvas>
          </div>
        </div>

        <div class="sp-card p-5">
          <div class="flex items-center justify-between mb-3">
            <div>
              <h3 class="sp-section-title">Weighted Score Contribution</h3>
              <p class="text-xs text-[var(--sp-text-muted)]">
                Financial (25%) · Technical (20%) · Schedule (20%) · Legal (20%) · Operational (15%)
              </p>
            </div>
          </div>
          <div class="relative h-64">
            <canvas #barCanvas></canvas>
          </div>
        </div>
      </section>

      <!-- Conditions for Success -->
      <section class="sp-card p-5">
        <h3 class="sp-section-title mb-3">
          Verdict Conditions for Success ({{ proposal.feasibility.verdict }})
        </h3>
        <div class="grid grid-cols-1 md:grid-cols-3 gap-3">
          @for (cond of proposal.feasibility.conditions_for_success; track cond; let i = $index) {
            <div class="sp-card-muted p-3.5 text-xs text-[var(--sp-text-2)] flex items-start gap-2.5">
              <span
                class="shrink-0 h-5 w-5 rounded-full bg-emerald-500/15 border border-emerald-500/35 text-emerald-700 dark:text-emerald-300 flex items-center justify-center text-[10px] font-bold font-mono"
              >
                {{ i + 1 }}
              </span>
              <span class="leading-relaxed">{{ cond }}</span>
            </div>
          }
        </div>
      </section>

      <!-- Detailed 5-Pillar Matrix Cards -->
      <section class="space-y-3">
        <h3 class="sp-section-title">Detailed 5-Pillar Scorecard</h3>
        <div class="grid grid-cols-1 md:grid-cols-2 gap-4">
          @for (p of proposal.feasibility.pillars; track p.pillar) {
            <article class="sp-card p-5 space-y-3">
              <div class="flex items-center justify-between gap-2">
                <div>
                  <h4 class="text-sm font-bold text-[var(--sp-text)]">{{ p.pillar }}</h4>
                  <span class="text-[11px] text-[var(--sp-text-muted)] sp-tabular">
                    Weight {{ p.weight * 100 | number: '1.0-0' }}% · Weighted Contribution:
                    {{ p.weighted_score | number: '1.1-1' }}
                  </span>
                </div>
                <div class="flex items-center gap-2">
                  <span
                    class="rounded-md px-2 py-0.5 text-[10px] font-bold uppercase"
                    [ngClass]="statusBadgeClass(p.status)"
                  >
                    {{ p.status }}
                  </span>
                  <span class="font-mono text-sm font-bold text-[var(--sp-text)] sp-tabular">
                    {{ p.score | number: '1.0-1' }}
                  </span>
                </div>
              </div>

              <!-- Progress Bar -->
              <div class="h-1.5 w-full rounded-full bg-[var(--sp-surface-2)] overflow-hidden">
                <div
                  class="h-full rounded-full transition-all"
                  [style.width.%]="p.score"
                  [ngClass]="barColorClass(p.status)"
                ></div>
              </div>

              <p class="text-xs text-[var(--sp-text-2)] leading-relaxed">{{ p.summary }}</p>

              <ul class="space-y-1 text-[11px] text-[var(--sp-text-muted)]">
                @for (f of p.key_factors; track f) {
                  <li>• {{ f }}</li>
                }
              </ul>

              <div class="pt-2.5 border-t border-[var(--sp-border)] text-[11px] text-[var(--sp-text-2)]">
                <span class="font-semibold text-[var(--sp-text)]">Mitigation Focus:</span>
                {{ p.mitigation_focus }}
              </div>
            </article>
          }
        </div>
      </section>
    </div>
  `,
})
export class FeasibilityTabComponent implements AfterViewInit, OnChanges, OnDestroy {
  readonly theme = inject(ThemeService);
  @Input({ required: true }) proposal!: ProposalReport;

  @ViewChild('radarCanvas') radarCanvas?: ElementRef<HTMLCanvasElement>;
  @ViewChild('barCanvas') barCanvas?: ElementRef<HTMLCanvasElement>;

  private radarChart: Chart | null = null;
  private barChart: Chart | null = null;

  constructor() {
    effect(() => {
      this.theme.isDark();
      if (this.radarCanvas && this.barCanvas && this.proposal) {
        this.renderCharts();
      }
    });
  }

  ngAfterViewInit(): void {
    this.renderCharts();
  }

  ngOnChanges(changes: SimpleChanges): void {
    if (changes['proposal'] && this.radarCanvas && this.barCanvas) {
      this.renderCharts();
    }
  }

  ngOnDestroy(): void {
    this.radarChart?.destroy();
    this.barChart?.destroy();
  }

  private renderCharts(): void {
    if (!this.radarCanvas || !this.barCanvas || !this.proposal) {
      return;
    }

    this.radarChart?.destroy();
    this.barChart?.destroy();

    const dark = this.theme.isDark();
    const labelColor = dark ? '#cbd5e1' : '#334155';
    const mutedColor = dark ? '#8696ab' : '#64748b';
    const gridColor = dark ? 'rgba(255, 255, 255, 0.08)' : 'rgba(15, 23, 42, 0.08)';
    const accent = dark ? '#10b981' : '#047857';
    const accentFill = dark ? 'rgba(16, 185, 129, 0.18)' : 'rgba(4, 120, 87, 0.14)';

    const labels = this.proposal.feasibility.pillars.map((p) => p.pillar);
    const scores = this.proposal.feasibility.pillars.map((p) => p.score);
    const weighted = this.proposal.feasibility.pillars.map((p) => p.weighted_score);

    this.radarChart = new Chart(this.radarCanvas.nativeElement, {
      type: 'radar',
      data: {
        labels,
        datasets: [
          {
            label: 'Pillar Score (/100)',
            data: scores,
            backgroundColor: accentFill,
            borderColor: accent,
            borderWidth: 2,
            pointBackgroundColor: dark ? '#34d399' : '#047857',
            pointBorderColor: dark ? '#10161f' : '#ffffff',
            pointRadius: 3.5,
          },
        ],
      },
      options: {
        responsive: true,
        maintainAspectRatio: false,
        scales: {
          r: {
            min: 0,
            max: 100,
            ticks: {
              stepSize: 20,
              backdropColor: 'transparent',
              color: mutedColor,
              font: { size: 10 },
            },
            pointLabels: { font: { size: 11, weight: 'bold' }, color: labelColor },
            grid: { color: gridColor },
            angleLines: { color: gridColor },
          },
        },
        plugins: { legend: { display: false } },
      },
    });

    this.barChart = new Chart(this.barCanvas.nativeElement, {
      type: 'bar',
      data: {
        labels,
        datasets: [
          {
            label: 'Weighted Points',
            data: weighted,
            backgroundColor: dark
              ? ['#10b981', '#14b8a6', '#f59e0b', '#38bdf8', '#94a3b8']
              : ['#047857', '#0f766e', '#d97706', '#0369a1', '#475569'],
            borderRadius: 6,
            maxBarThickness: 24,
          },
        ],
      },
      options: {
        indexAxis: 'y',
        responsive: true,
        maintainAspectRatio: false,
        scales: {
          x: {
            min: 0,
            max: 25,
            grid: { color: gridColor },
            ticks: { font: { size: 10 }, color: mutedColor },
          },
          y: {
            grid: { display: false },
            ticks: { font: { size: 11 }, color: labelColor },
          },
        },
        plugins: { legend: { display: false } },
      },
    });
  }

  statusBadgeClass(status: string): string {
    if (status === 'Strong') {
      return 'bg-emerald-500/12 text-emerald-700 dark:text-emerald-300 border border-emerald-500/30';
    }
    if (status === 'Moderate') {
      return 'bg-amber-500/12 text-amber-700 dark:text-amber-300 border border-amber-500/30';
    }
    return 'bg-rose-500/12 text-rose-700 dark:text-rose-300 border border-rose-500/30';
  }

  barColorClass(status: string): string {
    if (status === 'Strong') {
      return 'bg-emerald-500';
    }
    if (status === 'Moderate') {
      return 'bg-amber-500';
    }
    return 'bg-rose-500';
  }
}
