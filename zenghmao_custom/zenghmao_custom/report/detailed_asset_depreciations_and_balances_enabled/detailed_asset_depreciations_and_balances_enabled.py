# Copyright (c) 2013, Frappe Technologies Pvt. Ltd.
# For license information, please see license.txt

import frappe
from frappe import _
from frappe.utils import add_days, flt, formatdate

def execute(filters=None):
    if not filters:
        filters = {}

    if not filters.get('from_date') or not filters.get('to_date') or not filters.get('company'):
        frappe.throw(_("Please set From Date, To Date, and Company filters."))

    filters.day_before_from_date = add_days(filters.from_date, -1)

    columns = get_columns(filters)
    data = get_data(filters)

    return columns, data

def get_data(filters):
    data = []

    asset_categories = get_asset_categories(filters)
    depreciation_data = get_depreciation_data(filters)

    if not asset_categories:
        frappe.msgprint(_("No asset categories found for the given filters."))

    for category in asset_categories:
        row = frappe._dict(category)

        row.cost_as_on_to_date = (
            flt(row.cost_as_on_from_date)
            + flt(row.cost_of_new_purchase)
            - flt(row.cost_of_sold_asset)
            - flt(row.cost_of_scrapped_asset)
        )

        dep_data = next((d for d in depreciation_data if d.asset_category == row.asset_category), None)

        if dep_data:
            row.update(dep_data)

            row.accumulated_depreciation_as_on_to_date = (
                flt(row.accumulated_depreciation_as_on_from_date)
                + flt(row.depreciation_amount_during_the_period)
                - flt(row.depreciation_eliminated_during_the_period)
            )

            row.net_asset_value_as_on_from_date = (
                flt(row.cost_as_on_from_date) - flt(row.accumulated_depreciation_as_on_from_date)
            )

            row.net_asset_value_as_on_to_date = (
                flt(row.cost_as_on_to_date) - flt(row.accumulated_depreciation_as_on_to_date)
            )

            data.append(row)

    return data

def get_asset_categories(filters):
    condition = ""
    if filters.get("asset_category"):
        condition += " and asset_category = %(asset_category)s"

    return frappe.db.sql("""
        SELECT asset_category,
               SUM(CASE WHEN purchase_date < %(from_date)s AND (IFNULL(disposal_date, '') = '' OR disposal_date >= %(from_date)s)
                        THEN gross_purchase_amount ELSE 0 END) AS cost_as_on_from_date,
               SUM(CASE WHEN purchase_date >= %(from_date)s THEN gross_purchase_amount ELSE 0 END) AS cost_of_new_purchase,
               SUM(CASE WHEN IFNULL(disposal_date, '') != '' AND disposal_date BETWEEN %(from_date)s AND %(to_date)s AND status = 'Sold'
                        THEN gross_purchase_amount ELSE 0 END) AS cost_of_sold_asset,
               SUM(CASE WHEN IFNULL(disposal_date, '') != '' AND disposal_date BETWEEN %(from_date)s AND %(to_date)s AND status = 'Scrapped'
                        THEN gross_purchase_amount ELSE 0 END) AS cost_of_scrapped_asset
        FROM `tabAsset`
        WHERE docstatus = 1 AND company = %(company)s AND purchase_date <= %(to_date)s {condition}
        GROUP BY asset_category
    """.format(condition=condition), {
        "from_date": filters.from_date,
        "to_date": filters.to_date,
        "company": filters.company,
        "asset_category": filters.get("asset_category")
    }, as_dict=True)

def get_depreciation_data(filters):
    condition = ""
    if filters.get("asset_category"):
        condition = " AND a.asset_category = '{}'".format(filters.get("asset_category"))

    return frappe.db.sql("""
        SELECT results.asset_category,
               SUM(results.accumulated_depreciation_as_on_from_date) AS accumulated_depreciation_as_on_from_date,
               SUM(results.depreciation_eliminated_during_the_period) AS depreciation_eliminated_during_the_period,
               SUM(results.depreciation_amount_during_the_period) AS depreciation_amount_during_the_period
        FROM (
            SELECT a.asset_category,
                   SUM(CASE WHEN gle.posting_date < %(from_date)s
                             AND (IFNULL(a.disposal_date, '') = '' OR a.disposal_date >= %(from_date)s)
                            THEN gle.debit ELSE 0 END) AS accumulated_depreciation_as_on_from_date,
                   SUM(CASE WHEN IFNULL(a.disposal_date, '') != ''
                             AND a.disposal_date BETWEEN %(from_date)s AND %(to_date)s
                             AND gle.posting_date <= a.disposal_date
                            THEN gle.debit ELSE 0 END) AS depreciation_eliminated_during_the_period,
                   SUM(CASE WHEN gle.posting_date BETWEEN %(from_date)s AND %(to_date)s
                             AND (IFNULL(a.disposal_date, '') = '' OR gle.posting_date <= a.disposal_date)
                            THEN gle.debit ELSE 0 END) AS depreciation_amount_during_the_period
            FROM `tabGL Entry` gle
            JOIN `tabAsset` a ON gle.against_voucher = a.name
            JOIN `tabAsset Category Account` aca ON aca.parent = a.asset_category AND aca.company_name = %(company)s
            JOIN `tabCompany` company ON company.name = %(company)s
            WHERE a.docstatus = 1 AND a.company = %(company)s
              AND gle.debit != 0 AND gle.is_cancelled = 0
              AND gle.account = IFNULL(aca.depreciation_expense_account, company.depreciation_expense_account)
              AND a.purchase_date <= %(to_date)s
              {condition}
            GROUP BY a.asset_category
            UNION
            SELECT a.asset_category,
                   SUM(CASE WHEN IFNULL(a.disposal_date, '') = '' OR a.disposal_date BETWEEN %(from_date)s AND %(to_date)s
                        THEN a.opening_accumulated_depreciation ELSE 0 END) AS accumulated_depreciation_as_on_from_date,
                   SUM(CASE WHEN a.disposal_date BETWEEN %(from_date)s AND %(to_date)s
                        THEN a.opening_accumulated_depreciation ELSE 0 END) AS depreciation_eliminated_during_the_period,
                   0 AS depreciation_amount_during_the_period
            FROM `tabAsset` a
            WHERE a.docstatus = 1 AND a.company = %(company)s AND a.purchase_date <= %(to_date)s
              {condition}
            GROUP BY a.asset_category
        ) AS results
        GROUP BY results.asset_category
    """.format(condition=condition), {
        "from_date": filters.from_date,
        "to_date": filters.to_date,
        "company": filters.company
    }, as_dict=True)

def get_columns(filters):
    return [
        {"label": _("Asset Category"), "fieldname": "asset_category", "fieldtype": "Data", "width": 160},
        {"label": _("Cost as on") + " " + formatdate(filters.day_before_from_date), "fieldname": "cost_as_on_from_date", "fieldtype": "Currency", "width": 140},
        {"label": _("Cost of New Purchase"), "fieldname": "cost_of_new_purchase", "fieldtype": "Currency", "width": 140},
        {"label": _("Cost of Sold Asset"), "fieldname": "cost_of_sold_asset", "fieldtype": "Currency", "width": 140},
        {"label": _("Cost of Scrapped Asset"), "fieldname": "cost_of_scrapped_asset", "fieldtype": "Currency", "width": 140},
        {"label": _("Cost as on") + " " + formatdate(filters.to_date), "fieldname": "cost_as_on_to_date", "fieldtype": "Currency", "width": 140},
        {"label": _("Accumulated Depreciation as on") + " " + formatdate(filters.day_before_from_date), "fieldname": "accumulated_depreciation_as_on_from_date", "fieldtype": "Currency", "width": 240},
        {"label": _("Depreciation Amount during the period"), "fieldname": "depreciation_amount_during_the_period", "fieldtype": "Currency", "width": 220},
        {"label": _("Depreciation Eliminated due to disposal"), "fieldname": "depreciation_eliminated_during_the_period", "fieldtype": "Currency", "width": 240},
        {"label": _("Accumulated Depreciation as on") + " " + formatdate(filters.to_date), "fieldname": "accumulated_depreciation_as_on_to_date", "fieldtype": "Currency", "width": 240},
        {"label": _("Net Asset Value as on") + " " + formatdate(filters.day_before_from_date), "fieldname": "net_asset_value_as_on_from_date", "fieldtype": "Currency", "width": 200},
        {"label": _("Net Asset Value as on") + " " + formatdate(filters.to_date), "fieldname": "net_asset_value_as_on_to_date", "fieldtype": "Currency", "width": 200},
    ]
