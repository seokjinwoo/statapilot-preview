# Code signing policy

**Status:** StataPilot is seeking approval for free code signing. The Windows installer in v0.3.0-beta.3 is unsigned. No certificate has been granted and no existing release has been signed by the Foundation.

The intended attribution for future approved releases is “Free code signing provided by [SignPath.io](https://about.signpath.io/), certificate by [SignPath Foundation](https://signpath.org/).” This statement applies only once a release is explicitly marked as signed and its signature can be verified.

## Responsibilities

- Author and committer — [seokjinwoo](https://github.com/seokjinwoo)
- Reviewer of external contributions — [seokjinwoo](https://github.com/seokjinwoo)
- Manual signing approver — [seokjinwoo](https://github.com/seokjinwoo)

StataPilot is an independent, single-maintainer MIT project. All members must use MFA for repository and signing access. Changes from other contributors must be reviewed by the maintainer before merging. Every signing request requires manual approval. The maintainer will investigate reports of misuse and cooperate with the Foundation.

## What may be signed

Only the StataPilot Windows installer built from this repository in [GitHub Actions](https://github.com/seokjinwoo/statapilot-preview/actions/workflows/windows.yml) is in scope. Before approval, check the source commit, reviewed build scripts, dependency versions, workflow run, artifact identity, product name (StataPilot) and release version. Configure corresponding restrictions in SignPath before requesting a signature. Never submit locally uploaded replacements, arbitrary files, or individual third-party binaries for signing.

The installer bundles an open-source Python runtime and dependencies. It does not redistribute Stata or PyStata. Users supply their own licensed installation. Verify a future signed download using Windows file properties and compare its SHA-256 with the checksum for that specific release. A checksum alone does not identify the publisher.

[Privacy policy](PRIVACY.md) · [Security policy](SECURITY.md) · [Build instructions](packaging/BUILD.md)
