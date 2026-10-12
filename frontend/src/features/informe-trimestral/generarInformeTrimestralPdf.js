import { jsPDF } from 'jspdf';
import autoTable from 'jspdf-autotable';
import { QUARTERS, compliance } from './model';

/** PDF del registro DP-RG.02 en carta vertical. Texto del encabezado y pie tomado del formato Word. */
const MARGIN = 36;
const TOP = 104;
const BOTTOM = 50;
const GRAY = [217, 217, 217];
const MONTHS_ES = ['enero', 'febrero', 'marzo', 'abril', 'mayo', 'junio', 'julio', 'agosto', 'septiembre', 'octubre', 'noviembre', 'diciembre'];

const mark = (value, expected) => (value === expected ? 'X' : '');
const longDate = (iso) => {
  const [y, m, d] = (iso || '').split('-');
  return y && m && d ? `${Number(d)} de ${MONTHS_ES[Number(m) - 1]} de ${y}` : '';
};
const monthYear = (value) => {
  const [y, m] = (value || '').split('-');
  if (!y || !m) return value || '';
  const name = MONTHS_ES[Number(m) - 1];
  return `${name[0].toUpperCase()}${name.slice(1)} ${y}`;
};
const label = (content, props = {}) => ({ content, ...props, styles: { fontStyle: 'bold', fillColor: GRAY, ...props.styles } });
const cell = (content, props = {}) => ({ content: content ?? '', ...props });

async function loadLogo() {
  try {
    const blob = await (await fetch('/uptap-logo.png')).blob();
    const dataUrl = await new Promise((resolve, reject) => {
      const reader = new FileReader();
      reader.onload = () => resolve(reader.result);
      reader.onerror = reject;
      reader.readAsDataURL(blob);
    });
    const image = new Image();
    image.src = dataUrl;
    await image.decode();
    return { dataUrl, ratio: image.width / image.height };
  } catch {
    return null; // Sin logo el PDF sigue siendo válido.
  }
}

/** Encabezado institucional y pie de cada página; se dibuja al final, cuando ya se conoce el total. */
function drawChrome(doc, logo, page, total) {
  const width = doc.internal.pageSize.getWidth();
  const height = doc.internal.pageSize.getHeight();
  const x0 = MARGIN; const x1 = width - MARGIN; const y0 = 24; const y1 = 92;
  const midLeft = x0 + 110; const midRight = x1 - 150;
  doc.setDrawColor(0); doc.setLineWidth(0.5); doc.setTextColor(0);
  doc.rect(x0, y0, x1 - x0, y1 - y0);
  doc.line(midLeft, y0, midLeft, y1); doc.line(midRight, y0, midRight, y1);
  if (logo) { const h = 38; doc.addImage(logo.dataUrl, 'PNG', x0 + 8, y0 + 6, h * logo.ratio, h); }
  doc.setFont('helvetica', 'bold'); doc.setFontSize(7);
  doc.text('EDUCAR PARA PRODUCIR', x0 + 55, y1 - 9, { align: 'center' });
  const center = (midLeft + midRight) / 2;
  doc.setFont('helvetica', 'normal'); doc.setFontSize(8);
  doc.text('Tipo de documento: Procedimiento Operativo', center, y0 + 24, { align: 'center' });
  doc.setFont('helvetica', 'bold'); doc.setFontSize(10);
  doc.text('GESTIÓN DEL PROGRAMA OPERATIVO ANUAL', center, y0 + 48, { align: 'center' });
  doc.setFont('helvetica', 'normal'); doc.setFontSize(8);
  ['Código: PPE-PO-01', 'Emisión: 12 de junio 2009', 'Revisión: 01', `Página: ${page} de ${total}`]
    .forEach((line, i) => doc.text(line, midRight + 8, y0 + 14 + i * 16));
  doc.setFontSize(7);
  doc.text('Documento controlado por medios electrónicos. Para uso exclusivo de la Universidad Politécnica de Tapachula    www.uptapachula.edu.mx', MARGIN, height - 34);
  doc.text(`DP-RG.02    Rev.02    12 Feb 2025    Pág ${page} de ${total}`, width - MARGIN, height - 24, { align: 'right' });
}

export async function generarInformeTrimestralPdf(report) {
  const { year, quarter, work_area: workArea, month_year: month, actions = [] } = report;
  const logo = await loadLogo();
  const doc = new jsPDF({ unit: 'pt', format: 'letter' });
  const margin = { top: TOP, bottom: BOTTOM, left: MARGIN, right: MARGIN };
  const sixCols = Object.fromEntries([0, 1, 2, 3, 4, 5].map((i) => [i, { cellWidth: 90 }]));
  let gap = 0;

  const table = (body, columnStyles, extra = {}) => {
    autoTable(doc, {
      body, theme: 'grid', margin, tableWidth: 540, columnStyles,
      startY: doc.lastAutoTable ? doc.lastAutoTable.finalY + gap : TOP,
      styles: { font: 'helvetica', fontSize: 8, cellPadding: 4, lineColor: [0, 0, 0], lineWidth: 0.5, textColor: 0, valign: 'middle' },
      rowPageBreak: 'avoid',
      didDrawCell: (data) => { if (data.cell.raw?.url) doc.link(data.cell.x, data.cell.y, data.cell.width, data.cell.height, { url: data.cell.raw.url }); },
      ...extra,
    });
    gap = 0;
  };

  table([[label('Registro Informe Trimestral', { styles: { halign: 'center', fontSize: 11 } })]], { 0: { cellWidth: 540 } });

  const quarterColumns = { 0: { cellWidth: 140 }, 1: { cellWidth: 100 }, 2: { cellWidth: 100 }, 3: { cellWidth: 100 }, 4: { cellWidth: 100 } };
  table([
    [label('Trimestre: (Marcar con una X)', { rowSpan: 2 }), ...QUARTERS.map((q) => label(`${q.label} (${q.months})`, { styles: { halign: 'center' } }))],
    QUARTERS.map((q) => cell(mark(String(quarter), q.value), { styles: { halign: 'center', fontStyle: 'bold', minCellHeight: 20 } })),
  ], quarterColumns);

  table([[label('Área Trabajo:'), cell(workArea), label('Mes y año:'), cell(monthYear(month))]],
    { 0: { cellWidth: 90 }, 1: { cellWidth: 180 }, 2: { cellWidth: 90 }, 3: { cellWidth: 180 } });

  (actions.length ? actions : [{}]).forEach((a, index) => {
    if (index > 0) gap = 10;
    const percent = compliance(a.planned ?? '', a.done ?? '');
    table([
      [label('PIDE'), cell(a.pide_code || a.pide), label('CACEI'), cell(a.cacei_code || a.cacei), label('SEAES'), cell(a.seaes_code || a.seaes)],
      [label('Número de Acción:', { rowSpan: 2 }), cell(a.number, { rowSpan: 2 }),
        label('Acción especificada en el PAT (Marcar con una X)', { colSpan: 2, rowSpan: 2 }),
        label('SI', { styles: { halign: 'center' } }), label('NO', { styles: { halign: 'center' } })],
      [cell(mark(a.in_pat, 'si'), { styles: { halign: 'center', fontStyle: 'bold' } }), cell(mark(a.in_pat, 'no'), { styles: { halign: 'center', fontStyle: 'bold' } })],
      [label('Descripción de Actividades Desarrolladas', { colSpan: 6, styles: { halign: 'center' } })],
      [cell(a.description, { colSpan: 6, styles: { minCellHeight: 70, valign: 'top' } })],
      [label('Programado (P):'), label('Realizado (R):'), label('Cumplimiento ((R/P)*100):'), label('Justificación de incumplimiento', { colSpan: 3 })],
      [cell(a.planned), cell(a.done), cell(percent === null ? '' : `${percent}%`), cell(a.shortfall_reason, { colSpan: 3, styles: { minCellHeight: 36, valign: 'top' } })],
      [label('Impacto de la actividad:', { rowSpan: 3 }), cell(a.impact, { colSpan: 3, rowSpan: 3, styles: { valign: 'top' } }),
        label('Destacar para informe de Gobierno', { colSpan: 2, styles: { halign: 'center' } })],
      [label('SI', { styles: { halign: 'center' } }), label('NO', { styles: { halign: 'center' } })],
      [cell(mark(a.highlight, 'si'), { styles: { halign: 'center', fontStyle: 'bold', minCellHeight: 20 } }), cell(mark(a.highlight, 'no'), { styles: { halign: 'center', fontStyle: 'bold' } })],
      [label('Fecha de Realización:', { colSpan: 2 }), cell(longDate(a.done_date), { colSpan: 4 })],
      [label('Evidencia fotográfica:', { colSpan: 6 })],
      [cell(a.evidence_url, { colSpan: 6, url: a.evidence_url, styles: { textColor: a.evidence_url ? [0, 0, 238] : 0, minCellHeight: 24 } })],
    ], sixCols);
  });

  gap = 16;
  const { prepared_by: preparedBy, report_date: reportDate, approved_by: approvedBy, received_date: receivedDate } = report;
  table([
    [cell(`Elaboró: ${preparedBy || ''}`, { styles: { fontStyle: 'bold', minCellHeight: 36, valign: 'top' } }),
      cell(`Tapachula, Chiapas, a ${longDate(reportDate) || '___ de ____ de _____'}`, { styles: { fontStyle: 'bold', valign: 'top' } })],
    [cell(`Vo.Bo.: ${approvedBy || ''}`, { styles: { fontStyle: 'bold', minCellHeight: 36, valign: 'top' } }),
      cell(`Fecha de recepción: ${longDate(receivedDate)}`, { styles: { fontStyle: 'bold', valign: 'top' } })],
  ], { 0: { cellWidth: 270 }, 1: { cellWidth: 270 } });

  const total = doc.getNumberOfPages();
  for (let page = 1; page <= total; page += 1) { doc.setPage(page); drawChrome(doc, logo, page, total); }
  doc.save(`Informe-Trimestral-${year}-T${quarter}.pdf`);
}