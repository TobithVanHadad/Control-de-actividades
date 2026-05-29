# Despliegue en nube

Objetivo: que la app no dependa de que la computadora local este encendida.

Arquitectura recomendada:

```text
Cloudflare dominio -> Render app Python/Streamlit -> Supabase Postgres
```

## 1. Base de datos

En Supabase crea un proyecto Postgres y copia la connection string.

No pegues la contrasena en GitHub. La URL completa va como variable secreta:

```text
DATABASE_URL=postgresql://postgres:[PASSWORD]@[HOST]:5432/postgres
```

Si quieres crear las tablas manualmente, abre `cloud/supabase_schema.sql` en el SQL editor de Supabase y ejecutalo.

## 2. Migrar la base local

Instala dependencias:

```powershell
pip install -r requirements.txt
```

Ejecuta la migracion desde la carpeta del proyecto:

```powershell
$env:DATABASE_URL="postgresql://postgres:[PASSWORD]@[HOST]:5432/postgres"
python cloud\migrate_sqlite_to_postgres.py
```

Si estas probando una base nueva y quieres borrar lo que exista antes de importar:

```powershell
python cloud\migrate_sqlite_to_postgres.py --reset
```

## 3. Render

El archivo `render.yaml` ya define:

- servicio web Python,
- comando de instalacion,
- comando de arranque de Streamlit,
- variable secreta `DATABASE_URL`.

En Render crea un Blueprint o Web Service conectado al repo de GitHub. Cuando pida variables de entorno, agrega `DATABASE_URL`.

## 4. Cloudflare

Cuando Render te de una URL publica, en Cloudflare crea un registro:

```text
tipo: CNAME
nombre: actividades
destino: tu-app.onrender.com
proxy: activado
```

Esto ya no necesita Cloudflare Tunnel porque la app vive en internet, no en tu computadora.

## 5. Modo local

Si `DATABASE_URL` no existe, la app sigue usando:

```text
data/actividades.db
```

Asi puedes seguir probando localmente sin tocar la base en nube.
