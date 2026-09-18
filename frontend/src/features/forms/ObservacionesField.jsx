export default function ObservacionesField({ value, onChange, disabled }) {
  return <label>Observaciones<textarea name="observaciones" value={value || ''} onChange={(e) => onChange(e.target.value)} disabled={disabled} maxLength={5000} rows={5} /></label>;
}
