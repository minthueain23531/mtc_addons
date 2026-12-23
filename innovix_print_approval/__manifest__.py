{
    "name": "Print Approval",
    "author": "Agga, Innovix Solutions",
    "depends": ["base", "web", "mail",'hr',"innovix_approver"],
    "data": [
        "security/ir.model.access.csv",

        "views/hr_employee.xml",
        "views/innovix_approval_report.xml",
        "views/menus.xml",
    ],
    "license": "LGPL-3"
}
