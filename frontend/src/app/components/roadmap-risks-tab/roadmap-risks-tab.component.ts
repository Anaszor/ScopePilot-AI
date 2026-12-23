import { CommonModule, CurrencyPipe } from '@angular/common';
import { Component, Input } from '@angular/core';

import { ProposalReport } from '../../models/proposal.model';

@Component({
  selector: 'sp-roadmap-risks-tab',
  standalone: true,
  imports: [CommonModule, CurrencyPipe],
  template: `
    <div class="space-y-6">
      <!-- Delivery Roadmap Timeline -->
      <section class="sp-card p-5 space-y-4">
        <div>
          <h3 class="sp-section-title">Phased Delivery Roadmap &amp; Critical Path</h3>
          <p class="text-xs text-slate-500">
            Two-week sprint cadence with formal phase exit gates to control scope and schedule risk.
          </p>
        </div>

        <div class="grid grid-cols-1 md:grid-cols-2 gap-4">
          @for (phase of proposal.roadmap; track phase.phase_number) {
            <article class="sp-card-muted p-4 space-y-2.5">
              <div class="flex items-center justify-between gap-2">
                <span class="text-xs font-bold text-ink-900">
                  Phase {{ phase.phase_number }}: {{ phase.name }}
                </span>
                <span
                  class="shrink-0 rounded-md bg-white border border-slate-200 px-2 py-0.5 font-mono text-[11px] font-semibold text-brand-700"
                >
                  W{{ phase.start_week }}–W{{ phase.end_week }} ({{ phase.duration_weeks }}w)
                </span>
              </div>

              <ul class="space-y-1 text-xs text-slate-700">
                @for (del of phase.deliverables; track del) {
                  <li>• {{ del }}</li>
                }
              </ul>

              <div class="pt-2 border-t border-slate-200/80 text-[11px] space-y-1">
                <p class="text-emerald-800">
                  <span class="font-semibold">Exit Criteria:</span> {{ phase.exit_criteria }}
                </p>
                <p class="text-amber-800">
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
          <p class="text-xs text-slate-500">
            Immediate, low-cost actions that generate visible operational value before full build launch.
          </p>
        </div>

        <div class="grid grid-cols-1 md:grid-cols-3 gap-3.5">
          @for (qw of proposal.quick_wins; track qw.title) {
            <div class="rounded-xl border border-emerald-200/80 bg-emerald-50/40 p-4 space-y-2">
              <div class="flex items-center justify-between gap-2">
                <span
                  class="rounded bg-emerald-700 px-2 py-0.5 text-[10px] font-bold uppercase text-white"
                >
                  {{ qw.timeframe_weeks }} wk
                </span>
                <span class="font-mono text-xs font-bold text-ink-900">
                  {{ qw.estimated_cost_usd | currency: 'USD' : 'symbol' : '1.0-0' }}
                </span>
              </div>
              <h4 class="text-xs font-bold text-ink-900">{{ qw.title }}</h4>
              <p class="text-[11px] text-slate-700 leading-relaxed">
                {{ qw.expected_impact }}
              </p>
              <div class="text-[11px] text-slate-500 pt-1">
                Owner: <span class="font-semibold text-ink-800">{{ qw.owner }}</span>
              </div>
            </div>
          }
        </div>
      </section>

      <!-- Gap Analysis (Client Blind Spots) -->
      <section class="sp-card p-5 space-y-3">
        <div>
          <h3 class="sp-section-title">Proactive Gap Analysis (Overlooked Essentials)</h3>
          <p class="text-xs text-slate-500">
            Critical enterprise controls (security, backups, monitoring, training, SLAs) missing from most initial briefs.
          </p>
        </div>

        <div class="grid grid-cols-1 md:grid-cols-2 gap-3">
          @for (gap of proposal.gap_analysis; track gap.title) {
            <div class="sp-card-muted p-4 space-y-1.5">
              <div class="flex items-center justify-between gap-2">
                <span class="text-[11px] font-semibold uppercase tracking-wider text-slate-500">
                  {{ gap.category }}
                </span>
                <span
                  class="rounded px-2 py-0.5 text-[10px] font-bold uppercase"
                  [ngClass]="severityClass(gap.severity)"
                >
                  {{ gap.severity }}
                </span>
              </div>
              <h4 class="text-xs font-bold text-ink-900">{{ gap.title }}</h4>
              <p class="text-[11px] text-slate-600">{{ gap.why_missing_hurts }}</p>
              <p class="text-[11px] text-ink-800 pt-1">
                <span class="font-semibold">Action:</span> {{ gap.recommended_action }}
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
              <tr class="border-b border-slate-200 text-[11px] uppercase text-slate-500">
                <th class="py-2 pr-3 font-semibold">ID / Area</th>
                <th class="py-2 px-3 font-semibold">Risk</th>
                <th class="py-2 px-3 font-semibold">Severity</th>
                <th class="py-2 px-3 font-semibold">Mitigation</th>
                <th class="py-2 pl-3 font-semibold">Owner</th>
              </tr>
            </thead>
            <tbody class="divide-y divide-slate-100">
              @for (r of proposal.risks; track r.id) {
                <tr>
                  <td class="py-2.5 pr-3 align-top whitespace-nowrap">
                    <div class="font-mono font-bold text-ink-900">{{ r.id }}</div>
                    <div class="text-[11px] text-slate-500">{{ r.category }}</div>
                  </td>
                  <td class="py-2.5 px-3 align-top text-ink-800">{{ r.risk }}</td>
                  <td class="py-2.5 px-3 align-top whitespace-nowrap">
                    <span
                      class="rounded px-2 py-0.5 text-[10px] font-bold uppercase"
                      [ngClass]="severityClass(r.severity)"
                    >
                      {{ r.severity }}
                    </span>
                  </td>
                  <td class="py-2.5 px-3 align-top text-slate-700">{{ r.mitigation }}</td>
                  <td class="py-2.5 pl-3 align-top font-medium text-ink-800 whitespace-nowrap">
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
              <div class="sp-card-muted p-3 text-xs space-y-1">
                <div class="flex items-center gap-2">
                  <span class="font-mono text-[10px] font-bold text-brand-700">{{ a.id }}</span>
                  <span class="font-semibold text-ink-900">{{ a.area }}</span>
                </div>
                <p class="text-slate-700">{{ a.assumption }}</p>
                <p class="text-[11px] text-slate-500">
                  <span class="font-semibold">Validation:</span> {{ a.validation_step }}
                </p>
              </div>
            }
          </div>
        </div>

        <div class="sp-card p-5 space-y-3">
          <h3 class="sp-section-title">
            Critic Agent Quality Audit ({{ proposal.critic_retries }} retries)
          </h3>
          <ul class="space-y-2 text-xs text-slate-700">
            @for (note of proposal.critic_notes; track note) {
              <li class="sp-card-muted p-3 flex items-start gap-2">
                <span class="text-emerald-700 font-bold">✓</span>
                <span>{{ note }}</span>
              </li>
            }
          </ul>
        </div>
      </section>
    </div>
  `,
})
export class RoadmapRisksTabComponent {
  @Input({ required: true }) proposal!: ProposalReport;

  severityClass(severity: string): string {
    switch (severity) {
      case 'Critical':
        return 'bg-rose-100 text-rose-800 border border-rose-200';
      case 'High':
        return 'bg-amber-100 text-amber-800 border border-amber-200';
      case 'Medium':
        return 'bg-blue-50 text-blue-800 border border-blue-200';
      default:
        return 'bg-slate-100 text-slate-700 border border-slate-200';
    }
  }
}
