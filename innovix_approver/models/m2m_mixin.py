from odoo import fields


class Many2manyDynamicRelation(fields.Many2many):

    def setup_nonrelated(self, model):
        self.relation = f'{model._table}_{self.column1}_{self.column2}_rel'
        comodel = model.env[self.comodel_name]
        tables = sorted([model._table, comodel._table,self.column2])
        self.relation = '%s_%s_%s_rel' % tuple(tables)
        super(Many2manyDynamicRelation, self).setup_nonrelated(model)
