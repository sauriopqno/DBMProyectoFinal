"""
Pruebas del rediseño de app_tienda.py.

1. Integridad: la clase ConexionHibrida (lógica de conexión Oracle + MongoDB) debe ser
   idéntica, carácter por carácter, a la versión original guardada en
   tests/app_tienda_original.py.txt.
2. Conexión real: se instancia ConexionHibrida y se verifica MongoDB (ping + datos)
   y Oracle (conectado o en modo respaldo simulado).
3. Humo de la interfaz: se construye toda la UI con una página falsa y se navega
   por todas las vistas sin escribir nada en las bases de datos.

Ejecutar:  .venv/bin/python -m unittest tests.test_conexion -v
"""
import ast
import os
import sys
import unittest

RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, RAIZ)

import app_tienda  # noqa: E402

ORIGINAL = os.path.join(RAIZ, "tests", "app_tienda_original.py.txt")
ACTUAL = os.path.join(RAIZ, "app_tienda.py")


def _leer(ruta):
    with open(ruta, encoding="utf-8") as f:
        return f.read()


def _segmento(fuente, nombre_clase):
    arbol = ast.parse(fuente)
    for nodo in arbol.body:
        if isinstance(nodo, ast.ClassDef) and nodo.name == nombre_clase:
            return ast.get_source_segment(fuente, nodo)
    raise AssertionError(f"No se encontró la clase {nombre_clase}")


def _cabecera(fuente):
    """Todo lo previo a la clase (imports, detección de oracledb)."""
    lineas = fuente.splitlines()
    for i, l in enumerate(lineas):
        if l.startswith("class ConexionHibrida"):
            return "\n".join(lineas[:i]).rstrip()
    raise AssertionError("No se encontró ConexionHibrida")


class TestIntegridadCodigoConexion(unittest.TestCase):
    def test_clase_conexion_identica_al_original(self):
        orig = _segmento(_leer(ORIGINAL), "ConexionHibrida")
        act = _segmento(_leer(ACTUAL), "ConexionHibrida")
        self.assertEqual(orig, act, "La clase ConexionHibrida fue modificada")

    def test_cabecera_e_imports_identicos(self):
        self.assertEqual(_cabecera(_leer(ORIGINAL)), _cabecera(_leer(ACTUAL)))

    def test_credenciales_y_dsn_intactos(self):
        src = _leer(ACTUAL)
        for literal in (
            "mongodb+srv://<USUARIO>:<PASSWORD>@<CLUSTER>.mongodb.net/",
            'self.oracle_user = "Proyecto"',
            'self.oracle_pass = "<ORACLE_PASSWORD>"',
            'self.oracle_dsn = "192.168.56.1:1521/xe"',
            "serverSelectionTimeoutMS=5000",
        ):
            self.assertIn(literal, src)


class TestConexionReal(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.datos = app_tienda.ConexionHibrida()

    def test_mongodb_conectado(self):
        self.assertIsNotNone(self.datos.db, "MongoDB no conectó")
        self.assertIn(self.datos.db.name, ("proyectofinal", "proyectofinal;"))
        info = self.datos.mongo_client.server_info()
        self.assertIn("version", info)

    def test_mongodb_tiene_datos(self):
        self.assertGreater(self.datos.db.productos.count_documents({}), 0)
        self.assertGreater(self.datos.db.usuarios.count_documents({}), 0)

    def test_oracle_conectado_o_respaldo(self):
        if self.datos.oracle_conn is not None:
            self.assertTrue(self.datos.modo_sql.startswith("CONECTADO"))
            cur = self.datos.oracle_conn.cursor()
            cur.execute("SELECT 1 FROM dual")
            self.assertEqual(cur.fetchone()[0], 1)
            cur.close()
        else:
            self.assertTrue(self.datos.modo_sql.startswith("SIMULADO"))

    def test_consultas_sql_devuelven_estructura_esperada(self):
        info = self.datos.obtener_info_sql(1, 1)
        for k in ("depto", "tienda", "subdepto", "stock", "min"):
            self.assertIn(k, info)
        tickets, cierres = self.datos.consultar_vistas_oracle()
        self.assertGreater(len(tickets), 0)
        self.assertGreater(len(cierres), 0)
        self.assertEqual(len(tickets[0]), 8)
        self.assertEqual(len(cierres[0]), 6)


# ---------------------------------------------------------------------------
# Humo de interfaz (solo lectura)
# ---------------------------------------------------------------------------
class PaginaFalsa:
    def __init__(self):
        self.controls = []
        self.dialogos = []
        self.updates = 0

    def add(self, *c):
        self.controls.extend(c)

    def update(self):
        self.updates += 1

    def show_dialog(self, d):
        self.dialogos.append(d)

    def pop_dialog(self):
        if self.dialogos:
            self.dialogos.pop()


def recorrer(c):
    if c is None or isinstance(c, (str, int, float, bool)):
        return
    yield c
    for attr in ("content", "controls", "actions", "title", "cells", "rows", "columns", "label"):
        v = getattr(c, attr, None)
        if v is None:
            continue
        if isinstance(v, (list, tuple)):
            for x in v:
                yield from recorrer(x)
        else:
            yield from recorrer(v)


def textos(c):
    return [x.value for x in recorrer(c) if x.__class__.__name__ == "Text" and isinstance(x.value, str)]


def clic(pagina, etiqueta):
    """Dispara on_click del control más interno cuyo texto contiene `etiqueta`."""
    for x in recorrer(pagina):
        cb = getattr(x, "on_click", None)
        if cb is None:
            continue
        contenido = getattr(x, "content", None)
        if isinstance(contenido, str):
            ok = etiqueta in contenido
        else:
            ok = any(etiqueta in t for t in textos(contenido)) if contenido is not None else False
        if ok:
            cb(None)
            return True
    return False


class TestInterfazHumo(unittest.TestCase):
    def _sesion(self, rol):
        p = PaginaFalsa()
        app_tienda.main(p)
        self.assertTrue(any("Qué gusto volver a verte." in t for t in textos(p.controls[0])))
        self.assertTrue(clic(p, "Administrador" if rol == "administrador" else "Cliente"))
        self.assertTrue(clic(p, "Ingresar"), "No se encontró el botón Ingresar")
        return p

    def test_cliente_navega_por_todas_las_vistas(self):
        p = self._sesion("cliente")
        visibles = textos(p.controls[0])
        self.assertIn("Elegidos para ti", visibles)
        for etiqueta, esperado in (
            ("Mi carrito", "Mi carrito"),
            ("Pedidos y rastreo", "Seguimiento"),
            ("Vistas Oracle SQL", "Reportes en vivo"),
            ("Catálogo híbrido", "Elegidos para ti"),
        ):
            self.assertTrue(clic(p, etiqueta), etiqueta)
            self.assertIn(esperado.upper() if esperado == "Seguimiento" else esperado, textos(p.controls[0]) + [t.upper() for t in textos(p.controls[0])])

    def test_admin_ve_panel_logistico(self):
        p = self._sesion("administrador")
        self.assertTrue(clic(p, "Control logístico"))
        self.assertIn("Control logístico de envíos", textos(p.controls[0]))


if __name__ == "__main__":
    unittest.main(verbosity=2)
