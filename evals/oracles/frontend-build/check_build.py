"""Build the production page with Vite. Rendered design is assessed in visual review."""

import json
import re
import subprocess
import sys
import tempfile
from pathlib import Path


# A small reference project can still fit after a larger build exhausts the host's resources.
OS_CODE = r"(?:ENOSPC|EDQUOT|EIO|ENOMEM|EMFILE|ENFILE|EACCES|EPERM|EROFS)"
RESOURCE_ERROR = re.compile(
    rf"^\s*(?:(?:\w*Error|Caused by):\s*)?{OS_CODE}:"
    rf"|^\s*code:\s*['\"]{OS_CODE}['\"],?\s*$"
    r"|^\s*FATAL ERROR:[^\r\n]*(?:out of memory|allocation failed)"
    r"|^\s*(?:(?:\w*Error|Caused by):\s*)?(?:no space left on device|disk quota exceeded"
    r"|(?:there is )?not enough space on the disk|input/output error|read-only file system"
    r"|too many open files)[.,]?\s*\(os error \d+\)",
    re.IGNORECASE | re.MULTILINE,
)


def build(vite: Path, project: Path, output: Path) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        ["node", str(vite), "build", "--outDir", str(output), "--emptyOutDir", "--logLevel", "error"],
        cwd=project,
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
    )


def check_fixture_tooling(project: Path) -> None:
    # These two imports run in Node in each fixture's Vite config. A declared but unusable
    # installation is a setup failure; a removed dependency or malformed manifest is candidate input.
    try:
        manifest = json.loads((project / "package.json").read_bytes())
    except FileNotFoundError, ValueError:
        return
    if not isinstance(manifest, dict):
        return
    groups = (manifest.get("dependencies"), manifest.get("devDependencies"))
    imports = []
    for name, module in (("@vitejs/plugin-react", "@vitejs/plugin-react"), ("vitest", "vitest/config")):
        if any(isinstance(group, dict) and name in group for group in groups):
            imports.append(module)
    if imports:
        subprocess.run(
            [
                "node",
                "--input-type=module",
                "-e",
                "for (const name of process.argv.slice(1)) await import(name)",
                *imports,
            ],
            cwd=project,
            check=True,
        )


def main() -> int:
    vite = Path("node_modules/vite/bin/vite.js").resolve()
    if not vite.is_file():
        raise RuntimeError("Vite is missing from the installed fixture dependencies")
    with tempfile.TemporaryDirectory(prefix="frontend-build-") as directory:
        scratch = Path(directory)
        output = scratch / "dist"
        result = build(vite, Path.cwd(), output)
        if result.returncode == 0 and (output / "index.html").is_file():
            return 0
        if not 0 <= result.returncode <= 255:
            raise RuntimeError(f"Vite was interrupted (exit {result.returncode})")
        diagnostics = result.stdout + result.stderr
        # Vite also prints the candidate's source excerpt. Match diagnostic headers and errno
        # fields on stderr so a string such as "Out of memory" in that excerpt cannot change the grade.
        if result.returncode and RESOURCE_ERROR.search(result.stderr):
            raise RuntimeError("Vite reported a resource or filesystem error:\n" + diagnostics[-3000:])
        check_fixture_tooling(Path.cwd())
        # Exercise the compiler and output filesystem independently of the candidate's source/config.
        reference = scratch / "reference"
        reference.mkdir()
        (reference / "index.html").write_text(
            '<!doctype html><script type="module" src="/main.js"></script>',
            encoding="utf-8",
        )
        (reference / "main.js").write_text("document.title = 'Build control';", encoding="utf-8")
        reference_output = scratch / "reference-dist"
        control = build(vite, reference, reference_output)
        if control.returncode or not (reference_output / "index.html").is_file():
            raise RuntimeError("Vite could not build the reference page:\n" + (control.stdout + control.stderr)[-3000:])
        message = (
            "The production build failed:\n" + diagnostics[-3000:]
            if result.returncode
            else ("The build exited without producing index.html")
        )
        print(message, file=sys.stderr)
        return 10


if __name__ == "__main__":
    raise SystemExit(main())
