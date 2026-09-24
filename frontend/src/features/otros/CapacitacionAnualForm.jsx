import ObservacionesField from '../../components/ObservacionesField';

/**
 * Esqueleto anual, pendiente de plantilla oficial. No equivale automaticamente a PAT.
 * @param {{data: Object, onChange: function(Object): void, disabled: boolean}} props
 */
export default function CapacitacionAnualForm({ data, onChange, disabled }) {
  return <ObservacionesField value={data.observaciones} onChange={(value) => onChange({ ...data, observaciones: value })} disabled={disabled} />;
}
