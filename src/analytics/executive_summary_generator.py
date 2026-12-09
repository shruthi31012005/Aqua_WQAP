# src/analytics/executive_summary_generator.py
import os
import json
import numpy as np
import pandas as pd
import matplotlib.pyplot as plt
from matplotlib.backends.backend_pdf import PdfPages
import matplotlib.image as mpimg

def generate_executive_summary(df, config, stats_df, compliance_json, insights_json, distribution_summary, trend_df, correlation_json, output_dir, chart_dir):
    """
    Generates text, JSON, and PDF executive reports from water quality analytics.
    Uses matplotlib as a robust and visually consistent engine to compile the PDF report.
    """
    os.makedirs(output_dir, exist_ok=True)
    
    total_samples = len(df)
    avg_health_score = insights_json.get("average_health_score", 100.0)
    compliance_pct = compliance_json.get("overall_compliance_rate_pct", 100.0)
    total_violations = sum(p["Acceptable Violations"] for p in compliance_json.get("parameter_compliance", []))
    
    # Identify most violated parameter
    most_violated = "None"
    max_v = 0
    for p in compliance_json.get("parameter_compliance", []):
        if p["Acceptable Violations"] > max_v:
            max_v = p["Acceptable Violations"]
            most_violated = p["Parameter"]

    # 1. Generate TXT Summary
    txt_path = os.path.join(output_dir, "executive_summary.txt")
    txt_lines = []
    txt_lines.append("==========================================================================")
    txt_lines.append("                 AQUA WQAP WATER QUALITY EXECUTIVE SUMMARY                ")
    txt_lines.append("==========================================================================")
    txt_lines.append(f"Generated At: {pd.Timestamp.now().strftime('%Y-%m-%d %H:%M:%S')}")
    txt_lines.append(f"Total Samples Evaluated: {total_samples}")
    txt_lines.append(f"Overall Compliance Rate: {compliance_pct}%")
    txt_lines.append(f"Average Water Quality Health Score: {avg_health_score} / 100")
    txt_lines.append(f"Total Limit Violations: {total_violations} (Most Violated: {most_violated})")
    txt_lines.append("--------------------------------------------------------------------------")
    txt_lines.append("\nKEY INSIGHTS & OBSERVATIONS:")
    for obs in insights_json.get("observations", []):
        txt_lines.append(f"• [{obs['type'].upper()}] {obs['insight']}")
        
    txt_lines.append("\nPARAMETER VIOLATION DETAILS:")
    for p in compliance_json.get("parameter_compliance", []):
        txt_lines.append(f"• {p['Parameter']}: {p['Acceptable Violations']} violations out of {p['Tested Samples']} tests (Compliance: {100.0 - p['Acceptable Violation %']}%)")
        
    txt_lines.append("\nDISTRIBUTION & OUTLIERS DETECTED:")
    for param, details in distribution_summary.items():
        outlier_text = f"Outliers: {details.get('iqr_outliers', 0)} (IQR) / {details.get('z_outliers', 0)} (Z-score)"
        txt_lines.append(f"• {param}: Skewness = {details.get('skewness', 0.0):.2f} ({details.get('shape', 'Symmetric')}). {outlier_text}")

    txt_lines.append("\nSIGNIFICANT CORRELATION RELATIONSHIPS:")
    rels = correlation_json.get("relationships", []) if correlation_json else []
    if rels:
        for r in rels:
            txt_lines.append(f"• {r['Parameter 1']} & {r['Parameter 2']}: r = {r['Correlation (r)']:.2f} ({r['Relationship']})")
    else:
        txt_lines.append("• No strong or moderate correlations detected between parameters.")

    with open(txt_path, "w", encoding="utf-8") as f:
        f.write("\n".join(txt_lines))
    print(f"[OK] Saved executive summary TXT -> {txt_path}")

    # 2. Generate JSON Summary
    json_path = os.path.join(output_dir, "executive_summary.json")
    summary_data = {
        "metadata": {
            "analytics_version": "1.0.0",
            "generated_at": pd.Timestamp.now().isoformat(),
            "records_processed": total_samples
        },
        "kpis": {
            "total_samples": total_samples,
            "overall_compliance_pct": compliance_pct,
            "avg_health_score": avg_health_score,
            "total_violations": total_violations,
            "most_violated_parameter": most_violated
        },
        "key_insights": insights_json.get("observations", []),
        "parameter_compliance": compliance_json.get("parameter_compliance", []),
        "correlations": rels
    }
    with open(json_path, "w", encoding="utf-8") as f:
        json.dump(summary_data, f, indent=4)
    print(f"[OK] Saved executive summary JSON -> {json_path}")

    # 3. Generate Styled PDF Report
    pdf_path = os.path.join(output_dir, "executive_summary.pdf")
    
    try:
        # Standard matplotlib styling for report pages
        plt.rcParams["font.family"] = "sans-serif"
        plt.rcParams["font.sans-serif"] = ["Arial", "Segoe UI", "DejaVu Sans"]
        
        with PdfPages(pdf_path) as pdf:
            # PAGE 1: TITLE & KEY OBSERVATIONS
            fig, ax = plt.subplots(figsize=(8.5, 11))
            ax.axis("off")
            
            # Draw header band
            fig.patch.set_facecolor("#FFFFFF")
            ax.fill_between([0, 1], [0.90, 0.90], [0.98, 0.98], color="#1F4E78", transform=ax.transAxes)
            fig.text(0.5, 0.935, "AQUAWQAP EXECUTIVE REPORT", color="white", fontsize=18, weight="bold", ha="center")
            
            # Report Metadata
            fig.text(0.1, 0.86, f"Generated: {pd.Timestamp.now().strftime('%B %d, %Y %I:%M %p')}", fontsize=9, color="#64748B")
            fig.text(0.1, 0.84, f"Data Source: MasterWaterQualityReport.xlsx", fontsize=9, color="#64748B")
            
            # Divider line
            ax.plot([0.1, 0.9], [0.82, 0.82], color="#E2E8F0", transform=ax.transAxes, linewidth=1)
            
            # KPI Row
            fig.text(0.1, 0.77, "DATASET SUMMARY KEY INDICATORS", fontsize=11, weight="bold", color="#1F4E78")
            
            kpi_y = 0.68
            # Total Samples
            fig.text(0.1, kpi_y, "Total Samples\nEvaluated", fontsize=9, color="#475569")
            fig.text(0.1, kpi_y - 0.04, f"{total_samples}", fontsize=18, weight="bold", color="#0F172A")
            
            # Compliance Rate
            fig.text(0.3, kpi_y, "Overall Compliance\nRate", fontsize=9, color="#475569")
            comp_color = "#10B981" if compliance_pct >= 90 else ("#F59E0B" if compliance_pct >= 75 else "#EF4444")
            fig.text(0.3, kpi_y - 0.04, f"{compliance_pct}%", fontsize=18, weight="bold", color=comp_color)
            
            # Avg Health Score
            fig.text(0.55, kpi_y, "Average Water\nHealth Score", fontsize=9, color="#475569")
            hs_color = "#10B981" if avg_health_score >= 80 else ("#F59E0B" if avg_health_score >= 60 else "#EF4444")
            fig.text(0.55, kpi_y - 0.04, f"{avg_health_score}/100", fontsize=18, weight="bold", color=hs_color)
            
            # Violations Count
            fig.text(0.75, kpi_y, "Total Parameter\nViolations", fontsize=9, color="#475569")
            fig.text(0.75, kpi_y - 0.04, f"{total_violations}", fontsize=18, weight="bold", color="#C65911" if total_violations > 0 else "#10B981")
            
            # Divider line
            ax.plot([0.1, 0.9], [0.61, 0.61], color="#E2E8F0", transform=ax.transAxes, linewidth=1)
            
            # Key Insights Section
            fig.text(0.1, 0.57, "EXECUTIVE INSIGHTS & OBSERVATIONS", fontsize=11, weight="bold", color="#1F4E78")
            
            y_offset = 0.53
            for obs in insights_json.get("observations", []):
                bullet = "•"
                prefix = f"[{obs['type'].upper()}]"
                text = f"{bullet} {prefix} {obs['insight']}"
                
                # Wrap text manually for the PDF output
                words = text.split()
                lines = []
                current_line = []
                for word in words:
                    if len(" ".join(current_line + [word])) > 80:
                        lines.append(" ".join(current_line))
                        current_line = [word]
                    else:
                        current_line.append(word)
                lines.append(" ".join(current_line))
                
                for line in lines:
                    fig.text(0.1, y_offset, line, fontsize=9.5, color="#1E293B")
                    y_offset -= 0.022
                y_offset -= 0.008
                
            # Embed compliance pie chart at the bottom
            pie_path = os.path.join(chart_dir, "compliance_pie_chart.png")
            if os.path.exists(pie_path):
                img = mpimg.imread(pie_path)
                # Position image in axes coordinates
                # Bbox: [left, bottom, width, height]
                new_ax = fig.add_axes([0.22, 0.06, 0.56, 0.25])
                new_ax.imshow(img)
                new_ax.axis("off")
                
            # Footer
            fig.text(0.5, 0.03, "Page 1 of 3  |  AquaWQAP Water Quality Platform Summary Report", fontsize=8, color="#94A3B8", ha="center")
            pdf.savefig(fig, dpi=150)
            plt.close(fig)
            
            # PAGE 2: COMPLIANCE MATRIX TABLE & BAR CHART
            fig, ax = plt.subplots(figsize=(8.5, 11))
            ax.axis("off")
            
            # Page Title
            fig.text(0.1, 0.93, "PARAMETER STANDARDS & COMPLIANCE ASSESSMENT", fontsize=13, weight="bold", color="#1F4E78")
            
            # Create compliance table data
            table_data = [["Parameter", "Acceptable Limit", "Tested", "Violations", "Compliance %"]]
            for p in compliance_json.get("parameter_compliance", [])[:12]:  # Show top 12
                comp_rate = round(100.0 - p["Acceptable Violation %"], 2)
                table_data.append([
                    p["Parameter"],
                    p["Acceptable Limit"],
                    str(p["Tested Samples"]),
                    str(p["Acceptable Violations"]),
                    f"{comp_rate}%"
                ])
                
            # Draw Table
            t_ax = fig.add_axes([0.1, 0.48, 0.8, 0.40])
            t_ax.axis("off")
            tbl = t_ax.table(cellText=table_data, loc="center", cellLoc="center")
            tbl.auto_set_font_size(False)
            tbl.set_fontsize(8.5)
            tbl.scale(1.0, 1.4)
            
            # Table headers style
            for col in range(5):
                cell = tbl[0, col]
                cell.set_text_props(weight="bold", color="white")
                cell.set_facecolor("#1F4E78")
                
            # Embed parameter violations bar chart at the bottom
            bar_path = os.path.join(chart_dir, "compliance_violations_bar_chart.png")
            if os.path.exists(bar_path):
                img = mpimg.imread(bar_path)
                new_ax = fig.add_axes([0.15, 0.08, 0.7, 0.35])
                new_ax.imshow(img)
                new_ax.axis("off")
                
            # Footer
            fig.text(0.5, 0.03, "Page 2 of 3  |  AquaWQAP Water Quality Platform Summary Report", fontsize=8, color="#94A3B8", ha="center")
            pdf.savefig(fig, dpi=150)
            plt.close(fig)
            
            # PAGE 3: DISTRIBUTIONS & TRENDS & CORRELATIONS
            fig, ax = plt.subplots(figsize=(8.5, 11))
            ax.axis("off")
            
            fig.text(0.1, 0.93, "DATA DISTRIBUTIONS, TRENDS & CORRELATIONS", fontsize=13, weight="bold", color="#1F4E78")
            
            # Distributions Overview
            fig.text(0.1, 0.89, "Distribution & Outlier Assessment", fontsize=10, weight="bold", color="#1F4E78")
            
            y_offset = 0.86
            count = 0
            for param, details in list(distribution_summary.items())[:6]:  # Show top 6
                out_txt = f"{details.get('iqr_outliers', 0)} IQR outliers / {details.get('z_outliers', 0)} Z-score outliers"
                shape_txt = f"{details.get('shape', 'Symmetric')} distribution (skew = {details.get('skewness', 0.0):.2f})"
                text = f"• {param.title()}: {shape_txt}. {out_txt}."
                fig.text(0.1, y_offset, text, fontsize=8.5, color="#1E293B")
                y_offset -= 0.022
                count += 1
                
            # Trend Analysis Overview
            fig.text(0.1, 0.71, "Month-over-Month Trend Direction", fontsize=10, weight="bold", color="#1F4E78")
            
            y_offset = 0.68
            # Find trend Excel columns or summarize from trend_df
            if trend_df is not None and not trend_df.empty:
                t_cols = list(trend_df.columns)
                if "Parameter" in t_cols and "Trend Direction" in t_cols:
                    for _, r in trend_df.iterrows():
                        p_name = r.get("Parameter")
                        t_dir = r.get("Trend Direction", "Stable")
                        mom_chg = r.get("Average MoM Change", 0.0)
                        text = f"• {p_name}: Trend classified as {t_dir} (Avg Monthly Change: {mom_chg:.2f})"
                        fig.text(0.1, y_offset, text, fontsize=8.5, color="#1E293B")
                        y_offset -= 0.022
            else:
                fig.text(0.1, y_offset, "• No monthly trend history could be established due to insufficient date coverage.", fontsize=8.5, style="italic")
                y_offset -= 0.022
                
            # Correlation Matrix Overview
            fig.text(0.1, 0.54, "Significant Correlation Relationships", fontsize=10, weight="bold", color="#1F4E78")
            
            y_offset = 0.51
            if rels:
                for r in rels[:6]:
                    text = f"• {r['Parameter 1']} & {r['Parameter 2']}: Pearson r = {r['Correlation (r)']:.2f} ({r['Relationship']})"
                    fig.text(0.1, y_offset, text, fontsize=8.5, color="#1E293B")
                    y_offset -= 0.022
            else:
                fig.text(0.1, y_offset, "• No significant parameter correlations detected in this dataset.", fontsize=8.5, style="italic")
                y_offset -= 0.022
                
            # Embed correlation heatmap at the bottom
            corr_path = os.path.join(chart_dir, "correlation_heatmap.png")
            if os.path.exists(corr_path):
                img = mpimg.imread(corr_path)
                new_ax = fig.add_axes([0.22, 0.08, 0.56, 0.35])
                new_ax.imshow(img)
                new_ax.axis("off")
                
            # Footer
            fig.text(0.5, 0.03, "Page 3 of 3  |  AquaWQAP Water Quality Platform Summary Report", fontsize=8, color="#94A3B8", ha="center")
            pdf.savefig(fig, dpi=150)
            plt.close(fig)
            
        print(f"[OK] Saved styled PDF Executive Summary -> {pdf_path}")
        
    except Exception as e:
        print(f"[ERROR] PDF generation failed: {e}")
        import traceback
        traceback.print_exc()

    return {
        "txt_report": txt_path,
        "json_report": json_path,
        "pdf_report": pdf_path
    }
