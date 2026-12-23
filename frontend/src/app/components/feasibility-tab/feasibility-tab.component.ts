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
} from '@angular/core';
import Chart from 'chart.js/auto';

import { ProposalReport } from '../../models/proposal.model';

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
              <p class="text-xs text-slate-500">
                Deterministic MCP scoring across all five consulting dimensions
              </p>
            </div>
            <span class="font-mono text-sm font-bold text-ink-900">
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
              <p class="text-xs text-slate-500">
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
        <h3 class="sp-section-title mb-2.5">
          Verdict Conditions for Success ({{ proposal.feasibility.verdict }})
        </h3>
        <div class="grid grid-cols-1 md:grid-cols-3 gap-3">
          @for (cond of proposal.feasibility.conditions_for_success; track cond; let i = $index) {
            <div class="sp-card-muted p-3 text-xs text-ink-800 flex items-start gap-2">
              <span
                class="shrink-0 h-5 w-5 rounded-full bg-ink-900 text-white flex items-center justify-center text-[10px] font-bold"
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
            <article class="sp-card p-4 space-y-3">
              <div class="flex items-center justify-between gap-2">
                <div>
                  <h4 class="text-sm font-bold text-ink-900">{{ p.pillar }}</h4>
                  <span class="text-[11px] text-slate-500">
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
                  <span class="font-mono text-sm font-bold text-ink-900">
                    {{ p.score | number: '1.0-1' }}
                  </span>
                </div>
              </div>

              <!-- Progress Bar -->
              <div class="h-1.5 w-full rounded-full bg-slate-100 overflow-hidden">
                <div
                  class="h-full rounded-full transition-all"
                  [style.width.%]="p.score"
                  [ngClass]="barColorClass(p.status)"
                ></div>
              </div>

              <p class="text-xs text-slate-700 leading-relaxed">{{ p.summary }}</p>

              <ul class="space-y-1 text-[11px] text-slate-600">
                @for (f of p.key_factors; track f) {
                  <li>• {{ f }}</li>
                }
              </ul>

              <div class="pt-2 border-t border-slate-100 text-[11px] text-slate-700">
                <span class="font-semibold text-ink-900">Mitigation Focus:</span>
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
  @Input({ required: true }) proposal!: ProposalReport;

  @ViewChild('radarCanvas') radarCanvas?: ElementRef<HTMLCanvasElement>;
  @ViewChild('barCanvas') barCanvas?: ElementRef<HTMLCanvasElement>;

  private radarChart: Chart | null = null;
  private barChart: Chart | null = null;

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
            backgroundColor: 'rgba(29, 78, 216, 0.14)',
            borderColor: '#1D4ED8',
            borderWidth: 2,
            pointBackgroundColor: '#0F172A',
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
            ticks: { stepSize: 20, backdropColor: 'transparent', font: { size: 10 } },
            pointLabels: { font: { size: 11, weight: 'bold' }, color: '#334155' },
            grid: { color: '#E2E8F0' },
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
            backgroundColor: ['#1D4ED8', '#0F766E', '#0284C7', '#334155', '#4F46E5'],
            borderRadius: 6,
            maxBarThickness: 26,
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
            grid: { color: '#F1F5F9' },
            ticks: { font: { size: 10 } },
          },
          y: {
            grid: { display: false },
            ticks: { font: { size: 11 }, color: '#334155' },
          },
        },
        plugins: { legend: { display: false } },
      },
    });
  }

  statusBadgeClass(status: string): string {
    if (status === 'Strong') {
      return 'bg-emerald-50 text-emerald-800 border border-emerald-200';
    }
    if (status === 'Moderate') {
      return 'bg-amber-50 text-amber-800 border border-amber-200';
    }
    return 'bg-rose-50 text-rose-800 border border-rose-200';
  }

  barColorClass(status: string): string {
    if (status === 'Strong') {
      return 'bg-emerald-600';
    }
    if (status === 'Moderate') {
      return 'bg-amber-500';
    }
    return 'bg-rose-600';
  }
}
