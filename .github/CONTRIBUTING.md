# Contributing

Thanks for your interest. hopper-documentation is a personal project with one maintainer, so small, focused changes with a clear problem statement are the easiest to review.

For a suspected vulnerability, do not open an issue: follow the [security policy](SECURITY.md) and report it privately.

## Before you start

- Use a [bug report](https://github.com/jonathanpah/hopper-documentation/issues/new?template=bug-report.yml) for a reproducible failure and a [change proposal](https://github.com/jonathanpah/hopper-documentation/issues/new?template=change-proposal.yml) for a specific change. Use [Discussions](https://github.com/jonathanpah/hopper-documentation/discussions) for questions and early ideas. Search existing issues first.
- For a larger change, open a proposal before writing code, so we can agree on the approach.
- For changes to the writing rules or templates, explain the current rule, the problem it causes, the behavior you want, the evidence and the trade-offs. A change there applies to both languages.

## Repository layout

The plugin is in `hopper-documentation/`. The specification (`dev/SPEC.md`), the acceptance tests (`dev/acceptance/`) and the unit tests (`dev/tests/`) are in `dev/`. [AGENTS.md](../AGENTS.md) has the full layout and the repository rules, and [docs/index.md](../docs/index.md) links every part.

## Design principles

- The program does the mechanical work, and the model writes only the content. Do not move mechanical steps to the model.
- The skill's writing rules and templates are the single source of what the model receives to write documents 3 to 7.
- Document 2 is append-only. A model response that fails validation is not written.
- The end-of-turn hook must never delay the tool. Failures are recorded in document 1 and in the data folder.
- Tool-specific behavior stays in that tool's adapter. The core does not depend on any single tool.
- Conversation and document text reaches the model with its block tags neutralized, and every saved output of a tool or of the model goes through redaction. A new secret format is added first as a case in `dev/acceptance/cases/redaction/cases.json`.
- The program uses only the Python standard library and supports Python 3.9.
- Separate observed behavior from documentation claims and assumptions. Do not claim speed or cost improvements without comparable measurements.

## Pull requests

1. Fork the repository and create a branch for one coherent change.
2. Run the unit tests and the acceptance tests in both languages from the repository root:

   ```sh
   for language in en pt-br; do
     (cd dev/acceptance/tests && TZ=UTC HOPPER_DOCUMENTATION_LANGUAGE=$language python3 -m unittest discover -s . -p 'test_*.py')
     HOPPER_DOCUMENTATION_LANGUAGE=$language python3 -m unittest discover -s dev/tests
   done
   ```

3. Add or update tests for the behavior you change. The specification and the acceptance tests are pinned by `dev/acceptance/MANIFEST.sha256`. If your change needs a new or different requirement, update `dev/SPEC.md` and the acceptance tests together, regenerate the manifest (SPEC, section 11) and say why in the pull request. When an acceptance test fails, fix the program, not the test.
4. Open a pull request to `main` using the template: the problem, the resulting behavior, how you verified it and any limitations.

Format and lint the code with [ruff](https://docs.astral.sh/ruff/) (`ruff format` and `ruff check`, settings in `pyproject.toml`), as CI does. Write code, comments and commit messages in English.

## Verification

- For program changes, run the tests above. When the change affects model calls or hooks, also do one real run in the affected tool and note the tool version and the result.
- For writing rule changes, compare the documents produced before and after on the same synthetic conversation.
- For tool compatibility claims, check installation, skill discovery, hook discovery, hook execution and document content separately. One passing does not establish the others.

Use synthetic conversations and disposable folders. Never submit passwords, access tokens, private keys, personal data, private conversation histories or documents that still contain sensitive data.

## Review

The maintainer reviews contributions as time allows and decides whether a change is merged. There is no guaranteed response time.

By submitting a contribution, you agree that it is licensed under the repository's [MIT License](../LICENSE). Please follow the [code of conduct](CODE_OF_CONDUCT.md).
