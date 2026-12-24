# Contributing

Keep the seven role names and handoffs consistent across both tools. Update the Codex worker TOML and matching skill together. Put common rules in templates/TEAM.md. Add tests for changed behaviour and include the results in your PR.

## Validate locally

Use Python 3.11 or newer. Edit shared files at the repository root. Run `python tools/package.py --sync` to refresh both plugins after editing templates, helpers, worker definitions, lessons, policies or PNG artwork. Commit the refreshed copies with their sources. The tests use the standard library and mock GitHub responses.

```sh
python tools/package.py
python -m unittest discover -s examples/split-bill -v
python -m unittest discover -s tests -v
claude plugin validate . --strict
claude plugin validate ./claude-code --strict
```

Test the [installation instructions](README.md#install) in clean client profiles. Use a disposable project to verify discovery, issue handoff, independent review, failed CI and a blocked release. Avoid real production credentials.

## Publish a version

1. Verify redistribution rights and the MIT grant for all included materials. Check the GitHub owner, repository URLs and CODEOWNERS.
2. Keep the version identical in both plugin manifests. Run the tests and inspect the staged files, including both hidden marketplace directories.
3. Push the reviewed commit to the intended GitHub repository. Confirm the test job succeeds and install both plugins from the GitHub marketplace source.
4. Tag that tested commit with the matching version prefixed with v. Attach both versioned ZIPs and SHA256SUMS from dist/ as described in the [submission checklist](docs/submission.md). Publish release notes with upgrade instructions and any breaking changes.

The repository serves as a GitHub-backed marketplace. Listing in a provider's curated directory is a separate process.
