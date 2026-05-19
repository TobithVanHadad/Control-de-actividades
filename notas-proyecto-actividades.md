# Sistema local de control de actividades

## Decision principal

El sistema sera una app web local. La computadora de Gerardo funcionara como servidor y guardara la base de datos. Los usuarios solo entraran por navegador desde otras computadoras; no deben instalar Python, SQLite, drivers ni herramientas adicionales.

## Objetivo

Controlar actividades asignadas por jefes o administradores con tiempos estandar definidos por actividad. El usuario no decide el porcentaje de avance ni el tiempo esperado; el sistema lo calcula con base en cantidad asignada, unidades terminadas y reglas configuradas.

## Alcance inicial

- Login y roles.
- Catalogo de actividades.
- Tiempos estandar configurables.
- Unidades configurables: SKU, etiquetas, documentos, marcas, archivos u otras.
- Asignacion de trabajo.
- Captura facil de avance diario.
- Captura de incidentes: meetings, capacitacion, bloqueos operativos y otros.
- Calculo automatico de avance, tiempo esperado y retrasos.
- Motivos de bloqueo.
- Dashboard para jefes.
- Reportes semanales y mensuales con avances e incidentes.
- Exportacion a Excel.
- Bandera de privacidad `Solo visible para jefes/admin` para directivos.
- Caracteristicas por usuario: marca realizada, especialidad, certificacion, habilidad, experiencia u otra.
- Edicion controlada de asignaciones.
- Cancelacion de asignaciones mal creadas sin borrar evidencia; quedan en historico.
- Auditoria de cambios y bitacora de estatus.
- Prioridades con color tipo semaforo.
- Linea de tiempo semanal en dashboard/reportes.
- Asignaciones grupales con miembros y avances por cada integrante.
- Autoasignacion de usuarios desde actividades activas del catalogo.
- Proyeccion mensual por responsable.
- Comparativo de tiempo estimado contra tiempo real reportado.
- Avisos internos de asignacion nueva, vencimiento y tiempo estimado casi agotado.

## Tecnologia propuesta

- Python para la app.
- Streamlit para interfaz web inicial.
- SQLite como base local al principio.
- Excel solo para importaciones/exportaciones.
- GitHub para guardar codigo e historial.

## MVP creado

Archivos principales:

- `app.py`: app web Streamlit con login, usuarios, catalogo, asignaciones, captura de avance y dashboard.
- `requirements.txt`: dependencias gratis necesarias.
- `iniciar_sistema.bat`: arranque rapido para Windows.
- `detener_sistema.bat`: detiene el proceso que este usando el puerto `8501`.
- `instalar_dependencias.bat`: instalacion de dependencias en la computadora servidor.
- `respaldar_base.bat`: respaldo manual de la base local.
- `data/actividades.db`: base local que se creara automaticamente al abrir la app.

Primer usuario:

```text
admin / admin123
```

## Analisis MASTER ETIQUETAS

Archivo revisado: `C:\Users\GERARDOGONZALEZ\Downloads\MASTER ETIQUETAS (1).xlsx`.

Resultados principales:

- SKUs en hoja `ETIQUETAS`: 6,135.
- Con fecha en `FECHA DE REVISION DE INFORMACION ING`: 2,085.
- Sin fecha en `FECHA DE REVISION DE INFORMACION ING`: 4,050.
- Estatus `NOT REVIEWED YET`: 4,916.
- Promedio historico bruto: 7.75 SKU/dia.
- Promedio quitando dias con 100+ SKU: 6.05 SKU/dia.
- Mediana historica: 4 SKU/dia.
- Estandar piloto recomendado: 5 SKU/persona/dia = 84 min/SKU si se consideran 7 horas efectivas.

Archivos generados en `analysis/`:

- `reporte_master_etiquetas.md`.
- `criterio_estandares_iniciales.md`.
- `evaluacion_iso_y_mejoras.md`.
- `etiquetas_limpio.csv`.
- `skus_por_dia_revision_ing.csv`.
- `skus_por_semana_revision_ing.csv`.
- `skus_por_mes_revision_ing.csv`.
- `productividad_responsable_revision_ing.csv`.

## Prueba tecnica actual

Se creo una pagina temporal de prueba en `firewall-test/server.ps1`.

Resultado actual:

- IP local detectada: `192.168.1.78`.
- Puerto de prueba: `8501`.
- Servidor local iniciado correctamente.
- Prueba local `http://127.0.0.1:8501`: OK.
- Firewall de Windows bloquea conexiones entrantes por defecto.
- No se pudo crear regla de firewall desde Codex por falta de permisos de administrador.
- Prueba desde celular en la red: OK.
- Prueba desde otra computadora nueva con IP `192.168.1.85`: esta en la misma red que el servidor.
- Desde el servidor se detectaron conexiones entrantes desde `192.168.1.85` al puerto `8501`, por lo que la red/firewall si permiten llegar.
- Se ajusto el servidor temporal para evitar bloqueos con conexiones multiples del navegador.

## Siguiente prueba

Desde otra computadora o celular en la misma red Wi-Fi/oficina, abrir:

```text
http://192.168.1.78:8501
```

Si abre la pagina "Prueba OK", el modelo local funciona.

Si no abre, probablemente hace falta abrir el puerto TCP `8501` en el Firewall de Windows con permisos de administrador o apoyo de TI.
