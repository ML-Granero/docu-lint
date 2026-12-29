---
title: Everything about coverage
publishDate: 2026-09-01
author: Test Author
authorTitle: Tester
description: Mixed fixture
---

## The shift

A few years ago, most engineering teams wrote every line of code by hand. That is no longer true: AI coding assistants now write a growing share of code, and the volume of pull requests is rising faster than humans can review them. According to a recent [survey](https://example.com/survey), 60% of developers use AI-generated code weekly. The shift is accelerating across the software industry.

## Why teams fall behind

Teams that gate on coverage ship with fewer regressions, while teams that don't keep paying for incidents, downtime, and technical debt. Consider one team we talked to: they went from weekly outages to one a quarter. As a result, they get ahead while others fall behind. What happens when a bug reaches production? The cost and the risk compound.

## How Acme helps

Today we're excited to announce coverage gates in Acme. We built this feature so you can block pull requests that drop coverage. To get started, install the Acme CLI, run `acme coverage publish` in CI, and enable the quality gate in the Acme dashboard. The new feature is now available.
