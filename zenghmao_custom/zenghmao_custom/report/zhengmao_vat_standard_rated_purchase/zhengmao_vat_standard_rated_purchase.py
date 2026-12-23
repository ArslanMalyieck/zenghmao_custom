import frappe


def execute(filters=None):
    filters = frappe._dict(filters or {})
    item_wise_query = """
        SELECT
            ROW_NUMBER() OVER (ORDER BY pi.posting_date ASC, pi.name ASC, pii.idx ASC) AS no,
            pi.posting_date AS posting_date,
            COALESCE(pi.mode_of_payment, pay.mode_of_payment, '') AS mode_of_payment,
            pi.name AS voucher_no,
            IFNULL(pi.bill_no, '') AS supplier_invoice_no,
            pi.supplier AS supplier,
            IFNULL(s.tax_id, '') AS tax_id,
            COALESCE(NULLIF(TRIM(pii.description), ''), pii.item_name) AS item_description,
            ROUND(IFNULL(pii.base_net_amount, 0), 2) AS before_vat,
            ROUND(
                IFNULL(pi.base_total_taxes_and_charges, 0)
                * IFNULL(pii.base_net_amount, 0)
                / NULLIF(pi.base_net_total, 0),
                2
            ) AS vat_amount,
            ROUND(
                IFNULL(pii.base_net_amount, 0)
                + (
                    IFNULL(pi.base_total_taxes_and_charges, 0)
                    * IFNULL(pii.base_net_amount, 0)
                    / NULLIF(pi.base_net_total, 0)
                ),
                2
            ) AS total
        FROM
            `tabPurchase Invoice` pi
        INNER JOIN
            `tabPurchase Invoice Item` pii ON pii.parent = pi.name
        LEFT JOIN
            `tabSupplier` s ON s.name = pi.supplier
        LEFT JOIN (
            SELECT
                per.reference_name,
                MAX(pe.mode_of_payment) AS mode_of_payment
            FROM
                `tabPayment Entry Reference` per
            INNER JOIN
                `tabPayment Entry` pe ON pe.name = per.parent AND pe.docstatus = 1
            WHERE
                per.reference_doctype = 'Purchase Invoice'
            GROUP BY
                per.reference_name
        ) pay ON pay.reference_name = pi.name
        WHERE
            pi.docstatus = 1
            AND pi.company = %(company)s
            AND pi.posting_date BETWEEN %(from_date)s AND %(to_date)s
            AND IFNULL(pi.base_total_taxes_and_charges, 0) > 0
            AND IFNULL(pii.base_net_amount, 0) > 0
        ORDER BY
            pi.posting_date ASC,
            pi.name ASC,
            pii.idx ASC
    """

    consolidated_query = """
        SELECT
            ROW_NUMBER() OVER (ORDER BY pi.posting_date ASC, pi.name ASC) AS no,
            pi.posting_date AS posting_date,
            COALESCE(pi.mode_of_payment, pay.mode_of_payment, '') AS mode_of_payment,
            pi.name AS voucher_no,
            IFNULL(pi.bill_no, '') AS supplier_invoice_no,
            pi.supplier AS supplier,
            IFNULL(s.tax_id, '') AS tax_id,
            ROUND(IFNULL(pi.base_net_total, 0), 2) AS before_vat,
            ROUND(IFNULL(pi.base_total_taxes_and_charges, 0), 2) AS vat_amount,
            ROUND(
                IFNULL(pi.base_net_total, 0) + IFNULL(pi.base_total_taxes_and_charges, 0),
                2
            ) AS total
        FROM
            `tabPurchase Invoice` pi
        LEFT JOIN
            `tabSupplier` s ON s.name = pi.supplier
        LEFT JOIN (
            SELECT
                per.reference_name,
                MAX(pe.mode_of_payment) AS mode_of_payment
            FROM
                `tabPayment Entry Reference` per
            INNER JOIN
                `tabPayment Entry` pe ON pe.name = per.parent AND pe.docstatus = 1
            WHERE
                per.reference_doctype = 'Purchase Invoice'
            GROUP BY
                per.reference_name
        ) pay ON pay.reference_name = pi.name
        WHERE
            pi.docstatus = 1
            AND pi.company = %(company)s
            AND pi.posting_date BETWEEN %(from_date)s AND %(to_date)s
            AND IFNULL(pi.base_total_taxes_and_charges, 0) > 0
        ORDER BY
            pi.posting_date ASC,
            pi.name ASC
    """

    item_wise_columns = [
        {"label": "NO", "fieldname": "no", "fieldtype": "Int", "width": 50},
        {"label": "Date", "fieldname": "posting_date", "fieldtype": "Date", "width": 100},
        {"label": "Mode of Paym", "fieldname": "mode_of_payment", "fieldtype": "Data", "width": 110},
        {"label": "Voucher No", "fieldname": "voucher_no", "fieldtype": "Link", "options": "Purchase Invoice", "width": 140},
        {"label": "Supplier Invoice No", "fieldname": "supplier_invoice_no", "fieldtype": "Data", "width": 140},
        {"label": "Supplier", "fieldname": "supplier", "fieldtype": "Link", "options": "Supplier", "width": 180},
        {"label": "Tax Id", "fieldname": "tax_id", "fieldtype": "Data", "width": 120},
        {"label": "Item Description2", "fieldname": "item_description", "fieldtype": "Data", "width": 200},
        {"label": "Before VAT (SAR)", "fieldname": "before_vat", "fieldtype": "Currency", "width": 120},
        {"label": "VAT AMT (SAR)", "fieldname": "vat_amount", "fieldtype": "Currency", "width": 120},
        {"label": "Total (SAR)", "fieldname": "total", "fieldtype": "Currency", "width": 120},
    ]

    consolidated_columns = [
        {"label": "NO", "fieldname": "no", "fieldtype": "Int", "width": 50},
        {"label": "Date", "fieldname": "posting_date", "fieldtype": "Date", "width": 100},
        {"label": "Mode of Paym", "fieldname": "mode_of_payment", "fieldtype": "Data", "width": 110},
        {"label": "Voucher No", "fieldname": "voucher_no", "fieldtype": "Link", "options": "Purchase Invoice", "width": 140},
        {"label": "Supplier Invoice No", "fieldname": "supplier_invoice_no", "fieldtype": "Data", "width": 140},
        {"label": "Supplier", "fieldname": "supplier", "fieldtype": "Link", "options": "Supplier", "width": 180},
        {"label": "Tax Id", "fieldname": "tax_id", "fieldtype": "Data", "width": 120},
        {"label": "Before VAT (SAR)", "fieldname": "before_vat", "fieldtype": "Currency", "width": 130},
        {"label": "VAT AMT (SAR)", "fieldname": "vat_amount", "fieldtype": "Currency", "width": 130},
        {"label": "Total (SAR)", "fieldname": "total", "fieldtype": "Currency", "width": 130},
    ]

    if filters.get("show_consolidated"):
        columns = consolidated_columns
        result = frappe.db.sql(consolidated_query, filters, as_dict=1)
    else:
        columns = item_wise_columns
        result = frappe.db.sql(item_wise_query, filters, as_dict=1)

    return columns, result
