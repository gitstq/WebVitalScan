"""
Tests for WebVitalScan diagnostic engine
"""
import os
import sys
import tempfile
import shutil

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from src.scanner import Scanner
from src.engine import (
    detect_framework, Framework, Severity,
    calculate_score, should_scan_file, collect_files,
)
from src.rules import ALL_RULES, get_rules_by_category
from src.reporters import (
    format_terminal_report, format_json_report,
    format_html_report, format_sarif_report,
)


def create_test_project(base_dir):
    """Create a test project with various frontend files"""
    os.makedirs(base_dir, exist_ok=True)

    # React component with issues
    react_file = os.path.join(base_dir, "App.jsx")
    with open(react_file, "w") as f:
        f.write("""
import React from 'react';
import _ from 'lodash';
import moment from 'moment';

const App = () => {
    const data = fetch('/api/data').then(r => r.json());
    const html = { __html: '<div>test</div>' };

    return (
        <div>
            <img src="/photo.jpg" />
            <div onClick={() => {}}>Click me</div>
            <input type="text" />
            <div dangerouslySetInnerHTML={html} />
            {items.map((item, index) => (
                <div key={index}>{item.name}</div>
            ))}
            {console.log('debug')}
            <div style={{ color: 'red', fontSize: '16px' }}>
                Content
            </div>
        </div>
    );
};

export default App;
""")

    # Vue component with issues
    vue_file = os.path.join(base_dir, "Counter.vue")
    with open(vue_file, "w") as f:
        f.write("""
<template>
    <div>
        <button @click="count++">Count: {{ count }}</button>
        <img src="/logo.png" />
        <div v-html="userInput"></div>
        <input type="email" />
        <div v-for="(item, i) in items" :key="i">
            {{ item.name }}
        </div>
    </div>
</template>

<script setup>
import { ref } from 'vue';

const api_key = 'sk-1234567890abcdefghijklmnop';
const count = ref(0);
const items = ref([]);
console.log('Vue component loaded');

try {
    dangerousOperation();
} catch(e) {
}

document.getElementById('app');
</script>
""")

    # Generic JS file with security issues
    js_file = os.path.join(base_dir, "utils.js")
    with open(js_file, "w") as f:
        f.write("""
// Utility functions
const API_KEY = 'ghp_test1234567890abcdefghijklmnopqrstuv';
const password = 'super_secret_password';

function processData(data) {
    const result = eval(data);
    fetch('http://example.com/api', {
        method: 'POST',
        body: JSON.stringify(data),
    });
    return result;
}

function getUser(id) {
    return fetch('http://api.example.com/users/' + id);
}
""")

    # HTML file
    html_file = os.path.join(base_dir, "index.html")
    with open(html_file, "w") as f:
        f.write("""<!DOCTYPE html>
<html>
<head>
    <title>Test Page</title>
    <link href="http://cdn.example.com/style.css" rel="stylesheet">
</head>
<body>
    <img src="/banner.jpg">
    <form>
        <input type="text" name="username">
        <input type="password" name="pass">
        <button type="submit">Submit</button>
    </form>
    <script src="http://cdn.example.com/app.js"></script>
</body>
</html>
""")

    # Clean file (no issues expected)
    clean_file = os.path.join(base_dir, "clean.tsx")
    with open(clean_file, "w") as f:
        f.write("""
import React from 'react';

interface CleanProps {
    title: string;
    count: number;
}

export const CleanComponent: React.FC<CleanProps> = ({ title, count }) => {
    return (
        <div role="region" aria-label={title}>
            <h1>{title}</h1>
            <p>Count: {count}</p>
            <img src="/photo.jpg" alt="A beautiful photo" width={800} height={600} />
            <label htmlFor="search-input">Search</label>
            <input id="search-input" type="search" aria-label="Search items" />
        </div>
    );
};
""")

    # Create node_modules (should be excluded)
    os.makedirs(os.path.join(base_dir, "node_modules", "react"), exist_ok=True)
    with open(os.path.join(base_dir, "node_modules", "react", "index.js"), "w") as f:
        f.write("// should be ignored\n")

    return base_dir


def test_framework_detection():
    """Test framework detection"""
    print("Testing framework detection...")

    # React
    content = "import React from 'react';\nexport default () => <div />;"
    assert detect_framework("test.jsx", content) == Framework.REACT

    # Vue
    content = '<template><div></div></template>\n<script setup>\nimport { ref } from "vue";\n</script>'
    assert detect_framework("test.vue", content) == Framework.VUE

    # Svelte
    content = '<script>\nimport { onMount } from "svelte";\n</script>'
    assert detect_framework("test.svelte", content) == Framework.SVELTE

    # HTML
    content = '<!DOCTYPE html><html><body></body></html>'
    assert detect_framework("test.html", content) == Framework.HTML

    # Angular
    content = '@Component({selector: "app-root"})\nexport class AppComponent {}'
    assert detect_framework("test.ts", content) == Framework.ANGULAR

    print("  ✅ Framework detection tests passed")


def test_should_scan_file():
    """Test file filtering"""
    print("Testing file filtering...")

    assert should_scan_file("/project/src/App.jsx") == True
    assert should_scan_file("/project/node_modules/react/index.js") == False
    assert should_scan_file("/project/dist/bundle.js") == False
    assert should_scan_file("/project/.git/config") == False
    assert should_scan_file("/project/src/styles.css") == False

    print("  ✅ File filtering tests passed")


def test_score_calculation():
    """Test health score calculation"""
    print("Testing score calculation...")

    from src.engine import DiagnosticIssue

    # No issues = 100
    score = calculate_score([], 100)
    assert score == 100.0

    # Some issues
    issues = [
        DiagnosticIssue(rule_id="TEST", severity=Severity.WARNING, message="test", file_path="test.jsx"),
        DiagnosticIssue(rule_id="TEST2", severity=Severity.INFO, message="test2", file_path="test.jsx"),
    ]
    score = calculate_score(issues, 100)
    assert 80 < score < 100

    # Many critical issues
    issues = [
        DiagnosticIssue(rule_id="TEST", severity=Severity.CRITICAL, message="test", file_path="test.jsx"),
    ] * 10
    score = calculate_score(issues, 50)
    assert score < 50

    print("  ✅ Score calculation tests passed")


def test_scanner():
    """Test full scan"""
    print("Testing full scan...")

    with tempfile.TemporaryDirectory() as tmpdir:
        create_test_project(tmpdir)
        scanner = Scanner(tmpdir)
        result = scanner.scan()

        assert result.total_files >= 4  # At least our test files
        assert result.total_issues > 0
        assert result.overall_score < 100
        assert len(result.frameworks_detected) > 0
        assert "react" in result.frameworks_detected or "vue" in result.frameworks_detected

        print(f"  📊 Score: {result.overall_score}, Issues: {result.total_issues}, Files: {result.total_files}")
        print(f"  🧩 Frameworks: {result.frameworks_detected}")
        print("  ✅ Scanner tests passed")


def test_reporters():
    """Test report formatting"""
    print("Testing report formatters...")

    with tempfile.TemporaryDirectory() as tmpdir:
        create_test_project(tmpdir)
        scanner = Scanner(tmpdir)
        result = scanner.scan()

        # Terminal report
        terminal = format_terminal_report(result)
        assert "WebVitalScan" in terminal
        assert "Health Score" in terminal

        # JSON report
        json_report = format_json_report(result)
        import json
        parsed = json.loads(json_report)
        assert parsed["overall_score"] == result.overall_score

        # HTML report
        html_report = format_html_report(result)
        assert "<!DOCTYPE html>" in html_report
        assert "WebVitalScan" in html_report

        # SARIF report
        sarif_report = format_sarif_report(result)
        sarif = json.loads(sarif_report)
        assert sarif["$schema"]
        assert sarif["runs"][0]["tool"]["driver"]["name"] == "WebVitalScan"

        print("  ✅ Reporter tests passed")


def test_exclude_patterns():
    """Test exclude patterns"""
    print("Testing exclude patterns...")

    with tempfile.TemporaryDirectory() as tmpdir:
        create_test_project(tmpdir)
        scanner = Scanner(tmpdir, exclude_patterns=[r"test_|spec_"])
        result = scanner.scan()

        # Should still scan our files (they don't match exclude)
        assert result.total_files >= 4

        print("  ✅ Exclude pattern tests passed")


def test_rules_registry():
    """Test rule registry"""
    print("Testing rule registry...")

    assert len(ALL_RULES) >= 20

    security_rules = get_rules_by_category("Security")
    assert len(security_rules) >= 3

    perf_rules = get_rules_by_category("Performance")
    assert len(perf_rules) >= 3

    print(f"  📋 Total rules: {len(ALL_RULES)}")
    print("  ✅ Rule registry tests passed")


def run_all_tests():
    """Run all tests"""
    print("\n" + "=" * 60)
    print("🏥 WebVitalScan Test Suite")
    print("=" * 60 + "\n")

    tests = [
        test_framework_detection,
        test_should_scan_file,
        test_score_calculation,
        test_rules_registry,
        test_scanner,
        test_reporters,
        test_exclude_patterns,
    ]

    passed = 0
    failed = 0

    for test in tests:
        try:
            test()
            passed += 1
        except Exception as e:
            print(f"  ❌ {test.__name__} FAILED: {e}")
            import traceback
            traceback.print_exc()
            failed += 1

    print("\n" + "=" * 60)
    print(f"  Results: {passed} passed, {failed} failed")
    print("=" * 60 + "\n")

    return failed == 0


if __name__ == "__main__":
    success = run_all_tests()
    sys.exit(0 if success else 1)
