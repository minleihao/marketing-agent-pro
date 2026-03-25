from __future__ import annotations

from datetime import date
from pathlib import Path

from docx import Document
from docx.enum.section import WD_SECTION
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Inches, Pt, RGBColor

OUT = Path('output/doc/Marketing_Copilot_Onboarding_Guide.docx')
OUT.parent.mkdir(parents=True, exist_ok=True)

ACCENT = RGBColor(21, 101, 216)
TEXT = RGBColor(16, 24, 40)
MUTED = RGBColor(90, 100, 114)


def set_cell_shading(cell, fill: str) -> None:
    tc_pr = cell._tc.get_or_add_tcPr()
    shd = OxmlElement('w:shd')
    shd.set(qn('w:fill'), fill)
    tc_pr.append(shd)


def set_page_margins(section) -> None:
    section.top_margin = Inches(0.75)
    section.bottom_margin = Inches(0.75)
    section.left_margin = Inches(0.8)
    section.right_margin = Inches(0.8)


def style_document(doc: Document) -> None:
    for section in doc.sections:
        set_page_margins(section)
    normal = doc.styles['Normal']
    normal.font.name = 'Aptos'
    normal.font.size = Pt(10.5)
    normal.font.color.rgb = TEXT
    for style_name, size in [('Title', 24), ('Heading 1', 16), ('Heading 2', 12.5), ('Heading 3', 11)]:
        style = doc.styles[style_name]
        style.font.name = 'Aptos'
        style.font.size = Pt(size)
        style.font.color.rgb = ACCENT if style_name != 'Heading 3' else TEXT


def add_title_page(doc: Document) -> None:
    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    r = p.add_run('Marketing Copilot')
    r.bold = True
    r.font.size = Pt(26)
    r.font.color.rgb = ACCENT

    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    r = p.add_run('Onboarding Guide for Non-Technical Marketing Professionals')
    r.bold = True
    r.font.size = Pt(18)
    r.font.color.rgb = TEXT

    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    r = p.add_run(
        'A practical guide to getting started, working efficiently, and collaborating safely in Marketing Copilot.'
    )
    r.font.size = Pt(11)
    r.font.color.rgb = MUTED

    doc.add_paragraph('')
    info = doc.add_paragraph()
    info.alignment = WD_ALIGN_PARAGRAPH.CENTER
    info.add_run(f'Version date: {date.today().isoformat()}').italic = True
    info.add_run('\nAudience: Marketing professionals, campaign managers, content marketers, lifecycle marketers, and product marketers')
    info.add_run('\nUI language: English')

    doc.add_paragraph('')
    box = doc.add_table(rows=3, cols=2)
    box.style = 'Table Grid'
    rows = [
        ('What this product does', 'Helps you create, refine, organize, and share marketing work with AI assistance.'),
        ('What you do not need', 'No coding, no prompt engineering background, and no technical setup to complete normal daily work.'),
        ('Best first goal', 'Use the sample chats, create one private chat, and complete one real marketing request in your first session.'),
    ]
    for idx, (left, right) in enumerate(rows):
        box.cell(idx, 0).text = left
        box.cell(idx, 1).text = right
        set_cell_shading(box.cell(idx, 0), 'EAF2FF')

    doc.add_section(WD_SECTION.NEW_PAGE)


def add_intro(doc: Document) -> None:
    doc.add_heading('1. What Marketing Copilot Is', level=1)
    doc.add_paragraph(
        'Marketing Copilot is a collaborative AI workspace built for marketing teams. It supports both free-form conversation '
        'and structured marketing task generation. It also includes shared Knowledge Base content, document upload, conversation '
        'history, and group-based visibility so teams can work individually or together.'
    )
    p = doc.add_paragraph(style='List Bullet')
    p.add_run('Use ').bold = True
    p.add_run('Chat mode').bold = True
    p.add_run(' for general thinking, rewriting, summarizing, planning, and Q&A.')
    p = doc.add_paragraph(style='List Bullet')
    p.add_run('Use ').bold = True
    p.add_run('Marketing mode').bold = True
    p.add_run(' when you want a more structured marketing brief with field-based inputs and controllable output sections.')
    p = doc.add_paragraph(style='List Bullet')
    p.add_run('Use ').bold = True
    p.add_run('Knowledge Base').bold = True
    p.add_run(' when you want outputs to reflect your brand rules, messaging standards, or reusable internal guidance.')

    doc.add_heading('2. What You Can Expect on Day One', level=1)
    table = doc.add_table(rows=1, cols=3)
    table.style = 'Table Grid'
    hdr = table.rows[0].cells
    hdr[0].text = 'Step'
    hdr[1].text = 'What to do'
    hdr[2].text = 'Why it matters'
    for cell in hdr:
        set_cell_shading(cell, 'DCEBFF')
    rows = [
        ('1', 'Sign in and open the left sidebar.', 'This is where all conversations live, including shared sample chats.'),
        ('2', 'Open the two sample chats in the General Group.', 'They show what good output looks like in both Chat and Marketing modes.'),
        ('3', 'Create one private chat.', 'This is the safest place to learn without affecting team-visible work.'),
        ('4', 'Try one real marketing request.', 'The product becomes much easier once you see how your own inputs affect the response.'),
        ('5', 'Review visibility before sharing.', 'This prevents accidental exposure of draft or sensitive work.'),
    ]
    for step, action, why in rows:
        cells = table.add_row().cells
        cells[0].text = step
        cells[1].text = action
        cells[2].text = why


def add_workspace_tour(doc: Document) -> None:
    doc.add_heading('3. Workspace Tour', level=1)
    doc.add_heading('Left sidebar', level=2)
    for line in [
        'Shows your conversation history.',
        'Includes shared sample conversations that come from the protected General Group.',
        'Lets you create a new chat or a new marketing task.',
        'Lets you rename or delete conversations as needed.',
    ]:
        doc.add_paragraph(line, style='List Bullet')

    doc.add_heading('Main conversation area', level=2)
    for line in [
        'Displays the active conversation.',
        'Shows uploaded file history and AI responses in the same thread.',
        'Supports formatted responses such as headings, bullets, tables, and bold text.',
    ]:
        doc.add_paragraph(line, style='List Bullet')

    doc.add_heading('Top controls', level=2)
    table = doc.add_table(rows=1, cols=3)
    table.style = 'Table Grid'
    head = table.rows[0].cells
    head[0].text = 'Control'
    head[1].text = 'What it changes'
    head[2].text = 'Practical guidance'
    for cell in head:
        set_cell_shading(cell, 'DCEBFF')
    controls = [
        ('Model', 'Which model generates the answer.', 'Use the default unless you have a specific reason to switch.'),
        ('Thinking Depth', 'How much reasoning effort the model uses.', 'Higher depth can improve complex work but may take longer.'),
        ('Visibility', 'Who can see the conversation.', 'Double-check this before sharing or discussing internal plans.'),
        ('Knowledge Base', 'Which shared or private guidance is applied.', 'Use this when brand consistency matters.'),
    ]
    for a, b, c in controls:
        row = table.add_row().cells
        row[0].text = a
        row[1].text = b
        row[2].text = c


def add_modes(doc: Document) -> None:
    doc.add_heading('4. Choosing the Right Work Mode', level=1)
    table = doc.add_table(rows=1, cols=4)
    table.style = 'Table Grid'
    hdr = table.rows[0].cells
    hdr[0].text = 'Mode'
    hdr[1].text = 'Best for'
    hdr[2].text = 'What you provide'
    hdr[3].text = 'Typical output'
    for cell in hdr:
        set_cell_shading(cell, 'DCEBFF')
    rows = [
        ('Chat', 'Exploration, rewriting, summarizing, Q&A, quick planning', 'A natural-language request, optional documents, optional Knowledge Base', 'Conversational answers, summaries, action lists, suggested next steps'),
        ('Marketing', 'Structured campaign work, channel-ready content, brief-driven generation', 'Prompt plus field inputs such as channel, product, audience, objective, and extra requirements', 'Brief, plan, marketing content, evaluation, or a selected subset of these'),
    ]
    for row_data in rows:
        row = table.add_row().cells
        for idx, value in enumerate(row_data):
            row[idx].text = value

    doc.add_paragraph(
        'If you are not sure which mode to choose, start in Chat mode for exploration and move to Marketing mode when you are ready '
        'to generate a more formal deliverable.'
    )


def add_marketing_mode(doc: Document) -> None:
    doc.add_heading('5. How to Use Marketing Mode Well', level=1)
    doc.add_paragraph('Recommended sequence:', style='Intense Quote')
    steps = [
        'Create a new Marketing conversation from the sidebar.',
        'Write the main Prompt in one clear sentence: what do you need, for whom, and to what end?',
        'Select one or more Channels if channel fit matters.',
        'Fill Product, Audience, and Objective. These fields materially improve output quality.',
        'Add Extra Requirements for tone, constraints, legal caution, length, or must-include details.',
        'Choose Output Sections depending on what you need now.',
        'Click Send and review the response before sharing it externally.',
    ]
    for idx, step in enumerate(steps, start=1):
        doc.add_paragraph(f'{idx}. {step}')

    doc.add_heading('Marketing input field guide', level=2)
    table = doc.add_table(rows=1, cols=3)
    table.style = 'Table Grid'
    hdr = table.rows[0].cells
    hdr[0].text = 'Field'
    hdr[1].text = 'What good input looks like'
    hdr[2].text = 'Common mistake'
    for cell in hdr:
        set_cell_shading(cell, 'DCEBFF')
    rows = [
        ('Prompt', 'Write the business ask clearly: "Draft a LinkedIn launch post for..."', 'Using a vague request such as "help me market this"'),
        ('Channels', 'Pick only the channels you really need.', 'Selecting every channel when the campaign is still unclear'),
        ('Product', 'Name the offer, product, service, or campaign asset.', 'Leaving it blank and expecting precise copy'),
        ('Audience', 'Describe who the message is for in business terms.', 'Using generic labels such as "everyone"'),
        ('Objective', 'State the immediate outcome: awareness, lead capture, launch, conversion, internal alignment.', 'Mixing too many goals into one request'),
        ('Extra Requirements', 'Add constraints such as tone, length, approvals, geographic focus, or compliance caution.', 'Using this field only for repeated prompt text'),
        ('Output Sections', 'Request only the sections you actually need.', 'Generating everything when you only need final marketing content'),
    ]
    for row_data in rows:
        row = table.add_row().cells
        for idx, value in enumerate(row_data):
            row[idx].text = value

    doc.add_heading('Understanding Output Sections', level=2)
    for line in [
        'Brief: clarifies the request, assumptions, missing information, and intended direction.',
        'Plan: outlines strategy, positioning, channel approach, and experiment logic.',
        'Marketing Content: generates the actual content or asset draft.',
        'Evaluation: reviews the result for quality, clarity, brand fit, conversion potential, and risk.',
    ]:
        doc.add_paragraph(line, style='List Bullet')


def add_chat_mode(doc: Document) -> None:
    doc.add_heading('6. How to Use Chat Mode Well', level=1)
    doc.add_paragraph(
        'Chat mode is best when you want to think with the assistant rather than fill a structured brief. It is useful for '
        'brainstorming, rewriting, summarizing meeting notes, converting rough ideas into clean messaging, and reviewing uploaded documents.'
    )
    for line in [
        'Ask one focused question at a time when possible.',
        'Paste short text directly into the chat if you need line-by-line revision.',
        'Upload source material if you want the assistant to work from an attachment rather than memory.',
        'Use follow-up questions to improve, shorten, localize, or reframe the answer instead of starting over.',
    ]:
        doc.add_paragraph(line, style='List Bullet')


def add_kb_and_files(doc: Document) -> None:
    doc.add_heading('7. Knowledge Base and Document Uploads', level=1)
    doc.add_heading('Knowledge Base', level=2)
    doc.add_paragraph(
        'Knowledge Base stores reusable brand and messaging guidance. In practice, this is where your team keeps durable rules such as '
        'brand voice, required terms, forbidden wording, positioning notes, and claims discipline.'
    )
    for line in [
        'Two default shared Knowledge Base entries are available through the General Group for all registered users.',
        'Select the Knowledge Base that best matches the work you are doing before you send a message.',
        'Different Knowledge Base versions may exist. Use the version that matches your current campaign or brand standard.',
        'If you do not need brand guidance for a request, leave Knowledge Base unset.',
    ]:
        doc.add_paragraph(line, style='List Bullet')

    doc.add_heading('Document uploads', level=2)
    doc.add_paragraph('Uploads are useful when the assistant should work from source material instead of a short prompt alone.')
    for line in [
        'Supported formats include TXT, MD, CSV, JSON, HTML, XML, YAML, PDF, and DOCX.',
        'Current file size limit is 3 MB per file.',
        'Scanned PDFs without extractable text are not supported yet.',
        'Uploaded files are recorded in the conversation history and can be used as context in later turns.',
    ]:
        doc.add_paragraph(line, style='List Bullet')


def add_sharing(doc: Document) -> None:
    doc.add_heading('8. Sharing, Visibility, and Groups', level=1)
    table = doc.add_table(rows=1, cols=3)
    table.style = 'Table Grid'
    hdr = table.rows[0].cells
    hdr[0].text = 'Visibility level'
    hdr[1].text = 'Who can see it'
    hdr[2].text = 'When to use it'
    for cell in hdr:
        set_cell_shading(cell, 'DCEBFF')
    rows = [
        ('Private', 'Only you', 'Drafting, early exploration, sensitive work, first-pass prompts'),
        ('Task Group', 'Approved members of a specific task group', 'Campaigns handled by a project team or cross-functional working group'),
        ('Company Group', 'Approved members of a specific company group', 'Reusable content or work that should be visible more broadly'),
    ]
    for row_data in rows:
        row = table.add_row().cells
        for idx, value in enumerate(row_data):
            row[idx].text = value

    doc.add_paragraph(
        'Every new registered user is automatically added to the protected General Group. This is why new users can see the default '
        'shared sample chats and default shared Knowledge Base entries immediately.'
    )
    doc.add_paragraph(
        'If you change a conversation from Private to a group-visible setting, make sure the content is ready for that audience. Visibility '
        'should be treated as a publishing decision, not just a storage setting.',
        style='List Bullet'
    )


def add_best_practices(doc: Document) -> None:
    doc.add_heading('9. Best Practices for Better Results', level=1)
    tips = [
        'Start with one concrete objective per request.',
        'Always define the audience in real business terms.',
        'Tell the assistant what not to do, not only what to do.',
        'Use uploaded files when the details matter.',
        'Review the answer before copying it into a campaign, deck, or customer-facing asset.',
        'Keep private work private until it is ready to share.',
        'Use the sample chats as formatting and quality references, not as scripts to copy blindly.',
    ]
    for tip in tips:
        doc.add_paragraph(tip, style='List Bullet')

    doc.add_heading('10. Common Mistakes to Avoid', level=1)
    mistakes = [
        'Giving a broad prompt without naming the audience or objective.',
        'Requesting too many deliverables in one message before the core direction is agreed.',
        'Selecting the wrong visibility level for a draft conversation.',
        'Ignoring the Knowledge Base when brand consistency matters.',
        'Treating the first answer as final instead of refining it through follow-up prompts.',
    ]
    for item in mistakes:
        doc.add_paragraph(item, style='List Bullet')


def add_troubleshooting(doc: Document) -> None:
    doc.add_heading('11. Troubleshooting', level=1)
    table = doc.add_table(rows=1, cols=2)
    table.style = 'Table Grid'
    hdr = table.rows[0].cells
    hdr[0].text = 'Situation'
    hdr[1].text = 'What to do'
    for cell in hdr:
        set_cell_shading(cell, 'DCEBFF')
    rows = [
        ('You cannot see a shared chat or Knowledge Base.', 'Check whether you are still a member of the relevant group and whether the item was shared to that group.'),
        ('The answer is too generic.', 'Add product, audience, objective, and one or two hard constraints. Then ask the assistant to revise.'),
        ('A file upload does not help the answer.', 'Confirm that the file type is supported and that the file contains extractable text.'),
        ('The response is too long.', 'Use Output Sections selectively or ask for a shorter version with a defined limit.'),
        ('The page looks stale or inconsistent.', 'Refresh the page and sign in again. If the issue persists, ask your internal admin for support.'),
    ]
    for a, b in rows:
        row = table.add_row().cells
        row[0].text = a
        row[1].text = b


def add_glossary(doc: Document) -> None:
    doc.add_heading('12. Quick Glossary', level=1)
    terms = [
        ('Chat mode', 'Free-form conversation mode for thinking, rewriting, summarizing, and general assistance.'),
        ('Marketing mode', 'Structured mode for campaign or content requests with dedicated input fields.'),
        ('Knowledge Base', 'Reusable shared guidance such as brand rules, terminology, and messaging standards.'),
        ('Thinking Depth', 'How much reasoning effort the model uses. Higher depth usually means more processing time.'),
        ('Visibility', 'Who can see a conversation or Knowledge Base item.'),
        ('General Group', 'Protected default group that all registered users join automatically.'),
        ('Task Group', 'A narrower project or workstream group used for shared collaboration.'),
        ('Company Group', 'A broader internal group used for more widely shared work.'),
    ]
    table = doc.add_table(rows=1, cols=2)
    table.style = 'Table Grid'
    hdr = table.rows[0].cells
    hdr[0].text = 'Term'
    hdr[1].text = 'Meaning'
    for cell in hdr:
        set_cell_shading(cell, 'DCEBFF')
    for term, meaning in terms:
        row = table.add_row().cells
        row[0].text = term
        row[1].text = meaning


def add_closing(doc: Document) -> None:
    doc.add_heading('13. Recommended First-Week Adoption Plan', level=1)
    for item in [
        'Day 1: Review the sample chats and create one private conversation in each mode.',
        'Day 2: Use Marketing mode for one real campaign or asset request.',
        'Day 3: Upload one source document and use it in a follow-up chat.',
        'Day 4: Apply a Knowledge Base to a real piece of messaging work.',
        'Day 5: Share one polished conversation with the right group and confirm the visibility setting before sending.',
    ]:
        doc.add_paragraph(item, style='List Number')
    doc.add_paragraph(
        'Once the team is comfortable with the basics, the product works best when it becomes part of the normal workflow for planning, '
        'drafting, reviewing, and preparing marketing assets - not just a one-off prompt tool.'
    )


def add_footer(section) -> None:
    footer = section.footer.paragraphs[0]
    footer.alignment = WD_ALIGN_PARAGRAPH.CENTER
    run = footer.add_run('Marketing Copilot | Onboarding Guide')
    run.font.size = Pt(9)
    run.font.color.rgb = MUTED


def main() -> None:
    doc = Document()
    style_document(doc)
    add_title_page(doc)
    add_intro(doc)
    add_workspace_tour(doc)
    add_modes(doc)
    add_marketing_mode(doc)
    add_chat_mode(doc)
    add_kb_and_files(doc)
    add_sharing(doc)
    add_best_practices(doc)
    add_troubleshooting(doc)
    add_glossary(doc)
    add_closing(doc)
    for section in doc.sections:
        add_footer(section)
    doc.save(OUT)
    print(OUT)


if __name__ == '__main__':
    main()
