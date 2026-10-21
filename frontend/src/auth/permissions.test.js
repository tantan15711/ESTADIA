import { test } from 'node:test';
import assert from 'node:assert/strict';
import { canCaptureDocuments } from './permissions.js';

test('el jefe superior solo revisa, mientras trabajador y director capturan', () => {
  assert.equal(canCaptureDocuments({ role: 'jefe_superior', is_superuser: false }), false);
  assert.equal(canCaptureDocuments({ role: 'director', is_superuser: false }), true);
  assert.equal(canCaptureDocuments({ role: 'trabajador', is_superuser: false }), true);
  assert.equal(canCaptureDocuments({ role: 'jefe_superior', is_superuser: true }), true);
  assert.equal(canCaptureDocuments(null), false);
});
