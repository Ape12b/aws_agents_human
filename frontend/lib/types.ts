export type ProjectStatus =
  | "draft"
  | "needs_information"
  | "ready_for_review"
  | "approved"
  | "released"
  | "in_production"
  | "blocked"
  | "complete";

export interface MissingField {
  field: string;
  question: string;
  severity: "required" | "recommended";
  reason: string;
}

export interface ProvenanceRecord {
  field: string;
  source: "provided" | "calculated" | "suggested" | "missing" | "human_approved";
  explanation: string;
}

export interface Project {
  id: string;
  name: string;
  customer?: string;
  source_summary: string;
  status: ProjectStatus;
  workflow_stage: "sheet" | "gauged";
  material_conflicts: Record<string, string>;
  material_approvals: Record<string, string>;
  gauging_issues: Record<string, string>;
  stock_research: Record<string, Array<{ title: string; url?: string; snippet?: string; status: string }>>;
  archived_at?: string | null;
  version: number;
  updated_at: string;
  specification: Record<string, string | number | boolean | string[] | null>;
  sign_items: Array<Record<string, string | number | boolean | string[] | null>>;
  provenance: ProvenanceRecord[];
  missing_fields: MissingField[];
  plan: {
    sheet_calculation?: {
      material_id: string;
      stock_width_in: number;
      stock_height_in: number;
      part_width_in: number | null;
      part_height_in: number | null;
      quantity: number;
      parts_per_sheet: number;
      sheets_required: number;
      material_utilization_pct: number;
      waste_pct: number;
      selected_orientation: string;
      algorithm: "rectangular_grid_v1" | "genetic_guillotine_v1";
      largest_continuous_offcut_sq_in?: number;
      placements: Array<{
        part_index: number;
        sheet_id: number;
        x_in: number;
        y_in: number;
        width_in: number;
        height_in: number;
        rotated: boolean;
        line_item_id?: string;
        line_item_part_number?: number;
      }>;
    };
    sheet_calculations: Array<NonNullable<Project["plan"]["sheet_calculation"]>>;
    linear_calculations: Array<{
      sku: string;
      required_length_ft: number;
      stock_length_ft: number;
      pieces_required: number;
      purchased_length_ft: number;
      waste_length_ft: number;
      waste_pct: number;
    }>;
    bom: Array<{
      sku: string;
      description: string;
      quantity: number;
      unit: string;
      source: string;
      notes: string[];
    }>;
    mounting_options: Array<{
      id: string;
      name: string;
      rationale: string;
      warnings: string[];
      requires_human_approval: boolean;
    }>;
    routing: Array<{
      sequence: number;
      operation: string;
      department: string;
      source: string;
    }>;
    inventory_issues: Array<{
      sku: string;
      required: number;
      available: number;
      shortage: number;
      unit: string;
      message: string;
    }>;
    production_assessment?: {
      accepted: boolean;
      estimated_days?: number;
      expected_completion_date?: string;
      risk: "low" | "medium" | "high";
      issues: string[];
      actions: string[];
      method: "transparent_rules_v1";
    };
  };
  audit_events: Array<{
    event: string;
    actor_type: string;
    actor_id: string;
    timestamp: string;
    details: Record<string, unknown>;
  }>;
}


export interface MaterialOption {
  id: string;
  description: string;
  material: string;
  thickness_in: number;
  stock_sizes: Array<{width_in: number; height_in: number; label: string}>;
  stock_note: string;
}
