import ObservacionesField from '../../components/ObservacionesField';

/**
 * Esqueleto cuatrimestral: conserva otras claves al actualizar observaciones.
 * @param {{data: Object, onChange: function(Object): void, disabled: boolean}} props
 */
export default function PlaneacionCuatrimestralForm({ data, onChange, disabled }) {
  return <ObservacionesField value={data.observaciones} onChange={(value) => onChange({ ...data, observaciones: value })} disabled={disabled} />;
}
