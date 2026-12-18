import base64

from odoo.exceptions import AccessError
from odoo.tests.common import TransactionCase, new_test_user

from .test_cs_social_work import TestCsSocialWorkBase

READERS = [
    'cs_piai.group_cs_psychology',
    'cs_piai.group_cs_medical',
    'cs_piai.group_cs_monitor',
    'cs_piai.group_cs_admin_staff',
]
EDITORS = ['cs_piai.group_cs_social', 'cs_piai.group_cs_direction']


class TestProcedureAccess(TestCsSocialWorkBase):
    """Gestiones y trámites (Nacho, 17-12-2026): todos los perfiles ven las gestiones y sus
    documentos en solo lectura; crear y modificar, solo Trabajo Social y Dirección."""

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        companies = cls.env['res.company'].search([])
        cls.users = {
            xmlid: new_test_user(
                cls.env, login='proc_%s' % xmlid.split('.')[-1],
                groups='base.group_user,%s' % xmlid,
                company_ids=[(6, 0, companies.ids)],
            )
            for xmlid in READERS + EDITORS
        }
        cls.procedure = cls.env['cs.social.procedure'].create({
            'resident_id': cls.resident.id,
            'social_worker_id': cls.worker.id,
            'procedure_type': 'sepe',
            'description': 'Alta como demandante de empleo',
        })
        cls.attachment = cls.env['ir.attachment'].create({
            'name': 'resolucion.pdf',
            'datas': base64.b64encode(b'%PDF-1.4 test'),
            'res_model': 'cs.social.procedure',
            'res_id': cls.procedure.id,
        })
        cls.procedure.attachment_ids = [(4, cls.attachment.id)]

    def test_every_profile_reads_procedures_and_documents(self):
        for xmlid, user in self.users.items():
            with self.subTest(group=xmlid):
                proc = self.procedure.with_user(user)
                proc.read(['name', 'procedure_type', 'description', 'attachment_ids'])
                self.attachment.with_user(user).read(['name', 'datas'])

    def test_readers_cannot_create_or_modify(self):
        for xmlid in READERS:
            Procedure = self.env['cs.social.procedure'].with_user(self.users[xmlid])
            with self.subTest(group=xmlid):
                self.assertFalse(Procedure.has_access('write'))
                self.assertFalse(Procedure.has_access('create'))
                self.assertFalse(Procedure.has_access('unlink'))
                with self.assertRaises(AccessError):
                    self.procedure.with_user(self.users[xmlid]).write({'description': 'cambio'})

    def test_editors_create_and_modify(self):
        for xmlid in EDITORS:
            Procedure = self.env['cs.social.procedure'].with_user(self.users[xmlid])
            with self.subTest(group=xmlid):
                self.assertTrue(Procedure.has_access('write'))
                self.assertTrue(Procedure.has_access('create'))

    def test_resident_counter_shows_procedures_to_readers(self):
        for xmlid in READERS:
            with self.subTest(group=xmlid):
                self.assertEqual(self.resident.with_user(self.users[xmlid]).social_procedure_count, 1)

    def test_state_buttons_only_for_editors(self):
        actions = {'action_start', 'action_wait', 'action_mark_done', 'action_mark_cancelled', 'action_set_pending'}
        for xmlid, user in self.users.items():
            arch = self.env['cs.social.procedure'].with_user(user).get_view(view_type='form')['arch']
            shown = {name for name in actions if 'name="%s"' % name in arch}
            with self.subTest(group=xmlid):
                self.assertEqual(shown, actions if xmlid in EDITORS else set())
