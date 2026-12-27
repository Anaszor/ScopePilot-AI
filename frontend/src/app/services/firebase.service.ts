import { Injectable, computed, signal } from '@angular/core';
import { initializeApp } from 'firebase/app';
import {
  GoogleAuthProvider,
  User,
  getAuth,
  onAuthStateChanged,
  signInWithPopup,
  signOut,
} from 'firebase/auth';
import {
  Timestamp,
  Unsubscribe,
  collection,
  doc,
  getDoc,
  getFirestore,
  onSnapshot,
  query,
  setDoc,
  where,
} from 'firebase/firestore';

import firebaseConfig from '../../firebase-applet-config.json';
import { ProposalReport } from '../models/proposal.model';
import { CurrencyCode, ThemeMode } from './theme.service';

export type RbacRole = 'admin' | 'consultant' | 'client';

export enum OperationType {
  CREATE = 'create',
  UPDATE = 'update',
  DELETE = 'delete',
  LIST = 'list',
  GET = 'get',
  WRITE = 'write',
}

export interface FirestoreErrorInfo {
  error: string;
  operationType: OperationType;
  path: string | null;
  authInfo: {
    userId?: string | null;
    email?: string | null;
    emailVerified?: boolean | null;
    isAnonymous?: boolean | null;
    tenantId?: string | null;
    providerInfo?: { providerId?: string | null; email?: string | null }[];
  };
}

export interface SavedCloudProposal {
  proposalId: string;
  ownerId: string;
  projectTitle: string;
  domain: string;
  complexity: 'Low' | 'Medium' | 'High';
  region: string;
  verdict: 'Go' | 'Conditional Go' | 'No-Go';
  overallScore: number;
  recommendedCapexUsd: number;
  roiPercent: number;
  reportJson: string;
  isShared: boolean;
}

const app = initializeApp(firebaseConfig);
export const db = getFirestore(app, firebaseConfig.firestoreDatabaseId);
export const auth = getAuth(app);

const BOOTSTRAP_ADMIN_EMAIL = 'staranas16@gmail.com';

export function handleFirestoreError(
  error: unknown,
  operationType: OperationType,
  path: string | null,
): never {
  const u = auth.currentUser;
  const errInfo: FirestoreErrorInfo = {
    error: error instanceof Error ? error.message : String(error),
    operationType,
    path,
    authInfo: {
      userId: u?.uid,
      email: u?.email,
      emailVerified: u?.emailVerified,
      isAnonymous: u?.isAnonymous,
      tenantId: u?.tenantId,
      providerInfo:
        u?.providerData?.map((p) => ({
          providerId: p.providerId,
          email: p.email,
        })) || [],
    },
  };
  console.error('Firestore Error: ', JSON.stringify(errInfo));
  throw new Error(JSON.stringify(errInfo));
}

@Injectable({ providedIn: 'root' })
export class FirebaseService {
  readonly user = signal<User | null>(null);
  readonly role = signal<RbacRole>('client');
  readonly authReady = signal<boolean>(false);
  readonly signingIn = signal<boolean>(false);
  readonly guestMode = signal<boolean>(false);
  readonly authError = signal<string | null>(null);
  readonly needsExternalBrowser = signal<boolean>(false);
  readonly savedProposals = signal<SavedCloudProposal[]>([]);

  readonly isAuthenticated = computed(() => this.user() !== null);
  readonly showLoginPage = computed(
    () => this.authReady() && !this.isAuthenticated() && !this.guestMode(),
  );
  readonly isAdmin = computed(() => this.role() === 'admin');
  readonly isConsultantOrAdmin = computed(
    () => this.role() === 'admin' || this.role() === 'consultant',
  );

  private proposalsUnsub: Unsubscribe | null = null;

  constructor() {
    onAuthStateChanged(auth, (firebaseUser) => {
      this.proposalsUnsub?.();
      this.proposalsUnsub = null;
      this.user.set(firebaseUser);
      this.authReady.set(true);

      if (!firebaseUser) {
        this.role.set('client');
        this.savedProposals.set([]);
        return;
      }

      this.guestMode.set(false);
      const isBootstrapAdmin =
        Boolean(firebaseUser.emailVerified) &&
        firebaseUser.email?.toLowerCase() === BOOTSTRAP_ADMIN_EMAIL;
      this.role.set(isBootstrapAdmin ? 'admin' : 'client');

      void this.ensureUserProfile(firebaseUser, isBootstrapAdmin);
      this.subscribeToUserProposals(firebaseUser.uid);
    });
  }

  enterGuestMode(): void {
    this.authError.set(null);
    this.guestMode.set(true);
  }

  openLoginPage(): void {
    this.authError.set(null);
    this.guestMode.set(false);
  }

  getStandaloneUrl(): string {
    const url = new URL(window.location.href);
    if (url.hostname === '127.0.0.1') {
      url.hostname = 'localhost';
    }
    return url.toString();
  }

  async signInWithGoogle(): Promise<User | null> {
    this.authError.set(null);
    this.needsExternalBrowser.set(false);
    this.signingIn.set(true);

    // Firebase Auth authorizes localhost rather than numeric 127.0.0.1
    const standaloneUrl = new URL(window.location.href);
    if (standaloneUrl.hostname === '127.0.0.1') {
      standaloneUrl.hostname = 'localhost';
      window.location.replace(standaloneUrl.toString());
      return null;
    }

    if (window.self !== window.top) {
      this.needsExternalBrowser.set(true);
    }

    try {
      const cred = await signInWithPopup(auth, new GoogleAuthProvider());
      this.guestMode.set(false);
      return cred.user;
    } catch (err) {
      const code = (err as { code?: string })?.code ?? '';
      if (
        code === 'auth/popup-blocked' ||
        code === 'auth/popup-closed-by-user' ||
        code === 'auth/cancelled-popup-request' ||
        code === 'auth/unauthorized-domain'
      ) {
        this.needsExternalBrowser.set(true);
        this.authError.set(
          code === 'auth/unauthorized-domain'
            ? 'Domain authorization is propagating (~60s) or needs a full browser tab.'
            : 'Sign-in popup was blocked or closed. Open in a browser tab to sign in.',
        );
      } else {
        this.authError.set(
          err instanceof Error ? err.message : 'Google Sign-In failed.',
        );
      }
      return null;
    } finally {
      this.signingIn.set(false);
    }
  }

  async signOutUser(): Promise<void> {
    this.guestMode.set(false);
    await signOut(auth);
  }

  async getIdToken(): Promise<string | null> {
    const u = auth.currentUser;
    if (!u) {
      return null;
    }
    try {
      return await u.getIdToken();
    } catch {
      return null;
    }
  }

  private async ensureUserProfile(
    u: User,
    isBootstrapAdmin: boolean,
  ): Promise<void> {
    const userPath = `users/${u.uid}`;
    const privatePath = `users_private/${u.uid}`;
    const now = Timestamp.now();

    try {
      const userRef = doc(db, 'users', u.uid);
      const snap = await getDoc(userRef);
      if (snap.exists()) {
        const data = snap.data();
        const storedRole = data['role'] as RbacRole | undefined;
        this.role.set(isBootstrapAdmin ? 'admin' : storedRole ?? 'client');
      } else {
        const initialRole: RbacRole = isBootstrapAdmin ? 'admin' : 'client';
        await setDoc(userRef, {
          uid: u.uid,
          displayName: (u.displayName || u.email?.split('@')[0] || 'User').slice(0, 120),
          photoURL: (u.photoURL || '').slice(0, 2048),
          role: initialRole,
          createdAt: now,
          updatedAt: now,
        });
        this.role.set(initialRole);
      }

      if (u.email) {
        const privRef = doc(db, 'users_private', u.uid);
        const privSnap = await getDoc(privRef);
        if (!privSnap.exists()) {
          await setDoc(privRef, {
            uid: u.uid,
            email: u.email.slice(0, 320),
            preferredRegion: 'MENA',
            preferredCurrency: 'USD',
            preferredTheme: 'light',
            updatedAt: now,
          });
        }
      }
    } catch (err) {
      try {
        handleFirestoreError(err, OperationType.WRITE, userPath || privatePath);
      } catch {
        // Logged structurally; keep UI responsive
      }
    }
  }

  private subscribeToUserProposals(uid: string): void {
    const q = query(collection(db, 'proposals'), where('ownerId', '==', uid));
    this.proposalsUnsub = onSnapshot(
      q,
      (snapshot) => {
        const items: SavedCloudProposal[] = snapshot.docs.map((d) => {
          const data = d.data();
          return {
            proposalId: String(data['proposalId'] ?? d.id),
            ownerId: String(data['ownerId'] ?? uid),
            projectTitle: String(data['projectTitle'] ?? 'Untitled Proposal'),
            domain: String(data['domain'] ?? 'general_enterprise'),
            complexity: (data['complexity'] ?? 'Medium') as 'Low' | 'Medium' | 'High',
            region: String(data['region'] ?? 'MENA'),
            verdict: (data['verdict'] ?? 'Conditional Go') as
              | 'Go'
              | 'Conditional Go'
              | 'No-Go',
            overallScore: Number(data['overallScore'] ?? 0),
            recommendedCapexUsd: Number(data['recommendedCapexUsd'] ?? 0),
            roiPercent: Number(data['roiPercent'] ?? 0),
            reportJson: String(data['reportJson'] ?? '{}'),
            isShared: Boolean(data['isShared']),
          };
        });
        this.savedProposals.set(items);
      },
      (err) => {
        try {
          handleFirestoreError(err, OperationType.LIST, 'proposals');
        } catch {
          // Structured error logged
        }
      },
    );
  }

  async saveProposalToCloud(
    report: ProposalReport,
    isShared = false,
  ): Promise<boolean> {
    let u = auth.currentUser;
    if (!u) {
      u = await this.signInWithGoogle();
      if (!u) {
        return false;
      }
    }

    const path = `proposals/${report.proposal_id}`;
    const now = Timestamp.now();
    const payload = {
      proposalId: report.proposal_id.slice(0, 64),
      ownerId: u.uid,
      projectTitle: report.project_title.slice(0, 200),
      domain: report.discovery_context.domain.slice(0, 64),
      complexity: report.discovery_context.complexity,
      region: report.discovery_context.region.slice(0, 64),
      verdict: report.feasibility.verdict,
      overallScore: report.feasibility.overall_score,
      recommendedCapexUsd: report.financials.capex_usd,
      roiPercent: report.financials.roi_percent,
      reportJson: JSON.stringify(report).slice(0, 199_000),
      isShared,
      createdAt: now,
      updatedAt: now,
    };

    try {
      await setDoc(doc(db, 'proposals', report.proposal_id), payload);
      return true;
    } catch (err) {
      handleFirestoreError(err, OperationType.CREATE, path);
    }
  }

  async saveUserPreferences(
    region: string,
    currency: CurrencyCode,
    theme: ThemeMode,
  ): Promise<void> {
    const u = auth.currentUser;
    if (!u || !u.email) {
      return;
    }
    const path = `users_private/${u.uid}`;
    try {
      await setDoc(doc(db, 'users_private', u.uid), {
        uid: u.uid,
        email: u.email.slice(0, 320),
        preferredRegion: region.slice(0, 64),
        preferredCurrency: currency,
        preferredTheme: theme,
        updatedAt: Timestamp.now(),
      });
    } catch (err) {
      try {
        handleFirestoreError(err, OperationType.WRITE, path);
      } catch {
        // Logged structurally
      }
    }
  }

  async saveWorkspaceDefaultsToCloud(defaults: {
    defaultRegion: string;
    defaultCurrency: CurrencyCode;
    defaultContingencyPercent: number;
    defaultStrategy: 'Build' | 'Buy' | 'Hybrid';
  }): Promise<void> {
    const u = auth.currentUser;
    if (!u || !this.isAdmin()) {
      return;
    }
    const path = 'workspace_defaults/global';
    try {
      await setDoc(doc(db, 'workspace_defaults', 'global'), {
        defaultRegion: defaults.defaultRegion.slice(0, 64),
        defaultCurrency: defaults.defaultCurrency,
        defaultContingencyPercent: defaults.defaultContingencyPercent,
        defaultStrategy: defaults.defaultStrategy,
        updatedBy: u.uid,
        updatedAt: Timestamp.now(),
      });
    } catch (err) {
      handleFirestoreError(err, OperationType.WRITE, path);
    }
  }
}
