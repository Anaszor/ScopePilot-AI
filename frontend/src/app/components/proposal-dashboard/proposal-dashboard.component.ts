import { CommonModule } from '@angular/common';
import { Component, inject, signal } from '@angular/core';

import { ApiService } from '../../services/api.service';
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
    <main class="flex flex-col h-full min-h-0 bg-[#F6F8FB]">
      @if (api.activeProposal(); as proposal) {
        <!-- Sticky Dashboard Top Bar -->
        <div
          class="bg-white border-b border-slate-200/90 px-5 py-3.5 shrink-0 space-y-3"
        >
          <div class="flex flex-wrap items-start justify-between gap-3">
            <div class="min-w-0">
              <div class="text-[11px] font-semibold uppercase tracking-wider text-brand-700">
                Executive Advisory Proposal
              </div>
              <h2 class="text-base font-bold text-ink-900 truncate">
                {{ proposal.project_title }}
              </h2>
            </div>
            <sp-export-bar [proposalId]="proposal.proposal_id" />
          </div>

          <!-- Tab Navigation -->
          <nav class="flex flex-wrap gap-1.5" aria-label="Proposal sections">
            @for (tab of tabs; track tab.key) {
              <button
                [id]="'tab-' + tab.key"
                type="button"
                class="rounded-lg px-3.5 py-1.5 text-xs font-semibold transition"
                [ngClass]="
                  activeTab() === tab.key
                    ? 'bg-ink-900 text-white'
                    : 'text-slate-600 hover:bg-slate-100 hover:text-ink-900'
                "
                (click)="activeTab.set(tab.key)"
              >
                {{ tab.label }}
              </button>
            }
          </nav>
        </div>

        <!-- Tab Body -->
        <div class="flex-1 overflow-y-auto p-5 lg:p-6 min-h-0">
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
        <!-- Executive Empty State -->
        <div
          class="flex-1 flex items-center justify-center p-8 overflow-y-auto"
        >
          <div class="max-w-xl w-full space-y-6">
            <div class="space-y-2">
              <div class="sp-kpi-label text-brand-700">
                Multi-Agent Consulting Architecture
              </div>
              <h2 class="text-2xl font-bold tracking-[-0.02em] text-ink-900">
                From vague idea to board-ready feasibility study in minutes.
              </h2>
              <p class="text-sm text-slate-600 leading-relaxed">
                Start a brief on the left to activate ScopePilot AI's six
                specialized LangGraph agents, Qdrant hybrid RAG blueprints, and
                deterministic FastMCP financial tools.
              </p>
            </div>

            <div class="grid grid-cols-1 sm:grid-cols-2 gap-3.5">
              <div class="sp-card p-4 space-y-1">
                <div class="text-xs font-bold text-ink-900">
                  1. Smart Discovery Interview
                </div>
                <p class="text-xs text-slate-500">
                  Identifies missing scope dimensions and offers clickable
                  quick-reply chips before modeling.
                </p>
              </div>
              <div class="sp-card p-4 space-y-1">
                <div class="text-xs font-bold text-ink-900">
                  2. Three Delivery Options + Build vs. Buy
                </div>
                <p class="text-xs text-slate-500">
                  Compares MVP, Balanced, and Enterprise tiers alongside Build,
                  Buy, and Hybrid trade-offs.
                </p>
              </div>
              <div class="sp-card p-4 space-y-1">
                <div class="text-xs font-bold text-ink-900">
                  3. Deterministic 5-Pillar Feasibility &amp; ROI
                </div>
                <p class="text-xs text-slate-500">
                  Zero hallucinated math: CapEx, OpEx, Payback, and What-If
                  sliders execute via Python/SQL MCP tools.
                </p>
              </div>
              <div class="sp-card p-4 space-y-1">
                <div class="text-xs font-bold text-ink-900">
                  4. Executive PDF &amp; Multi-Sheet Excel
                </div>
                <p class="text-xs text-slate-500">
                  Export polished board reports and 7-sheet financial models
                  ready for stakeholder review.
                </p>
              </div>
            </div>
          </div>
        </div>
      }
    </main>
  `,
})
export class ProposalDashboardComponent {
  readonly api = inject(ApiService);
  readonly activeTab = signal<DashboardTab>('overview');

  readonly tabs: { key: DashboardTab; label: string }[] = [
    { key: 'overview', label: 'Overview & Options' },
    { key: 'feasibility', label: '5-Pillar Feasibility' },
    { key: 'budget', label: 'Budget, ROI & What-If' },
    { key: 'roadmap', label: 'Roadmap, Gaps & Risks' },
  ];
}
