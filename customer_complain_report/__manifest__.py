# -*- coding: utf-8 -*-
{
    'name': 'Customer Complain Report',
    'version': '18.0.1.0.0',
    'summary': 'Customer Complain Report provides the PDF Reports Of The Products That Will Expires Within The Entered Date',
    'description': 'Customer Complain Report provides the PDF Reports Of The Products That Will Expires Within The Entered Date',
    'author': 'Innovix',
    'maintainer': 'Innovix Solutions',
    'company': 'Innovix Solutions',
    'website': 'https://www.innovixsolutions.com',
    'depends': ['crm_customer_complaint_resolution','base','web'],
    'category': 'CRM',
    'demo': [],
    'data': ['views/customer_complain_views.xml',
             'security/ir.model.access.csv',
             'report/customer_complain_report.xml',
             'report/customer_complain_template.xml'],
    "assets": {
        "web.assets_backend": [
            "customer_complain_report/static/src/css/**/*",
        ]
    },
    'installable': True,
    'images': [''],
    'qweb': [],
    'license': 'AGPL-3',
}
