---
name: verify-retail-metrics
description: Reconcile store/SKU and calendar decisions against an independent oracle, then drive the visible bilingual evidence.
---
**Doctor:** use Python 3.12 with requirements-check.txt, Node 24 and the checked-in marts. No account, raw upstream download, deployment or AI evaluation is required.
**Run from the root:** `python audit/verify_rules.py --prove-mutants`. The nonzero exit names the rule and first value that differs. CI uses the identical command; do not rebaseline expected values to quiet it. Golden changes require the input/version change and an explanation of grain, denominator and evidence.
**Screen check:** after `npm ci && npm run build`, run `npx playwright test tests/e2e/stakeholder.spec.ts`. It starts/stops its own local preview, opens the real guide, changes language and selects a different period. The official build, not a stand-in, is tested by CI.
**Evidence and scope:** local terminal and GitHub Actions log retain expected/observed counts and mutation red lines. Temporary mutated modules and synthetic marts are automatically removed. See [feature map](features/README.md).
