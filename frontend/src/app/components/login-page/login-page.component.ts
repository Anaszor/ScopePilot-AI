import { CommonModule } from '@angular/common';
import { Component, inject } from '@angular/core';

import { FirebaseService } from '../../services/firebase.service';
import { ThemeService } from '../../services/theme.service';

@Component({
  selector: 'sp-login-page',
  standalone: true,
  imports: [CommonModule],
  template: `
    <div class="min-h-[100dvh] sp-canvas flex flex-col lg:grid lg:grid-cols-12">
      <!-- Left Architectural Brand Panel -->
      <section
        class="lg:col-span-6 xl:col-span-7 flex flex-col justify-between p-6 sm:p-10 lg:p-14 border-b lg:border-b-0 lg:border-r border-[var(--sp-border)] bg-[var(--sp-surface)]"
      >
        <!-- Top Brand Bar -->
        <div class="flex items-center justify-between gap-3">
          <div class="flex items-center gap-2.5">
            <div
              class="h-9 w-9 rounded-xl bg-gradient-to-br from-emerald-600 to-emerald-700 text-white flex items-center justify-center shadow-[0_2px_8px_rgba(4,120,87,0.24)]"
              aria-hidden="true"
            >
              <svg class="w-4 h-4" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2">
                <circle cx="12" cy="12" r="9" class="opacity-45" />
                <polygon points="15.5,8.5 13.4,13.4 8.5,15.5 10.6,10.6" fill="currentColor" stroke="none" />
              </svg>
            </div>
            <div>
              <div class="text-[15px] font-bold tracking-[-0.02em] text-[var(--sp-text)]">
                ScopePilot<span class="text-emerald-600 dark:text-emerald-400 font-semibold ml-1">AI</span>
              </div>
              <div class="text-[11px] text-[var(--sp-text-muted)]">
                Executive Advisory &amp; Feasibility Studio
              </div>
            </div>
          </div>

          <button
            type="button"
            class="h-8 w-8 rounded-lg border border-[var(--sp-border-strong)] bg-[var(--sp-surface-2)] hover:bg-[var(--sp-surface-hover)] text-[var(--sp-text-2)] flex items-center justify-center transition"
            [title]="theme.isDark() ? 'Switch to Light Theme' : 'Switch to Dark Theme'"
            (click)="theme.toggleTheme()"
          >
            @if (theme.isDark()) {
              <svg class="w-3.5 h-3.5" fill="none" viewBox="0 0 24 24" stroke="currentColor" stroke-width="2">
                <circle cx="12" cy="12" r="4" />
                <path stroke-linecap="round" d="M12 2v2m0 16v2M4.93 4.93l1.41 1.41m11.32 11.32l1.41 1.41M2 12h2m16 0h2M4.93 19.07l1.41-1.41m11.32-11.32l1.41-1.41" />
              </svg>
            } @else {
              <svg class="w-3.5 h-3.5" fill="none" viewBox="0 0 24 24" stroke="currentColor" stroke-width="2">
                <path stroke-linecap="round" stroke-linejoin="round" d="M21 12.79A9 9 0 1111.21 3 7 7 0 0021 12.79z" />
              </svg>
            }
          </button>
        </div>

        <!-- Editorial Value Proposition -->
        <div class="py-10 lg:py-0 max-w-xl space-y-6">
          <p class="text-[11px] font-bold uppercase tracking-[0.12em] text-emerald-700 dark:text-emerald-400">
            Multi-Agent Consulting Workspace
          </p>
          <h1 class="font-serif text-4xl sm:text-5xl leading-[1.08] tracking-[-0.02em] text-[var(--sp-text)]">
            Board-ready feasibility studies, modeled with zero guesswork.
          </h1>
          <p class="text-sm text-[var(--sp-text-muted)] leading-relaxed">
            Pair multi-turn discovery interviews with deterministic Python &amp; SQL financial
            modeling, 5-pillar feasibility scoring, and one-click executive PDF &amp; Excel exports.
          </p>

          <!-- Compact Capability Highlights -->
          <div class="grid grid-cols-1 sm:grid-cols-3 gap-4 pt-3 border-t border-[var(--sp-border)]">
            <div class="space-y-1">
              <div class="text-xs font-bold text-[var(--sp-text)]">6 LangGraph Agents</div>
              <p class="text-[11px] text-[var(--sp-text-muted)] leading-relaxed">
                Interviewer, Architect, Estimator, Feasibility, Risk &amp; Critic.
              </p>
            </div>
            <div class="space-y-1">
              <div class="text-xs font-bold text-[var(--sp-text)]">Deterministic Math</div>
              <p class="text-[11px] text-[var(--sp-text-muted)] leading-relaxed">
                Regional SQL rate cards, CapEx/OpEx, ROI, payback &amp; What-If.
              </p>
            </div>
            <div class="space-y-1">
              <div class="text-xs font-bold text-[var(--sp-text)]">Role-Based Access</div>
              <p class="text-[11px] text-[var(--sp-text-muted)] leading-relaxed">
                Admin, Consultant &amp; Client permissions backed by Firestore.
              </p>
            </div>
          </div>
        </div>

        <!-- Subtle Footer Metric Bar -->
        <div class="hidden lg:flex items-center justify-between text-[11px] text-[var(--sp-text-muted)] pt-6 border-t border-[var(--sp-border)]">
          <span>MENA · North America · Western Europe · APAC · LATAM</span>
          <span class="font-mono">PDF · 7-Sheet XLSX · JSON</span>
        </div>
      </section>

      <!-- Right Sign-In Panel -->
      <section
        class="lg:col-span-6 xl:col-span-5 flex-1 flex items-center justify-center p-6 sm:p-10"
      >
        <div class="w-full max-w-[400px] space-y-6">
          <div class="sp-card p-7 sm:p-8 space-y-6">
            <div class="space-y-1.5">
              <h2 class="text-xl font-bold tracking-[-0.02em] text-[var(--sp-text)]">
                Sign in to your workspace
              </h2>
              <p class="text-xs text-[var(--sp-text-muted)] leading-relaxed">
                Authenticate with Google to sync proposals to Cloud Firestore, access role-based controls, and save preferences.
              </p>
            </div>

            @if (firebase.authError(); as err) {
              <div
                class="rounded-xl border border-amber-500/35 bg-amber-500/10 px-3.5 py-2.5 text-xs text-amber-800 dark:text-amber-200 space-y-1.5"
              >
                <p>{{ err }}</p>
                @if (firebase.needsExternalBrowser()) {
                  <a
                    [href]="firebase.getStandaloneUrl()"
                    target="_blank"
                    rel="noopener noreferrer"
                    class="inline-block underline font-semibold"
                  >
                    Open in full browser tab →
                  </a>
                }
              </div>
            }

            <!-- Primary Google Sign-In Button -->
            <div class="space-y-3">
              <button
                id="login-google-btn"
                type="button"
                class="w-full flex items-center justify-center gap-3 rounded-xl border border-[var(--sp-border-strong)] bg-[var(--sp-surface)] hover:bg-[var(--sp-surface-2)] text-[var(--sp-text)] px-4 py-3 text-xs font-semibold shadow-sm transition active:scale-[0.99] disabled:opacity-50"
                [disabled]="firebase.signingIn()"
                (click)="firebase.signInWithGoogle()"
              >
                <svg class="w-4 h-4 shrink-0" viewBox="0 0 24 24" aria-hidden="true">
                  <path fill="#4285F4" d="M22.56 12.25c0-.78-.07-1.53-.2-2.25H12v4.26h5.92a5.06 5.06 0 0 1-2.2 3.32v2.77h3.57c2.08-1.92 3.28-4.74 3.28-8.1z"/>
                  <path fill="#34A853" d="M12 23c2.97 0 5.46-.98 7.28-2.66l-3.57-2.77c-.98.66-2.23 1.06-3.71 1.06-2.86 0-5.29-1.93-6.16-4.53H2.18v2.84C3.99 20.53 7.7 23 12 23z"/>
                  <path fill="#FBBC05" d="M5.84 14.09c-.22-.66-.35-1.36-.35-2.09s.13-1.43.35-2.09V7.07H2.18C1.43 8.55 1 10.22 1 12s.43 3.45 1.18 4.93l2.85-2.22.81-.62z"/>
                  <path fill="#EA4335" d="M12 5.38c1.62 0 3.06.56 4.21 1.64l3.15-3.15C17.45 2.09 14.97 1 12 1 7.7 1 3.99 3.47 2.18 7.07l3.66 2.84c.87-2.6 3.3-4.53 6.16-4.53z"/>
                </svg>
                <span>
                  {{ firebase.signingIn() ? 'Signing in...' : 'Continue with Google' }}
                </span>
              </button>

              <div class="relative flex items-center py-1">
                <div class="flex-1 border-t border-[var(--sp-border)]"></div>
                <span class="px-3 text-[10.5px] font-medium uppercase tracking-wider text-[var(--sp-text-muted)]">
                  or
                </span>
                <div class="flex-1 border-t border-[var(--sp-border)]"></div>
              </div>

              <button
                id="login-guest-btn"
                type="button"
                class="sp-btn-secondary w-full py-2.5 rounded-xl text-xs font-semibold"
                (click)="firebase.enterGuestMode()"
              >
                Explore Workspace as Guest
              </button>
            </div>

            <!-- RBAC Role Summary -->
            <div class="rounded-xl bg-[var(--sp-surface-2)] border border-[var(--sp-border)] p-3.5 space-y-2">
              <div class="text-[10px] font-bold uppercase tracking-wider text-[var(--sp-text-muted)]">
                Workspace Roles (RBAC)
              </div>
              <div class="space-y-1 text-[11px] text-[var(--sp-text-2)]">
                <div class="flex justify-between">
                  <span class="font-semibold text-[var(--sp-text)]">Admin</span>
                  <span class="text-[var(--sp-text-muted)]">Rate cards, defaults &amp; user roles</span>
                </div>
                <div class="flex justify-between">
                  <span class="font-semibold text-[var(--sp-text)]">Consultant</span>
                  <span class="text-[var(--sp-text-muted)]">Full scoping, exports &amp; cloud sync</span>
                </div>
                <div class="flex justify-between">
                  <span class="font-semibold text-[var(--sp-text)]">Client</span>
                  <span class="text-[var(--sp-text-muted)]">Discovery chat &amp; saved studies</span>
                </div>
              </div>
            </div>
          </div>

          <p class="text-center text-[11px] text-[var(--sp-text-muted)]">
            Secured with Firebase Authentication &amp; Cloud Firestore Rules.
          </p>
        </div>
      </section>
    </div>
  `,
})
export class LoginPageComponent {
  readonly firebase = inject(FirebaseService);
  readonly theme = inject(ThemeService);
}
