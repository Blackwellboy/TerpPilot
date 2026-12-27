"""Run the checks for the Android version:  python lab/check.py      needs a JDK 17 or 21 (JAVA_HOME), and the internet the first time"""
import os
from pathlib import Path
import re
import subprocess
import sys
import xml.etree.ElementTree as ET

ROOT = Path(__file__).resolve().parents[1]
MODULES = [m for m in ("core",) if (ROOT / m).is_dir()]


def check_private():
    """Nobody's own folders, keys or name. Only file names and line numbers are printed. TERP_PRIVATE_WORDS holds more words, with commas between them."""
    private = os.getenv("TERP_PRIVATE_WORDS", "").split(",")
    owner = Path.home().name
    if len(owner) > 3 and owner.lower() not in ("user", "root", "runner", "admin", "administrator"):
        private.append(owner)
    patterns = [r"[a-z]:[\\/]+users[\\/]", r"/(?:Users|home)/[\w.-]+/", r"\bsk-(?:ant-)?[A-Za-z0-9_-]{24,}", r"-----BEGIN (?:RSA |EC )?PRIVATE KEY-----"]
    patterns.extend(r"(?<!\w)" + re.escape(w.strip()) + r"(?!\w)" for w in private if w.strip())
    words = re.compile("|".join(patterns), re.I)
    files = list(ROOT.glob("*.kts")) + list(ROOT.glob("*.md")) + list((ROOT / "lab").glob("*.py"))
    for module in MODULES:
        files += [ROOT / module / "build.gradle.kts", *(ROOT / module / "src").rglob("*.kt")]
    return [f"{path.relative_to(ROOT)}:{n}: possible private words" for path in files
            for n, line in enumerate(path.read_text(encoding="utf-8").splitlines(), 1) if words.search(line)]


def main():
    problems = check_private()
    print("private words", "FAIL" if problems else "OK", flush=True)
    gradle = str(ROOT / ("gradlew.bat" if os.name == "nt" else "gradlew"))
    if subprocess.run([gradle, "--continue", *(f":{m}:test" for m in MODULES)], cwd=ROOT).returncode:
        problems.append("Tests or build failed. The first lines above say where.")
    for module in MODULES:
        count = sum(int(ET.parse(path).getroot().attrib["tests"]) for path in (ROOT / module / "build/test-results/test").glob("TEST-*.xml"))
        print(f"{module}: {count} tests")
        if not count:
            problems.append(f"No {module} tests found")
    for problem in problems:
        print("FAIL", problem)
    print("CHECKS FAILED" if problems else "ALL CHECKS PASSED")
    return int(bool(problems))


if __name__ == "__main__":
    sys.exit(main())
