from django.contrib.auth import get_user_model
from django.test import TestCase

from accounts.models import Role

User = get_user_model()


class MunicipalAccountantRoleTests(TestCase):
    def test_role_is_seeded_and_permanent(self):
        role = Role.objects.get(name=Role.NAME_MUNICIPAL_ACCOUNTANT)
        self.assertEqual(role.status, Role.STATUS_ACTIVE)
        self.assertIn(role.name, Role.PERMANENT_NAMES)
        self.assertTrue(role.can_access_site)
        self.assertTrue(role.can_view_all_equipment)
        self.assertTrue(role.can_view_reports)
        self.assertFalse(role.can_manage_users)
        self.assertFalse(role.can_manage_equipment)
        self.assertFalse(role.acts_as_supply_officer)

    def test_accountant_sees_accounting_features(self):
        role = Role.objects.get(name=Role.NAME_MUNICIPAL_ACCOUNTANT)
        user = User.objects.create_user(
            username='accountant1',
            email='accountant1@example.com',
            password='pass1234',
            role=role,
        )
        self.assertTrue(user.is_municipal_accountant)
        self.assertTrue(user.can_access_ppe_ledger)
        self.assertTrue(user.sees_full_equipment_list())
        self.assertTrue(user.sees_full_dashboard())
        self.assertTrue(user.can_access_insights)
        self.assertTrue(user.can_edit_depreciation_rate)
        self.assertFalse(user.is_admin)
        self.assertFalse(user.is_custodian)
        self.assertFalse(user.is_employee)


class AccountingClerkIRoleTests(TestCase):
    def test_role_is_seeded_and_permanent(self):
        role = Role.objects.get(name=Role.NAME_ACCOUNTING_CLERK_I)
        self.assertEqual(role.status, Role.STATUS_ACTIVE)
        self.assertIn(role.name, Role.PERMANENT_NAMES)
        self.assertEqual(Role.preset_for_name(role.name), 'accountant')
        self.assertTrue(role.can_access_site)
        self.assertTrue(role.can_view_all_equipment)
        self.assertTrue(role.can_view_reports)
        self.assertFalse(role.can_manage_users)
        self.assertFalse(role.can_manage_equipment)
        self.assertFalse(role.acts_as_supply_officer)

    def test_clerk_can_open_ppe_ledger(self):
        role = Role.objects.get(name=Role.NAME_ACCOUNTING_CLERK_I)
        user = User.objects.create_user(
            username='clerk1',
            email='clerk1@example.com',
            password='pass1234',
            role=role,
            first_name='Hans Christopher',
            last_name='Tahadlangit',
        )
        self.assertTrue(user.is_accounting_clerk)
        self.assertTrue(user.can_access_ppe_ledger)
        self.assertTrue(user.sees_full_equipment_list())
        self.assertTrue(user.sees_full_dashboard())
        self.assertTrue(user.can_access_insights)
        self.assertFalse(user.can_edit_depreciation_rate)
        self.assertFalse(user.is_municipal_accountant)
        self.assertFalse(user.is_admin)
        self.assertFalse(user.is_employee)

    def test_ppe_ledger_signatories_come_from_users(self):
        from core.signatories import resolve_ppe_ledger_signatories

        clerk_role = Role.objects.get(name=Role.NAME_ACCOUNTING_CLERK_I)
        accountant_role = Role.objects.get(name=Role.NAME_MUNICIPAL_ACCOUNTANT)
        User.objects.create_user(
            username='clerk_sig',
            email='clerk_sig@example.com',
            password='pass1234',
            role=clerk_role,
            first_name='Hans Christopher S.',
            last_name='Tahadlangit',
        )
        User.objects.create_user(
            username='accountant_sig',
            email='accountant_sig@example.com',
            password='pass1234',
            role=accountant_role,
            first_name='Joanalyn A.',
            last_name='Maon',
        )
        site = type('Site', (), {
            'ppe_prepared_by_name': 'IGNORE PREPARED',
            'ppe_prepared_by_position': 'IGNORE PREPARED POS',
            'ppe_noted_by_name': 'IGNORE NOTED',
            'ppe_noted_by_position': 'IGNORE NOTED POS',
        })()
        resolved = resolve_ppe_ledger_signatories(site=site)
        self.assertEqual(resolved['prepared_by_name'], 'Hans Christopher S. Tahadlangit')
        self.assertEqual(resolved['prepared_by_position'], Role.NAME_ACCOUNTING_CLERK_I)
        self.assertEqual(resolved['noted_by_name'], 'Joanalyn A. Maon')
        self.assertEqual(resolved['noted_by_position'], Role.NAME_MUNICIPAL_ACCOUNTANT)

    def test_ppe_ledger_signatories_manual_override(self):
        from core.signatories import resolve_ppe_ledger_signatories

        resolved = resolve_ppe_ledger_signatories(
            prepared_by_name='Manual Clerk',
            prepared_by_position='Accounting Clerk I',
            noted_by_name='Manual Accountant, CPA',
            noted_by_position='Municipal Accountant',
        )
        self.assertEqual(resolved['prepared_by_name'], 'Manual Clerk')
        self.assertEqual(resolved['noted_by_name'], 'Manual Accountant, CPA')
        self.assertIsNone(resolved['prepared_by_user'])
        self.assertIsNone(resolved['noted_by_user'])


class JoCosRoleTests(TestCase):
    def test_jo_and_cos_are_seeded_as_staff(self):
        for name in (Role.NAME_JO, Role.NAME_COS):
            role = Role.objects.get(name=name)
            self.assertEqual(role.status, Role.STATUS_ACTIVE)
            self.assertIn(role.name, Role.PERMANENT_NAMES)
            self.assertEqual(Role.preset_for_name(name), 'staff')
            self.assertTrue(role.can_access_site)
            self.assertTrue(role.can_view_reports)
            self.assertFalse(role.can_view_all_equipment)
            self.assertFalse(role.can_manage_users)
            self.assertFalse(role.can_manage_equipment)

    def test_jo_user_sees_own_inventory_only(self):
        role = Role.objects.get(name=Role.NAME_JO)
        user = User.objects.create_user(
            username='jo1',
            email='jo1@example.com',
            password='pass1234',
            role=role,
        )
        self.assertTrue(user.is_employee)
        self.assertFalse(user.sees_full_equipment_list())
        self.assertFalse(user.sees_full_dashboard())
        self.assertFalse(user.can_access_insights)
        self.assertFalse(user.can_edit_depreciation_rate)
