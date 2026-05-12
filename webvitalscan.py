#!/usr/bin/env python3
"""
WebVitalScan - Lightweight Frontend Code Health Intelligence Diagnostic Engine
轻量级前端代码健康度智能诊断引擎

Usage:
    webvitalscan <project_path> [options]

Options:
    -v, --verbose          Show detailed output
    -o, --output FORMAT    Output format: terminal (default), json, html, sarif
    -f, --output-file FILE Save output to file
    --exclude PATTERN      Exclude files matching pattern (regex)
    --include PATTERN      Only include files matching pattern
    --min-severity LEVEL   Minimum severity: critical, error, warning, info
    --no-color             Disable colored output
    --version              Show version
    -h, --help             Show this help
"""

import sys
import os
import argparse

# Add parent directory to path for imports
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from src.scanner import Scanner
from src.reporters import (
    format_terminal_report,
    format_json_report,
    format_html_report,
    format_sarif_report,
)
from src.engine import Severity
from src import __version__


def parse_args():
    parser = argparse.ArgumentParser(
        prog="webvitalscan",
        description="🏥 WebVitalScan - Lightweight Frontend Code Health Intelligence Diagnostic Engine",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
  webvitalscan ./my-react-app
  webvitalscan ./my-project --output html -f report.html
  webvitalscan ./src --output json --verbose
  webvitalscan ./app --exclude "test_|spec_|mock_"
  webvitalscan . --output sarif -f results.sarif
        """,
    )

    parser.add_argument(
        "project_path",
        nargs="?",
        default=".",
        help="Path to the project directory to scan (default: current directory)",
    )
    parser.add_argument(
        "-v", "--verbose",
        action="store_true",
        help="Show detailed output with code snippets",
    )
    parser.add_argument(
        "-o", "--output",
        choices=["terminal", "json", "html", "sarif"],
        default="terminal",
        help="Output format (default: terminal)",
    )
    parser.add_argument(
        "-f", "--output-file",
        type=str,
        default=None,
        help="Save output to file",
    )
    parser.add_argument(
        "--exclude",
        type=str,
        nargs="*",
        default=[],
        help="Exclude files matching pattern(s)",
    )
    parser.add_argument(
        "--include",
        type=str,
        nargs="*",
        default=None,
        help="Only include files matching pattern(s)",
    )
    parser.add_argument(
        "--min-severity",
        choices=["critical", "error", "warning", "info", "hint"],
        default="hint",
        help="Minimum severity level to report (default: hint)",
    )
    parser.add_argument(
        "--no-color",
        action="store_true",
        help="Disable colored terminal output",
    )
    parser.add_argument(
        "--version",
        action="version",
        version=f"WebVitalScan v{__version__}",
    )

    return parser.parse_args()


def main():
    args = parse_args()

    project_path = args.project_path

    # Validate project path
    if not os.path.isdir(project_path):
        print(f"❌ Error: '{project_path}' is not a valid directory.", file=sys.stderr)
        sys.exit(1)

    # Disable colors if requested
    if args.no_color:
        os.environ["NO_COLOR"] = "1"

    # Create scanner
    scanner = Scanner(
        project_path=project_path,
        include_patterns=args.include,
        exclude_patterns=args.exclude,
        verbose=args.verbose,
    )

    # Run scan
    print(f"🔍 Scanning {os.path.abspath(project_path)}...", file=sys.stderr)

    try:
        result = scanner.scan()
    except KeyboardInterrupt:
        print("\n⚠️ Scan interrupted by user.", file=sys.stderr)
        sys.exit(130)
    except Exception as e:
        print(f"❌ Scan failed: {e}", file=sys.stderr)
        sys.exit(1)

    # Filter by minimum severity
    severity_order = ["hint", "info", "warning", "error", "critical"]
    min_idx = severity_order.index(args.min_severity)

    for fr in result.file_results:
        filtered_issues = []
        for issue in fr.issues:
            sev = issue.severity.value if hasattr(issue.severity, 'value') else str(issue.severity)
            if sev in severity_order:
                if severity_order.index(sev) >= min_idx:
                    filtered_issues.append(issue)
        fr.issues = filtered_issues

    # Recalculate counts
    from src.engine import Severity as Sev
    result.total_issues = sum(len(fr.issues) for fr in result.file_results)
    result.critical_count = sum(1 for fr in result.file_results for i in fr.issues if i.severity == Sev.CRITICAL)
    result.error_count = sum(1 for fr in result.file_results for i in fr.issues if i.severity == Sev.ERROR)
    result.warning_count = sum(1 for fr in result.file_results for i in fr.issues if i.severity == Sev.WARNING)
    result.info_count = sum(1 for fr in result.file_results for i in fr.issues if i.severity == Sev.INFO)

    # Format output
    if args.output == "terminal":
        report = format_terminal_report(result, verbose=args.verbose)
    elif args.output == "json":
        report = format_json_report(result)
    elif args.output == "html":
        report = format_html_report(result)
    elif args.output == "sarif":
        report = format_sarif_report(result)
    else:
        report = format_terminal_report(result, verbose=args.verbose)

    # Output
    if args.output_file:
        with open(args.output_file, "w", encoding="utf-8") as f:
            f.write(report)
        print(f"✅ Report saved to: {args.output_file}", file=sys.stderr)
    else:
        print(report)

    # Exit code based on score
    if result.overall_score < 50:
        sys.exit(2)
    elif result.critical_count > 0 or result.error_count > 0:
        sys.exit(1)
    else:
        sys.exit(0)


if __name__ == "__main__":
    main()
