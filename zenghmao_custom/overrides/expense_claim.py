from hrms.hr.doctype.expense_claim.expense_claim import ExpenseClaim, update_reimbursed_amount


class ZenghmaoExpenseClaim(ExpenseClaim):
	def on_submit(self):
		self.update_task_and_project()
		self.make_gl_entries()

		update_reimbursed_amount(self)

		self.update_claimed_amount_in_employee_advance()
