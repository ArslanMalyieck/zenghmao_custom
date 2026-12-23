import json
import os

import frappe
from frappe import _
from frappe.custom.doctype.custom_field.custom_field import create_custom_fields
from frappe.utils import now_datetime

CLAIMED_MODULES = [
	"Zenghmao Custom",
	"BOT Print",
	"Duplicate",
	"Site Suspend",
]

SOURCE_FIELDS = {
	"Sales Invoice": ["bank_details_section", "bank_acoount"],
	"Sales Invoice Item": ["column_break_tdbo"],
	"Expense Claim": ["disable_rounded_total", "rounded_total", "base_rounded_total"],
}

SOURCE_CUSTOM_FIELDS = {
	"Sales Invoice": [
		{
			"fieldname": "bank_details_section",
			"label": "Bank Details",
			"fieldtype": "Section Break",
			"insert_after": "amended_from",
			"module": "Zenghmao Custom",
		},
		{
			"fieldname": "bank_acoount",
			"label": "Bank Acoount",
			"fieldtype": "Link",
			"options": "Bank Account",
			"insert_after": "bank_details_section",
			"module": "Zenghmao Custom",
		},
	],
	"Sales Invoice Item": [
		{
			"fieldname": "column_break_tdbo",
			"fieldtype": "Column Break",
			"insert_after": "has_item_scanned",
			"module": "Zenghmao Custom",
		}
	],
	"Expense Claim": [
		{
			"fieldname": "disable_rounded_total",
			"label": "Disable Rounded Total",
			"fieldtype": "Check",
			"insert_after": "total_amount_reimbursed",
			"default": "0",
			"hidden": 1,
			"module": "Zenghmao Custom",
		},
		{
			"fieldname": "rounded_total",
			"label": "Rounded Total",
			"fieldtype": "Currency",
			"insert_after": "disable_rounded_total",
			"hidden": 1,
			"read_only": 1,
			"module": "Zenghmao Custom",
		},
		{
			"fieldname": "base_rounded_total",
			"label": "Base Rounded Total",
			"fieldtype": "Currency",
			"insert_after": "rounded_total",
			"hidden": 1,
			"read_only": 1,
			"module": "Zenghmao Custom",
		},
	],
}

STANDARD_REPORT_OVERRIDES = {
	"Asset Depreciations and Balances": {"add_total_row": 0},
	"Fixed Asset Register": {"add_total_row": 0},
	"General Ledger": {"add_total_row": 0},
	"Database Storage Usage By Tables": {"letter_head": "abc"},
}

STANDARD_PRINT_FORMAT_OVERRIDES = {
	"Detailed Tax Invoice": {"disabled": 0},
	"Simplified Tax Invoice": {"disabled": 0},
	"Tax Invoice": {"disabled": 0},
}

PACKAGED_REPORTS = [
	"Detailed Asset Depreciations and Balances Enabled",
	"User Activity Audit",
	"Zhengmao VAT Standard Rated Purchase",
]


def before_install():
	for doctype, fieldnames in SOURCE_FIELDS.items():
		for fieldname in fieldnames:
			frappe.db.delete("DocField", {"parent": doctype, "fieldname": fieldname})
	for module in CLAIMED_MODULES:
		if frappe.db.exists("Module Def", module):
			frappe.db.set_value("Module Def", module, "app_name", "zenghmao_custom", update_modified=False)
	frappe.clear_cache()


def claim_modules():
	for module in CLAIMED_MODULES:
		if frappe.db.exists("Module Def", module):
			frappe.db.set_value("Module Def", module, "app_name", "zenghmao_custom", update_modified=False)
		else:
			frappe.get_doc(
				{
					"doctype": "Module Def",
					"module_name": module,
					"app_name": "zenghmao_custom",
				}
			).insert(ignore_permissions=True)
	try:
		installed = frappe.get_single("Installed Applications")
		if "zenghmao_custom" not in [row.app_name for row in installed.installed_applications]:
			from zenghmao_custom import __version__

			installed.append(
				"installed_applications",
				{
					"app_name": "zenghmao_custom",
					"app_version": __version__,
					"git_branch": "main",
				},
			)
			installed.save(ignore_permissions=True)
	except Exception:
		frappe.log_error(title="Zenghmao claim_modules failed")


def ensure_source_fields():
	missing = {}
	for doctype, fields in SOURCE_CUSTOM_FIELDS.items():
		meta = frappe.get_meta(doctype)
		to_create = [dict(f) for f in fields if not meta.get_field(f["fieldname"])]
		if to_create:
			missing[doctype] = to_create
	if missing:
		create_custom_fields(missing, update=True)
		frappe.clear_cache()


def sync_standard_docperms():
	path = os.path.join(os.path.dirname(__file__), "data", "standard_docperms.json")
	if not os.path.exists(path):
		return
	rows = json.loads(open(path).read())
	pflags = [
		"read", "write", "create", "delete", "submit", "cancel", "amend",
		"report", "export", "print", "email", "share", "select", "if_owner", "import",
	]
	doctypes = set()
	for row in rows:
		parent = row["parent"]
		role = row["role"]
		permlevel = row.get("permlevel") or 0
		doctypes.add(parent)
		existing = frappe.db.sql(
			"select name from `tabDocPerm` where parent=%s and role=%s and permlevel=%s limit 1",
			(parent, role, permlevel),
			as_dict=True,
		)
		values = {flag: int(row.get(flag) or 0) for flag in pflags}
		if existing:
			sets = ", ".join([f"`{flag}`=%({flag})s" for flag in pflags])
			values.update({"name": existing[0]["name"]})
			frappe.db.sql(
				f"update `tabDocPerm` set {sets}, modified=%(modified)s, modified_by=%(modified_by)s where name=%(name)s",
				{**values, "modified": now_datetime(), "modified_by": frappe.session.user},
			)
		else:
			idx = frappe.db.sql(
				"select coalesce(max(idx),0)+1 from `tabDocPerm` where parent=%s", (parent,)
			)[0][0]
			base_cols = [
				"name", "creation", "modified", "modified_by", "owner", "docstatus",
				"idx", "parent", "parenttype", "parentfield", "role", "permlevel",
			]
			cols = base_cols + pflags
			cols_sql = ", ".join(
				[f"`{c}`" if c in pflags or c == "name" else c for c in cols]
			)
			ph = ", ".join([f"%({c})s" for c in cols])
			params = {
				"name": frappe.generate_hash(length=10),
				"creation": now_datetime(),
				"modified": now_datetime(),
				"modified_by": frappe.session.user,
				"owner": frappe.session.user,
				"docstatus": 0,
				"idx": idx,
				"parent": parent,
				"parenttype": "DocType",
				"parentfield": "permissions",
				"role": role,
				"permlevel": permlevel,
				**values,
			}
			frappe.db.sql(f"insert into `tabDocPerm` ({cols_sql}) values ({ph})", params)
	for doctype in doctypes:
		frappe.clear_cache(doctype=doctype)


def sync_standard_report_overrides():
	for report, values in STANDARD_REPORT_OVERRIDES.items():
		if frappe.db.exists("Report", report):
			frappe.db.set_value("Report", report, values, update_modified=False)


def sync_standard_print_format_overrides():
	for pf, values in STANDARD_PRINT_FORMAT_OVERRIDES.items():
		if frappe.db.exists("Print Format", pf):
			frappe.db.set_value("Print Format", pf, values, update_modified=False)


def sync_packaged_reports():
	for report in PACKAGED_REPORTS:
		if frappe.db.exists("Report", report):
			frappe.db.set_value(
				"Report",
				report,
				{
					"is_standard": "Yes",
					"module": "Zenghmao Custom",
					"report_script": None,
				},
				update_modified=False,
			)


def dedupe_custom_docperms():
	path = os.path.join(os.path.dirname(__file__), "fixtures", "custom_docperm.json")
	fixture_names = set()
	if os.path.exists(path):
		fixture_names = {row.get("name") for row in json.loads(open(path).read())}
	dups = frappe.db.sql(
		"""select parent, role, permlevel, count(*) c
		from `tabCustom DocPerm`
		group by parent, role, permlevel
		having c > 1""",
		as_dict=True,
	)
	for dup in dups:
		rows = frappe.get_all(
			"Custom DocPerm",
			filters={
				"parent": dup["parent"],
				"role": dup["role"],
				"permlevel": dup["permlevel"],
			},
			fields=["name"],
		)
		if not rows:
			continue
		keep = next((r["name"] for r in rows if r["name"] in fixture_names), rows[0]["name"])
		for row in rows:
			if row["name"] != keep:
				frappe.db.delete("Custom DocPerm", row["name"])


def _apply_all():
	try:
		from zenghmao_custom.bot_print import install as bot_print_install

		bot_print_install.after_migrate()
	except Exception:
		frappe.log_error(title="Zenghmao bot_print after_migrate failed")
	ensure_source_fields()
	claim_modules()
	sync_standard_docperms()
	sync_standard_report_overrides()
	sync_standard_print_format_overrides()
	sync_packaged_reports()
	dedupe_custom_docperms()
	try:
		from zenghmao_custom.overrides.ksa import apply_ksa_cancel_patch

		apply_ksa_cancel_patch()
	except Exception:
		frappe.log_error(title="Zenghmao KSA cancel patch failed")
	frappe.clear_cache()


def after_install():
	_apply_all()


def after_migrate():
	_apply_all()
