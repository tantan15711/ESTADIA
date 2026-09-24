/**
 * Campo compartido por formatos anteriores, limitado a 5000 caracteres como el backend.
 * @param {{value?: string, onChange: function(string): void, disabled: boolean}} props
 */
export default function ObservacionesField({ value, onChange, disabled }) {
  return <label>Observaciones<textarea name="observaciones" value={value || ''} onChange={(e) => onChange(e.target.value)} disabled={disabled} maxLength={5000} rows={5} /></label>;
}
