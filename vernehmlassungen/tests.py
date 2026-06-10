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


    def test_finalize_vernehmlassung(self):
        from .models import Vernehmlassung, Question
        v = Vernehmlassung.objects.create(
            title="Finalize Consultation",
            status=Vernehmlassung.Statuses.ONGOING,
            penholder=self.staff_user
        )
        q1 = Question.objects.create(
            vernehmlassung=v,
            header="Frage 1",
            question_text="Text 1",
            options=["ja", "nein"],
            order=1
        )
        q2 = Question.objects.create(
            vernehmlassung=v,
            header="Frage 2",
            question_text="Text 2",
            options=["A", "B"],
            order=2
        )

        # Non-penholder tries to finalize -> 403
        self.client.force_login(self.guest_user)
        payload = {
            "questions": [
                {"question_id": q1.id, "final_answer": "ja", "final_comment": "Agree"},
                {"question_id": q2.id, "final_answer": "A", "final_comment": "Option A"}
            ],
            "final_response_thanks": "Thanks all"
        }
        response = self.client.post(
            f'/api/vernehmlassungen/{v.id}/finalize',
            data=json.dumps(payload),
            content_type='application/json'
        )
        self.assertEqual(response.status_code, 403)

        # Penholder finalizes -> 200
        self.client.force_login(self.staff_user)
        response = self.client.post(
            f'/api/vernehmlassungen/{v.id}/finalize',
            data=json.dumps(payload),
            content_type='application/json'
        )
        self.assertEqual(response.status_code, 200)
        
        v.refresh_from_db()
        self.assertEqual(v.status, Vernehmlassung.Statuses.COMPLETED)
        self.assertEqual(v.final_response_thanks, "Thanks all")
        
        q1.refresh_from_db()
        self.assertEqual(q1.final_answer, "ja")
        self.assertEqual(q1.final_comment, "Agree")
        
        q2.refresh_from_db()
        self.assertEqual(q2.final_answer, "A")
        self.assertEqual(q2.final_comment, "Option A")

    def test_create_permanent_user(self):
        # Non-admin tries to create user -> 403
        self.client.force_login(self.guest_user)
        payload = {
            "email": "new_user@example.com",
            "first_name": "New",
            "last_name": "User",
            "role": "FRAKTION"
        }
        response = self.client.post(
            '/api/auth/users/create',
            data=json.dumps(payload),
            content_type='application/json'
        )
        self.assertEqual(response.status_code, 403)

        # Admin tries to create user -> 200
        self.client.force_login(self.admin_user)
        response = self.client.post(
            '/api/auth/users/create',
            data=json.dumps(payload),
            content_type='application/json'
        )
        self.assertEqual(response.status_code, 200)
        data = response.json()
        self.assertEqual(data['email'], "new_user@example.com")
        self.assertEqual(data['role'], "FRAKTION")
        
        # Verify user is created in database
        from django.contrib.auth import get_user_model
        User = get_user_model()
        new_u = User.objects.get(email="new_user@example.com")
        self.assertEqual(new_u.first_name, "New")
        self.assertEqual(new_u.last_name, "User")
        self.assertEqual(new_u.role, "FRAKTION")
        self.assertTrue(new_u.is_approved)

    def test_update_report_summary(self):
        from .models import Vernehmlassung
        v = Vernehmlassung.objects.create(
            title="Report Consultation",
            status=Vernehmlassung.Statuses.IN_PREPARATION,
            penholder=self.staff_user
        )
        # Non-penholder tries to update report -> 403
        self.client.force_login(self.guest_user)
        response = self.client.put(
            f'/api/vernehmlassungen/{v.id}/report',
            data=json.dumps({"report_summary": "Bad summary"}),
            content_type='application/json'
        )
        self.assertEqual(response.status_code, 403)

        # Penholder updates report -> 200
        self.client.force_login(self.staff_user)
        response = self.client.put(
            f'/api/vernehmlassungen/{v.id}/report',
            data=json.dumps({"report_summary": "Good summary"}),
            content_type='application/json'
        )
        self.assertEqual(response.status_code, 200)
        v.refresh_from_db()
        self.assertEqual(v.report_summary, "Good summary")

    def test_update_vernehmlassung_ongoing_and_completed(self):
        from .models import Vernehmlassung
        v = Vernehmlassung.objects.create(
            title="Ongoing Title",
            status=Vernehmlassung.Statuses.ONGOING,
            penholder=self.staff_user
        )
        # Penholder updates metadata of ongoing consultation -> 200
        self.client.force_login(self.staff_user)
        payload = {
            "title": "New Ongoing Title",
            "department": "Some Dept",
            "start_date": "2026-07-01",
            "end_date": "2026-07-31",
            "groups": ["GL"]
        }
        response = self.client.put(
            f'/api/vernehmlassungen/{v.id}',
            data=json.dumps(payload),
            content_type='application/json'
        )
        self.assertEqual(response.status_code, 200)
        v.refresh_from_db()
        self.assertEqual(v.title, "New Ongoing Title")

        # Update report of ongoing consultation -> 200
        response = self.client.put(
            f'/api/vernehmlassungen/{v.id}/report',
            data=json.dumps({"report_summary": "Ongoing report"}),
            content_type='application/json'
        )
        self.assertEqual(response.status_code, 200)
        v.refresh_from_db()
        self.assertEqual(v.report_summary, "Ongoing report")



