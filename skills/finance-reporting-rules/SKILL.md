---
name: finance-reporting-rules
description: Rules for financial reporting in Power BI — confirming data type (actual, budget, forecast, target, prior year), fiscal calendar, currency, sign conventions, variance and margin definitions, favourable/adverse logic, grain mixing, and reconciliation to control totals before publishing. Use whenever a report or measure involves income, costs, profit, margin, variance, budget, forecast, target, growth or financial statements.
---

# Financial reporting rules

## Confirm before building (ask; never assume)

- **Data type** of every figure: actual, budget, forecast (which version), target, plan, prior year,
  scenario. Never present a non-actual figure without labelling it.
- **Calendar**: fiscal year start and label format (e.g. UK public sector 1 April – 31 March, `2023/24`);
  standard months or 4-4-5. Time intelligence follows the fiscal year, never the calendar year, unless
  the brief says otherwise.
- **Currency** and exchange-rate basis (spot, average, budget rate); single reporting currency per visual.
- **Gross or net**, inclusive or exclusive of VAT/sales tax, before or after eliminations/intercompany.
- **Revenue basis** (accruals; recognition rule) where revenue is shown.
- **Reconciliation route**: which control total (ledger, management accounts, published accounts) the
  headline numbers must agree to.

## Definitions to write down per measure

- Variance = Actual − Comparator. State whether a positive variance is favourable: for income/profit
  yes; for costs **no** (overspend is positive and adverse). Implement a `… Variance Favourable` flag
  or sign-flip for costs so colour and arrows read correctly.
- Variance % = Variance ÷ |Comparator|; blank (not zero, not infinity) when the comparator is 0 or blank.
- Margin % = Result ÷ Income for the **same scope and period**. Name which result (operating surplus,
  EBITDA, net surplus) — different results give different margins.
- Growth % = (Current − Prior) ÷ |Prior|; percentage-point change for ratios.
- Target attainment % = Actual ÷ Target, only where both are at the same grain.

## Sign conventions

- Choose one convention per model and document it: either income positive / costs positive (with
  explicit subtraction), or ledger signs (credits negative). Convert at the model boundary, not in
  visuals.
- Check whether each source schedule is already signed (e.g. a balance sheet storing liabilities as
  negative) before flipping anything — double flips are a common error.

## Grain and scope guards

- Flag any measure that combines different grains (monthly budget vs annual actual), currencies,
  calendars, entity scopes or data types. Allocate or aggregate explicitly, and say how.
- Entity counts across periods use distinct counts.
- Averages of ratios are wrong for totals: compute ratios from summed numerators and denominators.

## Before calling anything done

- Reconcile headline KPIs to the agreed control total for at least one period and entity; record the
  figures compared and the difference.
- List every assumption and every figure that still needs the user's validation.
- Never describe a report as complete until the user has validated the numbers and business logic.
