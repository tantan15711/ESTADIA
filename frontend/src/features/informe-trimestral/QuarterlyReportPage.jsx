import { Link, useNavigate, useParams } from 'react-router-dom';
import { ArrowLeft, Send } from 'lucide-react';
import { useEffect, useState } from 'react';
import { formsApi, recordsApi } from '../../api/client';
import './informe-trimestral.css';
import { generarInformeTrimestralPdf } from './generarInformeTrimestralPdf';
/** Formulario aportado por el equipo. El borrador persiste únicamente área,
 * actividades y periodo mediante recordsApi; el envío y los adjuntos siguen
 * pendientes de integración. No sustituye el flujo de revisión en seguimiento/.
 */
export default function QuarterlyReportPage() {
  const { id } = useParams();
  const navigate = useNavigate();
  const [actividadDestacada, setActividadDestacada] = useState('');
  const [responsable, setResponsable] = useState('');
  const [pide, setPide] = useState('');
  const [cacei, setCacei] = useState('');
  const [seaes, setSeaes] = useState('');
  const [numeroAccion, setNumeroAccion] = useState('');
  const [accionPat, setAccionPat] = useState('');
  const [cumplimiento, setCumplimiento] = useState('');
  const [resultados, setResultados] = useState('');
  const [impacto, setImpacto] = useState('');
  const [anio, setAnio] = useState('2026');
  const [trimestre, setTrimestre] = useState('');
  const [area, setArea] = useState('');
  const [actividades, setActividades] = useState('');
  const [formDefinition, setFormDefinition] = useState(null);
  const [record, setRecord] = useState(null);
  const [loadingRecord, setLoadingRecord] = useState(Boolean(id));
  const [loadError, setLoadError] = useState('');
  const [guardando, setGuardando] = useState(false);

  useEffect(() => {
  if (!id) {
    setRecord(null);
    setAnio('2026');
    setTrimestre('');
    setArea('');
    setActividades('');
    setActividadDestacada('');
    setResponsable('');
    setPide('');
    setCacei('');
    setSeaes('');
    setNumeroAccion('');
    setAccionPat('');
    setCumplimiento('');
    setResultados('');
    setImpacto('');
    setLoadingRecord(false);
    setLoadError('');
    return;
  }

  let active = true;
  setLoadingRecord(true);
  setLoadError('');
  setRecord(null);

  recordsApi.get(id)
    .then((saved) => {
      if (!active) return;

      if (saved.form !== 'informe-trimestral') {
        throw new Error('El registro no es un Informe Trimestral.');
      }

      setRecord(saved);
      setAnio(String(saved.year));
      setTrimestre(String(saved.period));
      setArea(saved.data?.area_trabajo || '');
      setActividades(saved.data?.descripcion_actividades || '');
      setActividadDestacada(saved.data?.actividadDestacada || '');
      setResponsable(saved.data?.responsable || '');
      setPide(saved.data?.pide || '');
      setCacei(saved.data?.cacei || '');
      setSeaes(saved.data?.seaes || '');
      setNumeroAccion(saved.data?.numeroAccion || '');
      setAccionPat(saved.data?.accionPat || '');
      setCumplimiento(saved.data?.cumplimiento || '');
      setResultados(saved.data?.resultados || '');
      setImpacto(saved.data?.impacto || '');
    })
    .catch((error) => {
      if (active) setLoadError(error.message);
    })
    .finally(() => {
      if (active) setLoadingRecord(false);
    });

  return () => {
    active = false;
  };
}, [id]);
  const readonly = Boolean(record && !record.can_edit);

const exportarPDF = () => {
  generarInformeTrimestralPdf({
    ...(record?.data || {}),

    // Datos generales
    anio,
    trimestre,
    area_trabajo: area,
    responsable,
    numeroAccion,
    accionPat,
    pide,
    cacei,
    seaes,

    // Actividades y resultados
    descripcion_actividades: actividades,
    actividadDestacada,
    cumplimiento,
    resultados,
    impacto,

    // Compatibilidad con los nombres usados en el PDF
    destacarGobierno: actividadDestacada,
    elaborado: responsable,
    elaboro: responsable,
    });
   };
  const guardarBorrador = async () => {
  if (guardando || loadingRecord || readonly || loadError) return;
  if (!trimestre) {
    alert('Selecciona un trimestre antes de guardar.');
    return;
  }

  if (!area.trim()) {
    alert('Completa el área antes de guardar.');
    return;
  }

  if (!actividades.trim()) {
    alert('Completa las actividades realizadas antes de guardar.');
    return;
  }

  setGuardando(true);

  try {
    let form = formDefinition;

    if (!form) {
      const forms = await formsApi.list();
      form = forms.find((item) => item.code === 'informe-trimestral');

      if (!form) {
        throw new Error('El formato Informe Trimestral no está disponible.');
      }

      setFormDefinition(form);
    }

   
     const data = {
      ...(record?.data || {}),
      area_trabajo: area.trim(),
     descripcion_actividades: actividades.trim(),
     actividadDestacada: actividadDestacada,
     responsable: responsable.trim(),
     pide: pide.trim(),
     cacei: cacei.trim(),
     seaes: seaes.trim(),
     numeroAccion: numeroAccion.trim(),
     accionPat: accionPat.trim(),
     cumplimiento: cumplimiento,
     resultados: resultados.trim(),
     impacto: impacto.trim(),
     observaciones: record?.data?.observaciones || '',
     };

   let savedRecord;

if (id) {
  savedRecord = await recordsApi.update(id, {
    title: `Informe Trimestral - ${anio} - T${trimestre}`,
    year: Number(anio),
    period: Number(trimestre),
    data,
    version: record.version,
  });
} else {
  savedRecord = await recordsApi.create({
    form: form.code,
    title: `Informe Trimestral - ${anio} - T${trimestre}`,
    year: Number(anio),
    period: Number(trimestre),
    data,
  });
 }
    setRecord(savedRecord);
    if (!id) navigate(`/informe-trimestral/${savedRecord.id}`, { replace: true });

    alert('Borrador guardado. Solo se conservan el periodo, el área y las actividades realizadas.');
  } catch (error) {
    alert(error.message || 'No se pudo guardar el borrador.');
  } finally {
    setGuardando(false);
  }
  };
  if (loadingRecord) return <p role="status">Cargando informe...</p>;
  if (loadError) return <><p className="error" role="alert">{loadError}</p><Link to="/informe-trimestral/guardados">Volver a informes guardados</Link></>;
  return (
    <div className="informe-trimestral">

      <Link className="back-link" to="/">
        <ArrowLeft size={17} />
        Volver al inicio
      </Link>

      <div className="page-heading">
        <div>
          <p className="eyebrow">DP-RG.02</p>
          <h1>Informe Trimestral</h1>
        </div>

        <div className="informe-heading-actions"><span className="status">{record ? 'Borrador' : 'Nuevo'}</span><Link to="/informe-trimestral/guardados">Ver informes guardados</Link><Link to="/informe-trimestral/entregas">Entregas y revisiones</Link></div>
      </div>

      {record && <p className="informe-record-meta">Guardado por {record.owner_name} · {record.department_name} · {readonly ? 'Solo lectura' : `Versión ${record.version}`}</p>}
      <p className="informe-save-note">Actualmente se guardan el año, trimestre, área y actividades realizadas. Los demás campos y archivos de esta pantalla no se recuperan al volver a abrir el informe.</p>

      <fieldset className="informe-fields" disabled={readonly}>

      <section>
        <h2>1. Periodo</h2>

        <label>
          Año
        <input
          type="number"
          min="2000"
          value={anio}
          onChange={(e) => setAnio(e.target.value)}
       />
        </label>

        <label>
          Trimestre
         <select
           value={trimestre}
           onChange={(e) => setTrimestre(e.target.value)}
         >
            <option value="">Selecciona un trimestre</option>
            <option value="1">Primer trimestre</option>
            <option value="2">Segundo trimestre</option>
            <option value="3">Tercer trimestre</option>
            <option value="4">Cuarto trimestre</option>
          </select>
        </label>

        <label>
          Área
          <input type="text" placeholder="Nombre del área" value={area} onChange={(event) => setArea(event.target.value)} />
        </label>

        <label>
          Responsable
         <input
         type="text"
         placeholder="Nombre del responsable"
         value={responsable}
         onChange={(e) => setResponsable(e.target.value)}
         />
        </label>
      </section>
            <section>
        <h2>2. Planeación</h2>

        <label>
          Eje estratégico PIDE
          <input
           type="text"
           placeholder="Eje estratégico"
           value={pide}
           onChange={(e) => setPide(e.target.value)}
           />
        </label>

        <label>
          Categoría CACEI
         <input
          type="text"
          placeholder="Categoría CACEI"
          value={cacei}
          onChange={(e) => setCacei(e.target.value)}
          />
        </label>

        <label>
          Ámbito / indicador / criterio SEAES
         <input
         type="text"
         placeholder="Ámbito, indicador o criterio"
         value={seaes}
         onChange={(e) => setSeaes(e.target.value)}
         />
        </label>

        <label>
          Número de acción
          <input
           type="text"
           placeholder="Número de acción"
           value={numeroAccion}
           onChange={(e) => setNumeroAccion(e.target.value)}
           />
        </label>

        <label>
          Acción especificada en el PAT
         <textarea
         placeholder="Describe la acción especificada en el PAT"
         value={accionPat}
         onChange={(e) => setAccionPat(e.target.value)}
        />
        </label>
      </section>
            <section>
        <h2>3. Avance</h2>

        <label>
          Actividades realizadas
          <textarea placeholder="Describe las actividades realizadas" value={actividades} onChange={(event) => setActividades(event.target.value)} />
        </label>

        <label>
          Porcentaje de avance
         <input
          type="number"
          min="0"
          max="100"
          step="1"
          placeholder="0 - 100"
          value={cumplimiento}
          onChange={(e) => {
          const valor = e.target.value;
          if (valor === '') {
          setCumplimiento('');
          } else {
          setCumplimiento(
          String(Math.min(100, Math.max(0, Number(valor))))
         );
       }
    }}
  />
        </label>

        <label>
          Resultados obtenidos
        <textarea
         placeholder="Describe los resultados obtenidos"
         value={resultados}
         onChange={(e) => setResultados(e.target.value)}
         />
        </label>

        <label>
          Impacto de la actividad
         <textarea
         placeholder="Describe el impacto de la actividad"
         value={impacto}
         onChange={(e) => setImpacto(e.target.value)}
         />
        </label>
      </section>
            <section>
        <h2>4. Información cuantitativa</h2>

        <h3>Beneficiarios</h3>

        <label>
          Estudiantes
         <input type="number" min="0" step="1" placeholder="0" />
        </label>

        <label>
          Docentes
          <input type="number" min="0" step="1" placeholder="0" />
        </label>

        <label>
          Personal administrativo
          <input type="number" min="0" placeholder="0" />
        </label>

        <label>
          Público en general
          <input type="number" min="0" step="1" placeholder="0" />
        </label>

        <label>
          Visitas
          <input type="number" min="0" step="1" placeholder="0" />
        </label>

        <label>
          Personas atendidas
          <input type="number" min="0" step="1" placeholder="0" />
        </label>

        <label>
          Otros datos estadísticos
          <textarea placeholder="Indica otros datos cuantitativos relevantes" />
        </label>
      </section>
            <section>
        <h2>5. Actividad destacada</h2>

        <p>
       ¿La actividad es destacada o relevante a nivel estatal?
       </p>

      <label>
        <input
          type="radio"
          name="destacada"
         value="si"
         checked={actividadDestacada === 'si'}
         onChange={() => setActividadDestacada('si')}
      />
      Sí
      </label>

      <label>
       <input
         type="radio"
         name="destacada"
         value="no"
         checked={actividadDestacada === 'no'}
         onChange={() => setActividadDestacada('no')}
      />
      No
   </label>

    {actividadDestacada === 'si' && (
      <label>
        Descripción de relevancia
       <textarea
      placeholder="Describe por qué la actividad es relevante a nivel estatal"
      />
     </label>
    )}
      </section>
            <section>
        <h2>6. Fecha</h2>

       <label>
          Fecha de realización
        <input
          type="date"
          min={
          trimestre
          ? `${anio}-${String((Number(trimestre) - 1) * 3 + 1).padStart(2, '0')}-01`
        : undefined
     }
      max={
      trimestre
        ? new Date(Number(anio), Number(trimestre) * 3, 0)
            .toISOString()
            .slice(0, 10)
        : undefined
         }
       />
      </label>
      </section>
            <section>
        <h2>7. Evidencias</h2>

        <label>
          Fotografías representativas (máximo 2)
          <input
            type="file"
            accept="image/*"
            multiple
           onChange={(e) => {
             if (e.target.files.length > 2) {
               alert('Solo puedes seleccionar un máximo de 2 fotografías.');
               e.target.value = '';
             }
          }}
       />
        </label>

        <label>
          Documentos de soporte
          <input
            type="file"
            accept=".pdf,.doc,.docx"
            multiple
          />
        </label>

        <p>
          Se pueden adjuntar documentos como convenios, diplomas,
          reportes u otros documentos que respalden la actividad.
        </p>
      </section>
            <section>
        <h2>8. Revisión</h2>

        <p>
          Revisa la información antes de guardar o enviar el informe.
        </p>


      <button type="button" onClick={guardarBorrador} disabled={guardando || readonly}>
        {guardando ? 'Guardando...' : 'Guardar borrador'}
        </button>
      <button type="button" onClick={exportarPDF}>
          Descargar informe en PDF
       </button>

      <Link className="primary" to="/informe-trimestral/entregas"><Send size={17} />Preparar envío institucional</Link>
      </section>
      </fieldset>
    </div>
  );
}
