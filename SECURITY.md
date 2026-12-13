# Security policy

## Reporting a vulnerability

Please report security issues privately to **security@kgspin.pro**. Do not open a public issue, pull request or
discussion for a suspected vulnerability.

Include, where you can:
- the commit hash or tag;
- what the issue is and what an attacker could do with it;
- steps to reproduce, or a proof of concept;
- whether you believe it is already public.

What happens next:
1. We acknowledge your report.
2. We confirm or rule out the issue and tell you which.
3. If confirmed, we prepare a fix, agree a disclosure date with you, and credit you in the release notes unless you
   ask us not to.

Please give us a reasonable chance to fix the issue before you disclose it.

## Supported versions

Each release is built from a git tag of the form `v<version>` by the release workflow, which publishes it to PyPI
as `kgspin-blueprint`. Security fixes are made in the latest release only; older releases are not patched.

| version | supported |
|---|---|
| latest `v<version>` tag | yes |
| older tags | no |
| untagged commits | no |

## What this repository runs

This repository holds bundle declarations (YAML and JSON data) and the scripts that load, validate and compile them.
It downloads nothing at run time and loads no model. The engine that runs a compiled bundle, and the models it
downloads, are a separate project with its own security policy.

Compiling a bundle reads YAML and JSON from this tree only. Treat a bundle from an untrusted source as untrusted input.

## Scope

In scope: the code and data in this repository at a supported tag. Out of scope: third-party data (listed in NOTICE),
the engine that runs a compiled bundle, and vulnerabilities in dependencies that are already reported upstream
(report those upstream; tell us if our pinned version is affected).
