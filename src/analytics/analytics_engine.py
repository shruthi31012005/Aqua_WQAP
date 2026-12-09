# src/analytics/analytics_engine.py
import os
import json
import numpy as np
import pandas as pd

from src.analytics.statistics_analyzer import analyze_statistics, clean_numeric
from src.analytics.insights_generator import generate_insights
from src.analytics.distribution_analyzer import analyze_distributions
from src.analytics.trend_analyzer import analyze_trends
from src.analytics.compliance_analyzer import analyze_compliance
from src.analytics.correlation_analyzer import analyze_correlations
from src.analytics.parameter_rankings_analyzer import generate_parameter_rankings
from src.analytics.executive_summary_generator import generate_executive_summary
from src.database.database_manager import log_analytics_run

def run_analytics(excel_path=None, config_path=None, output_dir=None, chart_dir=None):
    """
    Main orchestrator for AquaWQAP Analytics.
    Runs statistics, insights, distributions, trends, compliance, correlations,
    parameter rankings, and executive summaries.
    Writes outputs/analytics/dashboard_summary.json and logs the run to SQLite.
    """
    # 1. Resolve paths
    base_dir = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
    
    if not excel_path:
        excel_path = os.path.join(base_dir, "reports", "master_reports", "MasterWaterQualityReport.xlsx")
    if not config_path:
        config_path = os.path.join(base_dir, "configs", "analytics_config.json")
    if not output_dir:
        output_dir = os.path.join(base_dir, "outputs", "analytics")
    if not chart_dir:
        chart_dir = os.path.join(output_dir, "charts")
        
    print(f"\n[ANALYTICS] Triggering analytics pipeline...")
    print(f"  Source Excel: {excel_path}")
    print(f"  Config File: {config_path}")
    print(f"  Output Dir: {output_dir}")
    
    # 2. Check source data
    if not os.path.exists(excel_path):
        # Check alternative reports directory
        alt_path = os.path.join(base_dir, "reports", "MasterWaterQualityReport.xlsx")
        if os.path.exists(alt_path):
            excel_path = alt_path
        else:
            print(f"[ERROR] Analytics aborted: Master report Excel not found at {excel_path}")
            log_analytics_run(0, 0.0, "[]", "FAILED: Master Excel not found")
            return False
            
    # 3. Load Excel Data
    try:
        # Load the PowerBI_Data sheet as it is flat and contains unmerged rows
        xls = pd.ExcelFile(excel_path)
        sheet_to_load = "PowerBI_Data" if "PowerBI_Data" in xls.sheet_names else xls.sheet_names[0]
        df = pd.read_excel(excel_path, sheet_name=sheet_to_load)
        print(f"[ANALYTICS] Successfully loaded sheet '{sheet_to_load}' with {len(df)} records.")
    except Exception as e:
        print(f"[ERROR] Analytics aborted: Failed to read Excel file: {e}")
        log_analytics_run(0, 0.0, "[]", f"FAILED: Read Excel error: {str(e)}")
        return False
        
    if df.empty:
        print("[WARNING] Analytics aborted: Dataset is empty.")
        log_analytics_run(0, 0.0, "[]", "FAILED: Empty dataset")
        return False
        
    # 4. Load configuration
    if os.path.exists(config_path):
        try:
            with open(config_path, "r", encoding="utf-8") as f:
                config = json.load(f)
        except Exception as e:
            print(f"[WARNING] Config load failed: {e}. Using default fallback config.")
            config = {}
    else:
        print(f"[WARNING] Config file not found at {config_path}. Using empty fallback config.")
        config = {}
        
    # Standardize columns to lower case map
    df_cols_lower = {col.lower().replace("_", " ").strip(): col for col in df.columns}
    
    # Helpers for dashboard calculations
    def get_avg_and_max(param_name):
        from src.analytics.statistics_analyzer import resolve_column
        col_name = resolve_column(param_name, df_cols_lower)
        if col_name:
            series = df[col_name].apply(clean_numeric).dropna()
            if not series.empty:
                return round(float(series.mean()), 2), round(float(series.max()), 2)
        return None, None

    total_samples = len(df)
    avg_ph, _ = get_avg_and_max("ph")
    avg_tds, highest_tds = get_avg_and_max("total dissolved solids")
    avg_hardness, highest_hardness = get_avg_and_max("total hardness")
    
    # 5. Run Modules
    stats_df = None
    if config.get("enable_statistics", True):
        print("[ANALYTICS] Running Statistics Analyzer...")
        stats_df = analyze_statistics(df, config, output_dir)
        
    insights_json = None
    if config.get("enable_insights", True):
        print("[ANALYTICS] Running Insights Generator...")
        insights_json = generate_insights(df, config, output_dir)
        
    dist_summary = None
    if config.get("enable_statistics", True):
        print("[ANALYTICS] Running Distribution & Outlier Analyzer...")
        dist_summary = analyze_distributions(df, config, output_dir, chart_dir)
        
    trend_json = None
    if config.get("enable_trends", True):
        print("[ANALYTICS] Running Trend Analyzer...")
        trend_json = analyze_trends(df, config, output_dir, chart_dir)
        
    compliance_json = None
    if config.get("enable_compliance", True):
        print("[ANALYTICS] Running Compliance Analyzer...")
        compliance_json = analyze_compliance(df, config, output_dir, chart_dir)
        
    correlation_json = None
    if config.get("enable_correlation", True):
        print("[ANALYTICS] Running Correlation Analyzer...")
        correlation_json = analyze_correlations(df, config, output_dir, chart_dir)
        
    if config.get("enable_parameter_rankings", True):
        print("[ANALYTICS] Running Parameter Rankings Analyzer...")
        generate_parameter_rankings(df, config, output_dir)
        
    # 5b. Run Advanced Water Quality Assessor & Decision Support Engine
    print("[ANALYTICS] Running Advanced Water Quality Assessor & Decision Support Engine...")
    assessment_json = None
    try:
        from src.analytics.water_quality_assessor import run_quality_assessment
        assessment_json = run_quality_assessment(df, config, output_dir)
    except Exception as e:
        print(f"[ERROR] Advanced Water Quality Assessor failed: {e}")
        import traceback
        traceback.print_exc()

    # 6. Run Executive Summary Generator
    # Format and pass correct objects
    distribution_summary_dict = {}
    if dist_summary:
        for item in dist_summary:
            distribution_summary_dict[item["parameter"]] = {
                "skewness": item["skewness"],
                "shape": item["skewness_classification"],
                "iqr_outliers": item["iqr_outliers_count"],
                "z_outliers": item["z_outliers_count"]
            }
            
    trend_rows = []
    if trend_json and "parameters" in trend_json:
        for param, metrics in trend_json["parameters"].items():
            mom_changes = metrics.get("mom_changes", [0.0])
            avg_mom = float(np.mean(mom_changes[1:])) if len(mom_changes) > 1 else 0.0
            trend_rows.append({
                "Parameter": param,
                "Trend Direction": metrics.get("direction", "Stable"),
                "Average MoM Change": avg_mom
            })
    trend_df = pd.DataFrame(trend_rows)
    
    print("[ANALYTICS] Compiling Executive Report (PDF/TXT/JSON)...")
    generate_executive_summary(
        df=df,
        config=config,
        stats_df=stats_df,
        compliance_json=compliance_json,
        insights_json=insights_json,
        distribution_summary=distribution_summary_dict,
        trend_df=trend_df,
        correlation_json=correlation_json,
        output_dir=output_dir,
        chart_dir=chart_dir
    )
    
    # 7. Compile dashboard_summary.json
    compliance_pct = compliance_json.get("overall_compliance_rate_pct", 100.0) if compliance_json else 100.0
    avg_health_score = insights_json.get("average_health_score", 100.0) if insights_json else 100.0
    
    # Identify most violated parameter & count violations
    most_violated = "None"
    total_violations = 0
    if compliance_json:
        max_v = 0
        for p in compliance_json.get("parameter_compliance", []):
            violations_count = p.get("Acceptable Violations", 0)
            total_violations += violations_count
            if violations_count > max_v:
                max_v = violations_count
                most_violated = p.get("Parameter", "None")

    dashboard_summary = {
        "analytics_version": "1.1.0",
        "generated_at": pd.Timestamp.now().strftime("%Y-%m-%d %H:%M:%S"),
        "records_processed": total_samples,
        "total_reports": total_samples,
        "avg_ph": avg_ph if avg_ph is not None else 7.0,
        "avg_tds": avg_tds if avg_tds is not None else 0.0,
        "avg_hardness": avg_hardness if avg_hardness is not None else 0.0,
        "overall_compliance_pct": compliance_pct,
        "most_violated_param": most_violated,
        "total_violations": total_violations,
        "highest_tds": highest_tds if highest_tds is not None else 0.0,
        "highest_hardness": highest_hardness if highest_hardness is not None else 0.0,
        "avg_health_score": avg_health_score
    }

    # Merge assessor metrics if available
    if assessment_json:
        kpis = assessment_json.get("kpis", {})
        dashboard_summary.update({
            "safe_samples_count": kpis.get("safe_count", 0),
            "needs_monitoring_count": kpis.get("monitoring_count", 0),
            "unsafe_samples_count": kpis.get("unsafe_count", 0),
            "most_common_issue": kpis.get("most_common_issue", "None"),
            "most_common_issue_samples": kpis.get("most_common_issue_samples", 0),
            "primary_assessment_type": kpis.get("primary_assessment_type", "Drinking Water Screening"),
            "water_quality_story": assessment_json.get("water_quality_story", ""),
            "safest_samples": assessment_json.get("safest_samples", []),
            "highest_risk_samples": assessment_json.get("highest_risk_samples", []),
            "parameter_violations_impact": assessment_json.get("parameter_violations_impact", []),
            "critical_alerts": assessment_json.get("critical_alerts", [])
        })

        # Append new observations to insights
        if insights_json:
            insights_json["observations"].append({
                "parameter": "Water Quality Story",
                "insight": assessment_json.get("water_quality_story", ""),
                "type": "success" if kpis.get("safe_percentage", 100.0) >= 80.0 else "warning"
            })
            for alert in assessment_json.get("critical_alerts", []):
                insights_json["observations"].append({
                    "parameter": f"Alert: {alert['sample_id']}",
                    "insight": f"Sample {alert['sample_id']} has a critical Health Score of {alert['health_score']}/100 and is classified as UNSAFE. Cause: {alert['root_cause']}",
                    "type": "danger"
                })
            
            # Re-save insights JSON
            try:
                insights_json_path = os.path.join(output_dir, "insights_report.json")
                with open(insights_json_path, "w", encoding="utf-8") as f:
                    json.dump(insights_json, f, indent=4)
            except Exception as ie:
                print(f"[WARNING] Failed to re-save insights JSON: {ie}")
    
    summary_path = os.path.join(output_dir, "dashboard_summary.json")
    with open(summary_path, "w", encoding="utf-8") as f:
        json.dump(dashboard_summary, f, indent=4)
    print(f"[OK] Saved dashboard cache summary -> {summary_path}")
    
    # 8. Log run history to SQLite
    generated_files = [
        "statistical_summary.xlsx",
        "statistical_summary.json",
        "insights_report.txt",
        "insights_report.json",
        "distribution_summary.txt",
        "distribution_summary.json",
        "trend_analysis.xlsx",
        "trend_analysis.json",
        "compliance_report.xlsx",
        "compliance_report.json",
        "correlation_analysis.xlsx",
        "parameter_rankings.xlsx",
        "executive_summary.txt",
        "executive_summary.json",
        "executive_summary.pdf",
        "sample_quality_scores.xlsx",
        "water_quality_assessment.xlsx",
        "water_quality_assessment.json",
        "water_quality_assessment.pdf"
    ]
    log_analytics_run(
        records_processed=total_samples,
        compliance_score=compliance_pct,
        generated_files=json.dumps(generated_files),
        status="SUCCESS"
    )
    print(f"[ANALYTICS] Pipeline executed successfully and logged to SQLite db.")
    return True

if __name__ == "__main__":
    run_analytics()
