from odoo import api, fields, models

AVAILABLE_PRIORITIES = [
    ('0', 'Low'),
    ('1', 'Medium'),
    ('2', 'High'),
    ('3', 'Very High'),
]


class ComplaintStage(models.Model):
    """ Model for complaint stages. This models the main stages of a document
        management flow. Main customer complaint objects will now use only stages, instead of state and stages.
        Stages are for example used to display the kanban view of records.
    """
    _name = "complaint.stage"
    _description = "Complaint Stages"
    _inherit = ['mail.thread']
    _order = "sequence, name, id"

    name = fields.Char('Complaint Stage Name', required=True, translate=True)
    sequence = fields.Integer('Sequence', default=1, help="Used to order stages. Lower is better.")
    is_done = fields.Boolean(
        string='Is Done',
        default=False,
    )
    fold = fields.Boolean('Folded in Pipeline',
        help='This stage is folded in the kanban view when there are no records in that stage to display.')

    assign_new_stage = fields.Boolean(
        string='New Stage',default=False)