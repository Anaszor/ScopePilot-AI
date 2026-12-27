import { HttpClient, HttpHeaders } from '@angular/common/http';
import { Injectable, computed, inject, signal } from '@angular/core';
import { firstValueFrom } from 'rxjs';

import {
  AgentTraceEvent,
  ChatMessage,
  ClarifyingQuestion,
  HealthResponse,
  OptionKey,
  ProposalReport,
  SensitivityRequest,
  SensitivityResponse,
  SessionDetail,
  SessionSummary,
} from '../models/proposal.model';
import { FirebaseService, RbacRole } from './firebase.service';
import { CurrencyCode, ThemeService } from './theme.service';

export type LlmProviderOption = 'builtin' | 'gemini' | 'openai' | 'anthropic';

export interface LlmConnectionConfig {
  provider: LlmProviderOption;
  model: string;
  apiKey: string;
  verified: boolean;
}

export interface WorkspaceDefaults {
  default_region: 'MENA' | 'North America' | 'Western Europe' | 'APAC' | 'LATAM';
  default_currency: CurrencyCode;
  default_contingency_percent: number;
  default_strategy: 'Build' | 'Buy' | 'Hybrid';
}

export interface RateCardItem {
  id: number;
  region: string;
  role: string;
  hourly_rate_usd: number;
  seniority: string;
}

export interface AdminUserItem {
  uid: string;
  email: string;
  display_name: string;
  role: RbacRole;
}

export interface DatasetSample {
  id: string;
  split: string;
  text: string;
  domain: string;
  complexity: 'Low' | 'Medium' | 'High';
  region: string;
  estimated_users: number;
  stated_budget_usd: number;
  requested_timeline_weeks: number;
  estimated_capex_usd: number;
  roi_percent: number;
  overall_score: number;
  verdict: 'Go' | 'Conditional Go' | 'No-Go';
  verdict_reason: string;
}

export interface DatasetSummary {
  total_records: number;
  filtered_count: number;
  verdict_distribution: Record<string, number>;
  domain_distribution: Record<string, number>;
  region_distribution: Record<string, number>;
  available_formats: string[];
  samples: DatasetSample[];
}

export interface EffortBenchmarkSample {
  benchmark_id: string;
  source_dataset: string;
  source_name: string;
  source_record_id: string;
  domain_sector: string;
  size_metric: string;
  size_value: number | null;
  actual_effort_hours: number;
  first_estimate_hours: number | null;
  overrun_percent: number | null;
  duration_months: number | null;
  complexity_tier: 'Low' | 'Medium' | 'High';
  implied_cost_usd_mena: number;
  implied_cost_usd_na: number;
  doi: string;
  source_url: string;
  license: string;
}

export interface RequirementBenchmarkSample {
  req_id: string;
  project_id: string;
  requirement_text: string;
  category_code: string;
  category_name: string;
  is_nfr: boolean;
  feasibility_pillar: string;
  source_dataset: string;
  doi: string;
  license: string;
  source_url: string;
}

export interface RateBenchmarkSample {
  rate_id: string;
  region: string;
  role: string;
  sample_size: number;
  countries_covered: number;
  median_annual_usd: number;
  p25_annual_usd: number;
  p75_annual_usd: number;
  implied_base_hourly_usd: number;
  implied_consulting_rate_usd: number;
  source_dataset: string;
  license: string;
  source_url: string;
}

export interface RiskBenchmarkSample {
  record_id: string;
  source_dataset: string;
  source_record_id: string;
  project_type: string;
  team_size: number | null;
  budget_usd: number;
  duration_months: number;
  complexity_indicator: string;
  variance_pct: number;
  original_label: string;
  mapped_verdict: 'Go' | 'Conditional Go' | 'No-Go';
  source_url: string;
}

export interface BenchmarkResponse<T> {
  dataset: 'effort' | 'risk' | 'requirements' | 'rates';
  total_records: number;
  filtered_count: number;
  filter_distribution: Record<string, number>;
  samples: T[];
}

export interface ExternalResourceRef {
  name: string;
  provider: string;
  license: string;
  url: string;
  usage: string;
  import_hint: string;
}

export interface DatasetCatalog {
  generated_at: string;
  summary: {
    total_empirical_projects: number;
    total_empirical_risk_cases?: number;
    total_empirical_requirements: number;
    total_empirical_rate_benchmarks?: number;
    stackoverflow_2026_respondents?: number;
    stackoverflow_2026_valid_salaries?: number;
    kaggle_raw_salary_records?: number;
    total_synthetic_feasibility_cases: number;
    total_all_records: number;
    empirical_source_count: number;
  };
  datasets: Array<{
    id: string;
    title: string;
    provenance: string;
    total_records: number;
    sources_count: number;
    median_effort_hours?: number;
    p75_effort_hours?: number;
    sources?: Record<
      string,
      {
        name: string;
        rows: number;
        median_effort_hours: number;
        p75_effort_hours: number;
        doi: string;
        citation: string;
        url: string;
        license: string;
        notes: string;
        empirical_overrun_rate_percent?: number;
      }
    >;
    stats?: {
      name: string;
      rows: number;
      functional_count?: number;
      nfr_count?: number;
      respondents?: number;
      valid_salaries?: number;
      doi: string;
      citation: string;
      url: string;
      license: string;
      notes: string;
    };
  }>;
  external_resources: ExternalResourceRef[];
}

export interface AuditEventItem {
  id: string;
  timestamp: string;
  action: string;
  actor: string;
  outcome: string;
  resource: string;
  detail: string;
}

const LLM_STORAGE_KEY = 'scopepilot_llm_config_v1';
const CLIENT_KEY_STORAGE = 'scopepilot_client_key_v1';

const DEFAULT_LLM_CONFIG: LlmConnectionConfig = {
  provider: 'builtin',
  model: 'gemini-2.0-flash',
  apiKey: '',
  verified: false,
};

@Injectable({ providedIn: 'root' })
export class ApiService {
  private readonly http = inject(HttpClient);
  private readonly firebase = inject(FirebaseService);
  private readonly theme = inject(ThemeService);
  private readonly apiBase = '/api';

  readonly sessionId = signal<string | null>(null);
  readonly messages = signal<ChatMessage[]>([]);
  readonly traceEvents = signal<AgentTraceEvent[]>([]);
  readonly activeProposal = signal<ProposalReport | null>(null);
  readonly selectedOptionKey = signal<OptionKey>('balanced');
  readonly selectedStrategy = signal<'Build' | 'Buy' | 'Hybrid' | null>(null);
  readonly activeDashboardTab = signal<'overview' | 'feasibility' | 'budget' | 'roadmap'>('overview');
  readonly isStreaming = signal<boolean>(false);
  readonly errorMessage = signal<string | null>(null);
  readonly health = signal<HealthResponse | null>(null);
  readonly sessions = signal<SessionSummary[]>([]);

  // Workspace defaults & UI state
  readonly defaults = signal<WorkspaceDefaults>({
    default_region: 'MENA',
    default_currency: 'USD',
    default_contingency_percent: 15,
    default_strategy: 'Hybrid',
  });
  readonly mobileView = signal<'chat' | 'proposal'>('chat');
  readonly hasUnreadProposal = signal<boolean>(false);
  readonly showAiModal = signal<boolean>(false);
  readonly showAdminModal = signal<boolean>(false);
  readonly showDatasetModal = signal<boolean>(false);
  readonly llmConfig = signal<LlmConnectionConfig>(this.loadStoredLlmConfig());

  readonly isLiveAiActive = computed(() => {
    const cfg = this.llmConfig();
    if (cfg.provider !== 'builtin' && cfg.apiKey.trim().length > 0) {
      return true;
    }
    const h = this.health();
    return h !== null && !h.demo_mode && h.llm_provider !== 'demo';
  });

  readonly activeModelLabel = computed(() => {
    const cfg = this.llmConfig();
    if (cfg.provider !== 'builtin' && cfg.apiKey.trim().length > 0) {
      const names: Record<string, string> = {
        gemini: 'Gemini',
        openai: 'OpenAI',
        anthropic: 'Claude',
      };
      return `${names[cfg.provider] ?? cfg.provider} · ${cfg.model}`;
    }
    const h = this.health();
    if (h && !h.demo_mode && h.llm_provider !== 'demo') {
      return h.llm_provider;
    }
    return 'Connect AI';
  });

  private loadStoredLlmConfig(): LlmConnectionConfig {
    try {
      const raw = localStorage.getItem(LLM_STORAGE_KEY);
      if (!raw) {
        return { ...DEFAULT_LLM_CONFIG };
      }
      const parsed = JSON.parse(raw) as Partial<LlmConnectionConfig>;
      return {
        provider: parsed.provider ?? 'builtin',
        model: parsed.model ?? 'gemini-2.0-flash',
        apiKey: parsed.apiKey ?? '',
        verified: Boolean(parsed.verified),
      };
    } catch {
      return { ...DEFAULT_LLM_CONFIG };
    }
  }

  saveLlmConfig(config: LlmConnectionConfig): void {
    this.llmConfig.set(config);
    try {
      if (config.provider === 'builtin' || !config.apiKey.trim()) {
        localStorage.removeItem(LLM_STORAGE_KEY);
      } else {
        localStorage.setItem(LLM_STORAGE_KEY, JSON.stringify(config));
      }
    } catch {
      // Ignore storage restrictions
    }
  }

  private getOrCreateClientSessionKey(): string {
    try {
      const existing = localStorage.getItem(CLIENT_KEY_STORAGE);
      if (existing && existing.length >= 16) {
        return existing;
      }
      const generated =
        typeof crypto !== 'undefined' && typeof crypto.randomUUID === 'function'
          ? crypto.randomUUID()
          : `sp-${Date.now()}-${Math.random().toString(36).slice(2, 14)}`;
      localStorage.setItem(CLIENT_KEY_STORAGE, generated);
      return generated;
    } catch {
      return 'sp-ephemeral-session-key';
    }
  }

  private async authHeaders(extra?: Record<string, string>): Promise<HttpHeaders> {
    const raw: Record<string, string> = {
      'X-Client-Session-Key': this.getOrCreateClientSessionKey(),
      ...(extra ?? {}),
    };
    const token = await this.firebase.getIdToken();
    if (token) {
      raw['Authorization'] = `Bearer ${token}`;
    }
    return new HttpHeaders(raw);
  }

  async testLlmConnection(
    provider: Exclude<LlmProviderOption, 'builtin'>,
    model: string,
    apiKey: string,
  ): Promise<{ connected: boolean; provider: string; model: string }> {
    const headers = await this.authHeaders({ 'X-LLM-API-Key': apiKey.trim() });
    return firstValueFrom(
      this.http.post<{ connected: boolean; provider: string; model: string }>(
        `${this.apiBase}/llm/test`,
        { provider, model, api_key: '' },
        { headers },
      ),
    );
  }

  setMobileView(view: 'chat' | 'proposal'): void {
    this.mobileView.set(view);
    if (view === 'proposal') {
      this.hasUnreadProposal.set(false);
    }
  }

  async loadHealth(): Promise<void> {
    try {
      const res = await firstValueFrom(
        this.http.get<HealthResponse>(`${this.apiBase}/health`),
      );
      this.health.set(res);
    } catch {
      this.health.set(null);
    }
  }

  async loadDefaults(): Promise<void> {
    try {
      const res = await firstValueFrom(
        this.http.get<WorkspaceDefaults>(`${this.apiBase}/settings/defaults`),
      );
      this.defaults.set({
        default_region: res.default_region,
        default_currency: res.default_currency,
        default_contingency_percent: res.default_contingency_percent,
        default_strategy: res.default_strategy,
      });
    } catch {
      // Keep client fallback defaults
    }
  }

  async loadSessions(): Promise<void> {
    try {
      const headers = await this.authHeaders();
      const list = await firstValueFrom(
        this.http.get<SessionSummary[]>(`${this.apiBase}/sessions`, { headers }),
      );
      this.sessions.set(list);
    } catch {
      // Non-fatal
    }
  }

  async selectSession(id: string): Promise<void> {
    this.errorMessage.set(null);
    try {
      const headers = await this.authHeaders();
      const detail = await firstValueFrom(
        this.http.get<SessionDetail>(`${this.apiBase}/sessions/${id}`, { headers }),
      );
      this.sessionId.set(detail.id);
      this.messages.set(detail.messages);
      this.activeProposal.set(detail.latest_proposal);
      this.traceEvents.set([]);
      if (detail.latest_proposal) {
        this.selectedOptionKey.set(detail.latest_proposal.recommended_option_key);
        this.selectedStrategy.set(null);
      }
    } catch (err) {
      this.errorMessage.set(
        err instanceof Error ? err.message : 'Unable to load session.',
      );
    }
  }

  async deleteSession(id: string): Promise<void> {
    const headers = await this.authHeaders();
    await firstValueFrom(
      this.http.delete(`${this.apiBase}/sessions/${id}`, { headers }),
    );
    if (this.sessionId() === id) {
      this.startNewSession();
    }
    await this.loadSessions();
  }

  openSavedCloudProposal(reportJson: string): void {
    try {
      const parsed = JSON.parse(reportJson) as ProposalReport;
      this.activeProposal.set(parsed);
      this.selectedOptionKey.set(parsed.recommended_option_key);
      this.selectedStrategy.set(null);
      this.setMobileView('proposal');
    } catch {
      this.errorMessage.set('Could not parse saved cloud proposal.');
    }
  }

  startNewSession(): void {
    this.sessionId.set(null);
    this.messages.set([]);
    this.traceEvents.set([]);
    this.activeProposal.set(null);
    this.selectedOptionKey.set('balanced');
    this.selectedStrategy.set(null);
    this.errorMessage.set(null);
    this.hasUnreadProposal.set(false);
    this.mobileView.set('chat');
  }

  async sendMessage(
    message: string,
    forceGenerate = false,
    regionOverride?: string,
  ): Promise<void> {
    const trimmed = message.trim();
    if (!trimmed || this.isStreaming()) {
      return;
    }

    this.errorMessage.set(null);
    this.isStreaming.set(true);
    this.traceEvents.set([]);

    const optimisticMsg: ChatMessage = {
      id: `local-${Date.now()}`,
      role: 'user',
      content: trimmed,
      created_at: new Date().toISOString(),
    };
    this.messages.update((prev) => [...prev, optimisticMsg]);

    const headers: Record<string, string> = {
      'Content-Type': 'application/json',
      'X-Client-Session-Key': this.getOrCreateClientSessionKey(),
    };
    const token = await this.firebase.getIdToken();
    if (token) {
      headers['Authorization'] = `Bearer ${token}`;
    }
    const cfg = this.llmConfig();
    if (cfg.provider !== 'builtin' && cfg.apiKey.trim()) {
      headers['X-LLM-Provider'] = cfg.provider;
      headers['X-LLM-Model'] = cfg.model;
      headers['X-LLM-API-Key'] = cfg.apiKey.trim();
    }

    const effectiveRegion = regionOverride || this.defaults().default_region;

    try {
      const response = await fetch(`${this.apiBase}/chat`, {
        method: 'POST',
        headers,
        body: JSON.stringify({
          session_id: this.sessionId(),
          message: trimmed,
          force_generate: forceGenerate,
          region_override: regionOverride ? effectiveRegion : null,
        }),
      });

      if (!response.ok || !response.body) {
        const bodyText = await response.text().catch(() => '');
        throw new Error(
          `API returned status ${response.status}${bodyText ? `: ${bodyText.slice(0, 200)}` : ''}`,
        );
      }

      const reader = response.body.getReader();
      const decoder = new TextDecoder('utf-8');
      let buffer = '';

      while (true) {
        const { done, value } = await reader.read();
        if (done) {
          break;
        }
        buffer += decoder.decode(value, { stream: true });
        const chunks = buffer.split('\n\n');
        buffer = chunks.pop() ?? '';

        for (const chunk of chunks) {
          this.handleSseBlock(chunk);
        }
      }
      if (buffer.trim()) {
        this.handleSseBlock(buffer);
      }

      await this.loadSessions();
    } catch (err) {
      this.errorMessage.set(
        err instanceof Error
          ? err.message
          : 'Failed to stream advisory response.',
      );
    } finally {
      this.isStreaming.set(false);
    }
  }

  private handleSseBlock(rawBlock: string): void {
    let eventName = 'message';
    const dataLines: string[] = [];

    for (const line of rawBlock.split('\n')) {
      if (line.startsWith('event:')) {
        eventName = line.slice(6).trim();
      } else if (line.startsWith('data:')) {
        dataLines.push(line.slice(5).trim());
      }
    }

    if (dataLines.length === 0) {
      return;
    }

    let payload: Record<string, unknown>;
    try {
      payload = JSON.parse(dataLines.join('\n')) as Record<string, unknown>;
    } catch {
      return;
    }

    if (eventName === 'session' && typeof payload['session_id'] === 'string') {
      this.sessionId.set(payload['session_id']);
    } else if (eventName === 'trace') {
      this.traceEvents.update((prev) => [
        ...prev,
        payload as unknown as AgentTraceEvent,
      ]);
    } else if (eventName === 'message') {
      const assistantMsg: ChatMessage = {
        id: `asst-${Date.now()}`,
        role: 'assistant',
        content: String(payload['assistant_reply'] ?? ''),
        created_at: new Date().toISOString(),
      };
      this.messages.update((prev) => [...prev, assistantMsg]);
    } else if (eventName === 'clarification') {
      const assistantMsg: ChatMessage = {
        id: `asst-${Date.now()}`,
        role: 'assistant',
        content: String(payload['assistant_reply'] ?? ''),
        clarifying_questions: (payload['clarifying_questions'] ??
          []) as ClarifyingQuestion[],
        created_at: new Date().toISOString(),
      };
      this.messages.update((prev) => [...prev, assistantMsg]);
    } else if (eventName === 'proposal') {
      const proposal = payload['proposal'] as ProposalReport;
      const assistantMsg: ChatMessage = {
        id: `asst-${Date.now()}`,
        role: 'assistant',
        content: String(payload['assistant_reply'] ?? proposal.executive_summary),
        created_at: new Date().toISOString(),
      };
      this.messages.update((prev) => [...prev, assistantMsg]);
      this.activeProposal.set(proposal);
      this.selectedOptionKey.set(proposal.recommended_option_key);
      if (this.mobileView() === 'chat') {
        this.hasUnreadProposal.set(true);
      }
      if (this.firebase.isAuthenticated()) {
        void this.firebase.saveProposalToCloud(proposal, false).catch(() => {});
      }
    } else if (eventName === 'error') {
      this.errorMessage.set(
        String(payload['message'] ?? 'Multi-agent pipeline failed.'),
      );
    }
  }

  async runSensitivity(
    proposalId: string,
    payload: SensitivityRequest,
  ): Promise<SensitivityResponse> {
    const headers = await this.authHeaders();
    return firstValueFrom(
      this.http.post<SensitivityResponse>(
        `${this.apiBase}/proposals/${proposalId}/sensitivity`,
        payload,
        { headers },
      ),
    );
  }

  // Admin RBAC endpoints
  async updateWorkspaceDefaults(
    payload: WorkspaceDefaults,
  ): Promise<WorkspaceDefaults> {
    const headers = await this.authHeaders();
    const res = await firstValueFrom(
      this.http.put<WorkspaceDefaults>(
        `${this.apiBase}/settings/defaults`,
        payload,
        { headers },
      ),
    );
    this.defaults.set(payload);
    this.theme.setCurrency(payload.default_currency);
    await this.firebase.saveWorkspaceDefaultsToCloud({
      defaultRegion: payload.default_region,
      defaultCurrency: payload.default_currency,
      defaultContingencyPercent: payload.default_contingency_percent,
      defaultStrategy: payload.default_strategy,
    });
    return res;
  }

  async getRateCards(region?: string): Promise<RateCardItem[]> {
    const headers = await this.authHeaders();
    const qs = region ? `?region=${encodeURIComponent(region)}` : '';
    return firstValueFrom(
      this.http.get<RateCardItem[]>(`${this.apiBase}/admin/rate-cards${qs}`, {
        headers,
      }),
    );
  }

  async updateRateCard(
    region: string,
    role: string,
    hourly_rate_usd: number,
  ): Promise<void> {
    const headers = await this.authHeaders();
    await firstValueFrom(
      this.http.put(
        `${this.apiBase}/admin/rate-cards`,
        { region, role, hourly_rate_usd },
        { headers },
      ),
    );
  }

  async getAdminUsers(): Promise<AdminUserItem[]> {
    const headers = await this.authHeaders();
    return firstValueFrom(
      this.http.get<AdminUserItem[]>(`${this.apiBase}/admin/users`, { headers }),
    );
  }

  async updateAdminUserRole(uid: string, role: RbacRole): Promise<void> {
    const headers = await this.authHeaders();
    await firstValueFrom(
      this.http.put(
        `${this.apiBase}/admin/users/${uid}/role`,
        { role },
        { headers },
      ),
    );
  }

  async getSecurityAuditLog(): Promise<AuditEventItem[]> {
    const headers = await this.authHeaders();
    return firstValueFrom(
      this.http.get<AuditEventItem[]>(`${this.apiBase}/admin/audit-log`, { headers }),
    );
  }

  getExportUrl(proposalId: string, format: 'pdf' | 'xlsx' | 'json'): string {
    return `${this.apiBase}/proposals/${proposalId}/export?format=${format}`;
  }

  async downloadExport(
    proposalId: string,
    format: 'pdf' | 'xlsx' | 'json',
  ): Promise<void> {
    this.errorMessage.set(null);
    const headers: Record<string, string> = {
      'X-Client-Session-Key': this.getOrCreateClientSessionKey(),
    };
    const token = await this.firebase.getIdToken();
    if (token) {
      headers['Authorization'] = `Bearer ${token}`;
    }
    const res = await fetch(this.getExportUrl(proposalId, format), { headers });
    if (!res.ok) {
      this.errorMessage.set(`Export failed (HTTP ${res.status}). Verify session ownership.`);
      return;
    }
    const blob = await res.blob();
    const disp = res.headers.get('content-disposition') ?? '';
    const match = /filename="?([^"]+)"?/i.exec(disp);
    const filename = match?.[1] ?? `scopepilot-proposal.${format}`;
    const url = URL.createObjectURL(blob);
    const a = document.createElement('a');
    a.href = url;
    a.download = filename;
    document.body.appendChild(a);
    a.click();
    a.remove();
    setTimeout(() => URL.revokeObjectURL(url), 1000);
  }

  async getDatasetSummary(
    verdict?: string,
    domain?: string,
    limit = 40,
  ): Promise<DatasetSummary> {
    const params = new URLSearchParams();
    params.set('limit', String(limit));
    if (verdict && verdict !== 'all') {
      params.set('verdict', verdict);
    }
    if (domain && domain !== 'all') {
      params.set('domain', domain);
    }
    return firstValueFrom(
      this.http.get<DatasetSummary>(`${this.apiBase}/dataset/summary?${params.toString()}`),
    );
  }

  async getDatasetCatalog(): Promise<DatasetCatalog> {
    return firstValueFrom(
      this.http.get<DatasetCatalog>(`${this.apiBase}/dataset/catalog`),
    );
  }

  async getEffortBenchmarks(
    source?: string,
    limit = 50,
  ): Promise<BenchmarkResponse<EffortBenchmarkSample>> {
    const params = new URLSearchParams();
    params.set('dataset', 'effort');
    params.set('limit', String(limit));
    if (source && source !== 'all') {
      params.set('source', source);
    }
    return firstValueFrom(
      this.http.get<BenchmarkResponse<EffortBenchmarkSample>>(
        `${this.apiBase}/dataset/benchmarks?${params.toString()}`,
      ),
    );
  }

  async getRequirementBenchmarks(
    category?: string,
    limit = 50,
  ): Promise<BenchmarkResponse<RequirementBenchmarkSample>> {
    const params = new URLSearchParams();
    params.set('dataset', 'requirements');
    params.set('limit', String(limit));
    if (category && category !== 'all') {
      params.set('category', category);
    }
    return firstValueFrom(
      this.http.get<BenchmarkResponse<RequirementBenchmarkSample>>(
        `${this.apiBase}/dataset/benchmarks?${params.toString()}`,
      ),
    );
  }

  async getRiskBenchmarks(
    source?: string,
    limit = 60,
  ): Promise<BenchmarkResponse<RiskBenchmarkSample>> {
    const params = new URLSearchParams();
    params.set('dataset', 'risk');
    params.set('limit', String(limit));
    if (source && source !== 'all') {
      params.set('source', source);
    }
    return firstValueFrom(
      this.http.get<BenchmarkResponse<RiskBenchmarkSample>>(
        `${this.apiBase}/dataset/benchmarks?${params.toString()}`,
      ),
    );
  }

  async getRateBenchmarks(
    region?: string,
    limit = 100,
  ): Promise<BenchmarkResponse<RateBenchmarkSample>> {
    const params = new URLSearchParams();
    params.set('dataset', 'rates');
    params.set('limit', String(limit));
    if (region && region !== 'all') {
      params.set('region', region);
    }
    return firstValueFrom(
      this.http.get<BenchmarkResponse<RateBenchmarkSample>>(
        `${this.apiBase}/dataset/benchmarks?${params.toString()}`,
      ),
    );
  }

  getDatasetDownloadUrl(
    format: 'csv' | 'jsonl',
    dataset:
      | 'feasibility'
      | 'effort'
      | 'risk'
      | 'requirements'
      | 'kaggle_requirements'
      | 'rates'
      | 'kaggle_salaries' = 'feasibility',
  ): string {
    return `${this.apiBase}/dataset/download?dataset=${dataset}&format=${format}`;
  }
}
