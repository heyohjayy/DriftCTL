"""Protect scan inputs and publish a report only after the audit append succeeds."""

from contextlib import contextmanager
from pathlib import Path
from tempfile import NamedTemporaryFile
from typing import Iterator


def _terraform_file(path: Path) -> bool:
    name = path.name.lower()
    return (
        name.endswith((".tf", ".tf.json", ".tfvars", ".tfvars.json", ".tfstate", ".tfplan"))
        or ".tfstate." in name
        or name == ".terraform.lock.hcl"
    )


def _same_file(first: Path, second: Path) -> bool:
    if first == second:
        return True
    try:
        return first.samefile(second)
    except FileNotFoundError:
        return False


def _project_inputs(root: Path) -> Iterator[Path]:
    # Inspect only the project root, backend metadata and local workspaces.
    for path in root.iterdir():
        if _terraform_file(path) and path.is_file():
            yield path
    for folder in (root / ".terraform", root / "terraform.tfstate.d"):
        if folder.is_dir():
            for path in folder.glob("**/*.tfstate*"):
                if path.is_file():
                    yield path


def validate_output_paths(
    report: Path, audit: Path, expected: Path | None, live: Path | None,
    terraform_dir: Path | None, config: Path | None,
) -> None:
    inputs = {p.resolve() for p in (expected, live, config, Path("driftctl.toml")) if p}
    if terraform_dir:
        inputs.update(p.resolve() for p in _project_inputs(terraform_dir))

    for path in (report, audit):
        if path.is_symlink() or (path.exists() and not path.is_file()):
            raise ValueError(f"Invalid output path {path}. Select a regular file.")
        resolved = path.resolve()
        if (_terraform_file(resolved) or resolved.name.lower() == "driftctl.toml"
                or any(_same_file(resolved, source) for source in inputs)):
            raise ValueError(f"Output path {path} overlaps a scan input. Choose a separate file.")

    first, second = report.resolve(), audit.resolve()
    if _same_file(first, second) or first in second.parents or second in first.parents:
        raise ValueError("Report and audit paths overlap. Choose two separate files.")


@contextmanager
def pending_report(path: Path, markdown: str) -> Iterator[None]:
    """Keep the previous report in place until the caller finishes writing the audit."""
    path.parent.mkdir(parents=True, exist_ok=True)
    stream = NamedTemporaryFile(mode="w", encoding="utf-8", dir=path.parent, delete=False)
    temporary = Path(stream.name)
    try:
        with stream:
            stream.write(markdown)
        yield
        temporary.replace(path)
    finally:
        temporary.unlink(missing_ok=True)
