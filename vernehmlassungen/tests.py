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

    def test_create_from_rtf_unauthorized(self):
        self.data_dir = Path(__file__).resolve().parent.parent / 'data'
        self.client.force_login(self.guest_user)
        with open(self.data_dir / 'Fragebogen__nur_zur_Inhaltserarbeitung.rtf', 'rb') as fp:
            response = self.client.post(
                '/api/vernehmlassungen/create-from-rtf',
                {'file': fp}
            )
        self.assertEqual(response.status_code, 403)

    def test_create_from_rtf_authorized(self):
        self.data_dir = Path(__file__).resolve().parent.parent / 'data'
        self.client.force_login(self.admin_user)
        with open(self.data_dir / 'Fragebogen__nur_zur_Inhaltserarbeitung.rtf', 'rb') as fp:
            response = self.client.post(
                '/api/vernehmlassungen/create-from-rtf',
                {'file': fp}
            )
        self.assertEqual(response.status_code, 200)
        data = response.json()
        self.assertIn('Kantonale Gesundheits- und Sozialschulen', data['title'])
        from .models import Vernehmlassung
        v = Vernehmlassung.objects.get(id=data['id'])
        self.assertEqual(v.title, data['title'])
        self.assertEqual(v.questions.count(), 2)

    def test_update_vernehmlassung_authorized(self):
        from .models import Vernehmlassung
        v = Vernehmlassung.objects.create(
            title="Old Title",
            department="Old Dept",
            status=Vernehmlassung.Statuses.IN_PREPARATION
        )
        self.client.force_login(self.admin_user)
        payload = {
            "title": "New Title",
            "department": "New Dept",
            "start_date": "2026-07-01",
            "end_date": "2026-07-31",
            "groups": ["GL", "FA"]
        }
        response = self.client.put(
            f'/api/vernehmlassungen/{v.id}',
            data=json.dumps(payload),
            content_type='application/json'
        )
        self.assertEqual(response.status_code, 200)
        v.refresh_from_db()
        self.assertEqual(v.title, "New Title")
        self.assertEqual(set(v.groups.values_list('group_name', flat=True)), {"GL", "FA"})

    def test_vote_and_comment_during_preparation(self):
        from .models import Vernehmlassung, Question
        v = Vernehmlassung.objects.create(
            title="Prep Consultation",
            status=Vernehmlassung.Statuses.IN_PREPARATION,
            penholder=self.staff_user
        )
        q = Question.objects.create(
            vernehmlassung=v,
            header="Frage 1",
            question_text="Text",
            options=["ja", "nein"]
        )

        # Non-penholder guest tries to vote -> 403
        self.client.force_login(self.guest_user)
        response = self.client.post(
            f'/api/vernehmlassungen/questions/{q.id}/vote',
            data=json.dumps({"selection": "ja"}),
            content_type='application/json'
        )
        self.assertEqual(response.status_code, 403)

        # Penholder tries to vote -> 200
        self.client.force_login(self.staff_user)
        response = self.client.post(
            f'/api/vernehmlassungen/questions/{q.id}/vote',
            data=json.dumps({"selection": "ja"}),
            content_type='application/json'
        )
        self.assertEqual(response.status_code, 200)

        # Non-penholder guest tries to comment -> 403
        self.client.force_login(self.guest_user)
        response = self.client.post(
            f'/api/vernehmlassungen/questions/{q.id}/comment',
            data=json.dumps({"text": "My comment"}),
            content_type='application/json'
        )
        self.assertEqual(response.status_code, 403)

        # Penholder tries to comment -> 200
        self.client.force_login(self.staff_user)
        response = self.client.post(
            f'/api/vernehmlassungen/questions/{q.id}/comment',
            data=json.dumps({"text": "My comment"}),
            content_type='application/json'
        )
        self.assertEqual(response.status_code, 200)
