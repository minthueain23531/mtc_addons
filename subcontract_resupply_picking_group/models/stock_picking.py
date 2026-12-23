# -*- coding: utf-8 -*-

from odoo import fields, models,_
from odoo.exceptions import UserError


class StockPicking(models.Model):
    _inherit = 'stock.picking'


    subcontract_resupply_purchase_id = fields.Many2one(
        comodel_name='purchase.order',
        string='Subcontract Resupply Purchase Order',
        copy=False,
        index=True,
        readonly=True,
    )
    subcontract_resupply_receipt_id = fields.Many2one(
        comodel_name='stock.picking',
        string='Subcontract Resupply Receipt',
        copy=False,
        index=True,
        readonly=True,
    )

    def button_validate(self):
        self._check_subcontracting_resupplies_done()
        return super().button_validate()


    def _action_done(self):
        self._check_subcontracting_resupplies_done()
        return super()._action_done()

    def _check_subcontracting_resupplies_done(self):
        for picking in self:
            pending_resupplies = picking._get_pending_subcontracting_resupplies()
            if not pending_resupplies:
                continue
            raise UserError(_(
                "You cannot validate this finished goods receipt until the raw material resupply has been completed and marked as Done.\n\n"
                "Pending Raw Material Resupply: %s",
                ", ".join(pending_resupplies.mapped('name')),
            ))

    def _get_pending_subcontracting_resupplies(self):
        self.ensure_one()
        if self.picking_type_id.code != 'incoming':
            return self.env['stock.picking']

        resupplies = self.env['stock.picking']
        for purchase in self.move_ids.purchase_line_id.order_id:
            resupplies |= purchase._get_subcontracting_resupplies()

        if self._is_subcontract():
            productions = self._get_subcontract_production()
            resupplies |= productions.move_raw_ids.move_orig_ids.picking_id

        return (resupplies - self).filtered(lambda resupply: resupply.state != 'done')

    def action_record_components(self):
        """Prefill component consumption from the completed resupplies.

        The standard subcontracting form initializes component quantities from
        the BoM.  A component can be resupplied through more than one stock
        move, so use the actual completed quantity of every originating
        resupply move instead.
        """
        action = super().action_record_components()
        production_id = action.get('res_id')
        if production_id:
            self.env['mrp.production'].browse(
                production_id
            )._set_component_quantities_from_resupply()

        return action


    def _prepare_subcontract_mo_vals(self, subcontract_move, bom):
        vals = super()._prepare_subcontract_mo_vals(subcontract_move, bom)
        self.env['procurement.group'].browse(
            vals['procurement_group_id']
        ).subcontract_resupply_receipt_id = self
        return vals

    def action_cancel(self):
        production_ids = self.env.context.get(
            'subcontract_productions_to_cancel'
        )
        if not production_ids:
            return super().action_cancel()

        shared_resupplies = self.filtered(
            lambda picking: picking.subcontract_resupply_purchase_id
            and picking.move_ids.move_dest_ids.raw_material_production_id.filtered(
                lambda production: production.id not in production_ids
                and production.state != 'cancel'
            )
        )
        return super(StockPicking, self - shared_resupplies).action_cancel()
