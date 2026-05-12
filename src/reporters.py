"""
Report formatters - Terminal, JSON, HTML, SARIF
报告格式化器 - 终端、JSON、HTML、SARIF
"""

import json
import os
from datetime import datetime
from typing import Optional

from .engine import (
    ScanResult, FileResult, DiagnosticIssue,
    Severity, get_score_grade, SEVERITY_ICONS,
    SEVERITY_COLORS, RESET_COLOR,
)


# ═══════════════════════════════════════════════════════════════════════
# TERMINAL REPORT
# ═══════════════════════════════════════════════════════════════════════

def format_terminal_report(result: ScanResult, verbose: bool = False) -> str:
    """Format scan result as a colorful terminal report"""
    lines = []

    # Header
    lines.append("")
    lines.append("╔══════════════════════════════════════════════════════════════╗")
    lines.append("║          🏥 WebVitalScan - Frontend Health Report           ║")
    lines.append("╚══════════════════════════════════════════════════════════════╝")
    lines.append("")

    # Score
    grade, grade_color = get_score_grade(result.overall_score)
    score_color = grade_color

    lines.append(f"  📊 Health Score: {score_color}{result.overall_score}/100{RESET_COLOR} (Grade: {score_color}{grade}{RESET_COLOR})")
    lines.append(f"  📁 Files Scanned: {result.total_files}")
    lines.append(f"  🔍 Total Issues: {result.total_issues}")
    lines.append("")

    # Issue breakdown
    lines.append("  ─── Issue Breakdown ──────────────────────────────────────")
    if result.critical_count > 0:
        lines.append(f"  🔴 Critical: {result.critical_count}")
    if result.error_count > 0:
        lines.append(f"  ❌ Errors:   {result.error_count}")
    if result.warning_count > 0:
        lines.append(f"  ⚠️  Warnings: {result.warning_count}")
    if result.info_count > 0:
        lines.append(f"  ℹ️  Info:     {result.info_count}")
    if result.total_issues == 0:
        lines.append(f"  ✅ No issues found! Code looks healthy.")
    lines.append("")

    # Frameworks
    if result.frameworks_detected:
        fw_str = ", ".join(result.frameworks_detected)
        lines.append(f"  🧩 Frameworks Detected: {fw_str}")
        lines.append("")

    # Category breakdown
    category_counts = {}
    for fr in result.file_results:
        for issue in fr.issues:
            cat = issue.category or "Other"
            category_counts[cat] = category_counts.get(cat, 0) + 1

    if category_counts:
        lines.append("  ─── Issues by Category ─────────────────────────────────")
        cat_icons = {
            "Security": "🔒", "Performance": "⚡", "Architecture": "🏗️",
            "Accessibility": "♿", "Correctness": "✅", "Bundle Size": "📦",
        }
        for cat, count in sorted(category_counts.items(), key=lambda x: -x[1]):
            icon = cat_icons.get(cat, "📌")
            lines.append(f"  {icon} {cat}: {count}")
        lines.append("")

    # File results
    if verbose or result.total_issues > 0:
        lines.append("  ─── Detailed Issues ────────────────────────────────────")

        # Sort files by issue count
        sorted_files = sorted(result.file_results, key=lambda f: len(f.issues), reverse=True)

        for fr in sorted_files:
            if not fr.issues and not verbose:
                continue

            # Show relative path
            rel_path = fr.file_path
            try:
                rel_path = os.path.relpath(fr.file_path, result.project_path)
            except ValueError:
                pass

            file_grade, file_grade_color = get_score_grade(fr.score)
            lines.append("")
            lines.append(f"  📄 {rel_path}  [{file_grade_color}{fr.score}{RESET_COLOR}]  ({fr.framework})")

            for issue in fr.issues[:10]:  # Limit to 10 issues per file
                icon = SEVERITY_ICONS.get(issue.severity, "•")
                sev_color = SEVERITY_COLORS.get(issue.severity, "")
                lines.append(f"     {icon} {sev_color}[{issue.severity.value.upper()}]{RESET_COLOR} {issue.rule_id}: {issue.message}")
                if issue.line:
                    lines.append(f"        → Line {issue.line}: {issue.code_snippet[:80]}")
                if issue.fix_suggestion:
                    lines.append(f"        💡 Fix: {issue.fix_suggestion[:100]}")

            if len(fr.issues) > 10:
                lines.append(f"     ... and {len(fr.issues) - 10} more issues")

    # Footer
    lines.append("")
    lines.append("  ─── Summary ──────────────────────────────────────────────")
    lines.append(f"  ⏱️  Scan completed in {result.scan_time_ms:.0f}ms")
    lines.append(f"  📅 {result.scan_date}")
    lines.append("")

    # Score bar
    bar_width = 40
    filled = int(result.overall_score / 100 * bar_width)
    bar = "█" * filled + "░" * (bar_width - filled)
    lines.append(f"  [{bar}] {result.overall_score}%")
    lines.append("")

    return "\n".join(lines)


# ═══════════════════════════════════════════════════════════════════════
# JSON REPORT
# ═══════════════════════════════════════════════════════════════════════

def format_json_report(result: ScanResult, pretty: bool = True) -> str:
    """Format scan result as JSON"""
    indent = 2 if pretty else None
    return json.dumps(result.to_dict(), indent=indent, ensure_ascii=False)


# ═══════════════════════════════════════════════════════════════════════
# SARIF REPORT (GitHub Code Scanning compatible)
# ═══════════════════════════════════════════════════════════════════════

def format_sarif_report(result: ScanResult) -> str:
    """Format scan result as SARIF (Static Analysis Results Interchange Format)"""
    sarif = {
        "$schema": "https://raw.githubusercontent.com/oasis-tcs/sarif-spec/master/Schemata/sarif-schema-2.1.0.json",
        "version": "2.1.0",
        "runs": [{
            "tool": {
                "driver": {
                    "name": "WebVitalScan",
                    "version": "1.0.0",
                    "informationUri": "https://github.com/gitstq/WebVitalScan",
                    "rules": [],
                }
            },
            "results": [],
            "invocations": [{
                "executionSuccessful": True,
                "endTimeUtc": result.scan_date,
            }],
        }],
    }

    # Collect unique rules
    rules_map = {}
    for fr in result.file_results:
        for issue in fr.issues:
            if issue.rule_id not in rules_map:
                rules_map[issue.rule_id] = {
                    "id": issue.rule_id,
                    "shortDescription": {"text": issue.message[:100]},
                    "fullDescription": {"text": issue.message},
                    "helpUri": f"https://github.com/gitstq/WebVitalScan#rule-{issue.rule_id}",
                    "defaultConfiguration": {
                        "level": _severity_to_sarif_level(issue.severity),
                    },
                    "properties": {
                        "category": issue.category,
                    },
                }

    sarif["runs"][0]["tool"]["driver"]["rules"] = list(rules_map.values())

    # Collect results
    for fr in result.file_results:
        for issue in fr.issues:
            sarif_result = {
                "ruleId": issue.rule_id,
                "level": _severity_to_sarif_level(issue.severity),
                "message": {"text": issue.message},
                "locations": [{
                    "physicalLocation": {
                        "artifactLocation": {"uri": fr.file_path},
                        "region": {
                            "startLine": issue.line or 1,
                            "startColumn": issue.column or 1,
                        },
                    }
                }],
            }
            if issue.fix_suggestion:
                sarif_result["fixes"] = [{
                    "description": {"text": issue.fix_suggestion},
                }]
            sarif["runs"][0]["results"].append(sarif_result)

    return json.dumps(sarif, indent=2, ensure_ascii=False)


def _severity_to_sarif_level(severity: Severity) -> str:
    mapping = {
        Severity.CRITICAL: "error",
        Severity.ERROR: "error",
        Severity.WARNING: "warning",
        Severity.INFO: "note",
        Severity.HINT: "note",
    }
    return mapping.get(severity, "note")


# ═══════════════════════════════════════════════════════════════════════
# HTML REPORT
# ═══════════════════════════════════════════════════════════════════════

def format_html_report(result: ScanResult) -> str:
    """Format scan result as a standalone HTML report"""

    grade, _ = get_score_grade(result.overall_score)

    # Build issues HTML
    issues_html = ""
    sorted_files = sorted(result.file_results, key=lambda f: len(f.issues), reverse=True)

    for fr in sorted_files:
        if not fr.issues:
            continue
        rel_path = fr.file_path
        try:
            rel_path = os.path.relpath(fr.file_path, result.project_path)
        except ValueError:
            pass

        file_grade, _ = get_score_grade(fr.score)
        sev_colors = {
            "critical": "#dc3545", "error": "#dc3545",
            "warning": "#ffc107", "info": "#0d6efd", "hint": "#6c757d",
        }

        for issue in fr.issues:
            sev = issue.severity.value if hasattr(issue.severity, 'value') else str(issue.severity)
            color = sev_colors.get(sev, "#6c757d")
            issues_html += f"""
            <tr>
                <td><span style="color:{color};font-weight:bold;text-transform:uppercase;">{sev}</span></td>
                <td><code>{issue.rule_id}</code></td>
                <td>{rel_path}:{issue.line or '-'}</td>
                <td>{issue.message}</td>
                <td>{issue.category}</td>
                <td>{issue.fix_suggestion or '-'}</td>
            </tr>"""

    if not issues_html:
        issues_html = """<tr><td colspan="6" style="text-align:center;color:#28a745;font-weight:bold;">
            ✅ No issues found! Your code is healthy.</td></tr>"""

    # Category breakdown
    cat_counts = {}
    for fr in result.file_results:
        for issue in fr.issues:
            cat = issue.category or "Other"
            cat_counts[cat] = cat_counts.get(cat, 0) + 1

    cat_html = ""
    cat_icons = {
        "Security": "🔒", "Performance": "⚡", "Architecture": "🏗️",
        "Accessibility": "♿", "Correctness": "✅", "Bundle Size": "📦",
    }
    for cat, count in sorted(cat_counts.items(), key=lambda x: -x[1]):
        icon = cat_icons.get(cat, "📌")
        pct = (count / max(result.total_issues, 1)) * 100
        cat_html += f"""
        <div style="display:flex;align-items:center;gap:8px;margin:4px 0;">
            <span>{icon} {cat}</span>
            <div style="flex:1;background:#e9ecef;border-radius:4px;height:20px;overflow:hidden;">
                <div style="width:{pct}%;height:100%;background:#4f46e5;border-radius:4px;"></div>
            </div>
            <span style="font-weight:bold;">{count}</span>
        </div>"""

    html = f"""<!DOCTYPE html>
<html lang="en">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>WebVitalScan Report - {result.project_path}</title>
    <style>
        * {{ margin: 0; padding: 0; box-sizing: border-box; }}
        body {{ font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, sans-serif; background: #f8f9fa; color: #212529; }}
        .container {{ max-width: 1200px; margin: 0 auto; padding: 20px; }}
        .header {{ background: linear-gradient(135deg, #4f46e5, #7c3aed); color: white; padding: 30px; border-radius: 12px; margin-bottom: 24px; }}
        .header h1 {{ font-size: 28px; margin-bottom: 8px; }}
        .header p {{ opacity: 0.9; }}
        .score-card {{ background: white; border-radius: 12px; padding: 24px; box-shadow: 0 1px 3px rgba(0,0,0,0.1); margin-bottom: 24px; display: flex; align-items: center; gap: 24px; }}
        .score-circle {{ width: 120px; height: 120px; border-radius: 50%; display: flex; align-items: center; justify-content: center; font-size: 36px; font-weight: bold; color: white; }}
        .score-good {{ background: linear-gradient(135deg, #28a745, #20c997); }}
        .score-warn {{ background: linear-gradient(135deg, #ffc107, #fd7e14); }}
        .score-bad {{ background: linear-gradient(135deg, #dc3545, #e83e8c); }}
        .stats {{ display: grid; grid-template-columns: repeat(auto-fit, minmax(150px, 1fr)); gap: 16px; flex: 1; }}
        .stat {{ text-align: center; }}
        .stat-value {{ font-size: 28px; font-weight: bold; }}
        .stat-label {{ color: #6c757d; font-size: 14px; }}
        .card {{ background: white; border-radius: 12px; padding: 24px; box-shadow: 0 1px 3px rgba(0,0,0,0.1); margin-bottom: 24px; }}
        .card h2 {{ font-size: 20px; margin-bottom: 16px; padding-bottom: 12px; border-bottom: 2px solid #e9ecef; }}
        table {{ width: 100%; border-collapse: collapse; font-size: 14px; }}
        th {{ background: #f8f9fa; padding: 12px 8px; text-align: left; font-weight: 600; border-bottom: 2px solid #dee2e6; }}
        td {{ padding: 10px 8px; border-bottom: 1px solid #e9ecef; vertical-align: top; }}
        tr:hover {{ background: #f8f9fa; }}
        code {{ background: #e9ecef; padding: 2px 6px; border-radius: 4px; font-size: 13px; }}
        .badge {{ display: inline-block; padding: 2px 8px; border-radius: 12px; font-size: 12px; font-weight: 600; }}
        .footer {{ text-align: center; color: #6c757d; padding: 20px; font-size: 14px; }}
        .frameworks {{ display: flex; gap: 8px; flex-wrap: wrap; margin-top: 8px; }}
        .fw-badge {{ background: #e0e7ff; color: #4f46e5; padding: 4px 12px; border-radius: 20px; font-size: 13px; font-weight: 500; }}
    </style>
</head>
<body>
    <div class="container">
        <div class="header">
            <h1>🏥 WebVitalScan Report</h1>
            <p>Frontend Code Health Intelligence Diagnostic</p>
            <p style="margin-top:8px;font-size:14px;">Project: <strong>{result.project_path}</strong> | Scanned: {result.scan_date}</p>
        </div>

        <div class="score-card">
            <div class="score-circle {'score-good' if result.overall_score >= 70 else 'score-warn' if result.overall_score >= 50 else 'score-bad'}">
                {result.overall_score}
            </div>
            <div class="stats">
                <div class="stat">
                    <div class="stat-value">{result.total_files}</div>
                    <div class="stat-label">📁 Files Scanned</div>
                </div>
                <div class="stat">
                    <div class="stat-value" style="color:#dc3545;">{result.critical_count + result.error_count}</div>
                    <div class="stat-label">🔴 Critical + Errors</div>
                </div>
                <div class="stat">
                    <div class="stat-value" style="color:#ffc107;">{result.warning_count}</div>
                    <div class="stat-label">⚠️ Warnings</div>
                </div>
                <div class="stat">
                    <div class="stat-value" style="color:#0d6efd;">{result.info_count}</div>
                    <div class="stat-label">ℹ️ Info</div>
                </div>
                <div class="stat">
                    <div class="stat-value">⏱️ {result.scan_time_ms:.0f}ms</div>
                    <div class="stat-label">Scan Time</div>
                </div>
            </div>
        </div>

        {"<div class='card'><h2>🧩 Frameworks Detected</h2><div class='frameworks'>" + "".join(f"<span class='fw-badge'>{fw}</span>" for fw in result.frameworks_detected) + "</div></div>" if result.frameworks_detected else ""}

        <div class="card">
            <h2>📊 Issues by Category</h2>
            {cat_html if cat_html else '<p style="color:#28a745;">✅ No issues found!</p>'}
        </div>

        <div class="card">
            <h2>🔍 Detailed Issues ({result.total_issues})</h2>
            <div style="overflow-x:auto;">
                <table>
                    <thead>
                        <tr>
                            <th>Severity</th>
                            <th>Rule</th>
                            <th>Location</th>
                            <th>Message</th>
                            <th>Category</th>
                            <th>Fix Suggestion</th>
                        </tr>
                    </thead>
                    <tbody>
                        {issues_html}
                    </tbody>
                </table>
            </div>
        </div>

        <div class="footer">
            <p>Generated by <strong>WebVitalScan v1.0.0</strong> | Lightweight Frontend Code Health Intelligence Diagnostic Engine</p>
        </div>
    </div>
</body>
</html>"""

    return html
