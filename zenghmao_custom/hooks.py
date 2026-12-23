app_name = "zenghmao_custom"
app_title = "Zenghmao Custom"
app_publisher = "Metadaftr"
app_description = "Zenghmao customizations consolidated app"
app_email = "info@metadaftr.com"
app_license = "mit"

before_install = "zenghmao_custom.install.before_install"
after_install = "zenghmao_custom.install.after_install"
after_migrate = ["zenghmao_custom.install.after_migrate"]

doctype_js = {
	"Role": "public/js/duplicate_role.js",
	"User": "public/js/duplicate_user.js",
	"Sales Invoice": "public/js/bot_print_sales_invoice.js",
}

doc_events = {
	"User Permission": {
		"before_delete": "zenghmao_custom.duplicate.doctype.user_permission_manager.user_permission_manager.prevent_managed_permission_deletion"
	},
	"Sales Invoice": {
		"validate": "zenghmao_custom.bot_print.sales_invoice.set_pdf_foreign_amounts"
	},
}

jinja = {
	"methods": [
		"zenghmao_custom.bot_print.jinja.show_pdf_foreign_amount",
		"zenghmao_custom.bot_print.jinja.pdf_foreign_currency",
		"zenghmao_custom.bot_print.jinja.pdf_foreign_amount",
	]
}

before_request = [
	"zenghmao_custom.site_suspend.utils.check_suspension",
	"zenghmao_custom.overrides.ksa.apply_ksa_cancel_patch",
]

override_doctype_class = {
	"Expense Claim": "zenghmao_custom.overrides.expense_claim.ZenghmaoExpenseClaim",
	"Sales Invoice Additional Fields": "zenghmao_custom.overrides.ksa.ZenghmaoSalesInvoiceAdditionalFields",
}

fixtures = [
	{"dt": "Custom Field"},
	{"dt": "Property Setter"},
	{"dt": "Client Script"},
	{"dt": "Server Script"},
	{"dt": "Custom DocPerm"},
	{"dt": "Report"},
	{"dt": "Print Format"},
]
