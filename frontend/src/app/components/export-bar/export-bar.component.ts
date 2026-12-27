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
      <button
        id="export-pdf-link"
        type="button"
        class="sp-btn-primary px-3 py-1.5 text-[11px]"
        [disabled]="exporting() !== null"
        (click)="download('pdf')"
      >
        {{ exporting() === 'pdf' ? 'Exporting...' : 'PDF' }}
        <span class="hidden sm:inline" [class.hidden]="exporting() === 'pdf'">Report</span>
      </button>
      <button
        id="export-xlsx-link"
        type="button"
        class="sp-btn-secondary px-2.5 py-1.5 text-[11px]"
        [disabled]="exporting() !== null"
        (click)="download('xlsx')"
      >
        {{ exporting() === 'xlsx' ? '...' : 'Excel' }}
        <span class="hidden sm:inline" [class.hidden]="exporting() === 'xlsx'">.xlsx</span>
      </button>
      <button
        id="export-json-link"
        type="button"
        class="sp-btn-secondary px-2.5 py-1.5 text-[11px]"
        [disabled]="exporting() !== null"
        (click)="download('json')"
      >
        {{ exporting() === 'json' ? '...' : 'JSON' }}
      </button>
    </div>
  `,
})
export class ExportBarComponent {
  readonly api = inject(ApiService);
  private readonly firebase = inject(FirebaseService);

  @Input({ required: true }) proposalId!: string;

  readonly saving = signal<boolean>(false);
  readonly savedOk = signal<boolean>(false);
  readonly exporting = signal<'pdf' | 'xlsx' | 'json' | null>(null);

  async download(format: 'pdf' | 'xlsx' | 'json'): Promise<void> {
    this.exporting.set(format);
    try {
      await this.api.downloadExport(this.proposalId, format);
    } finally {
      this.exporting.set(null);
    }
  }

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
