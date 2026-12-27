import { CommonModule } from '@angular/common';
import { Component, OnInit, inject } from '@angular/core';

import { ChatPaneComponent } from './components/chat-pane/chat-pane.component';
import { HeaderComponent } from './components/header/header.component';
import { ProposalDashboardComponent } from './components/proposal-dashboard/proposal-dashboard.component';
import { ApiService } from './services/api.service';

@Component({
  selector: 'sp-root',
  standalone: true,
  imports: [CommonModule, HeaderComponent, ChatPaneComponent, ProposalDashboardComponent],
  templateUrl: './app.component.html',
})
export class AppComponent implements OnInit {
  readonly api = inject(ApiService);

  ngOnInit(): void {
    void this.api.loadHealth();
    void this.api.loadDefaults();
    void this.api.loadSessions();
  }
}
