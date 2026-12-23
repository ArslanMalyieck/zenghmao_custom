# Zenghmao Custom

Consolidated Frappe/ERPNext custom application for the Zenghmao system.

This app replaces the old custom applications below and keeps their
customizations, DocTypes, API, JS, Jinja helpers, hooks, fixtures and print/report
customizations in one maintainable app:

- `duplicate` — role duplication and user permission manager
- `bot_print` — PDF foreign-amount display fields, validation, Jinja helpers and multi-currency print format patch
- `site_suspend` — request-level site suspension check using site config `suspended`

It also carries the production changes that were previously made directly in the
`erpnext`, `hrms` and `ksa_compliance` source trees, and the database-level
customizations (custom fields, property setters, scripts, reports, print formats
and custom document permissions).

## Tested Versions

| Component | Version |
| --- | --- |
| Frappe | 15.87.0 |
| ERPNext | 15.85.0 |
| HRMS | 15.52.1 |
| KSA Compliance | 0.57.2 |
| Ecommerce Integrations | 1.20.1 |
| Python | 3.12+ |
| MariaDB | 10.11+ |

## Included Customizations

### Database fixtures

- **142 Custom Fields** — 136 existing custom fields plus 6 source-level fields converted to custom fields so data is preserved:
  - `Sales Invoice`: `bank_details_section`, `bank_acoount`
  - `Sales Invoice Item`: `column_break_tdbo`
  - `Expense Claim`: `disable_rounded_total`, `rounded_total`, `base_rounded_total`
- **161 Property Setters** — includes original field/state customizations plus `Expense Claim` approval status default `Approved`
- **4 Client Scripts** — Sales Invoice ZATCA status list, Mode of Payment scripts for Purchase Invoice and Expense Claim, and Expense Claim script
- **1 Server Script** — disabled script preserved from production
- **1581 Custom DocPerm rows** — production document permission overrides
- **Custom Report Builder reports**:
  - `VAT report every month`
  - `进项税`
- **5 custom print formats**:
  - `Zenghmao Sales Invoice`
  - `Zhengmao Multiple Currency`
  - `Multi Currency Sales Order (Zhengmao)`
  - `purchase print(ZNM)`
  - `1`

### App Script Reports

- `Zhengmao VAT Standard Rated Purchase` — converted from a Server Script/report_script report to a proper app Script Report (no dependency on `server_script_enabled`)
- `Detailed Asset Depreciations and Balances Enabled`
- `User Activity Audit`

### Standard report / print format overrides

Applied by `zenghmao_custom.install` after install/migrate:

- `Asset Depreciations and Balances` → `add_total_row = 0`
- `Fixed Asset Register` → `add_total_row = 0`
- `General Ledger` → `add_total_row = 0`
- `Database Storage Usage By Tables` → `letter_head = abc`
- Enabled standard formats: `Tax Invoice`, `Simplified Tax Invoice`, `Detailed Tax Invoice`

### Merged old applications

#### Duplicate (`zenghmao_custom.duplicate`)

- DocTypes: `Role Duplicate`, `Role Duplicate Permissions`, `User Permission Manager`, `User Permission Details`
- Duplicate Role button and permission summary on Role/User forms
- API: `zenghmao_custom.duplicate.api.role_utils`, `zenghmao_custom.duplicate.api.user_permission_utils`
- Web pages: `/duplicate-role`, `/user-permission-manager`
- User Permission `before_delete` guard

#### BOT Print (`zenghmao_custom.bot_print`)

- Sales Invoice custom fields: PDF Display Currency, Exchange Rate, VAT Amount, Taxable Amount, PDF section (print-only; does not change invoice totals, GL or ZATCA XML)
- Sales Invoice `validate` hook: `set_pdf_foreign_amounts`
- Client-side rate/amount helper JS
- Jinja methods: `show_pdf_foreign_amount`, `pdf_foreign_currency`, `pdf_foreign_amount`
- `after_migrate` patch for Multi Currency print formats

#### Site Suspend (`zenghmao_custom.site_suspend`)

- `before_request` check: if site config `suspended` is truthy, site returns HTTP 402 with the temporary-unavailable page

### Source-level overrides moved to this app

- `Expense Claim`:
  - `ZenghmaoExpenseClaim` controller override allows submit without forcing approval status away from Draft
  - Approval status default set to `Approved`
  - Hidden rounded-total fields added
- `Sales Invoice Additional Fields`:
  - `ZenghmaoSalesInvoiceAdditionalFields` overrides `before_cancel` to preserve production behavior
- KSA cancellation:
  - `prevent_cancellation_of_sales_invoice` override shows an alert message instead of throwing, matching the production customization
- Document permissions:
  - `Repost Item Valuation`: `System Manager Readonly` added; `Accounts Manager` and `System Manager` cancel/amend flags restored
  - `Sales Invoice Additional Fields`: `System Manager` full permissions restored
  - `Sales Invoice`: `Accounts User Readonly` permission restored

## Repository Structure

```text
zenghmao_custom/
├── zenghmao_custom/
│   ├── hooks.py
│   ├── install.py
│   ├── modules.txt
│   ├── fixtures/
│   │   ├── custom_field.json
│   │   ├── property_setter.json
│   │   ├── client_script.json
│   │   ├── server_script.json
│   │   ├── custom_docperm.json
│   │   ├── report.json
│   │   └── print_format.json
│   ├── data/standard_docperms.json
│   ├── overrides/
│   │   ├── expense_claim.py
│   │   └── ksa.py
│   ├── bot_print/
│   ├── duplicate/
│   ├── site_suspend/
│   ├── public/js/
│   ├── www/
│   └── zenghmao_custom/report/
│       ├── zhengmao_vat_standard_rated_purchase/
│       ├── detailed_asset_depreciations_and_balances_enabled/
│       └── user_activity_audit/
├── pyproject.toml
├── README.md
└── license.txt
```

## Installation (fresh site)

```bash
bench get-app https://github.com/ArslanMalyieck/zenghmao_custom.git
bench --site <SITE> install-app zenghmao_custom
bench --site <SITE> migrate
bench build --app zenghmao_custom
bench --site <SITE> clear-cache
```

> If your site already has the old custom apps installed, use the migration
> sequence below.

## Migration from old custom apps (production / restored backup)

Always take a full database + files backup first.

1. **Deploy clean base app versions** (do not run `migrate` yet):
   - frappe `v15.87.0`
   - erpnext `v15.85.0`
   - hrms `v15.52.1`
   - ksa_compliance `0.57.2`
   - ecommerce_integrations `v1.20.1`
2. Keep old custom app directories temporarily (`duplicate`, `bot_print`, `site_suspend`) in the bench.
3. Get/deploy `zenghmao_custom` and install it with `--force`:
   ```bash
   bench get-app https://github.com/ArslanMalyieck/zenghmao_custom.git
   bench --site <SITE> install-app zenghmao_custom --force
   ```
   `before_install` deletes the old source DocField entries for the six converted
   fields before fixtures recreate them as Custom Fields, preserving existing DB
   columns and values.
4. Uninstall old apps:
   ```bash
   bench --site <SITE> uninstall-app duplicate --yes --no-backup
   bench --site <SITE> uninstall-app bot_print --yes --no-backup
   bench --site <SITE> uninstall-app site_suspend --yes --no-backup
   ```
5. Remove old app names/directories from `sites/apps.txt` and `apps/`.
6. Migrate and build:
   ```bash
   bench --site <SITE> migrate
   bench build --app zenghmao_custom
   bench --site <SITE> clear-cache
   bench restart
   ```
7. Verify login, Sales Invoice custom fields, Expense Claim fields, reports,
   print formats, Role duplicate button, KSA cancel alert, and site suspension hook.

## Verification Checklist

- `bench --site <SITE> list-apps` shows base apps + `zenghmao_custom`
- Custom Field count = 142, Property Setter = 161, Custom DocPerm = 1581
- `Zhengmao VAT Standard Rated Purchase` report executes without server-script dependency
- `Detailed Asset Depreciations and Balances Enabled` and `User Activity Audit` report execute
- Custom print formats appear in print format list
- Existing Sales Invoice and Expense Claim row counts and rounded-total values are preserved after migration

## Known Notes

- `Fichier des Ecritures Comptables [FEC]` exists as an orphan standard Report
  document in the production backup without source code in the provided zip or
  exact-version git apps; it is left untouched in the restored DB and is not
  recreated by this app.
- There were no custom Workflow documents in the source DB; standard workflow
  states/actions come from base apps.

## Contributing

```bash
cd apps/zenghmao_custom
pre-commit install
```

## License

MIT
