import { jsPDF } from 'jspdf';
import autoTable from 'jspdf-autotable';
import { QUARTERS, compliance } from './model.js';

/**
 * PDF del registro DP-RG.02 Rev.02, replicando la hoja del Word: encabezado y pie por pÃ¡gina,
 * una hoja por acciÃ³n (el Word indica "repetir lo anterior para cada acciÃ³n") y firmas al final.
 * Medidas del .docx: carta, mÃ¡rgenes 68/62 pt, tablas en twips / 20.
 * Los textos-guÃ­a del Word ("[Redactar de forma precisaâ€¦]") no se imprimen: ahÃƒÂ­ va lo capturado.
 */
const PAGE_W = 612;
const PAGE_H = 792;
const LEFT = 68.05;
const RIGHT = 549.65;
const BODY_TOP = 74;
const BODY_BOTTOM = 712;
const G1 = [204, 204, 204];
const G2 = [191, 191, 191];
const G3 = [217, 217, 217];
const LINK = [5, 99, 193];
const LINE = 0.5;
const PAD_X = 4;
const PAD_Y = 3;
const CHUNK_LINES = 6;
const BLOCK_MIN_ROOM = 400;
const MONTHS_ES = ['enero', 'febrero', 'marzo', 'abril', 'mayo', 'junio', 'julio', 'agosto', 'septiembre', 'octubre', 'noviembre', 'diciembre'];
const tw = (twips) => twips / 20;
const sum = (list) => list.reduce((a, b) => a + b, 0);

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
const cell = (content, styles = {}, props = {}) => ({ content: content ?? '', ...props, styles });
const label = (content, fill, props = {}, styles = {}) => cell(content, { fillColor: fill, fontStyle: 'bold', halign: 'center', ...styles }, props);
const sides = (top, bottom) => ({ top: top ? LINE : 0, right: LINE, bottom: bottom ? LINE : 0, left: LINE });

/**
 * Texto de captura a todo el ancho. Si es largo se parte en filas de pocas lÃ­neas: asÃ­ el salto de
 * pÃ¡gina cae entre lÃ­neas y no manda todo el texto a la hoja siguiente dejando media hoja vacÃ­a.
 */
function contentRows(doc, text, width, size, minHeight) {
  const value = String(text ?? '').trim();
  if (!value) return [[cell('', { minCellHeight: minHeight }, { colSpan: 9 })]];
  doc.setFont('helvetica', 'normal'); doc.setFontSize(size);
  const lines = doc.splitTextToSize(value, width - 2 * PAD_X);
  if (lines.length <= CHUNK_LINES) return [[cell(lines.join('\n'), { valign: 'top', overflow: 'visible', minCellHeight: minHeight }, { colSpan: 9 })]];
  const rows = [];
  for (let i = 0; i < lines.length; i += CHUNK_LINES) {
    const first = i === 0;
    const last = i + CHUNK_LINES >= lines.length;
    rows.push([cell(lines.slice(i, i + CHUNK_LINES).join('\n'), {
      valign: 'top', overflow: 'visible', lineWidth: sides(first, last),
      cellPadding: { top: first ? PAD_Y : 0, bottom: last ? PAD_Y : 0, left: PAD_X, right: PAD_X },
    }, { colSpan: 9 })]);
  }
  return rows;
}

/** Imagen ajustada dentro de una caja, centrada vertical y, si se pide, tambiÃ©n horizontalmente. */
function drawImage(doc, dataUrl, x, y, maxW, maxH, centerX = false) {
  if (!dataUrl) return;

  const validImage = dataUrl.match(/^data:image\/(png|jpeg|jpg|webp);base64,/i);
  if (!validImage) {
    console.warn("Formato de imagen no compatible con el PDF; se omitirÃ¡ el logo.");
    return;
  }

  let props;
  try {
    props = doc.getImageProperties(dataUrl);
  } catch {
    console.warn("No se pudo leer el logo; se omitirÃ¡.");
    return;
  }
  const ratio = props.width / props.height;

  let w = maxW;
  let h = w / ratio;

  if (h > maxH) {
    h = maxH;
    w = h * ratio;
  }

  const match = dataUrl.match(/^data:image\/(png|jpeg|jpg|webp);base64,/i);
  if (!match) {
    console.warn("Formato de imagen no compatible con el PDF; se omitirÃ¡ el logo.");
    return;
  }

  let format = match[1].toUpperCase();
  if (format === "JPG") format = "JPEG";

  doc.addImage(
    dataUrl,
    format,
    x + (centerX ? (maxW - w) / 2 : 0),
    y + (maxH - h) / 2,
    w,
    h
  );
}

function drawHeader(doc, assets) {
  const x0 = LEFT; const x1 = RIGHT; const y0 = 27; const y1 = 69; const divider = x0 + 97.6;
  doc.setDrawColor(127); doc.setLineWidth(0.5);
  doc.rect(x0, y0, x1 - x0, y1 - y0);
  doc.line(divider, y0, divider, y1);
  doc.setDrawColor(0); doc.setLineWidth(2.2);
  doc.line(x0, y1, x1, y1);
  drawImage(doc, assets.uptap, x0 + 3, y0 + 1, 91.6, 40, true);
  doc.setFont('helvetica', 'normal'); doc.setFontSize(9); doc.setTextColor(127);
  doc.text('Registro', x1 - 4, y0 + 16, { align: 'right' });
  doc.setFontSize(11.5); doc.setTextColor(0);
  doc.text('Informe Trimestral', x1 - 4, y0 + 31, { align: 'right' });
}

function drawFooter(doc, assets, page, total) {
  doc.setDrawColor(0); doc.setLineWidth(2);
  doc.line(LEFT, 719.6, RIGHT + 1.5, 719.6);
  doc.setLineWidth(0.6);
  doc.line(LEFT, 722.8, RIGHT + 1.5, 722.8);
  drawImage(doc, assets.educacion, 73.4, 723.5, 100, 24);
  doc.setFont('helvetica', 'normal'); doc.setFontSize(7); doc.setTextColor(0);
  doc.text('Documento controlado por medios electrÃ³nicos.', 187.5, 731.5);
  doc.text('Para uso exclusivo de la Universidad PolitÃ©cnica de Tapachula', 187.5, 739.3);
  doc.setTextColor(89);
  doc.text('www.uptapachula.edu.mx', 187.5, 747);
  doc.setTextColor(0); doc.setFontSize(6);
  ['DP-RG.02', 'Rev.02', '12 Feb 2025', `PÃ¡g ${page} de ${total}`].forEach((line, i) => doc.text(line, 495, 728.8 + i * 6.6, { align: 'right' }));
  drawImage(doc, assets.utp, 503, 722.5, 47, 20);
}

const BASE_STYLES = {
  font: 'helvetica', fontSize: 10, textColor: 0, lineColor: 0, lineWidth: LINE,
  cellPadding: { top: PAD_Y, bottom: PAD_Y, left: PAD_X, right: PAD_X }, valign: 'middle', overflow: 'linebreak',
};

export function buildInformeTrimestralPdf(report, assets = {}) {
  const { year, quarter, work_area: workArea, month_year: month, actions = [] } = report;
  const doc = new jsPDF({ unit: 'pt', format: 'letter' });
  let gap = 0;

  /** Tabla con anchos exactos (pt) y borde izquierdo `left`; continÃºa debajo de la anterior. */
  const table = (body, widths, left, extra = {}) => {
    autoTable(doc, {
      theme: 'grid', body, styles: BASE_STYLES,
      margin: { left, right: PAGE_W - left - sum(widths), top: BODY_TOP, bottom: PAGE_H - BODY_BOTTOM },
      tableWidth: sum(widths),
      columnStyles: Object.fromEntries(widths.map((w, i) => [i, { cellWidth: w }])),
      startY: extra.startY ?? ((doc.lastAutoTable ? doc.lastAutoTable.finalY : BODY_TOP) + gap),
      rowPageBreak: 'avoid',
      didDrawCell: (data) => {
        const raw = data.cell.raw;
        if (raw?.url) doc.link(data.cell.x, data.cell.y, data.cell.width, data.cell.height, { url: raw.url });
        if (raw?.quarter) {
          const cx = data.cell.x + data.cell.width / 2;
          doc.setTextColor(0); doc.setFont('helvetica', 'bold'); doc.setFontSize(10);
          doc.text(raw.quarter.label, cx, data.cell.y + 11, { align: 'center' });
          doc.setFont('helvetica', 'normal');
          doc.text(`(${raw.quarter.months})`, cx, data.cell.y + 22, { align: 'center' });
        }
      },
    });
    gap = 0;
  };

  const blocks = actions.length ? actions : [{}];
  blocks.forEach((a, index) => {
    // Cada acciÃ³n repite la hoja; continÃºa en la misma pÃ¡gina solo si queda espacio de sobra.
    let startY = BODY_TOP;
    if (index > 0) {
      const finalY = doc.lastAutoTable ? doc.lastAutoTable.finalY : BODY_TOP;
      if (BODY_BOTTOM - finalY >= BLOCK_MIN_ROOM) startY = finalY + 26; else doc.addPage();
    }
    gap = 0;

    // Tabla 1: trimestre, alineada a la derecha.
    const w1 = [2268, 1134, 992, 1134, 953].map(tw);
    table([
      [cell('Trimestre:\n(Marcar con una X)', { fillColor: G3, fontStyle: 'bold', halign: 'right' }, { rowSpan: 2 }),
        ...QUARTERS.map((q) => cell('', { halign: 'center', minCellHeight: 27 }, { quarter: q }))],
      QUARTERS.map((q) => cell(mark(String(quarter), q.value), { halign: 'center', fontStyle: 'bold', minCellHeight: 17 })),
    ], w1, RIGHT - sum(w1), { startY });

    // Tabla 2: Ã¡rea, mes y aÃ±o, PIDE / CACEI / SEAES (de esta acciÃ³n).
    gap = 14;
    const w2 = [1772, 1244, 1590, 1750, 1310, 1981].map(tw);
    table([
      [label('Ãrea Trabajo:', G3, {}, { minCellHeight: 24 }), cell(workArea, {}, { colSpan: 3 }),
        label('Mes y aÃ±o:', G3, {}, { halign: 'right' }), cell(monthYear(month), { halign: 'center' })],
      [label('PIDE', G3, {}, { minCellHeight: 20 }), cell(a.pide_code || a.pide), label('CACEI', G3), cell(a.cacei_code || a.cacei),
        label('SEAES', G3, {}, { halign: 'right' }), cell(a.seaes_code || a.seaes)],
    ], w2, 67.65);

    // Tabla 3: bloque de la acciÃ³n.
    gap = 19;
    const w3 = [2195, 268, 824, 1948, 1983, 1062, 79, 612, 653].map(tw);
    const full = sum(w3);
    const planned = a.planned ?? '';
    const percent = compliance(planned, a.done ?? '');
    const notInPlan = a.in_pat === 'no' || (planned !== '' && Number(planned) === 0);
    const percentText = percent !== null ? `${percent}%` : (notInPlan && (a.done ?? '') !== '' ? 'N/A' : '');
    const withUnit = (value) => (value === '' || value == null ? '' : `${value}${a.unit ? ` ${a.unit}` : ''}`);
    const link = a.evidence_url ? { url: a.evidence_url } : {};

    table([
      [label('NÃºmero de AcciÃ³n:', G1, { rowSpan: 2 }), cell(a.number, { halign: 'center', fontStyle: 'bold' }, { colSpan: 2, rowSpan: 2 }),
        label('AcciÃ³n especificada en el PAT\n(Marcar con una X)', G1, { colSpan: 4, rowSpan: 2 }),
        label('SI', G1), label('NO', G1)],
      [cell(mark(a.in_pat, 'si'), { halign: 'center', fontStyle: 'bold', minCellHeight: 14 }), cell(mark(a.in_pat, 'no'), { halign: 'center', fontStyle: 'bold' })],
      ...contentRows(doc, a.pat_action, full, 10, 39),
      [label('DescripciÃ³n de Actividades Desarrolladas', G1, { colSpan: 9 }, { minCellHeight: 20 })],
      ...contentRows(doc, a.description, full, 10, 50),
      [label('Programado (P):', G2, { colSpan: 2 }, { minCellHeight: 27.7 }), label('Realizado (R):', G2, { colSpan: 2 }),
        label('Cumplimiento\n((R/P)*100):', G2), label('JustificaciÃ³n de incumplimiento', G2, { colSpan: 4 })],
      [cell(withUnit(planned), { fontSize: 9, valign: 'top', minCellHeight: 42.6 }, { colSpan: 2 }), cell(withUnit(a.done), { fontSize: 9, valign: 'top' }, { colSpan: 2 }),
        cell(percentText, { fontSize: 9, valign: 'top' }), cell(a.shortfall_reason, { fontSize: 9, valign: 'top' }, { colSpan: 4 })],
      [label('Impacto de la actividad:', G2, { colSpan: 2, rowSpan: 3 }, { halign: 'left' }), cell(a.impact, { valign: 'top' }, { colSpan: 4, rowSpan: 3 }),
        cell('Destacar\npara informe\nde Gobierno', { fontStyle: 'bold', halign: 'center', minCellHeight: 36, cellPadding: { top: 2, bottom: 2, left: 1, right: 1 } }, { colSpan: 3 })],
      [cell('SI', { fontStyle: 'bold', halign: 'center', fontSize: 9, minCellHeight: 17 }, { colSpan: 2 }), cell('NO', { fontStyle: 'bold', halign: 'center', fontSize: 9 })],
      [cell(mark(a.highlight, 'si'), { fontStyle: 'bold', halign: 'center', minCellHeight: 20 }, { colSpan: 2 }), cell(mark(a.highlight, 'no'), { fontStyle: 'bold', halign: 'center' })],
      [label('Fecha de RealizaciÃ³n:', G2, { colSpan: 2 }, { halign: 'left', minCellHeight: 27.6 }), cell(longDate(a.done_date), {}, { colSpan: 7 })],
      [label('Evidencia fotogrÃ¡fica:', G2, { colSpan: 9 }, { halign: 'left', minCellHeight: 25.7 })],
      [cell(a.evidence_url, { textColor: LINK, minCellHeight: 30 }, { colSpan: 9, ...link })],
    ], w3, LEFT);
  });

  // Firmas: sin bordes, centradas y en negritas, como en la hoja 2 del Word.
  const { prepared_by: preparedBy, report_date: reportDate, approved_by: approvedBy, received_date: receivedDate } = report;
  let y = (doc.lastAutoTable ? doc.lastAutoTable.finalY : BODY_TOP) + 30;
  if (y + 90 > BODY_BOTTOM) { doc.addPage(); y = BODY_TOP + 46; }
  const sign = (title, name) => cell(name ? `${name}\n${title}` : title, { fontStyle: 'bold', halign: 'center' });
  const w4 = [4317, 5279].map(tw);
  autoTable(doc, {
    theme: 'plain', styles: { ...BASE_STYLES, lineWidth: 0, minCellHeight: 34 }, startY: y,
    margin: { left: LEFT + 1.9, right: PAGE_W - LEFT - 1.9 - sum(w4), top: BODY_TOP, bottom: PAGE_H - BODY_BOTTOM },
    tableWidth: sum(w4), columnStyles: { 0: { cellWidth: w4[0] }, 1: { cellWidth: w4[1] } },
    body: [
      [sign('ElaborÃ³', preparedBy), cell(`Tapachula, Chiapas, a ${longDate(reportDate) || '___  de ____  de _____'}`, { fontStyle: 'bold', halign: 'center' })],
      [sign('Vo.Bo.', approvedBy), cell(receivedDate ? `Fecha de recepciÃ³n\n${longDate(receivedDate)}` : 'Fecha de recepciÃ³n', { fontStyle: 'bold', halign: 'center' })],
    ],
  });

  const total = doc.getNumberOfPages();
  for (let page = 1; page <= total; page += 1) {
    doc.setPage(page);
    drawHeader(doc, assets);
    drawFooter(doc, assets, page, total);
  }
  doc.__fileName = `Informe-Trimestral-${year}-T${quarter}.pdf`;
  return doc;
}

async function loadImage(url) {
  try {
    const response = await fetch(url);

    if (!response.ok) {
      console.error("No se pudo cargar el logo:", url, response.status);
      return null;
    }

    const blob = await response.blob();

    const dataUrl = await new Promise((resolve, reject) => {
      const reader = new FileReader();
      reader.onload = () => resolve(reader.result);
      reader.onerror = reject;
      reader.readAsDataURL(blob);
    });

    console.log("Logo cargado:", url, {
      tipo: blob.type,
      bytes: blob.size,
      formato: String(dataUrl).slice(0, 30)
    });

    return dataUrl;
  } catch (error) {
    console.error("Error cargando el logo:", url, error);
    return null;
  }
}

/** Genera y descarga el PDF. Los logos salen de frontend/public/. */
export async function generarInformeTrimestralPdf(report) {
  const [uptap, educacion, utp] = await Promise.all(['/uptap-logo.png', '/logo-educacion.png', '/logo-utp.png'].map(loadImage));
  const doc = buildInformeTrimestralPdf(report, { uptap, educacion, utp });
  doc.save(doc.__fileName);
}


