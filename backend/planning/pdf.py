"""Exportacion DP-RG.01 en carta horizontal, sin depender de Word instalado.

La plantilla institucional es la referencia visual, no un motor de aprobaciones.
Los meses realizados proceden de informes aceptados. Los nombres al pie no constituyen firmas.
Platypus pagina textos y tablas extensos: nunca recorta datos para forzar dos hojas.
"""

from io import BytesIO
from decimal import Decimal
from pathlib import Path
from xml.sax.saxutils import escape

from reportlab.lib import colors
from reportlab.lib.enums import TA_CENTER, TA_LEFT
from reportlab.lib.pagesizes import landscape, letter
from reportlab.lib.styles import ParagraphStyle
from reportlab.pdfbase.pdfmetrics import stringWidth
from reportlab.pdfgen import canvas
from reportlab.platypus import SimpleDocTemplate, Paragraph, Table, TableStyle, Spacer, PageBreak, KeepTogether, Flowable

from .services import evaluation_progress

ASSETS = Path(__file__).with_name('assets')
PAGE_W, PAGE_H = landscape(letter)
LEFT, RIGHT = 52, 36
WIDTH = PAGE_W - LEFT - RIGHT
GRAY = colors.HexColor('#d9d9d9')
PURPLE = colors.HexColor('#69245f')
BLUE = colors.HexColor('#05a8e3')
BODY = ParagraphStyle('PAT', fontName='Helvetica', fontSize=9, leading=11, splitLongWords=True)
CENTER = ParagraphStyle('PAT center', parent=BODY, alignment=TA_CENTER)
SMALL = ParagraphStyle('PAT small', parent=CENTER, fontSize=7, leading=9)
HEADING = ParagraphStyle('PAT heading', parent=BODY, fontName='Helvetica-Bold', fontSize=12, leading=15, spaceBefore=10, spaceAfter=5)


def paragraph(value='', style=BODY):
    """Escapar contenido del usuario antes del mini-HTML que interpreta ReportLab."""
    return Paragraph(escape('' if value is None else str(value)).replace('\n', '<br/>'), style)


def decimal_text(value):
    return '' if value is None else format(Decimal(str(value)).normalize(), 'f')


class RotatedUnit(Flowable):
    """La unidad sigue el sentido vertical de la celda en la plantilla Word."""

    def __init__(self, value):
        super().__init__()
        self.text = str(value or '').replace('\n', ' ')

    def wrap(self, availWidth, availHeight):
        text_width = min(240, max(1, stringWidth(self.text, CENTER.fontName, CENTER.fontSize)))
        self.content = paragraph(self.text, CENTER)
        self.content_width, self.content_height = self.content.wrap(text_width, availWidth)
        self.width, self.height = self.content_height, self.content_width
        return self.width, self.height

    def draw(self):
        self.canv.saveState()
        self.canv.translate(0, self.content_width)
        self.canv.rotate(-90)
        self.content.drawOn(self.canv, 0, 0)
        self.canv.restoreState()


class NumberedCanvas(canvas.Canvas):
    """Segunda pasada para Pag. X de Y; solo guarda estados de este documento."""

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.pages = []

    def showPage(self):
        self.pages.append(dict(self.__dict__))
        self._startPage()

    def save(self):
        total = len(self.pages)
        for state in self.pages:
            self.__dict__.update(state)
            self.setFillColor(colors.HexColor('#666666'))
            self.setFont('Helvetica', 5.5)
            self.drawRightString(PAGE_W - RIGHT - 65, 20, f'Pág. {self._pageNumber} de {total}')
            super().showPage()
        super().save()


def stationery(c, doc):
    """Cabecera y pie tomados de las imagenes originales del Word DP-RG.01."""
    c.saveState()
    c.setStrokeColor(colors.HexColor('#9a9a9a'))
    c.setLineWidth(.5)
    c.rect(LEFT, PAGE_H - 66, WIDTH, 43)
    c.line(LEFT + 100, PAGE_H - 66, LEFT + 100, PAGE_H - 23)
    c.drawImage(str(ASSETS / 'image1.jpeg'), LEFT + 10, PAGE_H - 64, 80, 39, preserveAspectRatio=True, mask='auto')
    c.setFillColor(colors.HexColor('#888888'))
    c.setFont('Helvetica', 8)
    c.drawRightString(PAGE_W - RIGHT - 5, PAGE_H - 40, 'Registro')
    c.setFont('Helvetica', 12)
    c.drawRightString(PAGE_W - RIGHT - 5, PAGE_H - 55, 'Programa Anual de Trabajo (PAT)')
    c.line(LEFT, 48, PAGE_W - RIGHT, 48)
    c.line(LEFT, 46, PAGE_W - RIGHT, 46)
    c.drawImage(str(ASSETS / 'image2.png'), LEFT, 23, 106, 24, preserveAspectRatio=True, mask='auto')
    c.drawImage(str(ASSETS / 'utp.png'), PAGE_W - RIGHT - 56, 22, 54, 22, preserveAspectRatio=True, mask='auto')
    c.setFont('Helvetica', 6.5)
    for i, text in enumerate(['Documento controlado por medios electrónicos.', 'Para uso exclusivo de la Universidad Politécnica de Tapachula', 'www.uptapachula.edu.mx']):
        c.drawString(LEFT + 118, 37 - 8 * i, text)
    c.setFont('Helvetica', 5.5)
    for i, text in enumerate(['DP-RG.01', 'Rev.01', '08 Ene 2024']):
        c.drawRightString(PAGE_W - RIGHT - 65, 40 - i * 7, text)
    c.restoreState()


def general_table(plan):
    """Mismo orden de las dos filas de datos generales en ambas hojas."""
    data = [[paragraph('Responsable:', CENTER), paragraph(plan.responsible_name), paragraph('Área/Departamento:', CENTER), paragraph(plan.department_text or plan.department.name)],
            [paragraph('Área de adscripción:', CENTER), paragraph(plan.affiliation), paragraph('Programa de Trabajo:', CENTER), paragraph(plan.year, CENTER)]]
    table = Table(data, colWidths=[125, 237, 126, WIDTH - 488], minRowHeights=[25, 25])
    table.setStyle(TableStyle([
        ('VALIGN', (0, 0), (-1, -1), 'MIDDLE'), ('BACKGROUND', (0, 0), (0, -1), GRAY),
        ('BACKGROUND', (2, 0), (2, -1), GRAY), ('BOX', (1, 0), (1, 0), .5, colors.black),
        ('BOX', (3, 0), (3, 0), .5, colors.black), ('BOX', (1, 1), (1, 1), .5, colors.black),
        ('BOX', (3, 1), (3, 1), .5, colors.black), ('TOPPADDING', (0, 0), (-1, -1), 5), ('BOTTOMPADDING', (0, 0), (-1, -1), 5),
    ]))
    return table


def quantity_cell(planned, realized, height):
    """Dos mitades como Programado/Realizado en DP-RG.01."""
    table = Table([[paragraph(planned, CENTER)], [paragraph(realized, CENTER)]],
                  colWidths=[66], rowHeights=[height / 2, height / 2])
    table.setStyle(TableStyle([
        ('VALIGN', (0, 0), (-1, -1), 'MIDDLE'), ('ALIGN', (0, 0), (-1, -1), 'CENTER'),
        ('LINEBELOW', (0, 0), (0, 0), .5, colors.black),
        ('LEFTPADDING', (0, 0), (-1, -1), 0), ('RIGHTPADDING', (0, 0), (-1, -1), 0),
        ('TOPPADDING', (0, 0), (-1, -1), 0), ('BOTTOMPADDING', (0, 0), (-1, -1), 0),
    ]))
    return table


def action_table(plan):
    """Encabezado agrupado y calendario de doce columnas; solo acciones activas.

    Cada mes tiene dos mitades: programado arriba y realizado abajo.
    splitInRow permite continuar texto extenso en otra hoja sin recortarlo.
    """
    widths = [58, 61, 60, 143] + [17] * 12 + [47, 66, WIDTH - 639]
    first = ['EJE / ESTRATEGIA PIDE', 'CAT / IND DE CAT CACEI', 'ÁMBITO / INDICADOR / CRITERIO SEAES', 'ACCIONES', 'CALENDARIO / MESES'] + [''] * 11 + ['META', '', 'AVANCE']
    second = [''] * 4 + list('EFMAMJJASOND') + ['Unidad\nde\nmedida', 'Programado / Realizado', 'Porcentaje de cumplimiento']
    rows = [[paragraph(s, SMALL) for s in first], [paragraph(s, SMALL) for s in second]]
    styles = [('GRID', (0, 0), (-1, -1), .5, colors.black), ('VALIGN', (0, 0), (-1, -1), 'MIDDLE'),
              ('ALIGN', (16, 2), (16, -1), 'CENTER'),
              ('BACKGROUND', (0, 0), (-1, 1), GRAY), ('SPAN', (4, 0), (15, 0)), ('SPAN', (16, 0), (17, 0)),
              ('LEFTPADDING', (0, 0), (-1, -1), 3), ('RIGHTPADDING', (0, 0), (-1, -1), 3),
              ('TOPPADDING', (0, 0), (-1, -1), 5), ('BOTTOMPADDING', (0, 0), (-1, -1), 5),
              ('LEFTPADDING', (17, 2), (17, -1), 0), ('RIGHTPADDING', (17, 2), (17, -1), 0),
              ('TOPPADDING', (17, 2), (17, -1), 0), ('BOTTOMPADDING', (17, 2), (17, -1), 0)]
    for col in range(4):
        styles.append(('SPAN', (col, 0), (col, 1)))
    actions = [a for a in plan.actions.all() if a.is_active]
    progress = {row['number']: row for row in evaluation_progress(plan)}
    body_heights = []
    for index, a in enumerate(actions, 2):
        refs = [paragraph(getattr(a, f).code if getattr(a, f) else '', CENTER) for f in ['pide', 'cacei', 'seaes']]
        months = {m.month for m in a.schedule.all()}
        action_progress = progress.get(a.number, {})
        realized_months = set(action_progress.get('realized_months', []))
        quantity = action_progress.get('planned', len(months))
        actual = action_progress.get('realized', 0)
        percentage = progress.get(a.number, {}).get('percentage')
        height = max(62, min(240, stringWidth(a.unit or '', CENTER.fontName, CENTER.fontSize) + 12))
        body_heights.append(height)
        rows.append(refs + [paragraph(a.description)] + [paragraph('') for _ in range(12)]
                    + [RotatedUnit(a.unit), quantity_cell(quantity, actual, height),
                       paragraph(f'{decimal_text(percentage)}%' if percentage is not None else '', CENTER)])
        for m in range(1, 13):
            styles.append(('BACKGROUND', (m + 3, index), (m + 3, index), month_background(m in months, m in realized_months)))
    if not actions:
        rows.append([paragraph('') for _ in range(19)])
        body_heights.append(62)
    result = Table(rows, colWidths=widths, repeatRows=2, splitByRow=1, splitInRow=1,
                   minRowHeights=[20, 44] + body_heights)
    result.setStyle(TableStyle(styles))
    return result


def month_background(planned, realized):
    def draw(table, c, x, y, width, height):
        c.saveState()
        if planned:
            c.setFillColor(PURPLE)
            c.rect(x, y, width, height / 2, stroke=0, fill=1)
        if realized:
            c.setFillColor(BLUE)
            c.rect(x, y + height / 2, width, height / 2, stroke=0, fill=1)
        c.setStrokeColor(colors.black)
        c.setLineWidth(.5)
        c.line(x, y + height / 2, x + width, y + height / 2)
        c.restoreState()
    return draw


def name_block(plan):
    """Campos nominales para la impresion, sin simular una firma o visto bueno."""
    cells = [f'{plan.responsible_name or "Nombre completo"}\n{plan.responsible_position or "Cargo"}\nResponsable',
             f'{plan.supervisor_name or "Nombre completo"}\n{plan.supervisor_position or "Cargo"}\nVo.Bo. Jefe o Jefa Inmediato Superior',
             f'{plan.planning_director_name or "Nombre completo"}\nTitular de la Dirección de Planeación']
    table = Table([[paragraph(x, CENTER) for x in cells]], colWidths=[WIDTH / 3] * 3)
    table.setStyle(TableStyle([('VALIGN', (0, 0), (-1, -1), 'BOTTOM')]))
    return KeepTogether([Spacer(1, 25), table])


def narrative_box(text):
    table = Table([[paragraph(text)]], colWidths=[WIDTH], minRowHeights=[68], splitByRow=1, splitInRow=1)
    table.setStyle(TableStyle([('BOX', (0, 0), (-1, -1), .5, colors.black), ('VALIGN', (0, 0), (-1, -1), 'TOP'),
                               ('LEFTPADDING', (0, 0), (-1, -1), 7), ('TOPPADDING', (0, 0), (-1, -1), 7), ('BOTTOMPADDING', (0, 0), (-1, -1), 7)]))
    return table


def render_pat(plan):
    """Devuelve bytes PDF de un PAT ya autorizado por la vista; nunca consulta por ID."""
    buffer = BytesIO()
    doc = SimpleDocTemplate(buffer, pagesize=(PAGE_W, PAGE_H), leftMargin=LEFT, rightMargin=RIGHT,
                            topMargin=77, bottomMargin=57, title=f'PAT {plan.year}', author='Universidad Politécnica de Tapachula')
    story = [paragraph('PROGRAMA ANUAL DE TRABAJO POR ÁREA: PIDE Y CATEGORÍAS CACEI / SEAES.',
                        ParagraphStyle('title', parent=HEADING, alignment=TA_CENTER, fontSize=11)),
             general_table(plan), Spacer(1, 16), action_table(plan),
             paragraph('N/E: No especificado en el PIDE / CACEI / SEAES\nN/A: No aplica.'), name_block(plan), PageBreak(),
             general_table(plan), paragraph(f'EVALUACIÓN DEL PAT {plan.evaluation_year}', HEADING),
             paragraph('LOGROS DEL PAT:', HEADING),
             paragraph(f'El texto deberá hacer referencia a los logros o resultados alcanzados durante {plan.evaluation_year}.\n'
                       'Se pueden incluir el número de logros que se consideren relevantes, pero cada logro o resultado debe integrarse en párrafos de máximo 100 palabras. '
                       'Cuando se estime necesario, podrán incorporarse las tablas, gráficas, notas a pie de página, anexos y demás elementos que proporcione mayor claridad a la interpretación del texto. '
                       'El texto de las figuras y anexos no se contabilizará para el límite de extensión de las secciones.'), Spacer(1, 5)]
    story += [narrative_box('\n\n'.join(plan.evaluation_achievements)),
              paragraph('EVALUACIÓN DE LAS CAUSAS EN CASO DE NO HABER LOGRADO LAS METAS:', HEADING), narrative_box(plan.evaluation_causes),
              paragraph('DECISIONES O ACCIONES A CONSIDERAR PARA EL PAT DEL SIGUIENTE AÑO:', HEADING), narrative_box(plan.next_year_decisions)]
    doc.build(story, onFirstPage=stationery, onLaterPages=stationery, canvasmaker=NumberedCanvas)
    return buffer.getvalue()
