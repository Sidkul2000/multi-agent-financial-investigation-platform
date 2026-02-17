/**
 * API Client for Financial Investigation Platform.
 *
 * Provides typed API calls to the backend.
 */

import axios, { AxiosInstance } from 'axios';

// Types
export interface Investigation {
  investigation_id: string;
  account_id: string;
  transaction_ids: string[];
  trigger_reason: string;
  status: string;
  created_at: string;
  updated_at?: string;
  completed_at?: string;
  risk_level?: string;
  risk_score?: number;
}

export interface InvestigationDetail extends Investigation {
  triage_decision?: string;
  triage_priority?: string;
  suspicious_patterns?: Array<{
    pattern_type: string;
    description: string;
    severity: string;
  }>;
  policy_violations?: Array<{
    violation_type: string;
    description: string;
    severity: string;
    policy_citation: string;
  }>;
  guardrail_passed?: boolean;
  guardrail_checks?: Array<{
    check_name: string;
    passed: boolean;
    severity: string;
    message: string;
    details?: any;
  }>;
  confidence_score?: number;
  evidence_quality?: string;
  investigation_type?: string;
  total_tokens?: number;
  total_cost?: number;
  final_report?: {
    summary: any;
    findings: any;
    risk_assessment: any;
    recommendations: string[];
    next_steps: string[];
    conclusion: string;
  };
  error_message?: string;
  compliance_action?: {
    action_type: string;
    notes: string;
    officer_name: string;
    recorded_at: string;
  } | null;
  // Agent execution details for workflow viewer
  agent_history?: Array<{
    agent: string;
    action: string;
    timestamp: string;
    details?: any;
    status?: string;
  }>;
  llm_calls?: Array<{
    agent: string;
    prompt: string;
    response: string;
    tokens?: number;
    latency_ms?: number;
    timestamp: string;
  }>;
  tool_calls?: Array<{
    agent: string;
    tool: string;
    arguments: any;
    result: any;
    timestamp: string;
  }>;
  rag_retrievals?: Array<{
    agent: string;
    type: 'database' | 'vector_store';
    label: string;
    queries?: string[];
    items: Array<{
      source?: string;
      label?: string;
      summary?: string;
      citation?: string;
      relevance?: number;
      snippet?: string;
    }>;
  }>;
}

export interface CreateInvestigationRequest {
  account_id: string;
  transaction_ids: string[];
  trigger_reason: string;
  investigation_type?: string;
}

export interface ComplianceActionRequest {
  action_type: 'file_sar' | 'freeze_account' | 'close_no_action' | 'escalate' | 'request_info';
  notes?: string;
  officer_name: string;
}

export interface InvestigationListResponse {
  investigations: Investigation[];
  total: number;
  page: number;
  page_size: number;
}

// API Client
export class APIClient {
  private client: AxiosInstance;

  constructor(baseURL: string = 'http://localhost:8000') {
    this.client = axios.create({
      baseURL,
      headers: {
        'Content-Type': 'application/json',
      },
      timeout: 30000,
    });
  }

  /**
   * Create new investigation.
   */
  async createInvestigation(
    request: CreateInvestigationRequest
  ): Promise<Investigation> {
    const response = await this.client.post<Investigation>(
      '/api/v1/investigations',
      request
    );
    return response.data;
  }

  /**
   * List investigations with filters.
   */
  async listInvestigations(params?: {
    status?: string;
    risk_level?: string;
    page?: number;
    page_size?: number;
  }): Promise<InvestigationListResponse> {
    const response = await this.client.get<InvestigationListResponse>(
      '/api/v1/investigations',
      { params }
    );
    return response.data;
  }

  /**
   * Get investigation by ID.
   */
  async getInvestigation(investigationId: string): Promise<InvestigationDetail> {
    const response = await this.client.get<InvestigationDetail>(
      `/api/v1/investigations/${investigationId}`
    );
    return response.data;
  }

  /**
   * Get investigation trace.
   */
  async getInvestigationTrace(investigationId: string): Promise<any> {
    const response = await this.client.get(
      `/api/v1/investigations/${investigationId}/trace`
    );
    return response.data;
  }

  /**
   * Record a compliance action for a completed investigation.
   */
  async recordComplianceAction(
    investigationId: string,
    request: ComplianceActionRequest
  ): Promise<InvestigationDetail> {
    const response = await this.client.post<InvestigationDetail>(
      `/api/v1/investigations/${investigationId}/actions`,
      request
    );
    return response.data;
  }

  /**
   * Delete investigation.
   */
  async deleteInvestigation(investigationId: string): Promise<void> {
    await this.client.delete(`/api/v1/investigations/${investigationId}`);
  }

  /**
   * Health check.
   */
  async healthCheck(): Promise<{ status: string }> {
    const response = await this.client.get('/api/v1/health');
    return response.data;
  }
}

// Singleton instance
export const apiClient = new APIClient();
