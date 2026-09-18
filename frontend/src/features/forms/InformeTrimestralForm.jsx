import ObservacionesField from './ObservacionesField';

export default function InformeTrimestralForm({ data, onChange, disabled }) {
  const update = (key, value) => onChange({ ...data, [key]: value });
  return <>
    <label>Area de trabajo<input name="area_trabajo" value={data.area_trabajo || ''} maxLength={150} disabled={disabled} onChange={(e) => update('area_trabajo', e.target.value)} /></label>
    <label>Descripcion de actividades<textarea name="descripcion_actividades" value={data.descripcion_actividades || ''} maxLength={10000} disabled={disabled} rows={6} onChange={(e) => update('descripcion_actividades', e.target.value)} /></label>
    <ObservacionesField value={data.observaciones} onChange={(value) => update('observaciones', value)} disabled={disabled} />
  </>;
}
