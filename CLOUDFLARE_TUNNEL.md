# Publicar con Cloudflare Tunnel

Objetivo: que el dominio apunte a la app Streamlit que corre en esta computadora, sin abrir puertos del router y sin instalar nada en las computadoras de los usuarios.

## Requisitos

- El dominio debe estar agregado en Cloudflare.
- Los nameservers del dominio deben apuntar a Cloudflare.
- La app debe estar corriendo localmente en `http://127.0.0.1:8501`.
- `cloudflared.exe` debe estar instalado o descargado en esta computadora.

## Ruta recomendada: tunnel desde el Dashboard

1. Entra a Cloudflare.
2. Abre `Zero Trust`.
3. Ve a `Networks` > `Tunnels`.
4. Crea un tunnel nuevo.
5. Elige `Cloudflared`.
6. Nombre sugerido: `control-actividades`.
7. En conector, elige `Windows`.
8. Cloudflare mostrara un comando con un token. No lo pegues en GitHub ni lo guardes en archivos.
9. Corre el comando en PowerShell en la computadora donde vive la app.
10. En `Public Hostname`, agrega:
    - Subdomain: `actividades` o el nombre que decidas.
    - Domain: tu dominio.
    - Service type: `HTTP`.
    - URL: `localhost:8501`.
11. Guarda.

La URL final quedara parecida a:

```text
https://actividades.tudominio.com
```

## Seguridad recomendada

Antes de compartir la liga:

1. Cambia la contrasena del usuario `admin`.
2. Crea usuarios individuales para cada persona.
3. Activa Cloudflare Access para proteger el subdominio por correo.
4. Autoriza solo los correos de jefes/usuarios que deban entrar.

Cloudflare Access agrega una capa antes de la app: aunque alguien conozca la liga, primero tiene que pasar la validacion de Cloudflare.

## Limitaciones

- La computadora servidor debe estar encendida.
- La app Streamlit debe estar corriendo.
- El tunnel debe estar corriendo.
- SQLite sigue viviendo localmente en `data/actividades.db`.
- Para alta disponibilidad real, la siguiente etapa es mover la base a Postgres en la nube.
