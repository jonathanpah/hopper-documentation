# Contributing to hopper-documentation

Contributions can fix failures, clarify the writing rules, support new tool versions or improve the documentation. The plugin is in `hopper-documentation/`, with the fixed texts, writing rules and templates in English and Brazilian Portuguese. The specification (`SPEC.md`), the frozen acceptance criteria (`aceite/`), the executor tests (`tests/`), the documentation and the shared GitHub policies and templates stay at the repository root. A change to the writing rules or templates applies to both languages.

## Start with the problem

For suspected vulnerabilities, follow the [Security Policy](SECURITY.md) and report privately.

Use a bug report for a reproducible failure and a proposal for a specific change. Use [Discussions](https://github.com/jonathanpah/hopper-documentation/discussions) for questions or early ideas. Search existing issues before opening another one.

For changes to the writing rules or templates, explain the current rule, the problem it creates, the desired behavior, evidence and tradeoffs. A proposal is not approval to change the project's rules.

## Preserve the design

- The program does the mechanical work, and the model writes only the content. Do not move mechanical steps back to the model.
- The skill's writing rules and templates are the single source of what the model receives to write documents 3 to 7.
- Document 2 only receives additions. An answer from the model that fails validation is not written.
- The end-of-turn hook must not delay the tool. Failures are recorded in document 1 and in the data folder.
- What is specific to one tool stays in its adapter. The core does not depend on a single tool.
- Text from the conversation and from the documents enters the model input with its block tags turned into text, and every saved output of a tool or of the model goes through masking. A new secret format first enters as a B2 case.
- Keep the program on the Python standard library, compatible with Python 3.9.
- `SPEC.md`, `aceite/` and `.github/workflows/verificar.yml` are frozen criteria. They change only with the maintainer's approval. When an acceptance test fails, fix the package, not the test.
- Distinguish observed behavior from documentation claims and assumptions. Do not claim speed or cost improvements without comparable measurements.

## Open a pull request

1. Fork the repository and create a branch for one coherent change.
2. From the repository root, run the executor tests and the acceptance tests in both languages, as in the Tests section of the README. Add or update executor tests for the behavior you change.
3. Open a pull request to `main`, explaining the problem, the resulting behavior, the verification and the limitations.

A pull request proposes a change. It does not change this repository until the maintainer merges it.

## Verify proportionately

- For program changes, run the tests above and, when the change affects model calls or hooks, one real run in the affected tool. Record the tool version and the observed result.
- For writing rule changes, compare the documents produced before and after on the same synthetic conversation.
- For tool compatibility claims, keep separate claims for installation, skill discovery, hook discovery, hook execution and document content. Passing one does not establish the others.

Use synthetic conversations and disposable folders. Never submit passwords, access tokens, private keys, personal data, private conversation histories or documents with sensitive data still in them.

## Review and releases

Jonathan Honorio maintains the project and decides whether a change is accepted. Review does not imply a promised response time or acceptance. A release identifies a selected version and describes its changes and known limitations.

By submitting a contribution, you agree that it is provided under this repository's [MIT License](LICENSE). Follow the [Code of Conduct](CODE_OF_CONDUCT.md).
