import { HttpClient } from '@angular/common/http';
import { Injectable, inject, signal } from '@angular/core';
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

@Injectable({ providedIn: 'root' })
export class ApiService {
  private readonly http = inject(HttpClient);
  private readonly apiBase = '/api';

  readonly sessionId = signal<string | null>(null);
  readonly messages = signal<ChatMessage[]>([]);
  readonly traceEvents = signal<AgentTraceEvent[]>([]);
  readonly activeProposal = signal<ProposalReport | null>(null);
  readonly selectedOptionKey = signal<OptionKey>('balanced');
  readonly isStreaming = signal<boolean>(false);
  readonly errorMessage = signal<string | null>(null);
  readonly health = signal<HealthResponse | null>(null);
  readonly sessions = signal<SessionSummary[]>([]);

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

  async loadSessions(): Promise<void> {
    try {
      const list = await firstValueFrom(
        this.http.get<SessionSummary[]>(`${this.apiBase}/sessions`),
      );
      this.sessions.set(list);
    } catch {
      // Non-fatal during initial boot
    }
  }

  async selectSession(id: string): Promise<void> {
    this.errorMessage.set(null);
    try {
      const detail = await firstValueFrom(
        this.http.get<SessionDetail>(`${this.apiBase}/sessions/${id}`),
      );
      this.sessionId.set(detail.id);
      this.messages.set(detail.messages);
      this.activeProposal.set(detail.latest_proposal);
      this.traceEvents.set([]);
      if (detail.latest_proposal) {
        this.selectedOptionKey.set(detail.latest_proposal.recommended_option_key);
      }
    } catch (err) {
      this.errorMessage.set(
        err instanceof Error ? err.message : 'Unable to load session.',
      );
    }
  }

  startNewSession(): void {
    this.sessionId.set(null);
    this.messages.set([]);
    this.traceEvents.set([]);
    this.activeProposal.set(null);
    this.selectedOptionKey.set('balanced');
    this.errorMessage.set(null);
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

    try {
      const response = await fetch(`${this.apiBase}/chat`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          session_id: this.sessionId(),
          message: trimmed,
          force_generate: forceGenerate,
          region_override: regionOverride ?? null,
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
    return firstValueFrom(
      this.http.post<SensitivityResponse>(
        `${this.apiBase}/proposals/${proposalId}/sensitivity`,
        payload,
      ),
    );
  }

  getExportUrl(proposalId: string, format: 'pdf' | 'xlsx' | 'json'): string {
    return `${this.apiBase}/proposals/${proposalId}/export?format=${format}`;
  }
}
