from odoo import models, fields, api,_
import psycopg2


class AccountAsset(models.Model):
    _inherit = 'account.asset'

    code = fields.Char(string='Code')
    asset_code = fields.Char(string='Asset Code')
    old_code = fields.Char(string='Old Code')

    # Unfortunately, we override this function to stop posting the move entry when clicking the Validate button.
    def validate(self):
        fields = [
            'method',
            'method_number',
            'method_period',
            'method_progress_factor',
            'salvage_value',
            'original_move_line_ids',
        ]
        ref_tracked_fields = self.env['account.asset'].fields_get(fields)
        self.write({'state': 'open'})
        for asset in self:
            tracked_fields = ref_tracked_fields.copy()
            if asset.method == 'linear':
                del tracked_fields['method_progress_factor']
            dummy, tracking_value_ids = asset._mail_track(tracked_fields, dict.fromkeys(fields))
            asset_name = (_('Asset created'), _('An asset has been created for this move:'))
            msg = asset_name[1] + ' ' + asset._get_html_link()
            asset.message_post(body=asset_name[0], tracking_value_ids=tracking_value_ids)
            for move_id in asset.original_move_line_ids.mapped('move_id'):
                move_id.message_post(body=msg)
            try:
                if not asset.depreciation_move_ids:
                    asset.compute_depreciation_board()
                asset._check_depreciations()
                # asset.depreciation_move_ids.filtered(lambda move: move.state != 'posted')._post() // Close code to denied auto post
            except psycopg2.errors.CheckViolation:
                raise ValidationError(_("Atleast one asset (%s) couldn't be set as running because it lacks any required information", asset.name))

            if asset.account_asset_id.create_asset == 'no':
                asset._post_non_deductible_tax_value()

    @api.model_create_multi
    def create(self, vals_list):
        # for vals in vals_list:
            # model_id = vals.get('model_id')
            # if model_id:
            #     prefix = self.env['account.asset'].browse(model_id).code or ''
            #     next_seq_number = 1  # default
            #
            #     # Search last asset with same model
            #     last_asset = self.search([('model_id', '=', model_id)], order='id desc', limit=1)
            #     if last_asset and last_asset.asset_code and last_asset.asset_code.startswith(prefix):
            #         last_number = last_asset.asset_code[len(prefix):]
            #         if last_number.isdigit():
            #             next_seq_number = int(last_number) + 1
            #     vals['asset_code'] = f"{prefix}{str(next_seq_number).zfill(6)}"

        records = super(AccountAsset, self).create(vals_list)
        for record in records:
            model_id = record.model_id.id
            if model_id:
                prefix = self.env['account.asset'].browse(model_id).code or ''
                next_seq_number = 1  # default

                # Search last asset with same model
                last_asset = self.search([('model_id', '=', model_id), ('asset_code', '!=', False)], order='id desc', limit=1)
                if last_asset and last_asset.asset_code and last_asset.asset_code.startswith(prefix):
                    last_number = last_asset.asset_code[len(prefix):]
                    if last_number.isdigit():
                        next_seq_number = int(last_number) + 1
                record.asset_code = f"{prefix}{str(next_seq_number).zfill(6)}"
        return records
