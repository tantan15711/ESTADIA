import { Link } from 'react-router-dom';
import { ArrowLeft } from 'lucide-react';
import { useState } from 'react';
import { formsApi, recordsApi } from '../../api/client';
import './informe-trimestral.css';

export default function QuarterlyReportPage() {
  const [actividadDestacada, setActividadDestacada] = useState('');
  const [anio, setAnio] = useState('2026');
  const [trimestre, setTrimestre] = useState('');
  const [formDefinition, setFormDefinition] = useState(null);
  const [recordId, setRecordId] = useState(null);
  const [recordVersion, setRecordVersion] = useState(null);
  const [guardando, setGuardando] = useState(false);
  const guardarBorrador = async () => {
  if (!trimestre) {
    alert('Selecciona un trimestre antes de guardar.');
    return;
  }

  const formulario = document.querySelector('.informe-trimestral');

  const area = formulario.querySelector(
    'section:nth-of-type(1) input[type="text"]'
  )?.value || '';

  const actividades = formulario.querySelector(
    'section:nth-of-type(3) textarea'
  )?.value || '';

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
      area_trabajo: area.trim(),
      descripcion_actividades: actividades.trim(),
      observaciones: '',
    };

   let record;

if (recordId) {
  record = await recordsApi.update(recordId, {
    title: `Informe Trimestral - ${anio} - T${trimestre}`,
    year: Number(anio),
    period: Number(trimestre),
    data,
    version: recordVersion,
  });
} else {
  record = await recordsApi.create({
    form: form.code,
    title: `Informe Trimestral - ${anio} - T${trimestre}`,
    year: Number(anio),
    period: Number(trimestre),
    data,
  });
 }
    setRecordId(record.id);
    setRecordVersion(record.version);

    alert('Borrador guardado correctamente.');
  } catch (error) {
    alert(error.message || 'No se pudo guardar el borrador.');
  } finally {
    setGuardando(false);
  }
  };
const enviarInforme = () => {
  const formulario = document.querySelector(
    '.informe-trimestral'
  );

  const obligatorios = formulario.querySelectorAll(
    '[required]'
  );

  const faltantes = Array.from(obligatorios).filter((campo) => {
    if (campo.type === 'radio') {
      return !formulario.querySelector(
        `input[name="${campo.name}"]:checked`
      );
    }

    return !campo.value.trim();
  });

  if (faltantes.length > 0) {
    alert('Completa todos los campos obligatorios antes de enviar.');
    faltantes[0].focus();
    return;
  }

  alert('Validación completada. Falta conectar el envío con el servidor.');
};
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

        <span className="status">Pendiente</span>
      </div>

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
          <input type="text" placeholder="Nombre del área" />
        </label>

        <label>
          Responsable
          <input type="text" placeholder="Nombre del responsable" />
        </label>
      </section>
            <section>
        <h2>2. Planeación</h2>

        <label>
          Eje estratégico PIDE
          <input type="text" placeholder="Eje estratégico" />
        </label>

        <label>
          Categoría CACEI
          <input type="text" placeholder="Categoría CACEI" />
        </label>

        <label>
          Ámbito / indicador / criterio SEAES
          <input type="text" placeholder="Ámbito, indicador o criterio" />
        </label>

        <label>
          Número de acción
          <input type="text" placeholder="Número de acción" />
        </label>

        <label>
          Acción especificada en el PAT
          <textarea placeholder="Describe la acción especificada en el PAT" />
        </label>
      </section>
            <section>
        <h2>3. Avance</h2>

        <label>
          Actividades realizadas
          <textarea placeholder="Describe las actividades realizadas" />
        </label>

        <label>
          Porcentaje de avance
         <input
           type="number"
           min="0"
           max="100"
           step="1"
           placeholder="0 - 100"
            onChange={(e) => {
              const input = e.target;
              if (input.value !== '') {
               input.value = Math.min(100, Math.max(0, Number(input.value)));
              }
           }}
         />
        </label>

        <label>
          Resultados obtenidos
          <textarea placeholder="Describe los resultados obtenidos" />
        </label>

        <label>
          Impacto de la actividad
          <textarea placeholder="Describe el impacto de la actividad" />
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

        
      <button type="button" onClick={guardarBorrador} disabled={guardando}>
        {guardando ? 'Guardando...' : 'Guardar borrador'}
        </button>

      <button type="button" onClick={enviarInforme}>
       Enviar informe
      </button>
      </section>
    </div>
  );
}
