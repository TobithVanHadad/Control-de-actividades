# Sistema local de control de actividades

App web local para registrar actividades, avances y tiempos estandar. La computadora de Gerardo guarda la base de datos y los usuarios entran desde navegador.

## Primer arranque

Instalar dependencias una sola vez en la computadora servidor:

```text
doble clic en instalar_dependencias.bat
```

O desde terminal:

```powershell
pip install -r requirements.txt
```

Ejecutar la app:

```text
doble clic en iniciar_sistema.bat
```

Para publicarla por Cloudflare Tunnel, es mejor dejarla corriendo en segundo plano:

```text
doble clic en iniciar_publicacion.bat
```

Ese modo evita que la app se apague si una ventana de consola recibe `Ctrl+C`.

Para que el sistema se mantenga activo sin dar clic manualmente, usa el vigilante de inicio de Windows:

```text
doble clic en instalar_vigilante_inicio.bat
```

Esto instala un acceso directo en el inicio de Windows. Cuando tu sesion se abra, se prende un vigilante oculto que revisa cada 5 minutos si la app esta viva. Si se apago, la vuelve a iniciar.

Nota: para funcionar 24/7, la computadora debe permanecer encendida y con la sesion de Windows iniciada.

Si quieres el modo mas parecido a "servidor" despues de reiniciar la computadora, usa la tarea programada:

```text
clic derecho en instalar_autoarranque.bat > Ejecutar como administrador
```

Esto crea una tarea de Windows que intenta iniciar y vigilar la app automaticamente. Windows puede pedir permisos una sola vez.

Para quitarlo:

```text
doble clic en quitar_vigilante_inicio.bat
```

Para quitar el autoarranque por tarea programada:

```text
clic derecho en quitar_autoarranque.bat > Ejecutar como administrador
```

Para evitar que la computadora se suspenda cuando esta conectada a corriente:

```text
doble clic en evitar_suspension.bat
```

En Cloudflare Tunnel, el servicio debe apuntar a:

```text
HTTP -> localhost:8501
```

No uses la IP local en Cloudflare. La IP puede cambiar; `localhost:8501` no cambia porque Cloudflare Tunnel corre en esta misma computadora.

Para detenerla:

```text
doble clic en detener_sistema.bat
```

O desde terminal:

```powershell
streamlit run app.py --server.address 0.0.0.0 --server.port 8501
```

Entrar desde la misma computadora:

```text
http://127.0.0.1:8501
```

Entrar desde otras computadoras en la misma red:

```text
http://TU-IP-ACTUAL:8501
```

Si tu IP cambia, `iniciar_sistema.bat` mostrara la liga actual.

Tambien puedes dar doble clic en:

```text
ver_liga_sistema.bat
```

Ese archivo muestra la liga local, la liga por IP y la liga por nombre de computadora.

## Primer usuario

```text
Usuario: admin
Contrasena: admin123
```

Crea usuarios reales y despues cambia la contrasena del admin.

## Que guarda

La base de datos local se crea en:

```text
data/actividades.db
```

Haz respaldo frecuente de ese archivo.

Tambien puedes hacer doble clic en:

```text
respaldar_base.bat
```

## Flujo inicial

1. Entrar como admin.
2. Crear usuarios.
   - Para Gerardo/directivos, marcar `Solo visible para jefes/admin`.
   - En `Caracteristicas del usuario`, registrar marcas realizadas, especialidades o certificaciones.
3. Crear actividades en el catalogo con unidad y tiempo estandar.
4. Crear asignaciones con cantidad total y responsable.
   - Para trabajo compartido, marcar `Asignacion grupal` y seleccionar miembros.
5. Los usuarios tambien pueden entrar a `Autoasignar` y tomar actividades activas del catalogo.
6. Cada usuario registra unidades terminadas, minutos trabajados y bloqueos.
7. Cada usuario registra incidentes como meetings, capacitacion o bloqueos operativos.
8. El dashboard calcula avance, horas estimadas, horas reales, productividad y atrasos.
9. En `Dashboard` y `Reportes` se ve la linea de tiempo semanal.
10. En `Dashboard` y `Reportes` se ve la proyeccion mensual.
11. En `Asignaciones` se pueden corregir asignaciones mal capturadas y cancelar las incorrectas; las terminadas y canceladas quedan en `Historico`.
12. En `Auditoria` jefes/admin revisan cambios de asignaciones, avances, incidentes y usuarios.

## Avisos

La app muestra avisos internos cuando:

- hay una asignacion nueva sin avance,
- una asignacion esta por vencer en 2 dias o menos,
- una asignacion ya vencio,
- el tiempo real reportado ya esta cerca del tiempo estimado.

Estos avisos aparecen dentro de la app; no son notificaciones push externas.

## Prioridades

Las prioridades se muestran con color tipo semaforo:

- `urgente`: rojo.
- `alta`: amarillo/naranja.
- `normal`: verde.
- `baja`: gris.

## Idiomas

La app permite seleccionar idioma en el login y dentro del menu lateral.

- La interfaz principal puede mostrarse en espanol o ingles.
- El catalogo guarda actividades, unidades y notas del estandar en espanol e ingles.
- Si falta la traduccion en ingles de una actividad, la app muestra el texto en espanol como respaldo.
- Las traducciones son capturadas manualmente para evitar costos y evitar enviar informacion a servicios externos.

## Publicacion en linea

GitHub ayuda para guardar el codigo y conectar despliegues, pero GitHub Pages no es buena opcion para esta app porque Pages publica sitios estaticos de HTML, CSS y JavaScript. Esta app usa Python, Streamlit y una base de datos, asi que necesita un hosting que ejecute Python.

La app ya puede trabajar en dos modos:

- Sin `DATABASE_URL`: usa SQLite local en `data/actividades.db`.
- Con `DATABASE_URL`: usa Postgres/Supabase para que la base viva en internet.

Los archivos para nube estan en:

```text
cloud/README_NUBE.md
cloud/README_RAILWAY.md
cloud/supabase_schema.sql
cloud/migrate_sqlite_to_postgres.py
render.yaml
```

Ruta gratis recomendada para demo o visualizacion:

1. Subir este proyecto a un repositorio de GitHub.
2. Crear una app en Streamlit Community Cloud.
3. Conectar el repositorio.
4. Seleccionar `app.py` como archivo principal.
5. Compartir la liga `streamlit.app` con la jefa o el equipo.

Para uso real multiusuario desde Mexico y Europa:

1. Mantener GitHub + Streamlit Community Cloud para publicar la app.
2. Migrar la base de datos de SQLite local a Postgres gratis, por ejemplo Supabase Free o Neon Free.
3. Guardar las credenciales de la base en los secretos de Streamlit, no dentro del codigo.
4. Cambiar el acceso a datos de `sqlite3` a una conexion Postgres.

Nota importante: SQLite funciona bien en la computadora servidor local. En la nube gratuita no conviene como base principal porque el archivo local del servidor puede reiniciarse o no persistir como esperamos.
