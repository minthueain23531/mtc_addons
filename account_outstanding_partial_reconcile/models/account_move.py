from odoo import _, models
from odoo.exceptions import UserError


class AccountMove(models.Model):
    _inherit = "account.move"

    def action_open_outstanding_partial_reconcile_wizard(self, line_id):
        """Open the amount wizard from the outstanding credits/debits widget.

        Odoo 18's account payment field calls js_assign_outstanding_line from
        the Add button. This method is called by our small JS patch instead,
        leaving the original backend method available for standard callers.
        """
        self.ensure_one()
        outstanding_line = self.env["account.move.line"].browse(line_id).exists()
        if not outstanding_line:
            raise UserError(_("The selected outstanding journal item no longer exists."))

        self._check_outstanding_partial_reconcile_lines(outstanding_line)

        wizard = self.env["account.outstanding.partial.reconcile.wizard"].create(
            {
                "move_id": self.id,
                "outstanding_line_id": outstanding_line.id,
            }
        )
        return {
            "name": _("Apply Outstanding Amount"),
            "type": "ir.actions.act_window",
            "res_model": "account.outstanding.partial.reconcile.wizard",
            "view_mode": "form",
            "views": [(False, "form")],
            "res_id": wizard.id,
            "target": "new",
        }

    def _check_outstanding_partial_reconcile_lines(self, outstanding_line):
        self.ensure_one()
        if self.state != "posted" or not self.is_invoice(include_receipts=True):
            raise UserError(_("Outstanding entries can only be assigned to posted invoices or bills."))
        if outstanding_line.parent_state != "posted":
            raise UserError(_("Only posted outstanding journal items can be assigned."))
        if outstanding_line.reconciled:
            raise UserError(_("The selected outstanding journal item is already reconciled."))
        if outstanding_line.company_id != self.company_id:
            raise UserError(_("The outstanding journal item belongs to a different company."))
        if outstanding_line.partner_id != self.commercial_partner_id:
            raise UserError(_("The outstanding journal item belongs to a different partner."))

        invoice_lines = self._get_outstanding_partial_reconcile_invoice_lines(outstanding_line)
        if not invoice_lines:
            raise UserError(_("There is no open receivable/payable line on this document for this outstanding item."))

    def _get_outstanding_partial_reconcile_invoice_lines(self, outstanding_line):
        self.ensure_one()
        return self.line_ids.filtered(
            lambda line: line.account_id == outstanding_line.account_id
            and not line.reconciled
            and line.account_id.account_type in ("asset_receivable", "liability_payable")
        )
