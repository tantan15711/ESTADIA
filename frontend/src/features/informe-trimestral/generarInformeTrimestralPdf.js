import { jsPDF } from 'jspdf';
import autoTable from 'jspdf-autotable';

const MESES_TRIMESTRE = {
  1: 'Enero - Marzo',
  2: 'Abril - Junio',
  3: 'Julio - Septiembre',
  4: 'Octubre - Diciembre',
};

function texto(valor) {
  if (valor === null || valor === undefined) return '';
  return String(valor).trim();
}

function obtener(datos, ...claves) {
  for (const clave of claves) {
    const valor = datos[clave];
    if (valor !== null && valor !== undefined && valor !== '') {
      return texto(valor);
    }
  }
  return '';
}

export function generarInformeTrimestralPdf(datos = {}) {
  const doc = new jsPDF({
    orientation: 'portrait',
    unit: 'mm',
    format: 'a4',
  });

  const margen = 15;
  const ancho = 180;

  const anio =
    datos.anio || datos.year || new Date().getFullYear();

  const trimestre = Number(
    datos.trimestre || datos.periodo || datos.period || 1
  );

  const trimestreTexto =
    MESES_TRIMESTRE[trimestre] || '';

  const estilos = {
    theme: 'grid',
    margin: { left: margen, right: margen },
    styles: {
      font: 'helvetica',
      fontSize: 8,
      cellPadding: 2.5,
      overflow: 'linebreak',
      valign: 'middle',
      lineColor: [90, 90, 90],
      lineWidth: 0.2,
      textColor: [25, 25, 25],
    },
    headStyles: {
      fillColor: [235, 235, 235],
      textColor: [25, 25, 25],
      fontStyle: 'bold',
      halign: 'center',
    },
    bodyStyles: {
      minCellHeight: 7,
    },
  };

  function encabezado() {
    doc.setFont('helvetica', 'bold');
    doc.setFontSize(9);
    doc.text(
      'UNIVERSIDAD POLITÉCNICA DE TAPACHULA',
      margen,
      13
    );

    doc.setFontSize(8);
    doc.text('Registro: DP-RG.02', 195, 13, {
      align: 'right',
    });

    doc.setFont('helvetica', 'normal');
    doc.text('Revisión 02 | 12 de febrero de 2025', 105, 19, {
      align: 'center',
    });

    doc.setFont('helvetica', 'bold');
    doc.setFontSize(14);
    doc.text('INFORME TRIMESTRAL', 105, 28, {
      align: 'center',
    });

    doc.setLineWidth(0.4);
    doc.line(margen, 33, 195, 33);
  }

  encabezado();

  let y = 40;

  // 1. Datos generales
  doc.setFont('helvetica', 'bold');
  doc.setFontSize(10);
  doc.text('1. DATOS GENERALES', margen, y);

  autoTable(doc, {
    ...estilos,
    startY: y + 3,
    columnStyles: {
      0: { cellWidth: 55, fontStyle: 'bold' },
      1: { cellWidth: 125 },
    },
    body: [
      ['Año', String(anio)],
      [
        'Trimestre',
        trimestreTexto
          ? `${trimestre} (${trimestreTexto})`
          : String(trimestre),
      ],
      [
        'Área de trabajo',
        obtener(datos, 'area_trabajo', 'areaTrabajo', 'area'),
      ],
      [
        'Elaboró / Responsable',
        obtener(datos, 'responsable', 'elaboro'),
      ],
      [
        'Número de acción',
        obtener(datos, 'numero_accion', 'numeroAccion'),
      ],
      [
        'Acción especificada en el PAT',
        obtener(datos, 'accion_pat', 'accionPat'),
      ],
      ['PIDE', obtener(datos, 'pide')],
      ['CACEI', obtener(datos, 'cacei')],
      ['SEAES', obtener(datos, 'seaes')],
    ],
  });

  y = doc.lastAutoTable.finalY + 7;

  // 2. Descripción y avance
  doc.setFont('helvetica', 'bold');
  doc.setFontSize(10);
  doc.text(
    '2. DESCRIPCIÓN Y AVANCE DE ACTIVIDADES',
    margen,
    y
  );

  autoTable(doc, {
    ...estilos,
    startY: y + 3,
    styles: {
      ...estilos.styles,
      fontSize: 7.5,
      cellPadding: 2,
      valign: 'top',
    },
    head: [[
      'Descripción de actividades desarrolladas',
      'Programado (P)',
      'Realizado (R)',
      'Cumplimiento (%)',
    ]],
    body: [[
      obtener(
        datos,
        'descripcion_actividades',
        'actividades',
        'actividadDestacada'
      ),
      obtener(datos, 'programado'),
      obtener(datos, 'realizado'),
      obtener(datos, 'cumplimiento'),
    ]],
    columnStyles: {
      0: { cellWidth: 85 },
      1: { cellWidth: 25 },
      2: { cellWidth: 25 },
      3: { cellWidth: 45 },
    },
  });

  y = doc.lastAutoTable.finalY + 6;

  // 3. Resultados, justificación y evidencias
  autoTable(doc, {
    ...estilos,
    startY: y,
    columnStyles: {
      0: { cellWidth: 55, fontStyle: 'bold' },
      1: { cellWidth: 125 },
    },
    body: [
      [
        'Justificación de incumplimiento',
        obtener(datos, 'justificacion'),
      ],
      [
        'Resultados obtenidos',
        obtener(datos, 'resultados'),
      ],
      [
        'Impacto de la actividad',
        obtener(datos, 'impacto'),
      ],
      [
        'Destacar para informe de Gobierno',
        obtener(datos, 'destacar_gobierno', 'destacarGobierno'),
      ],
      [
        'Fecha de realización',
        obtener(datos, 'fecha_realizacion', 'fechaRealizacion'),
      ],
      [
        'Evidencia fotográfica / enlace',
        obtener(datos, 'evidencia', 'enlace_evidencia'),
      ],
      [
        'Observaciones',
        obtener(datos, 'observaciones'),
      ],
    ],
  });

  y = doc.lastAutoTable.finalY + 12;

  // Firmas: se mantienen juntas en una misma página.
  if (y > 245) {
    doc.addPage();
    y = 35;
  }

  doc.setFont('helvetica', 'bold');
  doc.setFontSize(9);
  doc.text('Elaboró', 55, y, { align: 'center' });
  doc.text('Vo. Bo.', 145, y, { align: 'center' });

  y += 15;

  doc.setLineWidth(0.3);
  doc.line(25, y, 85, y);
  doc.line(115, y, 175, y);

  y += 6;

  doc.setFont('helvetica', 'normal');
  doc.setFontSize(8);
  doc.text(
    obtener(datos, 'elaboro', 'responsable'),
    55,
    y,
    { align: 'center', maxWidth: 65 }
  );

  doc.text(
    obtener(datos, 'vobo'),
    145,
    y,
    { align: 'center', maxWidth: 65 }
  );

  y += 12;

  doc.text(
    `Tapachula, Chiapas, a ${obtener(datos, 'fecha_documento')}`,
    105,
    y,
    { align: 'center', maxWidth: ancho }
  );

  // Pie de página en todas las páginas.
  const paginas = doc.internal.getNumberOfPages();

  for (let pagina = 1; pagina <= paginas; pagina += 1) {
    doc.setPage(pagina);
    doc.setFont('helvetica', 'normal');
    doc.setFontSize(7);

    doc.text(
      'Documento electrónico controlado | DP-RG.02 Rev.02 | www.uptapachula.edu.mx',
      105,
      287,
      { align: 'center', maxWidth: 180 }
    );

    doc.text(`Página ${pagina} de ${paginas}`, 195, 292, {
      align: 'right',
    });
  }

  doc.save(`Informe_Trimestral_${anio}_T${trimestre}.pdf`);
}