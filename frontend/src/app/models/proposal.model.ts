export type ComplexityLevel = 'Low' | 'Medium' | 'High';
export type OptionKey = 'mvp' | 'balanced' | 'enterprise';
export type FeasibilityVerdict = 'Go' | 'Conditional Go' | 'No-Go';
export type PillarName =
  | 'Financial'
  | 'Technical'
  | 'Operational'
  | 'Schedule'
  | 'Legal & Compliance';

export interface ClarifyingQuestion {
  id: string;
  dimension:
    | 'domain'
    | 'users_scale'
    | 'platforms'
    | 'integrations'
    | 'budget_timeline'
    | 'region_compliance';
  question: string;
  why_it_matters: string;
  quick_replies: string[];
}

export interface DiscoveryContext {
  project_title: string;
  raw_idea: string;
  domain: string;
  complexity: ComplexityLevel;
  target_users: string;
  estimated_monthly_users: number;
  platforms: string[];
  integrations: string[];
  timeline_priority: string;
  budget_envelope_usd: number | null;
  region: string;
  compliance_requirements: string[];
  expected_annual_benefit_usd: number;
  captured_dimensions: string[];
  missing_dimensions: string[];
}

export interface AgentTraceEvent {
  agent: string;
  status: 'started' | 'tool_call' | 'completed' | 'retrying' | 'warning' | 'error';
  message: string;
  detail: Record<string, unknown>;
  duration_ms?: number | null;
  timestamp: string;
}

export interface BlueprintMatch {
  blueprint_id: string;
  title: string;
  domain: string;
  complexity: ComplexityLevel;
  region: string;
  relevance_score: number;
  typical_duration_weeks: number;
  typical_budget_usd: number;
  key_architecture: string[];
  lessons_learned: string;
}

export interface RoleEstimate {
  role: string;
  region: string;
  hourly_rate_usd: number;
  hours: number;
  subtotal_usd: number;
}

export interface CloudCostEstimate {
  tier_name: string;
  provider: string;
  compute_monthly_usd: number;
  database_monthly_usd: number;
  storage_network_monthly_usd: number;
  observability_security_monthly_usd: number;
  total_monthly_opex_usd: number;
  annual_opex_usd: number;
  sizing_notes: string;
}

export interface BudgetBreakdown {
  option_key: OptionKey;
  region: string;
  roles: RoleEstimate[];
  engineering_capex_usd: number;
  contingency_percent: number;
  contingency_usd: number;
  total_capex_usd: number;
  cloud_opex: CloudCostEstimate;
  support_maintenance_monthly_usd: number;
  total_monthly_opex_usd: number;
  three_year_tco_usd: number;
}

export interface DeliveryOption {
  option_key: OptionKey;
  name: string;
  tagline: string;
  recommended: boolean;
  timeline_weeks: number;
  team_size: number;
  scope_highlights: string[];
  architecture_summary: string;
  tradeoffs: string[];
  budget: BudgetBreakdown;
}

export interface BuildVsBuyOption {
  strategy: 'Build' | 'Buy' | 'Hybrid';
  summary: string;
  pros: string[];
  cons: string[];
  estimated_3yr_cost_usd: number;
  time_to_value_weeks: number;
  best_when: string;
}

export interface BuildVsBuyComparison {
  recommended_strategy: 'Build' | 'Buy' | 'Hybrid';
  rationale: string;
  options: BuildVsBuyOption[];
}

export interface PaybackPoint {
  month: number;
  cumulative_cost_usd: number;
  cumulative_benefit_usd: number;
  net_cumulative_value_usd: number;
}

export interface FinancialMetrics {
  capex_usd: number;
  monthly_opex_usd: number;
  annual_opex_usd: number;
  expected_annual_benefit_usd: number;
  three_year_tco_usd: number;
  three_year_gross_benefit_usd: number;
  net_three_year_value_usd: number;
  roi_percent: number;
  payback_months: number | null;
  npv_usd: number;
  irr_approx_percent: number;
  cashflow_curve: PaybackPoint[];
}

export interface SensitivityScenario {
  scenario_name: string;
  cost_overrun_percent: number;
  launch_delay_months: number;
  benefit_variance_percent: number;
  adjusted_capex_usd: number;
  adjusted_three_year_tco_usd: number;
  adjusted_net_three_year_value_usd: number;
  adjusted_roi_percent: number;
  adjusted_payback_months: number | null;
  verdict_impact: string;
}

export interface FeasibilityPillar {
  pillar: PillarName;
  score: number;
  weight: number;
  weighted_score: number;
  status: 'Strong' | 'Moderate' | 'At Risk';
  summary: string;
  key_factors: string[];
  mitigation_focus: string;
}

export interface FeasibilityStudy {
  overall_score: number;
  verdict: FeasibilityVerdict;
  verdict_justification: string;
  conditions_for_success: string[];
  pillars: FeasibilityPillar[];
}

export interface TimelinePhase {
  phase_number: number;
  name: string;
  duration_weeks: number;
  start_week: number;
  end_week: number;
  deliverables: string[];
  exit_criteria: string;
  critical_path_risk: string;
}

export interface QuickWin {
  title: string;
  timeframe_weeks: number;
  estimated_cost_usd: number;
  expected_impact: string;
  owner: string;
}

export interface CostOptimization {
  title: string;
  estimated_savings_usd: number;
  savings_percent_of_capex: number;
  approach: string;
  tradeoff_note: string;
}

export interface GapItem {
  category: string;
  title: string;
  severity: 'Critical' | 'High' | 'Medium';
  why_missing_hurts: string;
  recommended_action: string;
}

export interface RiskItem {
  id: string;
  category: string;
  risk: string;
  likelihood: 'Low' | 'Medium' | 'High';
  impact: 'Low' | 'Medium' | 'High';
  severity: 'Low' | 'Medium' | 'High' | 'Critical';
  mitigation: string;
  owner: string;
}

export interface AssumptionItem {
  id: string;
  area: string;
  assumption: string;
  validation_step: string;
}

export interface ProposalReport {
  proposal_id: string;
  session_id: string;
  created_at: string;
  project_title: string;
  executive_summary: string;
  discovery_context: DiscoveryContext;
  recommended_option_key: OptionKey;
  delivery_options: DeliveryOption[];
  build_vs_buy: BuildVsBuyComparison;
  feasibility: FeasibilityStudy;
  financials: FinancialMetrics;
  sensitivity_scenarios: SensitivityScenario[];
  roadmap: TimelinePhase[];
  quick_wins: QuickWin[];
  cost_optimizations: CostOptimization[];
  gap_analysis: GapItem[];
  assumptions: AssumptionItem[];
  risks: RiskItem[];
  reference_blueprints: BlueprintMatch[];
  critic_notes: string[];
  critic_retries: number;
  llm_provider_used: string;
}

export interface ChatMessage {
  id: string;
  role: 'user' | 'assistant' | 'system';
  content: string;
  clarifying_questions?: ClarifyingQuestion[];
  created_at: string;
}

export interface SessionSummary {
  id: string;
  title: string;
  status: string;
  domain?: string | null;
  latest_proposal_id?: string | null;
  created_at: string;
  updated_at: string;
}

export interface SessionDetail {
  id: string;
  title: string;
  status: string;
  discovery_context: Record<string, unknown>;
  messages: ChatMessage[];
  latest_proposal: ProposalReport | null;
  created_at: string;
  updated_at: string;
}

export interface SensitivityRequest {
  cost_overrun_percent: number;
  launch_delay_months: number;
  benefit_variance_percent: number;
  option_key?: OptionKey;
}

export interface SensitivityResponse {
  proposal_id: string;
  option_key: OptionKey;
  custom_scenario: SensitivityScenario;
  standard_scenarios: SensitivityScenario[];
  updated_cashflow_curve: PaybackPoint[];
}

export interface ComponentHealth {
  name: string;
  status: 'healthy' | 'degraded' | 'unavailable';
  detail: string;
}

export interface HealthResponse {
  status: 'healthy' | 'degraded';
  demo_mode: boolean;
  llm_provider: string;
  embedding_provider: string;
  components: ComponentHealth[];
  timestamp: string;
}
