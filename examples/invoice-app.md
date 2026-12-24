# Example: .agentwhale/project.md for an invoice app


A partly completed example. Don't copy this file into other projects.

## Product

- What: an invoicing app for small and medium businesses
- Target country: TBD (owner decides)
- Target customer and reason to switch: TBD (owner decides)
- Out of scope for v1: TBD (PM proposes, owner approves)

## Stack and commands

The Architect proposes these and the owner approves them.

- Language, framework, database: TBD
- Hosting (staging, production): TBD
- Install: TBD
- Run locally: TBD
- Test: TBD
- End-to-end test: TBD
- Lint and type check: TBD
- Reference feature to copy: TBD (set once the first complete feature is merged)

## Domain rules

Breaking one of these is always an S1 bug.

1. **Money** is an integer in the currency's minor unit, plus a currency code. Never use floats.
2. **Rounding** follows one documented rule, in one shared function. Rule: TBD (depends on country).
3. **Issued invoices never change.** Correct them with a credit note.
4. **Issued invoices keep their own copy** of tax rates, prices, and customer and seller details. Later edits to those records must not alter them.
5. **Invoice numbers** are assigned at issue, not at draft, and must be safe when two are issued at once. Format and gap rules: TBD (depends on country).
6. **Tenant isolation:** every query on customer data is filtered by `org_id`, and tests prove one organisation cannot read or change another's data.
7. **Audit log:** every financial event records who, what and when. Entries are never edited or deleted.

Tax and compliance rules need a cited official source and a check by a qualified person. An agent's memory is not a source.
