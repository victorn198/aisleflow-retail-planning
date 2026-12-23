# Working on AisleFlow

Start at the smallest contract that owns your change:

| If the request is about… | Start here |
| --- | --- |
| A raw CSV, store–product grain, inventory state, or forecast comparison | [Retail pipeline](pipeline/CONTEXT.md) |
| A filter, drill, chart, translation, or replenishment slider | [Decision interface](src/CONTEXT.md) |
| A change that crosses the browser/data boundary | [System and handoffs](CONTEXT.md) |
| Running the existing demo | [README](README.md) · [Português](README.pt-BR.md) |

Run commands from the repository root. Inspect only the task's inputs. If an upstream input is missing, identify it rather than inventing example business figures.

| Numerical rule | Blocking evidence |
|---|---|
| Inventory and forecast numerical regressions | [Versioned rules](audit/stakeholder_rules.v1.json) → [independent, fail-closed gate](audit/verify_rules.py); see [replay](.agents/skills/verify-retail-metrics/SKILL.md). |
