from django.test import TestCase
from pathlib import Path
from .parser_utils import convert_rtf_to_txt, parse_questionnaire_text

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
