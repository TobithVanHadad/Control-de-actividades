# Migrar la base a Railway Postgres

Objetivo: conservar la informacion actual de `data/actividades.db` y empezar a usar una base Postgres en Railway sin reiniciar el sistema.

La app ya soporta esto:

- Sin `DATABASE_URL`: usa `data/actividades.db`.
- Con `DATABASE_URL`: usa Postgres, incluyendo Railway.

## 1. Crear Postgres en Railway

1. En Railway abre tu proyecto.
2. Click en `+ New`.
3. Selecciona `Database`.
4. Selecciona `PostgreSQL`.
5. Espera a que termine de crear el servicio.

Railway crea variables como `PGHOST`, `PGPORT`, `PGUSER`, `PGPASSWORD`, `PGDATABASE` y `DATABASE_URL`.

## 2. Copiar la URL publica

Si tu app vive fuera de Railway, por ejemplo en Streamlit Community Cloud, necesitas una URL publica por TCP Proxy.

Busca en el servicio de PostgreSQL una variable tipo:

```text
DATABASE_PUBLIC_URL
```

Si no aparece, entra a la seccion de networking/TCP Proxy del servicio Postgres y habilita el proxy publico. Despues copia la URL publica.

En los siguientes pasos esa URL se usara como `DATABASE_URL`.

## 3. Migrar tu SQLite local a Railway

En PowerShell, desde la carpeta del proyecto:

```powershell
cd "C:\Users\GERARDOGONZALEZ\Documents\Codex\2026-05-11\oye-quiero-hacer-un-sistema-para"
pip install -r requirements.txt
```

Despues configura la URL de Railway solo en esa terminal:

```powershell
$env:DATABASE_URL="postgresql://..."
python cloud\migrate_sqlite_to_postgres.py
```

Si la base de Railway ya tiene datos de prueba y quieres reiniciarla:

```powershell
python cloud\migrate_sqlite_to_postgres.py --reset
```

## 4. Probar localmente contra Railway

En la misma terminal:

```powershell
$env:DATABASE_URL="postgresql://..."
streamlit run app.py
```

Entra, revisa usuarios, asignaciones y reportes. Si todo se ve bien, ya puedes configurar Streamlit Cloud.

## 5. Configurar Streamlit Cloud

En Streamlit Cloud:

1. Abre tu app.
2. Entra a `Settings`.
3. Entra a `Secrets`.
4. Agrega:

```toml
DATABASE_URL = "postgresql://..."
```

5. Guarda.
6. Reinicia/redeploy la app.

Desde ese momento la app publicada usara Railway en lugar del archivo SQLite local.

## 6. Importante

No subas `data/actividades.db` a GitHub.

No pegues la URL de Railway dentro del codigo ni en archivos del repo. La URL va solo en variables de entorno o secretos.
