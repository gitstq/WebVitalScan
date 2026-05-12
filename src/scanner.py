"""
Scanner - orchestrates the diagnostic process
扫描器 - 编排诊断流程
"""

import os
import time
import json
from datetime import datetime
from pathlib import Path
from typing import List, Optional, Dict, Any

from .engine import (
    ScanResult, FileResult, DiagnosticIssue,
    collect_files, detect_framework, calculate_score,
    Framework, SEVERITY_WEIGHTS, Severity,
)
from .rules import ALL_RULES, get_rules_by_framework


class Scanner:
    """Main diagnostic scanner"""

    def __init__(
        self,
        project_path: str,
        include_patterns: Optional[List[str]] = None,
        exclude_patterns: Optional[List[str]] = None,
        custom_rules: Optional[List] = None,
        verbose: bool = False,
    ):
        self.project_path = os.path.abspath(project_path)
        self.include_patterns = include_patterns
        self.exclude_patterns = exclude_patterns or []
        self.verbose = verbose
        self.rules = list(ALL_RULES)
        if custom_rules:
            self.rules.extend(custom_rules)

    def scan(self) -> ScanResult:
        """Run full diagnostic scan"""
        start_time = time.time()

        result = ScanResult(
            project_path=self.project_path,
            scan_date=datetime.now().isoformat(),
        )

        # Collect files
        files = collect_files(self.project_path, self.include_patterns)

        # Filter by exclude patterns
        if self.exclude_patterns:
            import re
            filtered = []
            for f in files:
                exclude = False
                for pattern in self.exclude_patterns:
                    if re.search(pattern, f):
                        exclude = True
                        break
                if not exclude:
                    filtered.append(f)
            files = filtered

        result.total_files = len(files)

        if not files:
            result.scan_time_ms = (time.time() - start_time) * 1000
            return result

        # Track frameworks
        frameworks_found = set()

        # Scan each file
        for file_path in files:
            file_start = time.time()
            file_result = self._scan_file(file_path)
            file_result.scan_time_ms = (time.time() - file_start) * 1000

            if file_result.framework:
                frameworks_found.add(file_result.framework)

            result.file_results.append(file_result)
            result.total_issues += len(file_result.issues)
            result.critical_count += sum(
                1 for i in file_result.issues if i.severity == Severity.CRITICAL
            )
            result.error_count += sum(
                1 for i in file_result.issues if i.severity == Severity.ERROR
            )
            result.warning_count += sum(
                1 for i in file_result.issues if i.severity == Severity.WARNING
            )
            result.info_count += sum(
                1 for i in file_result.issues if i.severity == Severity.INFO
            )

        result.frameworks_detected = sorted(frameworks_found)

        # Calculate overall score
        total_lines = sum(fr.total_lines for fr in result.file_results)
        all_issues = [i for fr in result.file_results for i in fr.issues]
        result.overall_score = calculate_score(all_issues, total_lines)

        result.scan_time_ms = (time.time() - start_time) * 1000

        return result

    def _scan_file(self, file_path: str) -> FileResult:
        """Scan a single file"""
        try:
            with open(file_path, "r", encoding="utf-8", errors="ignore") as f:
                content = f.read()
        except (IOError, OSError):
            return FileResult(file_path=file_path, framework="unknown")

        lines = content.split("\n")
        framework = detect_framework(file_path, content)

        file_result = FileResult(
            file_path=file_path,
            framework=framework.value,
            total_lines=len(lines),
        )

        # Get applicable rules
        applicable_rules = get_rules_by_framework(framework)

        # Run each rule
        for rule in applicable_rules:
            try:
                issues = rule.check(content, file_path)
                file_result.issues.extend(issues)
            except Exception:
                if self.verbose:
                    import traceback
                    traceback.print_exc()
                continue

        # Calculate file score
        file_result.score = calculate_score(file_result.issues, len(lines))

        return file_result

    def scan_incremental(self, changed_files: List[str]) -> ScanResult:
        """Scan only changed files (for CI/CD)"""
        start_time = time.time()

        result = ScanResult(
            project_path=self.project_path,
            scan_date=datetime.now().isoformat(),
        )

        frameworks_found = set()

        for file_path in changed_files:
            abs_path = file_path if os.path.isabs(file_path) else os.path.join(self.project_path, file_path)
            if not os.path.exists(abs_path):
                continue

            file_start = time.time()
            file_result = self._scan_file(abs_path)
            file_result.scan_time_ms = (time.time() - file_start) * 1000

            if file_result.framework:
                frameworks_found.add(file_result.framework)

            result.file_results.append(file_result)
            result.total_issues += len(file_result.issues)
            result.total_files += 1

        result.frameworks_detected = sorted(frameworks_found)

        total_lines = sum(fr.total_lines for fr in result.file_results)
        all_issues = [i for fr in result.file_results for i in fr.issues]
        result.overall_score = calculate_score(all_issues, total_lines)
        result.scan_time_ms = (time.time() - start_time) * 1000

        return result
