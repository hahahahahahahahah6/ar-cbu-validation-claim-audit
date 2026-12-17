# CBU documentation audit

This static auditor compares documentation statements with Python source calls
without executing inspected code. Its results are heuristic and should be
reviewed in context.

Install with `python3 -m pip install .` and run:

```sh
ar-cbu-validation-claim-audit audit /path/to/project
ar-cbu-validation-claim-audit audit /path/to/project --json --verbose
python3 -m ar_cbu_validation_claim_audit audit .
```

The root README and Markdown files under `docs` are examined, excluding fenced
blocks. Evidence confined to tests, examples, or fixtures produces a medium
severity finding; production evidence produces a high severity finding.

Finding identifiers:

```text
documented-ar-cbu-validation-claim-false
documented-no-ar-cbu-validation-claim-false
```

Use `--ignore` with comma-separated identifiers (repeatable) to suppress
findings. Use `--fail-on` to select findings that cause exit 1. Otherwise,
findings exit 2, a clean audit exits 0, and usage or read errors exit 1.
`--version` prints the version.
