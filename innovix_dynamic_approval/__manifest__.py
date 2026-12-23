{
    "name": "Innovix Dynamic Approval",
    "author": "Agga, Innovix Solutions",
    "depends": ["base", "web", "hr"],
    "data": [
        "security/ir.model.access.csv",

        "data/innovix_dynamic_approval_data.xml",

        "views/innovix_dynamic_approval.xml",
        "views/hr_emplopyee.xml",
        "views/innovix_dynamic_approval_state.xml",
        "views/menus.xml",

        "wizard/innovix_dynamic_approval_wizard.xml",
    ],
    "external_dependencies": {"python": ["roman"]},
    "license": "LGPL-3"
}
