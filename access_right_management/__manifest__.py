{
    "name": "Access Right Management",
    "author":"Agga, IdeaCode Academy",
    "depends":["base","web"],
    "data": [
        'security/access_right_control.xml',
        'security/ir.model.access.csv',
        'views/access_right_management.xml',
        'views/res_users.xml'
    ],
    "images":["static/description/icon.png"],
    'post_init_hook': 'post_install_action_dup_hook',
    "license":"LGPL-3"
}
