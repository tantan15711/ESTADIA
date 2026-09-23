"""QA visual opcional con el runtime de documentos (pypdf y pypdfium2).

No modifica la BD. Genera ejemplos sinteticos en tmp/pdfs, revisa orden/texto
y renderiza todas las hojas normales para compararlas con DP-RG.01.
"""
import sys
from pathlib import Path
from types import SimpleNamespace as NS
from decimal import Decimal

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from backend.planning.pdf import render_pat
from pypdf import PdfReader
import pypdfium2 as pdfium


class Relation(list):
    def all(self):
        return self


out = ROOT / 'tmp' / 'pdfs'
out.mkdir(parents=True, exist_ok=True)
actions = Relation([NS(is_active=True, pide=NS(code='N/A'), cacei=NS(code='6.1'), seaes=NS(code='5/19/1-7'),
    description=text, unit='Documento PAT 2027', planned_quantity=Decimal('1'), schedule=Relation([NS(month=month)]))
    for text, month in [('Enviar a validacion el Programa Anual de Trabajo a la Direccion de Planeacion, con visto bueno del titular del area de adscripcion.', 1),
                        ('Realizar el Programa Anual de Trabajo del siguiente ejercicio en colaboracion con el titular de la Direccion de adscripcion.', 12)]])
plan = NS(year=2027, evaluation_year=2026, responsible_name='Responsable de prueba', department=NS(name='Planeacion Educativa'),
          affiliation='Direccion de Planeacion', responsible_position='Analista', supervisor_name='Jefatura de prueba', supervisor_position='Direccion',
          planning_director_name='Titular de prueba', actions=actions, evaluation_achievements=['Se integraron los documentos de planeacion del ejercicio 2026.'],
          evaluation_causes='No se registraron incidencias en este ejemplo de prueba.', next_year_decisions='Continuar el seguimiento de las acciones programadas.')
file = out / 'pat-verificacion.pdf'
file.write_bytes(render_pat(plan))
reader = PdfReader(file)
assert len(reader.pages) == 2, len(reader.pages)
assert '2026' in reader.pages[1].extract_text()
assert 'Continuar el seguimiento' in reader.pages[1].extract_text()
assert float(reader.pages[0].mediabox.width) == 792
doc = pdfium.PdfDocument(str(file))
for i in range(len(doc)):
    doc[i].render(scale=1.5).to_pil().save(out / f'pat-{i + 1}.png')
plan.actions[0].description = ('Texto largo <b>literal</b> & continuidad ' * 120) + 'FIN_ACCION'
plan.evaluation_causes = ('Causas y resultados del ejercicio. ' * 250) + 'FIN_CAUSAS'
long = out / 'pat-extenso.pdf'
long.write_bytes(render_pat(plan))
text = '\n'.join(p.extract_text() for p in PdfReader(long).pages)
assert 'FIN_ACCION' in text and 'FIN_CAUSAS' in text and 'Continuar el seguimiento' in text
print(f'PDF normal: 2 hojas. PDF extenso: {len(PdfReader(long).pages)} hojas, contenido final conservado.')
