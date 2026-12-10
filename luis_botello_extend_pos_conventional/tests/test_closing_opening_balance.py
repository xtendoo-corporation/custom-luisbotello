from odoo.tests.common import tagged

from odoo.addons.pos_conventional_core.tests.common import PosConventionalTestCommon


@tagged("post_install", "-at_install")
class TestClosingOpeningBalance(PosConventionalTestCommon):
    def test_closing_data_includes_opening_balance(self):
        session = self.env["pos.session"].search([], limit=1)
        if not session:
            self.skipTest("No hay sesiones POS para probar.")
        session.cash_register_balance_start = 123.45
        data = session.get_closing_control_data_non_touch()
        self.assertEqual(data["opening_balance"], 123.45)
