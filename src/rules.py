"""
Rule definitions for frontend code health diagnostics
前端代码健康诊断规则定义

Categories: Security, Performance, Architecture, Accessibility, Correctness, Bundle Size
"""

import re
from typing import List, Dict, Any, Optional
from .engine import DiagnosticIssue, Severity, Framework


class Rule:
    """Base diagnostic rule"""
    id: str = ""
    name: str = ""
    description: str = ""
    severity: Severity = Severity.WARNING
    category: str = ""
    frameworks: List[Framework] = []
    patterns: List[str] = []
    fix_suggestion: str = ""

    def check(self, content: str, file_path: str) -> List[DiagnosticIssue]:
        raise NotImplementedError


class PatternRule(Rule):
    """Rule based on regex pattern matching"""

    def check(self, content: str, file_path: str) -> List[DiagnosticIssue]:
        issues = []
        lines = content.split("\n")

        for pattern_str in self.patterns:
            try:
                pattern = re.compile(pattern_str, re.IGNORECASE)
            except re.error:
                continue

            for i, line in enumerate(lines, 1):
                match = pattern.search(line)
                if match:
                    snippet = line.strip()[:120]
                    issues.append(DiagnosticIssue(
                        rule_id=self.id,
                        severity=self.severity,
                        message=self.description,
                        file_path=file_path,
                        line=i,
                        column=match.start() + 1,
                        framework="",
                        category=self.category,
                        fix_suggestion=self.fix_suggestion,
                        code_snippet=snippet,
                    ))

        return issues


class MultiLinePatternRule(Rule):
    """Rule that checks patterns across multiple lines"""

    def __init__(self):
        self.multi_line_patterns: List[Dict[str, Any]] = []

    def check(self, content: str, file_path: str) -> List[DiagnosticIssue]:
        issues = []
        lines = content.split("\n")

        for mp in self.multi_line_patterns:
            pattern = mp.get("pattern", "")
            context_lines = mp.get("context_lines", 0)
            try:
                compiled = re.compile(pattern, re.IGNORECASE | re.DOTALL)
            except re.error:
                continue

            for i, line in enumerate(lines):
                match = compiled.search(line)
                if match:
                    start = max(0, i - context_lines)
                    end = min(len(lines), i + context_lines + 1)
                    snippet = "\n".join(lines[start:end])
                    issues.append(DiagnosticIssue(
                        rule_id=self.id,
                        severity=self.severity,
                        message=self.description,
                        file_path=file_path,
                        line=i + 1,
                        framework="",
                        category=self.category,
                        fix_suggestion=self.fix_suggestion,
                        code_snippet=snippet.strip()[:200],
                    ))

        return issues


# ═══════════════════════════════════════════════════════════════════════
# SECURITY RULES
# ═══════════════════════════════════════════════════════════════════════

class DangerousInnerHTML(PatternRule):
    """Detect dangerous innerHTML usage"""
    id = "SEC001"
    name = "dangerous-inner-html"
    description = "Using dangerouslySetInnerHTML can lead to XSS attacks. Sanitize input before rendering."
    severity = Severity.CRITICAL
    category = "Security"
    frameworks = [Framework.REACT]
    patterns = [
        r'dangerouslySetInnerHTML\s*=',
        r'v-html\s*=',
        r'innerHTML\s*=',
        r'\{\/\*\s*@html\s*\*\/\}',
    ]
    fix_suggestion = "Use a sanitization library like DOMPurify, or use textContent instead."


class HardcodedSecrets(PatternRule):
    """Detect hardcoded secrets and API keys"""
    id = "SEC002"
    name = "hardcoded-secrets"
    description = "Hardcoded secrets/API keys detected. Use environment variables instead."
    severity = Severity.CRITICAL
    category = "Security"
    frameworks = []
    patterns = [
        r'(?:api[_-]?key|apikey|secret[_-]?key|access[_-]?token|private[_-]?key)\s*[:=]\s*["\'][^"\']{8,}["\']',
        r'(?:password|passwd|pwd)\s*[:=]\s*["\'][^"\']{4,}["\']',
        r'(?:Bearer|Token)\s+["\'][A-Za-z0-9\-_\.]{20,}["\']',
        r'AIza[0-9A-Za-z\-_]{35}',  # Google API key pattern
        r'sk-[a-zA-Z0-9]{20,}',     # OpenAI key pattern
        r'ghp_[a-zA-Z0-9]{36}',     # GitHub PAT pattern
        r'xox[bposa]-[a-zA-Z0-9\-]{10,}',  # Slack tokens
    ]
    fix_suggestion = "Move secrets to environment variables or a secure vault."


class EvalUsage(PatternRule):
    """Detect eval() and similar dangerous functions"""
    id = "SEC003"
    name = "eval-usage"
    description = "eval() is a security risk and performance concern. Avoid using it."
    severity = Severity.ERROR
    category = "Security"
    frameworks = []
    patterns = [
        r'\beval\s*\(',
        r'\bnew\s+Function\s*\(',
        r'\bsetTimeout\s*\(\s*["\']',
        r'\bsetInterval\s*\(\s*["\']',
    ]
    fix_suggestion = "Use JSON.parse() for data, or Function.prototype.bind for dynamic code."


class InsecureHttp(PatternRule):
    """Detect insecure HTTP URLs"""
    id = "SEC004"
    name = "insecure-http"
    description = "Using HTTP instead of HTTPS for external resources."
    severity = Severity.WARNING
    category = "Security"
    frameworks = []
    patterns = [
        r'(?:src|href|action|url)\s*[:=]\s*["\']http://[^"\']*["\']',
    ]
    fix_suggestion = "Use HTTPS URLs for all external resources."


class CorsWildcard(PatternRule):
    """Detect overly permissive CORS configuration"""
    id = "SEC005"
    name = "cors-wildcard"
    description = "CORS wildcard (*) allows any origin. Restrict to specific domains in production."
    severity = Severity.WARNING
    category = "Security"
    frameworks = []
    patterns = [
        r'Access-Control-Allow-Origin\s*[:=]\s*["\']?\*["\']?',
        r'cors\(\s*["\']*\*["\']*\s*\)',
    ]
    fix_suggestion = "Specify allowed origins explicitly."


# ═══════════════════════════════════════════════════════════════════════
# PERFORMANCE RULES
# ═══════════════════════════════════════════════════════════════════════

class InlineStyles(PatternRule):
    """Detect inline styles that hurt performance"""
    id = "PERF001"
    name = "inline-styles"
    description = "Inline styles cause layout thrashing. Use CSS classes or CSS-in-JS solutions."
    severity = Severity.WARNING
    category = "Performance"
    frameworks = [Framework.REACT, Framework.VUE, Framework.ANGULAR]
    patterns = [
        r'style\s*=\s*\{\{.*\}\}',
        r'style\s*=\s*["\'][^"\']*:[^"\']*;[^"\']*["\']',
    ]
    fix_suggestion = "Extract styles to CSS classes or use a CSS-in-JS library."


class LargeBundleImport(PatternRule):
    """Detect importing entire libraries instead of specific modules"""
    id = "PERF002"
    name = "large-bundle-import"
    description = "Importing entire library increases bundle size. Import specific modules."
    severity = Severity.WARNING
    category = "Performance"
    frameworks = []
    patterns = [
        r'import\s+_\s+from\s+["\']lodash["\']',
        r'import\s+.*\s+from\s+["\']moment["\']',
        r'import\s+.*\s+from\s+["\']underscore["\']',
        r'import\s+Vue\s+from\s+["\']vue["\']',
    ]
    fix_suggestion = "Use lodash-es/path imports, dayjs instead of moment, or tree-shakeable alternatives."


class MissingImageDimensions(PatternRule):
    """Detect img tags without width/height (causes CLS)"""
    id = "PERF003"
    name = "missing-image-dimensions"
    description = "Images without explicit dimensions cause Cumulative Layout Shift (CLS)."
    severity = Severity.INFO
    category = "Performance"
    frameworks = []
    patterns = [
        r'<img\s+(?![^>]*\bwidth\s*=)(?![^>]*\bheight\s*=)[^>]*>',
        r'<img\s+(?![^>]*\bwidth\s*=)[^>]*?(?![^>]*\bheight\s*=)[^>]*?>',
    ]
    fix_suggestion = "Add width and height attributes or use aspect-ratio CSS."


class ConsoleLogProduction(PatternRule):
    """Detect console.log statements"""
    id = "PERF004"
    name = "console-log-production"
    description = "console.log statements should be removed in production builds."
    severity = Severity.INFO
    category = "Performance"
    frameworks = []
    patterns = [
        r'console\.(log|debug|info|warn|error|trace)\s*\(',
    ]
    fix_suggestion = "Remove or use a logging library with environment-aware levels."


class ExpensiveRenderPattern(PatternRule):
    """Detect expensive render patterns"""
    id = "PERF005"
    name = "expensive-render"
    description = "Complex expressions in render can cause performance issues. Memoize expensive computations."
    severity = Severity.WARNING
    category = "Performance"
    frameworks = [Framework.REACT]
    patterns = [
        r'\.filter\s*\(.*\)\.map\s*\(.*\)\.sort\s*\(',
        r'JSON\.stringify\s*\([^)]{50,}\)',
        r'new\s+Date\s*\(\)\.toLocale',
    ]
    fix_suggestion = "Use useMemo/useMemoizedCallback for expensive computations."


class UnoptimizedListRendering(PatternRule):
    """Detect lists without virtualization or key props"""
    id = "PERF006"
    name = "unoptimized-list"
    description = "Large lists should use virtualization. Always provide unique key props."
    severity = Severity.WARNING
    category = "Performance"
    frameworks = [Framework.REACT, Framework.VUE]
    patterns = [
        r'\.map\s*\([^)]*\)\s*=>\s*<[^>]*(?!key=)',
        r'v-for\s*=\s*["\'][^"\']*["\'](?![^>]*:key)',
    ]
    fix_suggestion = "Add unique key props and consider virtualization for large lists (react-window, vue-virtual-scroller)."


# ═══════════════════════════════════════════════════════════════════════
# ARCHITECTURE RULES
# ═══════════════════════════════════════════════════════════════════════

class GodComponent(PatternRule):
    """Detect overly large components"""
    id = "ARCH001"
    name = "god-component"
    description = "Component exceeds 300 lines. Consider breaking into smaller, focused components."
    severity = Severity.WARNING
    category = "Architecture"
    frameworks = []
    patterns = []  # Handled by line count check

    def check(self, content: str, file_path: str) -> List[DiagnosticIssue]:
        issues = []
        line_count = len(content.split("\n"))
        if line_count > 300:
            issues.append(DiagnosticIssue(
                rule_id=self.id,
                severity=self.severity,
                message=f"File has {line_count} lines (max recommended: 300). Consider splitting into smaller modules.",
                file_path=file_path,
                line=line_count,
                category=self.category,
                fix_suggestion="Extract reusable logic into custom hooks/composables and split UI into sub-components.",
            ))
        return issues


class PropDrilling(PatternRule):
    """Detect deep prop passing (potential code smell)"""
    id = "ARCH002"
    name = "prop-drilling"
    description = "Props passed through 3+ levels. Consider using Context API or state management."
    severity = Severity.INFO
    category = "Architecture"
    frameworks = [Framework.REACT, Framework.VUE]
    patterns = [
        r'(?:props|attributes)\.\w+\.\w+\.\w+',
    ]
    fix_suggestion = "Use Context API (React), Provide/Inject (Vue), or a state management library."


class DirectDOMManipulation(PatternRule):
    """Detect direct DOM manipulation in framework code"""
    id = "ARCH003"
    name = "direct-dom-manipulation"
    description = "Direct DOM manipulation bypasses framework's virtual DOM. Use framework APIs."
    severity = Severity.WARNING
    category = "Architecture"
    frameworks = [Framework.REACT, Framework.VUE, Framework.ANGULAR]
    patterns = [
        r'document\.getElementById\s*\(',
        r'document\.querySelector\s*\(',
        r'document\.getElementsBy',
        r'\.addEventListener\s*\(',
        r'\.removeChild\s*\(',
    ]
    fix_suggestion = "Use refs (React), template refs (Vue), or ViewChild (Angular)."


class MixedConcerns(PatternRule):
    """Detect files mixing different concerns"""
    id = "ARCH004"
    name = "mixed-concerns"
    description = "File mixes API calls, business logic, and UI. Separate concerns for maintainability."
    severity = Severity.INFO
    category = "Architecture"
    frameworks = []
    patterns = [
        r'fetch\s*\(.*\).*return\s*<',
        r'axios\.[a-z]+\(.*\).*return\s*<',
    ]
    fix_suggestion = "Extract API calls into service/hook layers."


class IndexAsKey(PatternRule):
    """Detect using array index as key in lists"""
    id = "ARCH005"
    name = "index-as-key"
    description = "Using array index as key can cause rendering bugs. Use stable unique identifiers."
    severity = Severity.WARNING
    category = "Architecture"
    frameworks = [Framework.REACT, Framework.VUE]
    patterns = [
        r'key\s*=\s*\{index\}',
        r'key\s*=\s*["\']index["\']',
        r':key\s*=\s*["\']index["\']',
        r':key\s*=\s*["\']i["\']',
        r'key=\{i\}',
    ]
    fix_suggestion = "Use unique identifiers from your data (id, uuid) as keys."


# ═══════════════════════════════════════════════════════════════════════
# ACCESSIBILITY RULES
# ═══════════════════════════════════════════════════════════════════════

class MissingAltText(PatternRule):
    """Detect images without alt text"""
    id = "A11Y001"
    name = "missing-alt-text"
    description = "Image missing alt attribute. Screen readers cannot describe the image."
    severity = Severity.ERROR
    category = "Accessibility"
    frameworks = []
    patterns = [
        r'<img\s+(?![^>]*\balt\s*=)',
        r'<img\s+[^>]*?(?<!alt="")\s*(?<!alt=\{""\})>',
    ]
    fix_suggestion = "Add descriptive alt text: <img src='...' alt='Description of image' />"


class MissingLabel(PatternRule):
    """Detect form inputs without labels"""
    id = "A11Y002"
    name = "missing-label"
    description = "Form input missing associated label. Use <label> with htmlFor or aria-label."
    severity = Severity.ERROR
    category = "Accessibility"
    frameworks = []
    patterns = [
        r'<input\s+(?![^>]*\b(id=["\'][^"\']+["\']|aria-label|placeholder))[^>]*>',
        r'<select\s+(?![^>]*\b(id=["\'][^"\']+["\']|aria-label))[^>]*>',
        r'<textarea\s+(?![^>]*\b(id=["\'][^"\']+["\']|aria-label))[^>]*>',
    ]
    fix_suggestion = "Wrap input in <label> or add aria-label attribute."


class LowContrast(PatternRule):
    """Detect potential low contrast color values"""
    id = "A11Y003"
    name = "low-contrast"
    description = "Color value may not meet WCAG contrast ratio (4.5:1 for text)."
    severity = Severity.INFO
    category = "Accessibility"
    frameworks = []
    patterns = [
        r'(?:color|background-color|backgroundColor)\s*[:=]\s*["\']#(?:eee|ddd|ccc|bbb|aaa|999|888|f[0-6]{1}[0-9a-f]|0[0-9a-f]{2})["\']',
    ]
    fix_suggestion = "Ensure text/background contrast ratio meets WCAG AA (4.5:1) or AAA (7:1)."


class MissingRole(PatternRule):
    """Detect clickable divs without proper roles"""
    id = "A11Y004"
    name = "missing-role"
    description = "Clickable div/span should have role='button' and keyboard support."
    severity = Severity.WARNING
    category = "Accessibility"
    frameworks = []
    patterns = [
        r'<div\s+[^>]*?onClick[^>]*?(?!role=)',
        r'<span\s+[^>]*?onClick[^>]*?(?!role=)',
        r'<div\s+[^>]*?on:click[^>]*?(?!role=)',
    ]
    fix_suggestion = "Use <button> element or add role='button' and tabIndex/keyboard handlers."


# ═══════════════════════════════════════════════════════════════════════
# CORRECTNESS RULES
# ═══════════════════════════════════════════════════════════════════════

class MissingErrorBoundary(PatternRule):
    """Detect React apps without error boundaries"""
    id = "CORR001"
    name = "missing-error-boundary"
    description = "Consider adding Error Boundaries to prevent UI crashes from propagating."
    severity = Severity.INFO
    category = "Correctness"
    frameworks = [Framework.REACT]
    patterns = [
        r'componentDidCatch|getDerivedStateFromError',
    ]
    fix_suggestion = "Wrap components with Error Boundaries to gracefully handle runtime errors."


class AnyTypeUsage(PatternRule):
    """Detect 'any' type usage in TypeScript"""
    id = "CORR002"
    name = "any-type-usage"
    description = "Using 'any' type defeats TypeScript's type safety. Use specific types."
    severity = Severity.WARNING
    category = "Correctness"
    frameworks = []
    patterns = [
        r':\s*any\b',
        r'as\s+any\b',
        r'<any>',
        r':\s*any\[',
    ]
    fix_suggestion = "Replace 'any' with proper type definitions or 'unknown' for truly unknown types."


class EmptyCatchBlock(PatternRule):
    """Detect empty catch blocks"""
    id = "CORR003"
    name = "empty-catch-block"
    description = "Empty catch block silently swallows errors. At least log the error."
    severity = Severity.WARNING
    category = "Correctness"
    frameworks = []
    patterns = [
        r'catch\s*\([^)]*\)\s*\{\s*\}',
        r'catch\s*\{\s*\}',
    ]
    fix_suggestion = "Add error logging or handling in catch blocks."


class UnusedImportPattern(PatternRule):
    """Detect potentially unused imports"""
    id = "CORR004"
    name = "unused-import"
    description = "Import detected but no usage found in file. Consider removing unused imports."
    severity = Severity.INFO
    category = "Correctness"
    frameworks = []
    patterns = []  # Handled by specific logic

    def check(self, content: str, file_path: str) -> List[DiagnosticIssue]:
        issues = []
        lines = content.split("\n")
        import_pattern = re.compile(
            r'^import\s+(?:(?:\{[^}]*\}|\*\s+as\s+\w+|\w+)\s+from\s+)?["\']([^"\']+)["\']',
            re.MULTILINE
        )

        imports = []
        for i, line in enumerate(lines):
            match = import_pattern.match(line.strip())
            if match:
                imports.append((i + 1, match.group(1), line.strip()))

        # Check for default imports
        default_import = re.compile(r'^import\s+(\w+)\s+from\s+["\']([^"\']+)["\']', re.MULTILINE)
        for i, line in enumerate(lines):
            match = default_import.match(line.strip())
            if match:
                var_name = match.group(1)
                # Check if var_name is used elsewhere in the file
                usage_count = len(re.findall(r'\b' + re.escape(var_name) + r'\b', content))
                if usage_count <= 1:  # Only the import itself
                    issues.append(DiagnosticIssue(
                        rule_id=self.id,
                        severity=Severity.INFO,
                        message=f"Import '{var_name}' from '{match.group(2)}' appears unused.",
                        file_path=file_path,
                        line=i + 1,
                        category=self.category,
                        fix_suggestion="Remove unused imports to reduce bundle size.",
                        code_snippet=line.strip()[:120],
                    ))

        return issues


class StrictModeMissing(PatternRule):
    """Detect React apps without StrictMode"""
    id = "CORR005"
    name = "strict-mode-missing"
    description = "React.StrictMode helps identify potential issues during development."
    severity = Severity.INFO
    category = "Correctness"
    frameworks = [Framework.REACT]
    patterns = [
        r'Render\s+App\s+\/>|root\.render\s*\(<App',
    ]
    fix_suggestion = "Wrap your app with <React.StrictMode> to catch common mistakes."


# ═══════════════════════════════════════════════════════════════════════
# BUNDLE SIZE RULES
# ═══════════════════════════════════════════════════════════════════════

class HeavyDependency(PatternRule):
    """Detect imports of known heavy libraries"""
    id = "BUNDLE001"
    name = "heavy-dependency"
    description = "This library significantly increases bundle size. Consider lighter alternatives."
    severity = Severity.WARNING
    category = "Bundle Size"
    frameworks = []
    patterns = [
        r'from\s+["\']moment["\']',
        r'from\s+["\']jquery["\']',
        r'from\s+["\']bootstrap["\']',
        r'from\s+["\']@material-ui/core["\']',
        r'from\s+["\']antd["\']',
    ]
    fix_suggestion = "moment→dayjs, jquery→native DOM, bootstrap→Tailwind, MUI→Mantine/Headless UI."


class DuplicateDependencyImport(PatternRule):
    """Detect importing from same library in different styles"""
    id = "BUNDLE002"
    name = "duplicate-dependency-import"
    description = "Same library imported differently. Consolidate imports."
    severity = Severity.INFO
    category = "Bundle Size"
    frameworks = []
    patterns = []  # Handled by specific logic

    def check(self, content: str, file_path: str) -> List[DiagnosticIssue]:
        issues = []
        import_pattern = re.compile(r'from\s+["\']([^"\']+)["\']', re.MULTILINE)
        imports = import_pattern.findall(content)

        seen = {}
        for imp in imports:
            base = imp.split("/")[0]
            if base in seen and seen[base] != imp:
                issues.append(DiagnosticIssue(
                    rule_id=self.id,
                    severity=Severity.INFO,
                    message=f"Library '{base}' imported from multiple paths: '{seen[base]}' and '{imp}'.",
                    file_path=file_path,
                    category=self.category,
                    fix_suggestion="Consolidate imports to a single path for better tree-shaking.",
                ))
            seen[base] = imp

        return issues


# ═══════════════════════════════════════════════════════════════════════
# RULE REGISTRY
# ═══════════════════════════════════════════════════════════════════════

ALL_RULES = [
    # Security
    DangerousInnerHTML(),
    HardcodedSecrets(),
    EvalUsage(),
    InsecureHttp(),
    CorsWildcard(),
    # Performance
    InlineStyles(),
    LargeBundleImport(),
    MissingImageDimensions(),
    ConsoleLogProduction(),
    ExpensiveRenderPattern(),
    UnoptimizedListRendering(),
    # Architecture
    GodComponent(),
    PropDrilling(),
    DirectDOMManipulation(),
    MixedConcerns(),
    IndexAsKey(),
    # Accessibility
    MissingAltText(),
    MissingLabel(),
    LowContrast(),
    MissingRole(),
    # Correctness
    MissingErrorBoundary(),
    AnyTypeUsage(),
    EmptyCatchBlock(),
    UnusedImportPattern(),
    StrictModeMissing(),
    # Bundle Size
    HeavyDependency(),
    DuplicateDependencyImport(),
]


def get_rules_by_category(category: str) -> list:
    """Get all rules matching a category"""
    return [r for r in ALL_RULES if r.category.lower() == category.lower()]


def get_rules_by_framework(framework: Framework) -> list:
    """Get rules applicable to a specific framework"""
    return [r for r in ALL_RULES if not r.frameworks or framework in r.frameworks]


def get_rule_by_id(rule_id: str) -> Optional[Rule]:
    """Get a specific rule by ID"""
    for r in ALL_RULES:
        if r.id == rule_id:
            return r
    return None
