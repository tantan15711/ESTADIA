import ObservacionesField from './ObservacionesField';

export default function CapacitacionAnualForm({ data, onChange, disabled }) {
  return <ObservacionesField value={data.observaciones} onChange={(value) => onChange({ ...data, observaciones: value })} disabled={disabled} />;
}
