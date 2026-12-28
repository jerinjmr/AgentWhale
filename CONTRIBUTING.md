# Contributing

Edit the [shared core](core) and regenerate the four standalone plugins. Changes under `plugins/` are generated and will be overwritten by the next sync.

| Change | Source |
| --- | --- |
| Role behavior and descriptions | `core/roles/*.md` |
| Team rules, project template, CI gates | `core/templates/` |
| Worker configuration defaults | `core/automation.toml` |
| Project setup, worker and budget helpers | `core/scripts/` |
| Coordinator instructions | `core/coordinate.md.in` |
| Setup instructions and plugin guides | `core/setup.md.in`, `core/plugin-readme.md.in` |
| Shared version and metadata | `core/plugin.json` |
| Client metadata and Claude permissions | `core/claude-code.json`, `core/codex.json`, `core/claude-tools.json` |
| Format adapters, worker generation and ZIPs | `tools/package.py` |
| Policies, licenses, assets and lessons | Repository root, `assets/`, `docs/lessons-learned.md` |

Keep the seven role names consistent. The generator creates the Codex worker TOMLs from Dev, Reviewer and QA. Setup and coordination are utilities. Keep generated files in Git so clients can install directly from the repository.

## Validate locally

Use Python 3.11+ and Git. The test suite uses the standard library and mocks GitHub responses. Run from the repository root.

```sh
python tools/package.py --sync
python tools/package.py
python -m unittest discover -s examples/split-bill -v
python -m unittest discover -s tests -v
claude plugin validate . --strict
claude plugin validate ./plugins/claude-code --strict
```

Review the generated diff. A build without `--sync` fails on stale or unexpected plugin files. The versioned archives and SHA256SUMS are in `dist/`. Only use archives listed in the latest checksum file.

Test [local installation](docs/clients.md#local-installation) in clean client profiles. Use the [sample project](examples/split-bill) to check role discovery, independent handoffs, failed CI and a blocked release. Keep credentials and customer data out of fixtures.

## Publish a version

1. Update the shared version and [submission checklist](docs/submission.md). Verify ownership, attribution, license, policy links, marketplace paths and CODEOWNERS.
2. Regenerate and test. Commit the core, generated plugins and documentation together. Wait for the test job and review the four archives.
3. Verify clean installations from the merged GitHub repository. Tag the tested commit with the version prefixed with v. Attach the verified ZIPs and SHA256SUMS to the release and document upgrades.
4. Follow each provider's review process separately. Only the publisher should approve agreements and publication.
