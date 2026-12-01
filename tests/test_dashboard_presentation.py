from unittest.mock import patch
from streamlit.testing.v1 import AppTest
from ui.screens import dashboard  # Import sibling screens before patching permissions.


def test_dashboard_counts_respect_scope_and_create_permission():
    with patch('services.permissions.has_permission',return_value=False),patch('ui.screens.dashboard.quotations_repo.count_quotations',return_value=0) as counts,patch('ui.screens.dashboard.quotations_repo.list_quotations',return_value=[]),patch('ui.screens.dashboard.audit_log.list_logs',return_value=[]):
        app=AppTest.from_string('''
from models.user import User
from ui.screens.dashboard import render
render(User(id=91,employee_id='TEST',email='test@example.com',full_name='Example User',city='mumbai'))
''').run()
    assert not app.exception
    assert counts.call_count==9
    assert all(call.kwargs['user_id']==91 for call in counts.call_args_list)
    assert not any('Create' in button.label for button in app.button)
