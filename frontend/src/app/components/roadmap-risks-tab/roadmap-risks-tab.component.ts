import { CommonModule } from '@angular/common';
import { Component, Input, inject } from '@angular/core';

import { ProposalReport } from '../../models/proposal.model';
import { ThemeService } from '../../services/theme.service';

@Component({
  selector: 'sp-roadmap-risks-tab',
  standalone: true,
  imports: [CommonModule],
  template: `
    <div class="space-y-6">
      <!-- Delivery Roadmap Timeline -->
      <section class="sp-card p-5 space-y-4">
        <div class="flex flex-wrap items-end justify-between gap-2">
          <div>
            <h3 class="sp-section-title">Phased Delivery Roadmap &amp; Critical Path</h3>
            <p class="text-xs text-[var(--sp-text-muted)]">
              Two-week sprint cadence with formal phase exit gates to control scope and schedule risk.
            </p>
          </div>
          <span class="font-mono text-[11px] text-[var(--sp-text-muted)] sp-tabular">
            Total Horizon: {{ totalRoadmapWeeks() }} weeks
          </span>
        </div>

        <div class="grid grid-cols-1 md:grid-cols-2 gap-4">
          @for (phase of proposal.roadmap; track phase.phase_number) {
            <article class="sp-card-muted p-4 space-y-3">
              <div class="flex items-center justify-between gap-2">
                <span class="text-xs font-bold text-[var(--sp-text)]">
                  Phase {{ phase.phase_number }}: {{ phase.name }}
                </span>
                <span
                  class="shrink-0 rounded-md bg-[var(--sp-surface)] border border-[var(--sp-border-strong)] px-2 py-0.5 font-mono text-[11px] font-semibold text-emerald-600 dark:text-emerald-400 sp-tabular"
                >
                  W{{ phase.start_week }}–W{{ phase.end_week }} ({{ phase.duration_weeks }}w)
                </span>
              </div>

              <!-- Visual Phase Span Bar -->
              <div class="h-1.5 w-full rounded-full bg-[var(--sp-surface)] overflow-hidden relative">
                <div
                  class="absolute inset-y-0 rounded-full bg-emerald-500/85"
                  [style.left.%]="phaseOffsetPercent(phase.start_week)"
                  [style.width.%]="phaseWidthPercent(phase.duration_weeks)"
                ></div>
              </div>

              <ul class="space-y-1 text-xs text-[var(--sp-text-2)]">
                @for (del of phase.deliverables; track del) {
                  <li>• {{ del }}</li>
                }
              </ul>

              <div class="pt-2.5 border-t border-[var(--sp-border)] text-[11px] space-y-1">
                <p class="text-emerald-700 dark:text-emerald-300">
                  <span class="font-semibold">Exit Criteria:</span> {{ phase.exit_criteria }}
                </p>
                <p class="text-amber-700 dark:text-amber-300">
                  <span class="font-semibold">Critical Path Risk:</span>
                  {{ phase.critical_path_risk }}
                </p>
              </div>
            </article>
          }
        </div>
      </section>

      <!-- Quick Wins (1-2 Weeks) -->
      <section class="sp-card p-5 space-y-3">
        <div>
          <h3 class="sp-section-title">Quick Wins (Deliverable in 1–2 Weeks)</h3>
          <p class="text-xs text-[var(--sp-text-muted)]">
            Immediate, low-cost actions that generate visible operational value before full build launch.
          </p>
        </div>

        <div class="grid grid-cols-1 md:grid-cols-3 gap-3.5">
          @for (qw of proposal.quick_wins; track qw.title) {
            <div class="rounded-xl border border-emerald-500/25 bg-emerald-500/[0.06] p-4 space-y-2">
              <div class="flex items-center justify-between gap-2">
                <span
                  class="rounded-md bg-emerald-600 px-2 py-0.5 text-[10px] font-bold uppercase text-white"
                >
                  {{ qw.timeframe_weeks }} wk
                </span>
                <span class="font-mono text-xs font-bold text-[var(--sp-text)] sp-tabular">
                  {{ theme.formatMoney(qw.estimated_cost_usd) }}
                </span>
              </div>
              <h4 class="text-xs font-bold text-[var(--sp-text)]">{{ qw.title }}</h4>
              <p class="text-[11px] text-[var(--sp-text-2)] leading-relaxed">
                {{ qw.expected_impact }}
              </p>
              <div class="text-[11px] text-[var(--sp-text-muted)] pt-1">
                Owner: <span class="font-semibold text-[var(--sp-text)]">{{ qw.owner }}</span>
              </div>
            </div>
          }
        </div>
      </section>

      <!-- Gap Analysis (Client Blind Spots) -->
      <section class="sp-card p-5 space-y-3">
        <div>
          <h3 class="sp-section-title">Proactive Gap Analysis (Overlooked Essentials)</h3>
          <p class="text-xs text-[var(--sp-text-muted)]">
            Critical enterprise controls (security, backups, monitoring, training, SLAs) missing from most initial briefs.
          </p>
        </div>

        <div class="grid grid-cols-1 md:grid-cols-2 gap-3">
          @for (gap of proposal.gap_analysis; track gap.title) {
            <div class="sp-card-muted p-4 space-y-1.5">
              <div class="flex items-center justify-between gap-2">
                <span class="text-[10.5px] font-semibold uppercase tracking-wider text-[var(--sp-text-muted)]">
                  {{ gap.category }}
                </span>
                <span
                  class="rounded-md px-2 py-0.5 text-[10px] font-bold uppercase"
                  [ngClass]="severityClass(gap.severity)"
                >
                  {{ gap.severity }}
                </span>
              </div>
              <h4 class="text-xs font-bold text-[var(--sp-text)]">{{ gap.title }}</h4>
              <p class="text-[11px] text-[var(--sp-text-muted)] leading-relaxed">{{ gap.why_missing_hurts }}</p>
              <p class="text-[11px] text-[var(--sp-text-2)] pt-1">
                <span class="font-semibold text-[var(--sp-text)]">Action:</span> {{ gap.recommended_action }}
              </p>
            </div>
          }
        </div>
      </section>

      <!-- Risks & Mitigations Table -->
      <section class="sp-card p-5 space-y-3">
        <h3 class="sp-section-title">Risks &amp; Mitigations Register</h3>
        <div class="overflow-x-auto">
          <table class="w-full text-left border-collapse text-xs">
            <thead>
              <tr class="border-b border-[var(--sp-border-strong)] text-[10.5px] uppercase tracking-wider text-[var(--sp-text-muted)]">
                <th class="py-2 pr-3 font-semibold">ID / Area</th>
                <th class="py-2 px-3 font-semibold">Risk</th>
                <th class="py-2 px-3 font-semibold">Severity</th>
                <th class="py-2 px-3 font-semibold">Mitigation</th>
                <th class="py-2 pl-3 font-semibold">Owner</th>
              </tr>
            </thead>
            <tbody class="divide-y divide-[var(--sp-border)]">
              @for (r of proposal.risks; track r.id) {
                <tr>
                  <td class="py-2.5 pr-3 align-top whitespace-nowrap">
                    <div class="font-mono font-bold text-[var(--sp-text)]">{{ r.id }}</div>
                    <div class="text-[11px] text-[var(--sp-text-muted)]">{{ r.category }}</div>
                  </td>
                  <td class="py-2.5 px-3 align-top text-[var(--sp-text)]">{{ r.risk }}</td>
                  <td class="py-2.5 px-3 align-top whitespace-nowrap">
                    <span
                      class="rounded-md px-2 py-0.5 text-[10px] font-bold uppercase"
                      [ngClass]="severityClass(r.severity)"
                    >
                      {{ r.severity }}
                    </span>
                  </td>
                  <td class="py-2.5 px-3 align-top text-[var(--sp-text-2)]">{{ r.mitigation }}</td>
                  <td class="py-2.5 pl-3 align-top font-medium text-[var(--sp-text)] whitespace-nowrap">
                    {{ r.owner }}
                  </td>
                </tr>
              }
            </tbody>
          </table>
        </div>
      </section>

      <!-- Assumptions & Critic QA Notes -->
      <section class="grid grid-cols-1 lg:grid-cols-2 gap-4">
        <div class="sp-card p-5 space-y-3">
          <h3 class="sp-section-title">Key Planning Assumptions</h3>
          <div class="space-y-2.5">
            @for (a of proposal.assumptions; track a.id) {
              <div class="sp-card-muted p-3.5 text-xs space-y-1">
                <div class="flex items-center gap-2">
                  <span class="font-mono text-[10px] font-bold text-emerald-600 dark:text-emerald-400">{{ a.id }}</span>
                  <span class="font-semibold text-[var(--sp-text)]">{{ a.area }}</span>
                </div>
                <p class="text-[var(--sp-text-2)]">{{ a.assumption }}</p>
                <p class="text-[11px] text-[var(--sp-text-muted)]">
                  <span class="font-semibold text-[var(--sp-text-2)]">Validation:</span> {{ a.validation_step }}
                </p>
              </div>
            }
          </div>
        </div>

        <div class="sp-card p-5 space-y-3">
          <h3 class="sp-section-title">
            Critic Agent Quality Audit ({{ proposal.critic_retries }} retries)
          </h3>
          <ul class="space-y-2 text-xs text-[var(--sp-text-2)]">
            @for (note of proposal.critic_notes; track note) {
              <li class="sp-card-muted p-3.5 flex items-start gap-2.5">
                <span class="text-emerald-600 dark:text-emerald-400 font-bold">✓</span>
                <span class="leading-relaxed">{{ note }}</span>
              </li>
            }
          </ul>
        </div>
      </section>
    </div>
  `,
})
export class RoadmapRisksTabComponent {
  readonly theme = inject(ThemeService);
  @Input({ required: true }) proposal!: ProposalReport;

  totalRoadmapWeeks(): number {
    if (!this.proposal?.roadmap?.length) {
      return 1;
    }
    return Math.max(...this.proposal.roadmap.map((p) => p.end_week), 1);
  }

  phaseOffsetPercent(startWeek: number): number {
    const total = this.totalRoadmapWeeks();
    return Math.max(0, Math.min(100, ((startWeek - 1) / total) * 100));
  }

  phaseWidthPercent(durationWeeks: number): number {
    const total = this.totalRoadmapWeeks();
    return Math.max(6, Math.min(100, (durationWeeks / total) * 100));
  }

  severityClass(severity: string): string {
    switch (severity) {
      case 'Critical':
        return 'bg-rose-500/15 text-rose-700 dark:text-rose-300 border border-rose-500/30';
      case 'High':
        return 'bg-amber-500/15 text-amber-700 dark:text-amber-300 border border-amber-500/30';
      case 'Medium':
        return 'bg-teal-500/15 text-teal-700 dark:text-teal-300 border border-teal-500/30';
      default:
        return 'bg-[var(--sp-surface)] text-[var(--sp-text-muted)] border border-[var(--sp-border-strong)]';
    }
  }
}
