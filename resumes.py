"""Offline resume text extraction and editable, dictionary-based suggestions."""
import io
import re
import sys
import zipfile
from pathlib import Path
from xml.etree import ElementTree

for wheel in sorted((Path(__file__).resolve().parent / 'vendor').glob('*.whl')):
    sys.path.insert(0, str(wheel))

LIMIT = 3 * 1024 * 1024
WORD = '{http://schemas.openxmlformats.org/wordprocessingml/2006/main}'


def extract(data, kind):
    if not data or len(data) > LIMIT:
        raise ValueError('Choose a nonempty file up to 3 MiB.')
    if kind == 'txt':
        for encoding in ('utf-8-sig', 'gb18030'):
            try:
                text = data.decode(encoding)
                if '\x00' not in text:
                    break
            except UnicodeError:
                continue
        else:
            raise ValueError('Save the text file as UTF-8 and try again.')
    elif kind == 'docx':
        try:
            with zipfile.ZipFile(io.BytesIO(data)) as doc:
                part = doc.getinfo('word/document.xml')
                if part.file_size > 8 * 1024 * 1024:
                    raise ValueError('The document text is too large.')
                xml = doc.read(part)
                if b'<!DOCTYPE' in xml.upper():
                    raise ValueError('Word documents with a DTD are unsupported.')
                root = ElementTree.fromstring(xml)
                text = '\n'.join(''.join(t.text or '' for t in p.iter(WORD+'t'))
                                  for p in root.iter(WORD+'p'))
        except (zipfile.BadZipFile, KeyError, ElementTree.ParseError, RuntimeError) as err:
            raise ValueError('Could not read the Word document. Try a DOCX or TXT file.') from err
    elif kind == 'pdf':
        from pypdf import PdfReader
        try:
            reader = PdfReader(io.BytesIO(data))
            if reader.is_encrypted or len(reader.pages) > 30:
                raise ValueError()
            text = '\n'.join(page.extract_text() or '' for page in reader.pages)
        except Exception as err:
            raise ValueError('Could not read the PDF. Use an unencrypted text-based PDF of up to 30 pages, or paste the text.') from err
    else:
        raise ValueError('Choose a TXT, DOCX or text-based PDF file.')
    if not text.strip():
        raise ValueError('No text could be extracted. Convert scanned pages to text or select your skills manually.')
    if len(text) > 150000:
        raise ValueError('Resume text exceeds 150,000 characters.')
    return text


def suggest(text, skills, levels):
    aliases = {
        '财务分析': ('financial analysis',), '数据分析': ('data analysis', 'data analytics'),
        '项目管理': ('project management',), '机械制图': ('mechanical drafting',),
        '公文写作': ('official correspondence',), '平面设计': ('graphic design',),
        '视频剪辑': ('video editing',), '本科': ("bachelor's", 'bachelor', 'bachelors'),
        '硕士': ("master's", 'masters'), '博士': ('doctorate', 'phd', 'ph.d.'),
        '大专': ('associate degree',), '高中': ('senior secondary school', 'high school'),
        '初中': ('junior secondary school', 'middle school'), '小学': ('primary school',),
    }
    text = text.replace("’", "'")
    def has(name):
        for term in (name, *aliases.get(name, ())):
            pattern = re.escape(term)
            if term.isascii():
                pattern = r'(?<![a-zA-Z0-9_])' + pattern + r'(?![a-zA-Z0-9_])'
            if re.search(pattern, text, re.I):
                return True
        return False

    years = re.search(r'(?:一般工作年限|工作经验|工作年限)\s*[：:]?\s*([0-9]{1,2})\s*年|([0-9]{1,2})\s*年(?:一般)?工作经验', text)
    if not years:
        years = re.search(r'\b(?:work experience\s*:\s*(\d{1,2})\s*years?|(\d{1,2})\s*years? (?:of )?(?:work |professional )?experience)\b', text, re.I)
    return dict(skills=[s for s in skills if has(s)],
                education=next((s for s in reversed(levels) if has(s)), ''),
                years=int(years.group(1) or years.group(2)) if years else None)
