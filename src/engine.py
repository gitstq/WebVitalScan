"""
Core diagnostic engine - file scanning, rule matching, scoring
核心诊断引擎 - 文件扫描、规则匹配、评分
"""

import os
import re
import json
import time
import hashlib
from pathlib import Path
from typing import List, Dict, Any, Optional, Tuple
from dataclasses import dataclass, field, asdict
from enum import Enum


class Severity(Enum):
    """Issue severity levels"""
    CRITICAL = "critical"
    ERROR = "error"
    WARNING = "warning"
    INFO = "info"
    HINT = "hint"


class Framework(Enum):
    """Supported frameworks"""
    REACT = "react"
    VUE = "vue"
    SVELTE = "svelte"
    ANGULAR = "angular"
    HTML = "html"
    GENERIC = "generic"


@dataclass
class DiagnosticIssue:
    """Single diagnostic finding"""
    rule_id: str
    severity: Severity
    message: str
    file_path: str
    line: int = 0
    column: int = 0
    end_line: int = 0
    end_column: int = 0
    framework: str = ""
    category: str = ""
    fix_suggestion: str = ""
    code_snippet: str = ""

    def to_dict(self) -> Dict[str, Any]:
        d = asdict(self)
        d["severity"] = self.severity.value
        return d


@dataclass
class FileResult:
    """Scan result for a single file"""
    file_path: str
    framework: str
    total_lines: int = 0
    issues: List[DiagnosticIssue] = field(default_factory=list)
    score: float = 100.0
    scan_time_ms: float = 0.0

    def to_dict(self) -> Dict[str, Any]:
        return {
            "file_path": self.file_path,
            "framework": self.framework,
            "total_lines": self.total_lines,
            "issues": [i.to_dict() for i in self.issues],
            "score": self.score,
            "scan_time_ms": self.scan_time_ms,
        }


@dataclass
class ScanResult:
    """Complete scan result"""
    project_path: str
    total_files: int = 0
    total_issues: int = 0
    critical_count: int = 0
    error_count: int = 0
    warning_count: int = 0
    info_count: int = 0
    overall_score: float = 100.0
    frameworks_detected: List[str] = field(default_factory=list)
    file_results: List[FileResult] = field(default_factory=list)
    scan_time_ms: float = 0.0
    scan_date: str = ""

    def to_dict(self) -> Dict[str, Any]:
        return {
            "project_path": self.project_path,
            "total_files": self.total_files,
            "total_issues": self.total_issues,
            "critical_count": self.critical_count,
            "error_count": self.error_count,
            "warning_count": self.warning_count,
            "info_count": self.info_count,
            "overall_score": round(self.overall_score, 1),
            "frameworks_detected": self.frameworks_detected,
            "file_results": [f.to_dict() for f in self.file_results],
            "scan_time_ms": round(self.scan_time_ms, 2),
            "scan_date": self.scan_date,
        }


# ─── Framework Detection ───────────────────────────────────────────────

FRAMEWORK_PATTERNS = {
    Framework.REACT: [
        (r'import\s+.*\s+from\s+["\']react["\']', "react"),
        (r'from\s+["\']react-dom', "react-dom"),
        (r'import\s+React\s', "React import"),
        (r'jsx|tsx$', "jsx/tsx extension"),
        (r'createElement\(|jsx\(', "JSX API"),
    ],
    Framework.VUE: [
        (r'import\s+.*\s+from\s+["\']vue["\']', "vue"),
        (r'<template>|<script\s+setup|defineComponent', "Vue SFC"),
        (r'\.vue["\']', "vue extension"),
        (r'createApp\(|defineComponent\(', "Vue API"),
    ],
    Framework.SVELTE: [
        (r'<script\s+.*lang=["\']ts["\']\s*>', "Svelte script"),
        (r'\.svelte["\']|\.svelte$', "svelte extension"),
        (r'import\s+.*\s+from\s+["\']svelte', "svelte import"),
        (r'\$:|on:click|#each|#if', "Svelte syntax"),
    ],
    Framework.ANGULAR: [
        (r'@Component\(|@NgModule\(|@Injectable\(', "Angular decorator"),
        (r'import\s+.*\s+from\s+["\']@angular', "Angular import"),
        (r'\.component\.ts|\.module\.ts', "Angular file pattern"),
        (r'ngOnInit\(|ngOnDestroy\(', "Angular lifecycle"),
    ],
    Framework.HTML: [
        (r'<!DOCTYPE\s+html>|<html', "HTML document"),
        (r'<head>|<body>', "HTML tags"),
    ],
}

TARGET_EXTENSIONS = {
    ".js", ".jsx", ".ts", ".tsx", ".vue", ".svelte",
    ".html", ".htm", ".mjs", ".cjs",
}

EXCLUDE_DIRS = {
    "node_modules", ".git", "dist", "build", ".next",
    ".nuxt", ".output", ".svelte-kit", "vendor", "__pycache__",
    ".venv", "venv", "coverage", ".cache", ".turbo",
}


def detect_framework(file_path: str, content: str) -> Framework:
    """Detect which framework a file belongs to"""
    ext = Path(file_path).suffix.lower()

    if ext in (".vue",):
        return Framework.VUE
    if ext in (".svelte",):
        return Framework.SVELTE
    if ext in (".html", ".htm"):
        return Framework.HTML

    for framework, patterns in FRAMEWORK_PATTERNS.items():
        for pattern, _ in patterns:
            if re.search(pattern, content, re.IGNORECASE):
                return framework

    return Framework.GENERIC


def should_scan_file(file_path: str) -> bool:
    """Check if a file should be scanned"""
    path = Path(file_path)
    ext = path.suffix.lower()

    if ext not in TARGET_EXTENSIONS:
        return False

    for part in path.parts:
        if part in EXCLUDE_DIRS:
            return False

    return True


def collect_files(project_path: str, include_patterns: Optional[List[str]] = None) -> List[str]:
    """Collect all scannable files from project"""
    files = []
    root = Path(project_path)

    if not root.exists():
        return files

    for ext in TARGET_EXTENSIONS:
        for fp in root.rglob(f"*{ext}"):
            if should_scan_file(str(fp)):
                files.append(str(fp))

    return sorted(files)


# ─── Severity Weights ──────────────────────────────────────────────────

SEVERITY_WEIGHTS = {
    Severity.CRITICAL: 15,
    Severity.ERROR: 10,
    Severity.WARNING: 5,
    Severity.INFO: 1,
    Severity.HINT: 0,
}

SEVERITY_COLORS = {
    Severity.CRITICAL: "\033[91m",  # Red
    Severity.ERROR: "\033[91m",     # Red
    Severity.WARNING: "\033[93m",   # Yellow
    Severity.INFO: "\033[94m",      # Blue
    Severity.HINT: "\033[90m",      # Gray
}

SEVERITY_ICONS = {
    Severity.CRITICAL: "🔴",
    Severity.ERROR: "❌",
    Severity.WARNING: "⚠️",
    Severity.INFO: "ℹ️",
    Severity.HINT: "💡",
}

RESET_COLOR = "\033[0m"


def calculate_score(issues: List[DiagnosticIssue], total_lines: int) -> float:
    """Calculate health score (0-100) based on issues"""
    if total_lines == 0:
        return 100.0

    penalty = sum(SEVERITY_WEIGHTS[i.severity] for i in issues)

    # Scale penalty relative to code size (per 100 lines)
    density = (penalty / max(total_lines, 1)) * 100

    score = max(0.0, min(100.0, 100.0 - density))
    return round(score, 1)


def get_score_grade(score: float) -> Tuple[str, str]:
    """Get grade label and color for a score"""
    if score >= 90:
        return "A+", "\033[92m"  # Green
    elif score >= 80:
        return "A", "\033[92m"
    elif score >= 70:
        return "B", "\033[93m"   # Yellow
    elif score >= 60:
        return "C", "\033[93m"
    elif score >= 50:
        return "D", "\033[91m"   # Red
    else:
        return "F", "\033[91m"
