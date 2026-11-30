# Publicar el dashboard de Chile, paso a paso

No necesitas instalar Python. El dashboard está en inglés; esta guía es para configurar GitHub y Streamlit.

## 1. Crear el repositorio

1. Abre https://github.com/new con tu cuenta.
2. Escribe `chile-economic-dashboard` como nombre.
3. Selecciona **Public** y **Add a README file**.
4. Pulsa **Create repository**.

## 2. Subir los archivos

1. Extrae el ZIP que te entregué en una carpeta.
2. Dentro del repositorio, abre **Add file → Upload files**. En una ventana angosta, Add file puede aparecer como un botón **+**, junto a **Go to file**.
3. Arrastra el **contenido** de la carpeta extraída a la zona de carga. Incluye las carpetas `.github`, `.streamlit` y `tests`. No arrastres el ZIP ni la carpeta exterior completa.
4. Confirma con **Commit changes**. Reemplaza el README inicial si GitHub lo solicita.
5. Comprueba que `app.py`, `data_pipeline.py`, `requirements.txt` y `README.md` aparecen directamente al entrar al repositorio.
6. Comprueba que existe `.github/workflows/refresh.yml`. Es lo que activa la actualización automática. Si no se subió, selecciona **Add file → Create new file**, escribe ese nombre completo y pega el contenido de `refresh.yml` incluido en el ZIP. Guarda con **Commit changes**.

## 3. Guardar el token en GitHub de forma privada

Usa un token nuevo si el anterior apareció en una captura. No lo escribas en el chat ni dentro de un archivo del repositorio.

1. Dentro del repositorio abre **Settings**.
2. En la izquierda, busca **Secrets and variables → Actions**.
3. Pulsa **New repository secret**.
4. En **Name**, escribe exactamente `BCCH_API_TOKEN`.
5. En **Secret**, pega tu token privado del Banco Central.
6. Pulsa **Add secret**.

## 4. Descargar los primeros datos oficiales

1. Abre la pestaña **Actions** del repositorio.
2. Si GitHub te pide habilitar los workflows, acepta.
3. En la izquierda, selecciona **Refresh Chile data**.
4. Pulsa **Run workflow**, deja la rama **main** y confirma **Run workflow**.
5. Espera el resultado. Si termina en verde, vuelve a **Code**: debe aparecer una carpeta `data` con `latest.json` y `observations.csv`.
6. Si termina en rojo, abre el resultado y revisa el paso que falló. Puedes compartir el error, pero oculta cualquier credencial. La app identifica qué indicador no pudo actualizarse y conserva sus últimos datos válidos cuando existen.

## 5. Publicar en Streamlit

1. Abre https://share.streamlit.io/ e inicia sesión con GitHub.
2. Crea una app y elige **Deploy a public app from GitHub → Deploy now**. El nombre exacto del botón puede variar con el tamaño de la ventana.
3. Selecciona `Isadora-Maturana/chile-economic-dashboard`, rama `main`, archivo `app.py`.
4. En **Advanced settings**, elige **Python 3.12**.
5. En **Secrets**, escribe lo siguiente, ajustando el nombre si elegiste otro repositorio:

   ```toml
   GITHUB_REPOSITORY = "Isadora-Maturana/chile-economic-dashboard"
   ```

   Esto es la dirección del repositorio, no tu token. Para la configuración automática por GitHub no necesitas copiar el token también a Streamlit.
6. Pulsa **Deploy** y guarda el enlace terminado en `.streamlit.app`.

## 6. Comprobar el resultado

- Deben aparecer ocho tarjetas con cifras y fechas, y ocho gráficos, dos por fila.
- El período inicial es 2001. Algunas series comparables comienzan después y se indica en su explicación.
- El tipo de cambio se expresa como **pesos chilenos por un dólar estadounidense**.
- El cobre se expresa como **USD por libra**. Antes de octubre de 2012 es mensual; después es diario. Los segmentos se distinguen.
- El rendimiento a diez años es el de **subastas de bonos BTP del Tesoro**. Mira su fecha: no es una cotización diaria de mercado.
- Descarga el CSV. Para una fila de PIB o IMACEC, comprueba en una calculadora: `100 × (raw_value / year_ago_value − 1)`. Debe coincidir con `value`.
- Pulsa **Refresh data** para volver a consultar el archivo publicado. Una nueva descarga autenticada se inicia desde **Actions → Run workflow**. Si quieres que el botón descargue directamente del Banco Central, puedes añadir también `BCCH_API_TOKEN` a los Secrets privados de Streamlit.

## 7. Actualización cada mañana

El workflow está preparado para las **8:00 a.m. de America/Chicago**, incluyendo los cambios de horario de verano. Se activa al subirlo a la rama principal; el token válido es necesario para obtener datos. GitHub puede iniciar el trabajo con retraso, por lo que esta solución no garantiza ejecución al minuto exacto.

Cada intento usa observaciones fechadas hasta el día anterior. No todos los indicadores se publican diariamente: PIB es trimestral; inflación, IMACEC y desempleo tienen publicaciones mensuales. Cada tarjeta muestra su período real, sin rellenar fechas con cifras inventadas.

El Banco Central puede revisar cifras históricas y la API entrega la versión disponible en el momento de la consulta. El filtro de fechas no reconstruye exactamente qué datos eran públicos ayer.

El dashboard avisa si la última actualización está atrasada o si falló una serie. Revisa periódicamente Actions: GitHub puede desactivar los horarios en repositorios públicos inactivos. Renueva el token antes de su vencimiento y actualiza el secreto privado.

Si dejas la app abierta, consulta automáticamente si hay una nueva descarga publicada cada cinco minutos. Si Streamlit pone la app en reposo, tendrás que abrirla para despertarla; la descarga de GitHub sigue siendo independiente de las visitas.
