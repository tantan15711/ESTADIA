import ObservacionesField from '../../../components/ObservacionesField';

/**
 * Compatibilidad con registros antiguos. La pantalla actual es ../QuarterlyReportPage.jsx.
 * Captura provisional de area, actividades y observaciones; sin estado ni guardado propio.
 * @param {{data: Object, onChange: function(Object): void, disabled: boolean}} props
 */
export default function InformeTrimestralForm({ data, onChange, disabled }) {
  const update = (key, value) => onChange({ ...data, [key]: value });
  return <>
    <label>Área de trabajo<input name="area_trabajo" value={data.area_trabajo || ''} maxLength={150} disabled={disabled} onChange={(e) => update('area_trabajo', e.target.value)} /></label>
    <label>Descripción de actividades<textarea name="descripcion_actividades" value={data.descripcion_actividades || ''} maxLength={10000} disabled={disabled} rows={6} onChange={(e) => update('descripcion_actividades', e.target.value)} /></label>
    <ObservacionesField value={data.observaciones} onChange={(value) => update('observaciones', value)} disabled={disabled} />
  </>;
}
