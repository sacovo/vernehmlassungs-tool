from django.test import TestCase, Client
from pathlib import Path
import json
from django.contrib.auth import get_user_model
from .parser_utils import convert_rtf_to_txt, parse_questionnaire_text

User = get_user_model()

class ParserTestCase(TestCase):
    def setUp(self):
        self.data_dir = Path(__file__).resolve().parent.parent / 'data'

    def test_parse_health_school_questionnaire(self):
        rtf_path = self.data_dir / 'Fragebogen__nur_zur_Inhaltserarbeitung.rtf'
        self.assertTrue(rtf_path.exists(), f"File {rtf_path} not found")
        
        txt_content = convert_rtf_to_txt(rtf_path)
        metadata, questions = parse_questionnaire_text(txt_content)
        
        # Verify metadata
        self.assertEqual(metadata.get('department'), 'Bildung, Kultur und Sport')
        self.assertIn('Kantonale Gesundheits- und Sozialschulen', metadata.get('title'))
        self.assertEqual(metadata.get('start_date'), '22.05.2026')
        self.assertEqual(metadata.get('end_date'), '21.08.2026')
        
        # Verify questions
        self.assertEqual(len(questions), 2)
        self.assertEqual(questions[0]['header'], 'Frage 1')
        self.assertIn('Standorten für die BFGS', questions[0]['question_text'])
        self.assertEqual(questions[0]['options'], ['ja', 'ja, mit Vorbehalt', 'nein', 'keine Angabe'])
        
        self.assertEqual(questions[1]['header'], 'Frage 2')
        self.assertIn('Standort für die HFGS', questions[1]['question_text'])

    def test_parse_richtplan_questionnaire(self):
        rtf_path = self.data_dir / 'Fragebogen__nur_zur_Inhaltserarbeitung(1).rtf'
        self.assertTrue(rtf_path.exists(), f"File {rtf_path} not found")
        
        txt_content = convert_rtf_to_txt(rtf_path)
        metadata, questions = parse_questionnaire_text(txt_content)
        
        # Verify metadata
        self.assertEqual(metadata.get('department'), 'Bau, Verkehr und Umwelt')
        self.assertIn('Wohlen, Süd-Umfahrung', metadata.get('title'))
        self.assertEqual(metadata.get('start_date'), '13.05.2026')
        self.assertEqual(metadata.get('end_date'), '31.08.2026')
        
        # Verify questions
        self.assertEqual(len(questions), 3)
        self.assertEqual(questions[0]['options'], ['ja', 'ja, mit Vorbehalt', 'nein', 'keine Angabe'])
        self.assertEqual(questions[2]['options'], ['völlig einverstanden', 'eher einverstanden', 'eher dagegen', 'völlig dagegen', 'keine Angabe'])

    def test_parse_tax_questionnaire(self):
        rtf_path = self.data_dir / 'Fragebogen__nur_zur_Inhaltserarbeitung(2).rtf'
        self.assertTrue(rtf_path.exists(), f"File {rtf_path} not found")
        
        txt_content = convert_rtf_to_txt(rtf_path)
        metadata, questions = parse_questionnaire_text(txt_content)
        
        # Verify metadata
        self.assertEqual(metadata.get('department'), 'Finanzen und Ressourcen')
        self.assertIn('Wohneigentumsbesteuerung', metadata.get('title'))
        
        # Verify questions
        self.assertEqual(len(questions), 3)
        self.assertIn('Abzüge für Energiespar- und Umweltschutzmassnahmen', questions[0]['question_text'])
        self.assertEqual(questions[0]['options'], ['völlig einverstanden', 'eher einverstanden', 'eher dagegen', 'völlig dagegen', 'keine Angabe'])


class PermissionTestCase(TestCase):
    def setUp(self):
        self.client = Client()
        self.guest_user = User.objects.create_user(
            username='guest',
            email='guest@example.com',
            role=User.Roles.GUEST,
            is_approved=True
        )
        self.admin_user = User.objects.create_user(
            username='admin',
            email='admin@example.com',
            role=User.Roles.ADMIN,
            is_approved=True
        )
        self.staff_user = User.objects.create_user(
            username='staff',
            email='staff@example.com',
            role=User.Roles.GUEST,
            is_staff=True,
            is_approved=True
        )
        self.payload = {
            "title": "Test Vernehmlassung",
            "department": "Test Dept",
            "start_date": "2026-06-01",
            "end_date": "2026-06-30",
            "groups": ["GL", "FRAKTION"]
        }

    def test_unauthenticated_cannot_create(self):
        response = self.client.post(
            '/api/vernehmlassungen/create',
            data=json.dumps(self.payload),
            content_type='application/json'
        )
        self.assertEqual(response.status_code, 401)

    def test_guest_cannot_create(self):
        self.client.force_login(self.guest_user)
        response = self.client.post(
            '/api/vernehmlassungen/create',
            data=json.dumps(self.payload),
            content_type='application/json'
        )
        self.assertEqual(response.status_code, 403)

    def test_admin_can_create(self):
        self.client.force_login(self.admin_user)
        response = self.client.post(
            '/api/vernehmlassungen/create',
            data=json.dumps(self.payload),
            content_type='application/json'
        )
        self.assertEqual(response.status_code, 200)

    def test_staff_can_create(self):
        self.client.force_login(self.staff_user)
        response = self.client.post(
            '/api/vernehmlassungen/create',
            data=json.dumps(self.payload),
            content_type='application/json'
        )
        self.assertEqual(response.status_code, 200)
