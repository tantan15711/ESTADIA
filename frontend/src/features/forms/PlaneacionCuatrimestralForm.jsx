import ObservacionesField from './ObservacionesField';

export default function PlaneacionCuatrimestralForm({ data, onChange, disabled }) {
  return <ObservacionesField value={data.observaciones} onChange={(value) => onChange({ ...data, observaciones: value })} disabled={disabled} />;
}
