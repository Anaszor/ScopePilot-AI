import { CommonModule } from '@angular/common';
import { Component, OnInit, effect, inject } from '@angular/core';

import { ChatPaneComponent } from './components/chat-pane/chat-pane.component';
import { HeaderComponent } from './components/header/header.component';
import { LoginPageComponent } from './components/login-page/login-page.component';
import { ProposalDashboardComponent } from './components/proposal-dashboard/proposal-dashboard.component';
import { ApiService } from './services/api.service';
import { FirebaseService } from './services/firebase.service';

@Component({
  selector: 'sp-root',
  standalone: true,
  imports: [
    CommonModule,
    HeaderComponent,
    ChatPaneComponent,
    ProposalDashboardComponent,
    LoginPageComponent,
  ],
  templateUrl: './app.component.html',
})
export class AppComponent implements OnInit {
  readonly api = inject(ApiService);
  readonly firebase = inject(FirebaseService);

  constructor() {
    effect(() => {
      // Reload strictly owned sessions whenever signed-in identity changes
      this.firebase.user();
      if (this.firebase.authReady()) {
        void this.api.loadSessions();
      }
    });
  }

  ngOnInit(): void {
    void this.api.loadHealth();
    void this.api.loadDefaults();
  }
}
