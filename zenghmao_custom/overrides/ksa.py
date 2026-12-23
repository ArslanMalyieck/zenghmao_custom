import frappe
from frappe import _

from ksa_compliance.ksa_compliance.doctype.sales_invoice_additional_fields.sales_invoice_additional_fields import (
	SalesInvoiceAdditionalFields,
)


class ZenghmaoSalesInvoiceAdditionalFields(SalesInvoiceAdditionalFields):
	def before_cancel(self):
		return


def apply_ksa_cancel_patch():
	import ksa_compliance.standard_doctypes.sales_invoice as ksa_si

	if getattr(ksa_si, "_zenghmao_cancel_patched", False):
		return

	def prevent_cancellation_of_sales_invoice(self, method=None):
		if ksa_si.ZATCABusinessSettings.is_enabled_for_company(self.company):
			frappe.msgprint(
				msg=_("You cannot cancel sales invoice according to ZATCA Regulations."),
				title=_("This Action Is Not Allowed"),
				alert=True,
			)

	ksa_si.prevent_cancellation_of_sales_invoice = prevent_cancellation_of_sales_invoice
	ksa_si._zenghmao_cancel_patched = True


apply_ksa_cancel_patch()
