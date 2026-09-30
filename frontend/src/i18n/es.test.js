import test from 'node:test';
import assert from 'node:assert/strict';
import { fieldLabel, eventLabel, snapshotForDisplay } from './es.js';

test('etiquetas españolas sin cambiar claves internas', () => {
  assert.equal(fieldLabel('password'), 'Contraseña');
  assert.equal(fieldLabel('version'), 'Versión');
  assert.equal(eventLabel('submit'), 'Envío');
});

test('historial traducido sin alterar texto libre ni instantánea original', () => {
  const original = { state: 'correction', entries: [{ description: 'Mi texto original', government_candidate: true }], version: 2 };
  const display = snapshotForDisplay(original);
  assert.equal(display.Estado, 'Corrección requerida');
  assert.equal(display['Actividades reportadas'][0]['Descripción'], 'Mi texto original');
  assert.equal(display['Actividades reportadas'][0]['Propuesto para gobierno'], 'Sí');
  assert.equal(original.state, 'correction');
  assert.equal(original.entries[0].government_candidate, true);
});
