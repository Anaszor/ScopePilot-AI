import { CommonModule } from '@angular/common';
import { Component, inject, signal } from '@angular/core';

import { ApiService } from '../../services/api.service';
import { FirebaseService } from '../../services/firebase.service';
import { ThemeService } from '../../services/theme.service';
import { BudgetRoiTabComponent } from '../budget-roi-tab/budget-roi-tab.component';
import { ExportBarComponent } from '../export-bar/export-bar.component';
import { FeasibilityTabComponent } from '../feasibility-tab/feasibility-tab.component';
import { OverviewTabComponent } from '../overview-tab/overview-tab.component';
import { RoadmapRisksTabComponent } from '../roadmap-risks-tab/roadmap-risks-tab.component';

type DashboardTab = 'overview' | 'feasibility' | 'budget' | 'roadmap';

@Component({
  selector: 'sp-proposal-dashboard',
  standalone: true,
  imports: [
    CommonModule,
    ExportBarComponent,
    OverviewTabComponent,
    FeasibilityTabComponent,
    BudgetRoiTabComponent,
    RoadmapRisksTabComponent,
  ],
  template: `
    <main class="flex flex-col h-full min-h-0 sp-canvas">
      @if (api.activeProposal(); as proposal) {
        <!-- Sticky Executive Dashboard Header -->
        <div
          class="bg-[var(--sp-surface)] border-b border-[var(--sp-border)] px-4 sm:px-6 py-3.5 shrink-0 space-y-3"
        >
          <div class="flex flex-col sm:flex-row sm:items-center justify-between gap-3">
            <div class="min-w-0">
              <div class="flex items-center gap-2 text-[10.5px] font-semibold uppercase tracking-[0.09em] text-emerald-600 dark:text-emerald-400">
                <span>Executive Advisory Proposal</span>
                <span class="text-[var(--sp-border-strong)]">·</span>
                <span class="text-[var(--sp-text-muted)]">{{ proposal.discovery_context.region }}</span>
              </div>
              <h2 class="font-serif text-xl sm:text-2xl leading-tight text-[var(--sp-text)] truncate mt-0.5">
                {{ proposal.project_title }}
              </h2>
            </div>
            <sp-export-bar [proposalId]="proposal.proposal_id" />
          </div>

          <!-- Segmented Pill Tab Bar -->
          <nav
            class="inline-flex items-center gap-1 rounded-xl bg-[var(--sp-surface-2)] border border-[var(--sp-border)] p-1 overflow-x-auto no-scrollbar max-w-full"
            aria-label="Proposal sections"
          >
            @for (tab of tabs; track tab.key) {
              <button
                [id]="'tab-' + tab.key"
                type="button"
                class="shrink-0 whitespace-nowrap rounded-lg px-3.5 py-1.5 text-xs font-semibold transition"
                [ngClass]="
                  activeTab() === tab.key
                    ? 'bg-[var(--sp-surface)] text-[var(--sp-text)] shadow-sm border border-[var(--sp-border-strong)]'
                    : 'text-[var(--sp-text-muted)] hover:text-[var(--sp-text)] border border-transparent'
                "
                (click)="activeTab.set(tab.key)"
              >
                {{ tab.label }}
              </button>
            }
          </nav>
        </div>

        <!-- Tab Body -->
        <div class="flex-1 overflow-y-auto p-4 sm:p-6 min-h-0">
          @switch (activeTab()) {
            @case ('overview') {
              <sp-overview-tab [proposal]="proposal" />
            }
            @case ('feasibility') {
              <sp-feasibility-tab [proposal]="proposal" />
            }
            @case ('budget') {
              <sp-budget-roi-tab [proposal]="proposal" />
            }
            @case ('roadmap') {
              <sp-roadmap-risks-tab [proposal]="proposal" />
            }
          }
        </div>
      } @else {
        <!-- Flagship Editorial Studio Empty State -->
        <div class="flex-1 overflow-y-auto px-5 sm:px-8 lg:px-10 py-6 sm:py-7">
          <div class="max-w-4xl mx-auto space-y-6">
            <!-- Hero Header + Action -->
            <div class="flex flex-col md:flex-row md:items-end justify-between gap-4">
              <div class="space-y-2 max-w-2xl">
                <p class="text-[10.5px] font-bold uppercase tracking-[0.12em] text-emerald-700 dark:text-emerald-400">
                  Principal Advisory &amp; Feasibility Engine
                </p>
                <h2 class="font-serif text-3xl sm:text-[34px] leading-[1.1] tracking-[-0.015em] text-[var(--sp-text)]">
                  Turn vague product ideas into board-ready feasibility studies.
                </h2>
                <p class="text-xs sm:text-[13px] text-[var(--sp-text-muted)] leading-relaxed">
                  Six specialized LangGraph agents pair Qdrant blueprint retrieval with deterministic
                  Python &amp; SQL MCP financial modeling—so CapEx, ROI, payback, and 5-pillar
                  scores are never hallucinated.
                </p>
              </div>

              <div class="flex flex-wrap items-center gap-2 shrink-0">
                <button
                  id="launch-sample-study-btn"
                  type="button"
                  class="sp-btn-accent px-4 py-2 text-xs"
                  [disabled]="api.isStreaming()"
                  (click)="launchSampleStudy()"
                >
                  <span>Run Sample Warehouse Study</span>
                  <span aria-hidden="true">→</span>
                </button>
                <button
                  type="button"
                  class="lg:hidden sp-btn-secondary px-3.5 py-2 text-xs"
                  (click)="api.setMobileView('chat')"
                >
                  Open Chat
                </button>
              </div>
            </div>

            <!-- Live Executive Preview Showcase Card -->
            <section class="sp-card overflow-hidden">
              <div
                class="px-5 py-3 border-b border-[var(--sp-border)] bg-[var(--sp-surface-2)]/65 flex flex-wrap items-center justify-between gap-2"
              >
                <div class="flex items-center gap-2">
                  <span class="h-2 w-2 rounded-full bg-emerald-500"></span>
                  <span class="text-[11px] font-semibold text-[var(--sp-text)]">
                    Sample Output Blueprint — Multi-Warehouse ERP &amp; Order Hub
                  </span>
                </div>
                <span class="font-mono text-[10.5px] text-[var(--sp-text-muted)]">
                  MENA Rate Card · 3 Options · 5-Pillar Scorecard
                </span>
              </div>

              <div class="p-5 grid grid-cols-1 md:grid-cols-12 gap-6">
                <!-- Left: Verdict + 3-Option CapEx Comparison -->
                <div class="md:col-span-7 space-y-4">
                  <div class="flex flex-wrap items-center justify-between gap-3 pb-3 border-b border-[var(--sp-border)]">
                    <div class="flex items-center gap-2.5">
                      <span class="rounded-md bg-emerald-600 text-white px-2.5 py-1 text-[10px] font-bold uppercase tracking-wider">
                        GO · 84.2 / 100
                      </span>
                      <span class="text-xs font-medium text-[var(--sp-text-2)]">
                        Hybrid · Balanced Recommended
                      </span>
                    </div>
                    <span class="font-mono text-xs font-bold text-emerald-600 dark:text-emerald-400 sp-tabular">
                      ROI 146% · 14.2 mo Payback
                    </span>
                  </div>

                  <div class="space-y-3">
                    <div class="sp-kpi-label">Delivery Tier Comparison (CapEx)</div>
                    @for (tier of sampleTiers; track tier.name) {
                      <div class="space-y-1">
                        <div class="flex items-center justify-between text-xs">
                          <span class="font-medium text-[var(--sp-text)]">
                            {{ tier.name }}
                            @if (tier.recommended) {
                              <span class="ml-1.5 text-[10px] font-semibold text-emerald-600 dark:text-emerald-400">
                                Recommended
                              </span>
                            }
                          </span>
                          <span class="font-mono font-semibold text-[var(--sp-text-2)] sp-tabular">
                            {{ theme.formatMoney(tier.capexUsd) }} · {{ tier.weeks }}w
                          </span>
                        </div>
                        <div class="h-1.5 w-full rounded-full bg-[var(--sp-surface-2)] overflow-hidden">
                          <div
                            class="h-full rounded-full"
                            [style.width.%]="tier.barWidth"
                            [ngClass]="tier.recommended ? 'bg-emerald-500' : 'bg-slate-400/50 dark:bg-slate-500/60'"
                          ></div>
                        </div>
                      </div>
                    }
                  </div>
                </div>

                <!-- Right: 5-Pillar Readiness Bars -->
                <div class="md:col-span-5 md:border-l border-[var(--sp-border)] md:pl-6 space-y-3">
                  <div class="sp-kpi-label">5-Pillar Feasibility Matrix</div>
                  <div class="space-y-2.5">
                    @for (p of samplePillars; track p.name) {
                      <div class="space-y-1">
                        <div class="flex items-center justify-between text-[11px]">
                          <span class="text-[var(--sp-text-2)]">{{ p.name }}</span>
                          <span class="font-mono font-semibold text-[var(--sp-text)] sp-tabular">
                            {{ p.score }}
                          </span>
                        </div>
                        <div class="h-1.5 w-full rounded-full bg-[var(--sp-surface-2)] overflow-hidden">
                          <div
                            class="h-full rounded-full"
                            [style.width.%]="p.score"
                            [ngClass]="p.score >= 80 ? 'bg-emerald-500' : 'bg-amber-500'"
                          ></div>
                        </div>
                      </div>
                    }
                  </div>
                </div>
              </div>
            </section>

            <!-- Compact 4-Stage Pipeline Strip (Clean Typographic Rail) -->
            <section class="grid grid-cols-2 lg:grid-cols-4 gap-4 pt-1">
              @for (step of workflowStages; track step.num) {
                <div class="space-y-1 border-t border-[var(--sp-border-strong)] pt-3">
                  <div class="font-mono text-[10px] font-bold text-emerald-600 dark:text-emerald-400">
                    {{ step.num }}
                  </div>
                  <div class="text-xs font-semibold text-[var(--sp-text)]">
                    {{ step.title }}
                  </div>
                  <p class="text-[11px] text-[var(--sp-text-muted)] leading-relaxed">
                    {{ step.desc }}
                  </p>
                </div>
              }
            </section>

            <!-- Saved Cloud Proposals (Firestore) -->
            @if (firebase.savedProposals().length > 0) {
              <section class="space-y-3 pt-2">
                <div class="flex items-center justify-between">
                  <div class="sp-kpi-label">Saved Cloud Proposals (Firestore)</div>
                  <span class="text-[11px] text-[var(--sp-text-muted)] sp-tabular">
                    {{ firebase.savedProposals().length }} saved
                  </span>
                </div>
                <div class="grid grid-cols-1 sm:grid-cols-2 gap-3">
                  @for (sp of firebase.savedProposals(); track sp.proposalId) {
                    <button
                      type="button"
                      class="sp-card sp-card-interactive p-4 text-left space-y-1.5"
                      (click)="api.openSavedCloudProposal(sp.reportJson)"
                    >
                      <div class="flex items-center justify-between gap-2">
                        <span class="text-xs font-bold text-[var(--sp-text)] truncate">
                          {{ sp.projectTitle }}
                        </span>
                        <span class="rounded px-2 py-0.5 text-[10px] font-bold uppercase bg-emerald-500/12 text-emerald-700 dark:text-emerald-300 border border-emerald-500/25 shrink-0">
                          {{ sp.verdict }}
                        </span>
                      </div>
                      <div class="text-[11px] text-[var(--sp-text-muted)] sp-tabular">
                        {{ sp.region }} · {{ sp.overallScore }}/100 · ROI {{ sp.roiPercent }}%
                      </div>
                    </button>
                  }
                </div>
              </section>
            }
          </div>
        </div>
      }
    </main>
  `,
})
export class ProposalDashboardComponent {
  readonly api = inject(ApiService);
  readonly firebase = inject(FirebaseService);
  readonly theme = inject(ThemeService);
  readonly activeTab = signal<DashboardTab>('overview');

  readonly tabs: { key: DashboardTab; label: string }[] = [
    { key: 'overview', label: 'Overview & Options' },
    { key: 'feasibility', label: '5-Pillar Feasibility' },
    { key: 'budget', label: 'Budget, ROI & What-If' },
    { key: 'roadmap', label: 'Roadmap, Gaps & Risks' },
  ];

  readonly sampleTiers = [
    { name: 'MVP · Fast & Lean', capexUsd: 88500, weeks: 10, barWidth: 38, recommended: false },
    { name: 'Balanced · Production Core', capexUsd: 164000, weeks: 16, barWidth: 68, recommended: true },
    { name: 'Enterprise · Full Automation', capexUsd: 278000, weeks: 24, barWidth: 100, recommended: false },
  ];

  readonly samplePillars = [
    { name: 'Financial Viability', score: 88 },
    { name: 'Technical Readiness', score: 82 },
    { name: 'Operational Fit', score: 79 },
    { name: 'Schedule Realism', score: 84 },
    { name: 'Legal & Compliance', score: 86 },
  ];

  readonly workflowStages = [
    {
      num: '01',
      title: 'Discovery Interview',
      desc: 'Clarifies blind spots with quick-reply chips before scoping.',
    },
    {
      num: '02',
      title: '3 Options + Build vs. Buy',
      desc: 'MVP, Balanced, and Enterprise tiers with clear tradeoffs.',
    },
    {
      num: '03',
      title: 'Deterministic MCP Math',
      desc: 'SQL rate cards, ROI, payback curves, and What-If sliders.',
    },
    {
      num: '04',
      title: 'Board-Ready Exports',
      desc: 'Styled PDF report, 7-sheet Excel model, and Firestore sync.',
    },
  ];

  launchSampleStudy(): void {
    void this.api.sendMessage(
      'We need a multi-warehouse inventory & order management platform for 120 staff across 4 regional warehouses in MENA, web + mobile scanner app, ERP & barcode integration, balanced budget $175k.',
      true,
      'MENA',
    );
  }
}
