frappe.query_reports["Zhengmao VAT Standard Rated Purchase"] = {
    filters: [
        {
            fieldname: "company",
            label: __("Company"),
            fieldtype: "Link",
            options: "Company",
            default: "Zhengmao Yugou New Material Company",
            reqd: 1,
        },
        {
            fieldname: "from_date",
            label: __("From Date"),
            fieldtype: "Date",
            default: "2026-01-01",
            reqd: 1,
        },
        {
            fieldname: "to_date",
            label: __("To Date"),
            fieldtype: "Date",
            default: frappe.datetime.get_today(),
            reqd: 1,
        },
        {
            fieldname: "show_consolidated",
            label: __("Show Consolidated"),
            fieldtype: "Check",
            default: 0,
        },
    ],
};