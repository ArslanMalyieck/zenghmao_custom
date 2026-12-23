# Copyright (c) 2026
# For license information, please see license.txt

import frappe
from frappe import _


def execute(filters=None):
	filters = frappe._dict(filters or {})
	columns = get_columns()
	data = get_data(filters)
	summary = get_summary(data)
	return columns, data, None, None, summary


def get_columns():
	return [
		{"label": _("Date & Time"), "fieldname": "date_time", "fieldtype": "Datetime", "width": 160},
		{"label": _("User"), "fieldname": "user", "fieldtype": "Link", "options": "User", "width": 150},
		{"label": _("Action"), "fieldname": "action", "fieldtype": "Data", "width": 100},
		{"label": _("DocType"), "fieldname": "doctype_name", "fieldtype": "Link", "options": "DocType", "width": 150},
		{"label": _("Document Name"), "fieldname": "document_name", "fieldtype": "Dynamic Link",
			"options": "doctype_name", "width": 180},
		{"label": _("Owner"), "fieldname": "owner", "fieldtype": "Link", "options": "User", "width": 150},
		{"label": _("Modified By"), "fieldname": "modified_by", "fieldtype": "Link", "options": "User", "width": 150},
		{"label": _("Status"), "fieldname": "status", "fieldtype": "Data", "width": 100},
		{"label": _("Remarks"), "fieldname": "remarks", "fieldtype": "Data", "width": 260},
	]


MAX_ROWS = 5000  # safety cap when scanning every doctype (no DocType filter set)


def get_data(filters):
	action = filters.get("action")
	needs_doctype = {"Created", "Modified", "Submitted", "Cancelled"}
	data = []

	if not action or action in needs_doctype:
		doctypes = get_doctypes_to_scan(filters)

		if not filters.get("doctype") and len(doctypes) > 30:
			frappe.msgprint(
				_("No DocType selected — scanning all {0} accessible doctypes. This may take a moment; "
					"narrow by DocType for a faster report.").format(len(doctypes)),
				alert=True,
				indicator="orange",
			)

		for dt in doctypes:
			if len(data) >= MAX_ROWS:
				frappe.msgprint(
					_("Row limit ({0}) reached while scanning doctypes. Narrow the filters "
						"(DocType / User / Date range) to see more.").format(MAX_ROWS),
					alert=True,
					indicator="red",
				)
				break
			try:
				data += get_doc_events(dt, filters)
			except Exception:
				# Doctype has no standard owner/modified/docstatus columns, or table missing
				continue

	if not action or action == "Deleted":
		data += get_deleted_events(filters)

	data.sort(key=lambda d: d["date_time"] or "", reverse=True)
	return data


def get_doctypes_to_scan(filters):
	if filters.get("doctype"):
		return [filters.doctype]

	all_doctypes = frappe.get_all(
		"DocType",
		filters={"istable": 0, "issingle": 0},
		pluck="name",
	)
	return [dt for dt in all_doctypes if frappe.has_permission(dt, "read")]


def get_doc_events(doctype, filters):
	action = filters.get("action")
	table = "`tab{0}`".format(doctype.replace("`", ""))

	conditions, values = [], {}
	if filters.get("from_date"):
		conditions.append("modified >= %(from_date)s")
		values["from_date"] = filters.from_date
	if filters.get("to_date"):
		conditions.append("modified <= %(to_date)s")
		values["to_date"] = filters.to_date
	if filters.get("user"):
		conditions.append("(owner = %(user)s OR modified_by = %(user)s)")
		values["user"] = filters.user

	condition_str = " AND ".join(conditions) if conditions else "1=1"

	rows = frappe.db.sql(
		f"""
		SELECT name, creation, modified, owner, modified_by,
			IFNULL(docstatus, 0) AS docstatus
		FROM {table}
		WHERE {condition_str}
		ORDER BY modified DESC
		""",
		values,
		as_dict=True,
	)

	data = []
	user_filter = filters.get("user")

	for row in rows:
		if len(data) >= MAX_ROWS:
			break

		if (not action or action == "Created") and (not user_filter or row.owner == user_filter):
			data.append(_row(row.creation, row.owner, "Created", doctype, row.name,
				row.owner, row.modified_by, status_label(row.docstatus), "Document created"))

		if row.docstatus == 1 and (not action or action == "Submitted") and \
			(not user_filter or row.modified_by == user_filter):
			data.append(_row(row.modified, row.modified_by, "Submitted", doctype, row.name,
				row.owner, row.modified_by, status_label(row.docstatus),
				"Approximated from last modified (docstatus=1)"))

		if row.docstatus == 2 and (not action or action == "Cancelled") and \
			(not user_filter or row.modified_by == user_filter):
			data.append(_row(row.modified, row.modified_by, "Cancelled", doctype, row.name,
				row.owner, row.modified_by, status_label(row.docstatus),
				"Approximated from last modified (docstatus=2)"))

		if not action or action == "Modified":
			data += get_version_events(doctype, row.name, filters, row.owner)

	return data


def get_version_events(doctype, docname, filters, doc_owner):
	conditions = ["ref_doctype = %(doctype)s", "docname = %(docname)s"]
	values = {"doctype": doctype, "docname": docname}

	if filters.get("from_date"):
		conditions.append("creation >= %(from_date)s")
		values["from_date"] = filters.from_date
	if filters.get("to_date"):
		conditions.append("creation <= %(to_date)s")
		values["to_date"] = filters.to_date
	if filters.get("user"):
		conditions.append("owner = %(user)s")
		values["user"] = filters.user

	condition_str = " AND ".join(conditions)

	rows = frappe.db.sql(
		f"""
		SELECT name, creation, owner, data
		FROM `tabVersion`
		WHERE {condition_str}
		ORDER BY creation DESC
		""",
		values,
		as_dict=True,
	)

	data = []
	for row in rows:
		changed_fields = extract_changed_fields(row.data)
		if not changed_fields:
			continue
		data.append(_row(row.creation, row.owner, "Modified", doctype, docname,
			doc_owner, row.owner, "", "Changed: " + changed_fields))
	return data


def extract_changed_fields(data_json):
	try:
		version_data = frappe.parse_json(data_json)
	except Exception:
		return ""
	changed = version_data.get("changed") or []
	fields = [c[0] for c in changed if isinstance(c, list) and c]
	if not fields:
		return ""
	label = ", ".join(fields[:5])
	if len(fields) > 5:
		label += " ..."
	return label


def get_deleted_events(filters):
	conditions, values = [], {}
	if filters.get("from_date"):
		conditions.append("creation >= %(from_date)s")
		values["from_date"] = filters.from_date
	if filters.get("to_date"):
		conditions.append("creation <= %(to_date)s")
		values["to_date"] = filters.to_date
	if filters.get("user"):
		conditions.append("owner = %(user)s")
		values["user"] = filters.user
	if filters.get("doctype"):
		conditions.append("deleted_doctype = %(doctype)s")
		values["doctype"] = filters.doctype

	condition_str = " AND ".join(conditions) if conditions else "1=1"

	rows = frappe.db.sql(
		f"""
		SELECT name, creation, owner, deleted_doctype, deleted_name
		FROM `tabDeleted Document`
		WHERE {condition_str}
		ORDER BY creation DESC
		""",
		values,
		as_dict=True,
	)

	return [_row(r.creation, r.owner, "Deleted", r.deleted_doctype, r.deleted_name,
		r.owner, r.owner, "Deleted", "Document permanently deleted") for r in rows]


def status_label(docstatus):
	return {0: "Draft", 1: "Submitted", 2: "Cancelled"}.get(docstatus, "")


def _row(date_time, user, action, doctype_name, document_name, owner, modified_by, status, remarks):
	return {
		"date_time": date_time,
		"user": user,
		"action": action,
		"doctype_name": doctype_name,
		"document_name": document_name,
		"owner": owner,
		"modified_by": modified_by,
		"status": status,
		"remarks": remarks,
	}


def get_summary(data):
	counts = {"Created": 0, "Modified": 0, "Submitted": 0, "Cancelled": 0, "Deleted": 0}
	for d in data:
		if d["action"] in counts:
			counts[d["action"]] += 1

	return [
		{"label": _("Total Created"), "value": counts["Created"], "indicator": "Blue", "datatype": "Int"},
		{"label": _("Total Modified"), "value": counts["Modified"], "indicator": "Orange", "datatype": "Int"},
		{"label": _("Total Submitted"), "value": counts["Submitted"], "indicator": "Green", "datatype": "Int"},
		{"label": _("Total Cancelled"), "value": counts["Cancelled"], "indicator": "Red", "datatype": "Int"},
		{"label": _("Total Deleted"), "value": counts["Deleted"], "indicator": "Grey", "datatype": "Int"},
	]