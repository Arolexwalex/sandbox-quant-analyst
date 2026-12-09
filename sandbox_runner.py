from dataclasses import dataclass
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile


@dataclass
class ExecutionResult:
    success: bool
    stdout: str
    stderr: str
    mode: str


def _run_in_local_isolated_sandbox(
    code: str,
    data_csv: str = "data/prices.csv",
    timeout_seconds: int = 20,
) -> ExecutionResult:
    """Execute Python code in an isolated temp folder with a hard timeout."""
    with tempfile.TemporaryDirectory(prefix="quant_sandbox_") as tmp_dir:
        tmp_path = Path(tmp_dir)
        src_csv = Path(data_csv)
        if src_csv.exists():
            shutil.copy2(src_csv, tmp_path / "prices.csv")

        script_path = tmp_path / "analysis.py"
        script_path.write_text(code, encoding="utf-8")

        try:
            proc = subprocess.run(
                [sys.executable, "-I", str(script_path)],
                cwd=tmp_path,
                capture_output=True,
                text=True,
                timeout=timeout_seconds,
                env={"PATH": os.environ.get("PATH", ""), "PYTHONIOENCODING": "utf-8"},
            )
            return ExecutionResult(
                success=(proc.returncode == 0),
                stdout=proc.stdout.strip(),
                stderr=proc.stderr.strip(),
                mode="local_isolated",
            )
        except subprocess.TimeoutExpired:
            return ExecutionResult(
                success=False,
                stdout="",
                stderr=f"Execution timed out after {timeout_seconds}s.",
                mode="local_isolated",
            )


def _run_in_e2b_sandbox(
    code: str,
    data_csv: str = "data/prices.csv",
    timeout_seconds: int = 30,
) -> ExecutionResult:
    """Execute Python code inside an E2B Code Interpreter sandbox."""
    from e2b_code_interpreter import Sandbox

    sandbox = Sandbox.create(timeout=timeout_seconds + 30)
    try:
        src_csv = Path(data_csv)
        if src_csv.exists():
            sandbox.files.write("prices.csv", src_csv.read_text(encoding="utf-8"))

        execution = sandbox.run_code(code, timeout=timeout_seconds)
        stdout = "\n".join(execution.logs.stdout).strip()
        stderr_lines = list(execution.logs.stderr)
        if execution.error:
            stderr_lines.append(f"{execution.error.name}: {execution.error.value}")
        stderr = "\n".join(stderr_lines).strip()

        return ExecutionResult(
            success=(execution.error is None),
            stdout=stdout,
            stderr=stderr,
            mode="e2b",
        )
    finally:
        sandbox.kill()


def run_sandbox_code(
    code: str,
    data_csv: str = "data/prices.csv",
    timeout_seconds: int = 20,
) -> ExecutionResult:
    """Run Python code in E2B if E2B_API_KEY is configured; otherwise use local isolated sandbox."""
    if os.environ.get("E2B_API_KEY", "").strip():
        return _run_in_e2b_sandbox(code, data_csv=data_csv, timeout_seconds=timeout_seconds)
    return _run_in_local_isolated_sandbox(code, data_csv=data_csv, timeout_seconds=timeout_seconds)


if __name__ == "__main__":
    test_script = """
import pandas as pd

df = pd.read_csv("prices.csv", index_col="Date")
returns = df.pct_change().dropna()
print("Mean daily return (%):", (returns.mean() * 100).round(4).to_dict())
print("Daily volatility (%):", (returns.std() * 100).round(4).to_dict())
"""
    res = run_sandbox_code(test_script)
    print("Mode:", res.mode, "| Success:", res.success)
    print("STDOUT:\n", res.stdout)
    if res.stderr:
        print("STDERR:\n", res.stderr)
