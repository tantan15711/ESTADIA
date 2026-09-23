"""Migracion LOCAL y unica de SQLite a un PostgreSQL existente.

Ejecutar con el Python del backend y el servidor Django detenido. La clave del
administrador se solicita sin eco o se recibe en SGOE_POSTGRES_ADMIN_PASSWORD.
Nunca se incluye en el codigo, argumentos de proceso ni archivos de configuracion.

Se niega a reutilizar una base o rol existentes. Conserva SQLite, copia consistente,
fixture y configuracion anterior en tmp/postgres-migration (ignorado por Git).
Solo activa DATABASE_URL despues de verificar datos y pruebas en PostgreSQL.
"""

import argparse
import copy
import getpass
import io
import json
import os
from pathlib import Path
import secrets
import sqlite3
import subprocess
import sys
from datetime import datetime, timezone
from urllib.parse import quote

import psycopg
from psycopg import sql

ROOT = Path(__file__).resolve().parents[1]
BACKEND = ROOT / 'backend'
EXCLUDED = ['contenttypes', 'auth.permission', 'sessions.session']


def dump(database):
    """Permisos/tipos se regeneran; relaciones naturales conservan usuarios y roles.

    Se omiten sesiones para pedir login nuevo tras el cambio de motor. Registros,
    PAT, auditoria, cuentas, hashes de clave y permisos asignados se conservan.
    """
    from django.core.management import call_command
    output = io.StringIO()
    call_command('dumpdata', database=database, natural_foreign=True, natural_primary=True,
                 exclude=EXCLUDED, stdout=output, verbosity=0)
    return json.loads(output.getvalue())


def canonical(records):
    """Comparacion independiente del orden de SELECT y de IDs de permisos generados."""
    return sorted(json.dumps(record, sort_keys=True, ensure_ascii=True) for record in records)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--confirm-backend-stopped', action='store_true', required=True)
    args = parser.parse_args()
    sys.path.insert(0, str(BACKEND))
    os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'config.settings')
    import django
    django.setup()
    import environ
    from django.conf import settings
    from django.core.management import call_command
    from django.db import connections

    if not settings.DEBUG or connections['default'].vendor != 'sqlite':
        raise RuntimeError('Solo se admite desarrollo local actualmente conectado a SQLite.')
    password = os.environ.pop('SGOE_POSTGRES_ADMIN_PASSWORD', None) or getpass.getpass('Clave local de postgres: ')
    admin = psycopg.connect(host='127.0.0.1', port=5432, dbname='postgres', user='postgres',
                            password=password, connect_timeout=5, autocommit=True)
    del password
    database, role = 'sgoe', 'sgoe_app'
    if admin.execute('SELECT 1 FROM pg_database WHERE datname=%s', (database,)).fetchone():
        raise RuntimeError('La base sgoe ya existe. No se sobrescribe ni se mezcla informacion.')
    if admin.execute('SELECT 1 FROM pg_roles WHERE rolname=%s', (role,)).fetchone():
        raise RuntimeError('El rol sgoe_app ya existe. No se modifica su clave ni sus permisos.')

    stamp = datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%SZ')
    folder = ROOT / 'tmp' / 'postgres-migration' / stamp
    folder.mkdir(parents=True, exist_ok=False)
    env_path = BACKEND / '.env'
    old_env = env_path.read_bytes() if env_path.exists() else b''
    (folder / 'backend.env.before').write_bytes(old_env)
    source_path = Path(settings.DATABASES['default']['NAME'])
    # sqlite backup() es consistente aunque el archivo use WAL; copiar el archivo
    # directamente no garantiza incluir sus transacciones confirmadas.
    with sqlite3.connect(str(source_path)) as source, sqlite3.connect(str(folder / 'db.sqlite3')) as target:
        source.backup(target)
    records = dump('default')
    fixture = folder / 'records.json'
    fixture.write_text(json.dumps(records, ensure_ascii=True), encoding='utf-8')
    counts = {}
    for record in records:
        counts[record['model']] = counts.get(record['model'], 0) + 1
    print('Respaldo:', folder, flush=True)
    print('Objetos por modelo:', json.dumps(counts, sort_keys=True), flush=True)

    app_password = secrets.token_urlsafe(32)
    url = f'postgres://{role}:{quote(app_password, safe="")}@127.0.0.1:5432/{database}'
    # Se conserva el acceso generado incluso si una fase posterior falla; archivo
    # ignorado por Git. La clave administrativa NO se guarda.
    (folder / 'connection.env').write_text(f'DATABASE_URL={url}\n', encoding='utf-8')
    admin.execute(sql.SQL('CREATE ROLE {} LOGIN PASSWORD {} NOSUPERUSER NOCREATEDB NOCREATEROLE NOREPLICATION NOBYPASSRLS').format(
        sql.Identifier(role), sql.Literal(app_password)))
    admin.execute(sql.SQL('CREATE DATABASE {} OWNER {}').format(sql.Identifier(database), sql.Identifier(role)))
    del app_password
    config = copy.deepcopy(settings.DATABASES['default'])
    config.update(environ.Env.db_url_config(url))
    connections.databases['postgres_import'] = config
    call_command('migrate', database='postgres_import', interactive=False)
    call_command('loaddata', str(fixture), database='postgres_import')
    if canonical(records) != canonical(dump('postgres_import')):
        raise RuntimeError('Los datos importados no coinciden. SQLite sigue siendo la base activa.')
    print('Comparacion completa: mismos objetos y campos, incluidas claves y permisos.', flush=True)

    # El usuario de aplicacion no necesita CREATEDB. El administrador prepara una
    # base efimera unica; --keepdb evita que Django intente crear/borrar otras bases.
    test_database = 'sgoe_verify_' + secrets.token_hex(8)
    admin.execute(sql.SQL('CREATE DATABASE {} OWNER {}').format(sql.Identifier(test_database), sql.Identifier(role)))
    child_env = dict(os.environ, DATABASE_URL=url, SGOE_TEST_DB=test_database)
    code = (
        'import os,django; django.setup(); '
        'from django.conf import settings; '
        'settings.DATABASES["default"]["TEST"]["NAME"]=os.environ["SGOE_TEST_DB"]; '
        'from django.core.management import call_command; '
        'call_command("test", interactive=False, keepdb=True)'
    )
    try:
        subprocess.run([sys.executable, '-c', code], cwd=BACKEND, env=child_env, check=True)
    finally:
        # Solo esta base generada por la ejecucion; nunca borrar sgoe ni usar FORCE.
        admin.execute(sql.SQL('DROP DATABASE {}').format(sql.Identifier(test_database)))
    if canonical(records) != canonical(dump('default')):
        raise RuntimeError('SQLite cambio durante la copia. No se activa PostgreSQL.')
    if (env_path.read_bytes() if env_path.exists() else b'') != old_env:
        raise RuntimeError('.env cambio durante la copia. No se sobrescribe.')

    # Edicion automatica restringida a DATABASE_URL, conservando las otras opciones.
    lines = old_env.decode('utf-8-sig').splitlines()
    lines = [line for line in lines if line.split('=', 1)[0].strip() not in {'DATABASE_URL', 'export DATABASE_URL'}]
    lines.append(f'DATABASE_URL={url}')
    temporary = env_path.with_name('.env.postgres-pending')
    temporary.write_text('\n'.join(lines) + '\n', encoding='utf-8')
    temporary.replace(env_path)
    (folder / 'verification.json').write_text(json.dumps({
        'database': database, 'host': '127.0.0.1', 'port': 5432, 'role': role,
        'source': str(source_path), 'counts': counts, 'full_data_comparison': True,
        'postgres_tests_passed': True, 'activated': True, 'sessions_migrated': False,
    }, indent=2), encoding='utf-8')
    connections.close_all()
    admin.close()
    print('PostgreSQL activado en backend/.env. SQLite original conservado. Reiniciar Django.', flush=True)


if __name__ == '__main__':
    main()
