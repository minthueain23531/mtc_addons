from odoo import fields, models, api


class MailActivitySchedule(models.TransientModel):
    """
    Inheriting mail_activity_schedule model to add a feature of activity
    schedules for multiple users.
    """
    _inherit = 'mail.activity.schedule'

    department_id = fields.Many2one(
        'hr.department',
        string='Department',
        help='Select a department to automatically assign activities to all department members'
    )
    assign_multiple_user_ids = fields.Many2many(
        'res.users',
        domain="[('id', '!=', activity_user_id)]",
        help='Select the other users that you want to schedule the activity'
    )

    @api.onchange('department_id')
    def _onchange_department_id(self):
        """
        When a department is selected, automatically populate the
        assign_multiple_user_ids field with all users from that department,
        excluding the primary activity_user_id.
        """
        if self.department_id:
            # Get all users in the selected department
            department_users = self.env['hr.employee'].search([
                ('department_id', '=', self.department_id.id)
            ]).mapped('user_id')

            # Filter out the primary activity user if already selected
            # if self.activity_user_id:
            #     department_users = department_users.filtered(
            #         lambda u: u.id != self.activity_user_id.id
            #     )

            # Set the users to assign_multiple_user_ids
            self.assign_multiple_user_ids = [(6, 0, department_users.ids)]
        else:
            # Clear the field if department is removed
            self.assign_multiple_user_ids = [(5, 0, 0)]

    def _action_schedule_activities(self):
        self.ensure_one()
        if not self.assign_multiple_user_ids:
            return super()._action_schedule_activities()

        activities = self.env['mail.activity']
        records = self._get_applied_on_records()
        for user in self.assign_multiple_user_ids:
            activities |= records.activity_schedule(
                activity_type_id=self.activity_type_id.id,
                automated=False,
                summary=self.summary,
                note=self.note,
                user_id=user.id,
                date_deadline=self.date_deadline,
            )
        return activities

    # def _action_schedule_activities(self):
    #     """
    #     Override this method to customize the scheduling of activities for
    #     multiple users.
    #     """
    #     user_ids_to_schedule = ([user.id for user in
    #                             self.assign_multiple_user_ids])
    #                             # + [self.activity_user_id.id])
    #
    #     created_records = {}
    #     for user_id in user_ids_to_schedule:
    #         record = self._get_applied_on_records().activity_schedule(
    #             activity_type_id=self.activity_type_id.id,
    #             summary=self.summary,
    #             note=self.note,
    #             user_id=user_id,
    #             date_deadline=self.date_deadline
    #         )
    #         created_records[user_id] = record
    #     return created_records.get(self.activity_user_id.id)