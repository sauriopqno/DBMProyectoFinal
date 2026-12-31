# Tienda Departamental - Proyecto Final

Aplicación de tienda departamental hecha con **Flet** que integra dos modelos de datos:

- **MongoDB** para usuarios, productos y pedidos.
- **Oracle Database** para inventario, ventas y reportes SQL.

El proyecto incluye scripts de base de datos y una interfaz para recorrer el flujo de compra y consultar la información de ambas bases.

## Qué puedes explorar

- En [`MONGO_FINAL.txt`](./MONGO_FINAL.txt): creación y carga de colecciones MongoDB con documentos anidados y datos de muestra.
- En [`P_CODIGO_FINAL.txt`](./P_CODIGO_FINAL.txt): esquema Oracle con tablas, relaciones, triggers y vistas.
- En [`app_tienda.py`](./app_tienda.py): conexión desde Python, consultas SQL, registro de ventas y acceso a MongoDB.
- En [`PF_Aplicacion.pdf`](./PF_Aplicacion.pdf): referencia visual de la aplicación.

## Diagramas
### Oracle (SQL)
Modelo lógico:

![Modelo lógico SQL](docs/sql_modelo_logico.png)

Modelo físico normalizado:

![Modelo físico SQL](docs/sql_modelo_fisico.png)

Tablas históricas (auditoría):

![Tablas históricas SQL](docs/sql_tablas_historicas.png)

### MongoDB
Diagrama de colecciones y documentos (`usuarios`, `productos`, `pedidos`):

![Diagrama MongoDB](docs/mongo_diagrama.png)

## Requisitos

- Python 3.10 o posterior.
- Una instancia accesible de MongoDB (por ejemplo, MongoDB Atlas).
- Oracle Database para probar la integración SQL en vivo; la interfaz también dispone de datos SQL simulados.

## Instalación y ejecución

```bash
python -m venv .venv
```

Activa el entorno virtual:

```bash
# macOS/Linux
source .venv/bin/activate

# Windows PowerShell
.venv\Scripts\Activate.ps1
```

Instala dependencias e inicia la aplicación:

```bash
python -m pip install -r requirements.txt
python app_tienda.py
```

## Configuración de las bases de datos

Las credenciales no se incluyen en el repositorio. Actualmente, los valores de conexión se definen directamente en `ConexionHibrida` dentro de `app_tienda.py`; antes de ejecutar, reemplaza los marcadores de ejemplo con tus propios datos y no publiques credenciales reales:

- **MongoDB:** configura la URI `mongodb+srv://<USUARIO>:<PASSWORD>@<CLUSTER>.mongodb.net/`. Asegúrate de que tu usuario tenga permisos y que la red desde la que ejecutas esté autorizada en Atlas.
- **Oracle:** configura `oracle_user`, `oracle_pass` y `oracle_dsn` con el usuario, contraseña y dirección de tu instancia. Los valores actuales de ejemplo apuntan a Oracle XE en una red local de VirtualBox, por lo que no funcionarán fuera de ese entorno sin modificarlos.

Para preparar los datos:

1. Ejecuta `MONGO_FINAL.txt` con `mongosh` conectado a tu instancia. **El script elimina las colecciones `usuarios`, `productos` y `pedidos` antes de cargarlas**; úsalo solo en una base de pruebas o después de respaldar tus datos.
2. Ejecuta `P_CODIGO_FINAL.txt` desde el usuario/esquema de Oracle que utilizará la aplicación.
3. Inicia la aplicación y revisa la terminal: los mensajes indican si MongoDB y Oracle se conectaron.

## Modos de ejecución

- **MongoDB es necesario** para los datos de usuarios, catálogo y pedidos. Si la conexión falla, la aplicación informa el error, pero no ofrece un respaldo completo de MongoDB.
- **Oracle es opcional para recorrer la interfaz.** Si `oracledb` no está instalado o la conexión a Oracle falla, la aplicación usa datos SQL simulados para inventario y reportes. En ese caso no se están ejecutando consultas ni guardando ventas en Oracle.
- Para demostrar SQL en vivo, conecta Oracle y prepara el esquema con `P_CODIGO_FINAL.txt`; verifica en la interfaz que el estado SQL indique que está conectado.

## Pruebas

```bash
python tests/test_conexion.py
```

La suite incluye pruebas de conexión real a MongoDB y pruebas de interfaz; necesita una instancia MongoDB configurada con datos. Oracle puede estar conectado o usar el respaldo simulado. `tests/app_tienda_original.py.txt` conserva la versión de referencia utilizada por las pruebas de integridad.
