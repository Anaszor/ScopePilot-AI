import { CommonModule } from '@angular/common';
import { Component, Input, inject, signal } from '@angular/core';

import { ApiService } from '../../services/api.service';
import { FirebaseService } from '../../services/firebase.service';

@Component({
  selector: 'sp-export-bar',
  standalone: true,
  imports: [CommonModule],
  template: `
    <div class="flex flex-wrap items-center gap-1.5 shrink-0">
      <button
        id="save-cloud-btn"
        type="button"
        class="sp-btn-accent px-3 py-1.5 text-[11px]"
        [disabled]="saving()"
        (click)="saveToCloud()"
      >
        @if (saving()) {
          Saving...
        } @else if (savedOk()) {
          ✓ Saved
        } @else {
          Save <span class="hidden sm:inline">to Cloud</span>
        }
      </button>
      <a
        id="export-pdf-link"
        [href]="api.getExportUrl(proposalId, 'pdf')"
        target="_blank"
        rel="noopener"
        class="sp-btn-primary px-3 py-1.5 text-[11px]"
      >
        PDF <span class="hidden sm:inline">Report</span>
      </a>
      <a
        id="export-xlsx-link"
        [href]="api.getExportUrl(proposalId, 'xlsx')"
        target="_blank"
        rel="noopener"
        class="sp-btn-secondary px-2.5 py-1.5 text-[11px]"
      >
        Excel <span class="hidden sm:inline">.xlsx</span>
      </a>
      <a
        id="export-json-link"
        [href]="api.getExportUrl(proposalId, 'json')"
        target="_blank"
        rel="noopener"
        class="sp-btn-secondary px-2.5 py-1.5 text-[11px]"
      >
        JSON
      </a>
    </div>
  `,
})
export class ExportBarComponent {
  readonly api = inject(ApiService);
  private readonly firebase = inject(FirebaseService);

  @Input({ required: true }) proposalId!: string;

  readonly saving = signal<boolean>(false);
  readonly savedOk = signal<boolean>(false);

  async saveToCloud(): Promise<void> {
    const proposal = this.api.activeProposal();
    if (!proposal) {
      return;
    }
    this.saving.set(true);
    this.savedOk.set(false);
    try {
      const ok = await this.firebase.saveProposalToCloud(proposal, false);
      if (ok) {
        this.savedOk.set(true);
        setTimeout(() => this.savedOk.set(false), 3000);
      }
    } finally {
      this.saving.set(false);
    }
  }
}
