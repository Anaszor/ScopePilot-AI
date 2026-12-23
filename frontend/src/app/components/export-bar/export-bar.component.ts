import { CommonModule } from '@angular/common';
import { Component, Input, inject } from '@angular/core';

import { ApiService } from '../../services/api.service';

@Component({
  selector: 'sp-export-bar',
  standalone: true,
  imports: [CommonModule],
  template: `
    <div class="flex flex-wrap items-center gap-1.5 sm:gap-2">
      <a
        id="export-pdf-link"
        [href]="api.getExportUrl(proposalId, 'pdf')"
        target="_blank"
        rel="noopener"
        class="sp-btn-primary px-2.5 sm:px-3.5 py-1.5"
      >
        PDF <span class="hidden sm:inline">Report</span>
      </a>
      <a
        id="export-xlsx-link"
        [href]="api.getExportUrl(proposalId, 'xlsx')"
        target="_blank"
        rel="noopener"
        class="sp-btn-secondary px-2.5 sm:px-3.5 py-1.5"
      >
        Excel <span class="hidden sm:inline">(.xlsx)</span>
      </a>
      <a
        id="export-json-link"
        [href]="api.getExportUrl(proposalId, 'json')"
        target="_blank"
        rel="noopener"
        class="sp-btn-secondary px-2.5 sm:px-3.5 py-1.5"
      >
        JSON
      </a>
    </div>
  `,
})
export class ExportBarComponent {
  readonly api = inject(ApiService);
  @Input({ required: true }) proposalId!: string;
}
