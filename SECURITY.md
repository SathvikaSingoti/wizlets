# Security

Wizlets sends Python code from a laptop to phones, and phones send results back. That makes some bugs worse than others, so please report these privately rather than in a public issue.

## What counts

- A phone getting out of the browser sandbox, or reaching anything outside its Pyodide worker
- A way to join or watch a party without the join or host link
- A phone making the laptop run code, read files, or crash
- The dashboard showing text from a phone as HTML or running it as script

Wrong answers from a phone are a known gap, not a vulnerability. See the *Safety* section of the README, and [#16](https://github.com/SathvikaSingoti/wizlets/issues/16).

## How to report

Use **Report a vulnerability** on the repository's [Security tab](https://github.com/SathvikaSingoti/wizlets/security). Only I can see it. Say what you did, what happened, and the version or commit you were on.

I'll reply within a few days, fix it before talking about it publicly, and credit you in the changelog if you'd like.

## Supported versions

Only the latest release and `main` get fixes.
