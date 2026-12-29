---
title: Introducing coverage gates in Acme
publishDate: 2026-09-01
author: Test Author
authorTitle: Tester
description: Room 3 fixture
---

Today we're excited to announce coverage gates in Acme. We built this feature so you can block pull requests that drop coverage below a threshold.

To get started, install the Acme CLI and add a gate to your acme.toml:

```toml
[coverage]
gate = 80
```

1. Run `acme coverage publish` in CI.
2. Open the Acme dashboard and enable the quality gate.
3. Add the check to your branch protection rules.

Acme then posts PR comments with the coverage diff. The new feature is now available on every plan.

To set up gates on an existing project, configure the threshold in acme.toml, install the GitHub app, and run `acme check` locally first. Check out the docs at https://docs.example.com for every option, then get started on your next pull request.
