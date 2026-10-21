import { test } from 'node:test';
import assert from 'node:assert/strict';
import { canCaptureDocuments } from './permissions.js';

test('solo trabajador y director capturan PAT e informes', () => {
  assert.equal(canCaptureDocuments({ role: 'jefe_superior', is_superuser: false }), false);
  assert.equal(canCaptureDocuments({ role: 'auxiliar', is_superuser: false, planning_access: true }), false);
  assert.equal(canCaptureDocuments({ role: 'auxiliar', is_superuser: false, planning_access: false }), false);
  assert.equal(canCaptureDocuments({ role: 'superadmin', is_superuser: true }), false);
  assert.equal(canCaptureDocuments({ role: 'director', is_superuser: false }), true);
  assert.equal(canCaptureDocuments({ role: 'trabajador', is_superuser: false }), true);
  assert.equal(canCaptureDocuments({ role: 'director', is_superuser: true }), false);
  assert.equal(canCaptureDocuments(null), false);
});
