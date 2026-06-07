import subprocess
import tempfile
import os
import re
from pathlib import Path
from django.utils import timezone

def convert_rtf_to_txt(rtf_path):
    """
    Converts an RTF file to plain text using LibreOffice in headless mode.
    Returns the text content of the converted file.
    """
    with tempfile.TemporaryDirectory() as temp_dir:
        cmd = [
            'libreoffice',
            '--headless',
            '--convert-to', 'txt',
            '--outdir', temp_dir,
            str(rtf_path)
        ]
        
        try:
            subprocess.run(cmd, check=True, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
        except subprocess.CalledProcessError as e:
            raise RuntimeError(f"LibreOffice conversion failed: {e.stderr.decode('utf-8', errors='ignore')}")
            
        # Find the converted .txt file
        txt_files = list(Path(temp_dir).glob('*.txt'))
        if not txt_files:
            raise FileNotFoundError("LibreOffice did not produce a text file.")
            
        with open(txt_files[0], 'r', encoding='utf-8', errors='ignore') as f:
            content = f.read()
            
        return content


def parse_questionnaire_text(text_content):
    """
    Parses the converted questionnaire text into metadata and structured questions.
    """
    # Normalize line endings
    text_content = text_content.replace('\r\n', '\n')
    
    metadata = {}
    
    # Try to find title and dates
    duration_match = re.search(r'Anhörungsdauer\n(?:Die Anhörung dauert vom\s+)?([0-9.]+)\s+bis\s+([0-9.]+)', text_content)
    if duration_match:
        metadata['start_date'] = duration_match.group(1).strip().rstrip('.')
        metadata['end_date'] = duration_match.group(2).strip().rstrip('.')
        
    title_match = re.search(r'FRAGEBOGEN ZUR ANHÖRUNG\n([^\n]+)', text_content)
    if title_match:
        metadata['title'] = title_match.group(1).strip()
        
    dept_match = re.search(r'Departement\n([^\n]+)', text_content)
    if dept_match:
        metadata['department'] = dept_match.group(1).strip()
        
    # Split the document to find the start of the questions
    questions_part = ""
    questions_start = text_content.find("Fragen zur Anhörung")
    if questions_start != -1:
        questions_part = text_content[questions_start + len("Fragen zur Anhörung"):]
    else:
        questions_part = text_content

    # Now let's split by "Frage <number>"
    question_blocks = []
    matches = list(re.finditer(r'^(Frage \d+.*?)$', questions_part, re.MULTILINE))
    
    for i in range(len(matches)):
        start = matches[i].start()
        end = matches[i+1].start() if i + 1 < len(matches) else len(questions_part)
        question_blocks.append((matches[i].group(1), questions_part[start:end]))
        
    questions = []
    for order_idx, (header, block) in enumerate(question_blocks):
        lines = [line.strip() for line in block.split('\n') if line.strip()]
        
        question_text = ""
        context_lines = []
        options = []
        
        for line in lines[1:]:
            # Match standard bullet points from text conversion
            if line.startswith('•') or line.startswith('-') or (line.startswith('*') and not line.endswith('*')) or line.startswith('·'):
                option_val = re.sub(r'^[•\-\*·]\s*', '', line).strip()
                options.append(option_val)
            elif 'bitte wählen sie eine antwort aus' in line.lower():
                continue
            elif line.endswith('?'):
                question_text = line
            elif 'bemerkungen:' in line.lower() or 'schlusstellungnahme' in line.lower() or 'schlussbemerkungen' in line.lower():
                break
            elif '[text]' in line.lower():
                continue
            else:
                if line.startswith('    •') or line.startswith('\t•'):
                    option_val = re.sub(r'^\s*•\s*', '', line).strip()
                    options.append(option_val)
                elif not question_text:
                    context_lines.append(line)
                    
        if not question_text and context_lines:
            for j, line in enumerate(context_lines):
                if '?' in line:
                    question_text = line
                    context_lines = context_lines[:j]
                    break
            else:
                question_text = context_lines.pop() if context_lines else "Unbekannte Frage"
                
        context = " ".join(context_lines).strip()
        
        questions.append({
            'header': header.strip(),
            'question_text': question_text.strip(),
            'context': context,
            'options': options,
            'order': order_idx
        })
        
    return metadata, questions
