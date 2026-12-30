# Tienda Departamental - Proyecto Final (Galerías Imdiviana)

App web hecha con Flet que combina **MongoDB** (catálogo, usuarios, pedidos) y **Oracle SQL** (inventario, ventas, vistas).

## Uso

```
python -m venv .venv
source .venv/bin/activate        # Windows: .venv\Scripts\activate
pip install -r requirements.txt
python app_tienda.py
```

## Credenciales (no incluidas)

Por seguridad, las credenciales reales **no están en este repositorio**. En `app_tienda.py`, dentro de `ConexionHibrida`, reemplaza:

- `mongodb+srv://<USUARIO>:<PASSWORD>@<CLUSTER>.mongodb.net/` por tu cadena de conexión de MongoDB Atlas.
- `<ORACLE_PASSWORD>` (y, si hace falta, `oracle_user` y `oracle_dsn`) por los datos de tu Oracle.

Si Oracle no conecta (o no está instalado `oracledb`), la app funciona en modo SQL simulado.

## Bases de datos

- `MONGO_FINAL.txt`: script `mongosh` que crea `usuarios`, `productos` y `pedidos`.
- `P_CODIGO_FINAL.txt`: script Oracle con tablas, triggers y vistas.
- `PF_Aplicacion.pdf`: diseño de referencia de la interfaz.

## Pruebas

`python tests/test_conexion.py` (las de conexión real requieren las credenciales anteriores).
`tests/app_tienda_original.py.txt` es la referencia que usa la prueba de integridad.
