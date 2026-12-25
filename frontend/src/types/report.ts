export type ReportStatus = 'generating' | 'ready' | 'failed';

export type ReportType = 'template' | 'custom';

export interface ReportListItem {
  id: number;
  report_type: ReportType;
  user_prompt: string | null;
  status: ReportStatus;
  created_at: string;
}

export interface ReportTrackingItem extends ReportListItem {
  building_id: number;
}

export interface ReportEvidenceItem {
  section: string;
  index: number;
  keys: string[];
}

export interface TemplateReportResult {
  summary_3lines: string[];
  living_view: string;
  investment_view: string;
  risks: string[];
  evidence: ReportEvidenceItem[];
}

export interface CustomReportResult {
  title: string;
  answer: string;
  evidence: ReportEvidenceItem[];
  limitations: string[];
}

export interface ReportDataAsOf {
  satellite_period: string | null;
  trade_synced_at: string | null;
  crime_data_period: string | null;
  trades_from_ym: string | null;
  trades_to_ym: string | null;
  building_source_date: string | null;
}

interface ReportDetailCommon {
  report_id: number;
  building_id: number;
  radius_m: number;
  report_type: ReportType;
  user_prompt: string | null;
  created_at: string;
}

interface ReportDetailGenerating extends ReportDetailCommon {
  status: 'generating';
}

interface ReportDetailFailed extends ReportDetailCommon {
  status: 'failed';
  error: string;
}

interface ReportDetailReadyTemplate extends ReportDetailCommon {
  status: 'ready';
  report_type: 'template';
  model: string;
  template_version: string | null;
  data_as_of: ReportDataAsOf;
  result: TemplateReportResult;
}

interface ReportDetailReadyCustom extends ReportDetailCommon {
  status: 'ready';
  report_type: 'custom';
  model: string;
  prompt_version: string | null;
  data_as_of: ReportDataAsOf;
  result: CustomReportResult;
}

export type ReportDetail =
  | ReportDetailGenerating
  | ReportDetailFailed
  | ReportDetailReadyTemplate
  | ReportDetailReadyCustom;

export interface CreateReportInput {
  radius_m: number;
  report_type: ReportType;
  prompt?: string;
}
