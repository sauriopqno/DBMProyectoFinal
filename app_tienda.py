## Juan Diego Cárdenas Yanajara
## Imanol Elizondo Perucich
## Víctor Javier García Chavarría
## Magaly Anahis Valero Galván
## Proyecto Final - Tienda Departamental

import flet as ft
from pymongo import MongoClient
from datetime import datetime, timezone

try:
    import oracledb
    ORACLE_DISPONIBLE = True
except ImportError:
    ORACLE_DISPONIBLE = False


class ConexionHibrida:
    def __init__(self):
        # 1. Conexión a MongoDB Atlas (NoSQL)
        try:
            self.mongo_client = MongoClient(
                "mongodb+srv://<USUARIO>:<PASSWORD>@<CLUSTER>.mongodb.net/",
                serverSelectionTimeoutMS=5000
            )
            # Detecta automáticamente si la base tiene ';' al final o no
            nombres_bases = self.mongo_client.list_database_names()
            if "proyectofinal;" in nombres_bases:
                self.db = self.mongo_client["proyectofinal;"]
            else:
                self.db = self.mongo_client["proyectofinal"]
            self.mongo_client.server_info()
            print(f"[OK] MongoDB Conectado -> Base: {self.db.name}")
        except Exception as e:
            print(f"[ERROR] MongoDB: {e}")
            self.db = None

        # 2. Conexión a Oracle (SQL) en VirtualBox
        self.oracle_user = "Proyecto"
        self.oracle_pass = "<ORACLE_PASSWORD>"
        self.oracle_dsn = "192.168.56.1:1521/xe"
        self.oracle_conn = None
        self.modo_sql = "SIMULADO (Respaldo)"
        self.conectar_oracle()

        self.respaldo_sql = {
            1: {"depto": "Electrónica", "tienda": "Galerías Centro CDMX", "subdepto": "Electrónica Centro", "stock": 50, "min": 10},
            2: {"depto": "Línea Blanca", "tienda": "Galerías Poniente GDL", "subdepto": "Línea Blanca Poniente", "stock": 80, "min": 15},
            3: {"depto": "Ropa y Calzado", "tienda": "Galerías Norte MTY", "subdepto": "Ropa y Calzado Norte", "stock": 120, "min": 20},
            4: {"depto": "Alimentos y Bebidas", "tienda": "Galerías Oriente PUE", "subdepto": "Alimentos Oriente", "stock": 40, "min": 5},
            5: {"depto": "Deportes", "tienda": "Galerías Sur MID", "subdepto": "Deportes Sur", "stock": 95, "min": 15}
        }
        self.descuentos = [
            "1 - Buen Fin (15%)",
            "2 - Navidad (20%)",
            "3 - Verano (10%)",
            "4 - Hot Sale (25%)",
            "5 - Aniversario (30%)"
        ]
        self.metodos_pago = [
            "1 - Efectivo",
            "2 - Tarjeta de Débito",
            "3 - Tarjeta de Crédito",
            "4 - Transferencia SPEI",
            "5 - Tarjeta de Lealtad"
        ]
        self.sucursales = [
            "1 - Galerías Centro CDMX",
            "2 - Galerías Poniente GDL",
            "3 - Galerías Norte MTY",
            "4 - Galerías Oriente PUE",
            "5 - Galerías Sur MID"
        ]

    def conectar_oracle(self):
        if not ORACLE_DISPONIBLE:
            return
        try:
            self.oracle_conn = oracledb.connect(
                user=self.oracle_user,
                password=self.oracle_pass,
                dsn=self.oracle_dsn
            )
            self.modo_sql = "CONECTADO (192.168.56.1)"
            print("[OK] Oracle Conectado")
        except Exception as e:
            print(f"[Aviso] Oracle usando respaldo: {e}")

    def obtener_info_sql(self, id_prod, cve_depto):
        if self.oracle_conn:
            try:
                cur = self.oracle_conn.cursor()
                cur.execute("""
                    SELECT d.nombre_departamento, t.nombre_tienda, td.nombre_depto, i.stock_actual, i.stock_minimo
                    FROM pf_inv_tienda i
                    JOIN pf_tienda t ON i.cve_tienda = t.cve_tienda
                    JOIN pf_tienda_depto td ON t.cve_tienda = td.cve_tienda
                    JOIN pf_depto d ON td.cve_depto = d.cve_depto
                    WHERE i.cve_articulo = :1 AND d.cve_depto = :2
                """, [str(id_prod), int(cve_depto)])
                row = cur.fetchone()
                cur.close()
                if row:
                    return {"depto": row[0], "tienda": row[1], "subdepto": row[2], "stock": row[3], "min": row[4]}
            except Exception as e:
                print(f"Aviso consulta SQL producto: {e}")
        return self.respaldo_sql.get(int(id_prod), {"depto": "General", "tienda": "Galerías Centro CDMX", "subdepto": "General", "stock": 50, "min": 10})

    def registrar_venta(self, cve_cliente, cve_desc, cve_pago, articulos):
        if self.oracle_conn:
            try:
                cur = self.oracle_conn.cursor()
                out_id = cur.var(int)
                cur.execute("""
                    INSERT INTO pf_venta (fecha_venta, cve_cliente, cve_empleado, cve_caja, cve_estatus, cve_descuento)
                    VALUES (SYSDATE, :1, 1, 1, 1, :2) RETURNING cve_venta INTO :3
                """, [cve_cliente, cve_desc, out_id])
                raw_id = out_id.getvalue()
                v_id = int(raw_id[0]) if isinstance(raw_id, list) else int(raw_id)

                cur.execute("INSERT INTO pf_vent_met (cve_venta, cve_metodo_pago) VALUES (:1, :2)", [v_id, cve_pago])
                for art in articulos:
                    cur.execute(
                        "INSERT INTO pf_vent_art (cve_articulo, cve_venta, cantidad, precio_vendido) VALUES (:1, :2, :3, :4)",
                        [str(art["producto_id"]), v_id, int(art["cantidad"]), float(art["precio_unitario"])]
                    )
                    cur.execute(
                        "UPDATE pf_inv_tienda SET stock_actual = stock_actual - :1 WHERE cve_articulo = :2 AND stock_actual > :1",
                        [int(art["cantidad"]), str(art["producto_id"])]
                    )
                self.oracle_conn.commit()
                cur.close()
                return v_id
            except Exception as e:
                print(f"Aviso transacción SQL: {e}")

        for art in articulos:
            pid = int(art["producto_id"])
            if pid in self.respaldo_sql:
                self.respaldo_sql[pid]["stock"] = max(1, self.respaldo_sql[pid]["stock"] - int(art["cantidad"]))
        return self.db.pedidos.count_documents({}) + 1

    def consultar_vistas_oracle(self):
        if self.oracle_conn:
            try:
                cur = self.oracle_conn.cursor()
                cur.execute("SELECT cve_venta, TO_CHAR(fecha_venta, 'YYYY-MM-DD'), nombre_cliente, apellido_cliente, estatus, id_producto_nosql, cantidad, precio_vendido FROM Ticket ORDER BY cve_venta DESC")
                tickets = cur.fetchall()
                cur.execute("SELECT cve_turno_caja, cve_caja, nombre_tienda, cajero, TO_CHAR(fecha_inicio_turno, 'YYYY-MM-DD HH24:MI'), monto_inicial_efectivo FROM Cierre_Caja ORDER BY cve_turno_caja")
                cierres = cur.fetchall()
                cur.close()
                if tickets or cierres:
                    return tickets, cierres
            except Exception as e:
                print(f"Aviso vistas SQL: {e}")

        tickets = [
            (1, "2026-10-15", "Carlos", "Gómez", "Completada", "1", 2, 650.0),
            (2, "2026-10-18", "María", "López", "Completada", "2", 1, 1500.0),
            (3, "2026-10-20", "Juan", "Pérez", "Completada", "3", 3, 200.0),
            (4, "2026-10-22", "Ana", "García", "Completada", "4", 5, 110.0),
            (5, "2026-10-25", "Luis", "Ramírez", "Completada", "5", 1, 14500.0),
        ]
        cierres = [
            (1, 1, "Galerías Centro CDMX", "Carlos", "2026-10-01 08:00", 2500.0),
            (2, 2, "Galerías Poniente GDL", "María", "2026-10-01 08:00", 3000.0),
            (3, 3, "Galerías Norte MTY", "Juan", "2026-10-01 08:00", 2000.0),
            (4, 4, "Galerías Oriente PUE", "Ana", "2026-10-01 08:00", 3500.0),
            (5, 5, "Galerías Sur MID", "Luis", "2026-10-01 08:00", 2800.0),
        ]
        return tickets, cierres




# =====================================================================
#  SISTEMA DE DISEÑO · Galerías Imdiviana (basado en PF_Aplicacion.pdf)
#  Solo capa visual. La clase ConexionHibrida de arriba NO se modifica.
# =====================================================================
C_BG = "#EEF6F1"
C_SURFACE = "#FFFFFF"
C_PRIMARY = "#0B7A55"
C_PRIMARY_DARK = "#0F3D2E"
C_PRIMARY_DEEP = "#06402B"
C_SOFT = "#DCEEE3"
C_BORDER = "#D5E6DB"
C_TEXT = "#0F3D2E"
C_MUTED = "#5F7A6E"
C_WARN = "#B45309"
C_WARN_BG = "#FEF3C7"
C_DANGER = "#C0392B"

PORTADAS = [
    ("#D5EBDD", "#A8D2BC"),
    ("#DDEBE6", "#B3D3C9"),
    ("#E3EEDC", "#BCD7B0"),
    ("#D8E8EE", "#AFCFDA"),
    ("#E8EBDA", "#C9D2A6"),
]


def sombra():
    return ft.BoxShadow(
        blur_radius=24,
        color=ft.Colors.with_opacity(0.07, C_PRIMARY_DARK),
        offset=ft.Offset(0, 6),
    )


def tarjeta(content, padding=20, radius=20, **kw):
    return ft.Container(
        content=content, padding=padding, bgcolor=C_SURFACE, border_radius=radius,
        border=ft.Border.all(1, C_BORDER), shadow=sombra(), **kw
    )


def texto(valor, size=14, color=C_TEXT, weight=None, **kw):
    return ft.Text(valor, size=size, color=color, weight=weight, **kw)


def eyebrow(valor, color=C_PRIMARY):
    return ft.Text(
        valor.upper(), size=11, color=color, weight=ft.FontWeight.W_700,
        style=ft.TextStyle(letter_spacing=1.6)
    )


def pastilla(valor, fg=C_PRIMARY, bg=C_SOFT, icon=None, size=11):
    fila = []
    if icon:
        fila.append(ft.Icon(icon, size=size + 3, color=fg))
    fila.append(ft.Text(valor, size=size, color=fg, weight=ft.FontWeight.W_600))
    return ft.Container(
        content=ft.Row(fila, spacing=5, tight=True),
        bgcolor=bg, border_radius=20, padding=ft.Padding.symmetric(horizontal=10, vertical=5)
    )


def boton_primario(label, icon=None, on_click=None, width=None, height=48):
    return ft.Button(
        content=label, icon=icon, on_click=on_click, width=width, height=height,
        style=ft.ButtonStyle(
            bgcolor=C_PRIMARY, color="#FFFFFF", icon_color="#FFFFFF",
            shape=ft.RoundedRectangleBorder(radius=14),
            padding=ft.Padding.symmetric(horizontal=22, vertical=12),
            text_style=ft.TextStyle(size=14, weight=ft.FontWeight.W_700),
            elevation=0,
        ),
    )


def boton_contorno(label, icon=None, on_click=None, width=None, height=44):
    return ft.Button(
        content=label, icon=icon, on_click=on_click, width=width, height=height,
        style=ft.ButtonStyle(
            bgcolor=C_SURFACE, color=C_PRIMARY, icon_color=C_PRIMARY,
            side=ft.BorderSide(1.5, C_PRIMARY),
            shape=ft.RoundedRectangleBorder(radius=14),
            padding=ft.Padding.symmetric(horizontal=18, vertical=10),
            text_style=ft.TextStyle(size=13, weight=ft.FontWeight.W_700),
            elevation=0,
        ),
    )


def campo(label, **kw):
    return ft.TextField(
        label=label, border_radius=14, border_color=C_BORDER, focused_border_color=C_PRIMARY,
        bgcolor=C_SURFACE, filled=True, color=C_TEXT,
        label_style=ft.TextStyle(color=C_MUTED, size=13),
        content_padding=ft.Padding.symmetric(horizontal=16, vertical=14), **kw
    )


def selector(label, opciones, valor=None, **kw):
    return ft.Dropdown(
        label=label, value=valor, border_radius=14, border_color=C_BORDER,
        focused_border_color=C_PRIMARY, bgcolor=C_SURFACE, filled=True, color=C_TEXT,
        label_style=ft.TextStyle(color=C_MUTED, size=13),
        options=[ft.DropdownOption(o) for o in opciones], **kw
    )


def icono_depto(nombre):
    n = (nombre or "").lower()
    if "electr" in n:
        return ft.Icons.TV_OUTLINED
    if "blanca" in n:
        return ft.Icons.KITCHEN_OUTLINED
    if "ropa" in n or "calzado" in n:
        return ft.Icons.CHECKROOM_OUTLINED
    if "aliment" in n or "bebida" in n:
        return ft.Icons.BAKERY_DINING_OUTLINED
    if "deport" in n:
        return ft.Icons.SPORTS_SOCCER_OUTLINED
    return ft.Icons.STOREFRONT_OUTLINED


def iniciales(nombre):
    partes = [p for p in (nombre or "").split() if p]
    if not partes:
        return "?"
    if len(partes) == 1:
        return partes[0][:2].upper()
    return (partes[0][0] + partes[1][0]).upper()


def logo(color_texto=C_PRIMARY_DARK, size=22):
    return ft.Row([
        ft.Container(
            width=size * 1.9, height=size * 1.9, bgcolor=C_PRIMARY, border_radius=size * 0.6,
            alignment=ft.Alignment(0, 0),
            content=ft.Icon(ft.Icons.DOOR_SLIDING_OUTLINED, color="#FFFFFF", size=size * 1.1)
        ),
        ft.Column([
            ft.Text("GALERÍAS", size=9, color=C_MUTED if color_texto == C_PRIMARY_DARK else "#CFE8DA",
                    weight=ft.FontWeight.W_600, style=ft.TextStyle(letter_spacing=2.2)),
            ft.Text("Imdiviana", size=size, color=color_texto, weight=ft.FontWeight.W_800),
        ], spacing=0, tight=True)
    ], spacing=12, tight=True)


def encabezado(etiqueta, titulo, subtitulo=None):
    col = [eyebrow(etiqueta), ft.Text(titulo, size=30, color=C_TEXT, weight=ft.FontWeight.W_800)]
    if subtitulo:
        col.append(ft.Text(subtitulo, size=14, color=C_MUTED))
    return ft.Column(col, spacing=4)


def main(page: ft.Page):
    page.title = "Galerías Imdiviana | Oracle SQL + MongoDB"
    page.theme_mode = ft.ThemeMode.LIGHT
    page.theme = ft.Theme(color_scheme_seed=C_PRIMARY, use_material3=True)
    page.padding = 0
    page.bgcolor = C_BG

    datos = ConexionHibrida()
    if datos.db is None:
        page.add(ft.Container(
            expand=True, alignment=ft.Alignment(0, 0),
            content=tarjeta(ft.Column([
                ft.Icon(ft.Icons.CLOUD_OFF_OUTLINED, color=C_DANGER, size=44),
                ft.Text("No se pudo conectar a MongoDB Atlas", color=C_DANGER, size=22, weight=ft.FontWeight.W_800),
                ft.Text("Revisa tu conexión a internet y que tu IP esté permitida en Atlas.", color=C_MUTED, size=14),
            ], horizontal_alignment=ft.CrossAxisAlignment.CENTER, spacing=10), padding=40)
        ))
        return

    usuario_actual = {}

    # ---------- Banner de estado (notificaciones dentro de la interfaz) ----------
    lbl_banner = ft.Text("", color="#FFFFFF", weight=ft.FontWeight.W_600, size=14, expand=True)
    status_banner = ft.Container(
        visible=False, bgcolor=C_PRIMARY, padding=ft.Padding.symmetric(horizontal=16, vertical=12),
        border_radius=14,
        content=ft.Row([
            ft.Icon(ft.Icons.CHECK_CIRCLE_OUTLINE, color="#FFFFFF", size=20),
            lbl_banner,
            ft.IconButton(
                icon=ft.Icons.CLOSE, icon_color="#FFFFFF", icon_size=18,
                on_click=lambda e: ocultar_banner()
            ),
        ], spacing=10, vertical_alignment=ft.CrossAxisAlignment.CENTER)
    )

    def ocultar_banner():
        status_banner.visible = False
        page.update()

    def mostrar_alerta(mensaje, color=C_PRIMARY):
        status_banner.bgcolor = color
        lbl_banner.value = mensaje
        status_banner.visible = True
        page.update()

    main_content = ft.Column(expand=True, scroll=ft.ScrollMode.AUTO, spacing=22)
    main_wrapper = ft.Container(
        expand=True,
        padding=ft.Padding.symmetric(horizontal=36, vertical=28),
        content=ft.Column([status_banner, main_content], expand=True, spacing=14)
    )

    # ---------- Sidebar: etiquetas del usuario ----------
    lbl_user_info = ft.Text("", size=15, weight=ft.FontWeight.W_700, color=C_TEXT)
    lbl_user_sub = ft.Text("", size=11, color=C_MUTED)
    lbl_user_lealtad = ft.Text("", size=12, color="#FFFFFF", weight=ft.FontWeight.W_700)
    lbl_lealtad_tarjeta = ft.Text("", size=11, color="#CFE8DA")
    lbl_avatar = ft.Text("", size=14, color=C_PRIMARY, weight=ft.FontWeight.W_800)
    lbl_carrito_count = ft.Text("0", size=11, color="#FFFFFF", weight=ft.FontWeight.W_700)
    badge_carrito = ft.Container(
        content=lbl_carrito_count, bgcolor=C_PRIMARY, border_radius=20, visible=False,
        padding=ft.Padding.symmetric(horizontal=8, vertical=2)
    )
    tarjeta_lealtad = ft.Container(
        padding=16, border_radius=16,
        gradient=ft.LinearGradient(begin=ft.Alignment(-1, -1), end=ft.Alignment(1, 1),
                                   colors=[C_PRIMARY_DEEP, "#1F9468"]),
        content=ft.Column([
            ft.Row([
                ft.Text("PROGRAMA", size=9, color="#CFE8DA", weight=ft.FontWeight.W_600,
                        style=ft.TextStyle(letter_spacing=1.6)),
                ft.Icon(ft.Icons.AUTO_AWESOME, color="#FFFFFF", size=14),
            ], alignment=ft.MainAxisAlignment.SPACE_BETWEEN),
            lbl_user_lealtad,
            lbl_lealtad_tarjeta,
        ], spacing=4)
    )

    def recargar_usuario():
        nonlocal usuario_actual
        usuario_actual = datos.db.usuarios.find_one({"_id": usuario_actual["_id"]})
        lbl_user_info.value = usuario_actual.get("nombre_display", "")
        lbl_avatar.value = iniciales(usuario_actual.get("nombre_display", ""))
        rol = usuario_actual.get("rol", "cliente").upper()
        tipo = usuario_actual.get("tipo_cliente", usuario_actual.get("cargo", "")).upper()
        cve_sql = usuario_actual.get("cve_cliente_sql", "N/A")
        lbl_user_sub.value = f"{rol} ({tipo}) | SQL ID: #{cve_sql}"

        if "programa_lealtad" in usuario_actual:
            l = usuario_actual["programa_lealtad"]
            lbl_user_lealtad.value = f"Nivel {l['nivel']} • {l['puntos']} pts"
            lbl_lealtad_tarjeta.value = f"Tarjeta #{l['tarjeta']}"
        else:
            lbl_user_lealtad.value = "Rol Administrativo"
            lbl_lealtad_tarjeta.value = "Acceso de gerencia"

        total_art = usuario_actual.get("carrito", {}).get("total_articulos", 0)
        lbl_carrito_count.value = str(total_art)
        badge_carrito.visible = total_art > 0
        es_admin = (usuario_actual.get("rol") == "administrador")
        nav["admin"][0].visible = es_admin

    # ---------- Navegación lateral ----------
    nav = {}

    def nav_item(clave, icono, etiqueta, accion, extra=None, visible=True):
        ic = ft.Icon(icono, size=20, color=C_MUTED)
        tx = ft.Text(etiqueta, size=14, color=C_MUTED, weight=ft.FontWeight.W_600, expand=True)
        fila = [ic, tx] + ([extra] if extra else [])
        cont = ft.Container(
            content=ft.Row(fila, spacing=12, vertical_alignment=ft.CrossAxisAlignment.CENTER),
            padding=ft.Padding.symmetric(horizontal=14, vertical=12), border_radius=14,
            on_click=accion, ink=True, visible=visible
        )
        nav[clave] = (cont, ic, tx)
        return cont

    def marcar_nav(clave):
        for k, (cont, ic, tx) in nav.items():
            activo = (k == clave)
            cont.bgcolor = C_SOFT if activo else None
            ic.color = C_PRIMARY if activo else C_MUTED
            tx.color = C_PRIMARY if activo else C_MUTED
            tx.weight = ft.FontWeight.W_800 if activo else ft.FontWeight.W_600

    # ==================== VISTA 1: CATÁLOGO + RESEÑAS ====================
    def vista_catalogo(e=None):
        status_banner.visible = False
        marcar_nav("catalogo")
        main_content.controls.clear()

        productos = list(datos.db.productos.find({}))
        infos = {p["_id"]: datos.obtener_info_sql(p["_id"], p["departamento_sql"]) for p in productos}
        categorias = ["Todos"] + sorted({i["depto"] for i in infos.values()})
        filtro = {"cat": "Todos", "q": ""}
        tarjetas = []  # (card, depto, texto_busqueda)
        chips = {}

        def aplicar_filtro():
            q = filtro["q"].strip().lower()
            visibles = 0
            for card, depto, hay in tarjetas:
                ok = (filtro["cat"] == "Todos" or filtro["cat"] == depto) and (not q or q in hay)
                card.visible = ok
                visibles += 1 if ok else 0
            lbl_vacio.visible = (visibles == 0)
            lbl_total.value = f"{visibles} artículos"
            for nombre, chip in chips.items():
                activo = (nombre == filtro["cat"])
                chip.bgcolor = C_PRIMARY if activo else C_SURFACE
                chip.content.color = "#FFFFFF" if activo else C_TEXT
            page.update()

        def elegir_categoria(nombre):
            filtro["cat"] = nombre
            aplicar_filtro()

        def buscar(e):
            filtro["q"] = e.control.value or ""
            aplicar_filtro()

        lbl_total = ft.Text("", size=13, color=C_MUTED)
        lbl_vacio = ft.Text("No encontramos artículos con ese filtro.", color=C_MUTED, size=14, visible=False)

        for nombre in categorias:
            chips[nombre] = ft.Container(
                content=ft.Text(nombre, size=13, weight=ft.FontWeight.W_600, color=C_TEXT),
                padding=ft.Padding.symmetric(horizontal=16, vertical=8), border_radius=20,
                bgcolor=C_SURFACE, border=ft.Border.all(1, C_BORDER), ink=True,
                on_click=lambda e, n=nombre: elegir_categoria(n)
            )

        buscador = ft.TextField(
            hint_text="¿Qué estás buscando hoy?", prefix_icon=ft.Icons.SEARCH, border_radius=16,
            border_color=C_BORDER, focused_border_color=C_PRIMARY, bgcolor=C_SURFACE, filled=True,
            color=C_TEXT, on_change=buscar, content_padding=ft.Padding.symmetric(horizontal=16, vertical=14)
        )

        banner_puntos = ft.Container(
            padding=ft.Padding.symmetric(horizontal=22, vertical=18), border_radius=18, bgcolor=C_SOFT,
            border=ft.Border.all(1, C_BORDER),
            content=ft.Row([
                ft.Icon(ft.Icons.AUTO_AWESOME, color=C_PRIMARY, size=26),
                ft.Column([
                    ft.Text("Cada compra te da más.", size=16, weight=ft.FontWeight.W_800, color=C_TEXT),
                    ft.Text("Acumula puntos con tu tarjeta VIP: 1 punto por cada $20 MXN.", size=13, color=C_MUTED),
                ], spacing=2, expand=True),
                ft.Icon(ft.Icons.NORTH_EAST, color=C_PRIMARY, size=20),
            ], spacing=16, vertical_alignment=ft.CrossAxisAlignment.CENTER)
        )

        main_content.controls.append(encabezado(
            "Catálogo híbrido", "Elegidos para ti",
            "Productos desde MongoDB con inventario en vivo de Oracle (PF_INV_TIENDA)."
        ))
        main_content.controls.append(buscador)
        main_content.controls.append(ft.Row(list(chips.values()), wrap=True, spacing=10, run_spacing=10))
        main_content.controls.append(banner_puntos)
        main_content.controls.append(ft.Row([
            ft.Text("Productos", size=20, weight=ft.FontWeight.W_800, color=C_TEXT), lbl_total
        ], alignment=ft.MainAxisAlignment.SPACE_BETWEEN))

        rejilla = ft.Row(wrap=True, spacing=20, run_spacing=20)

        def abrir_detalle(prod, info_sql):
            calif = prod.get("calificaciones", {})
            resenas = calif.get("resenas", [])
            specs = prod.get("especificaciones", {})

            resenas_col = ft.Column(spacing=8)
            if not resenas:
                resenas_col.controls.append(ft.Text("Aún no hay reseñas. Sé el primero en opinar.", size=13, color=C_MUTED))
            for r in resenas[-4:][::-1]:
                resenas_col.controls.append(ft.Container(
                    padding=12, bgcolor=C_BG, border_radius=12,
                    content=ft.Column([
                        ft.Row([
                            ft.Text(r["nombre_usuario"], size=13, weight=ft.FontWeight.W_700, color=C_TEXT),
                            ft.Text(f"★ {r['puntuacion']}", size=12, color=C_WARN, weight=ft.FontWeight.W_700),
                        ], alignment=ft.MainAxisAlignment.SPACE_BETWEEN),
                        ft.Text(f"\"{r['comentario']}\"", size=13, color=C_MUTED),
                    ], spacing=3)
                ))

            input_resena = ft.TextField(
                hint_text="Escribe una nueva reseña...", expand=True, border_radius=14,
                border_color=C_BORDER, focused_border_color=C_PRIMARY, bgcolor=C_SURFACE, filled=True,
                color=C_TEXT, text_size=13, content_padding=ft.Padding.symmetric(horizontal=14, vertical=12)
            )

            def enviar_resena(e, p=prod, inp=input_resena):
                texto_r = (inp.value or "").strip()
                if not texto_r:
                    return
                nueva = {
                    "usuario_id": usuario_actual["_id"],
                    "nombre_usuario": usuario_actual["nombre_display"],
                    "puntuacion": 5.0,
                    "comentario": texto_r,
                    "fecha": datetime.now(timezone.utc)
                }
                lista_res = p.get("calificaciones", {}).get("resenas", []) + [nueva]
                prom = round(sum(x["puntuacion"] for x in lista_res) / len(lista_res), 1)
                datos.db.productos.update_one(
                    {"_id": p["_id"]},
                    {"$push": {"calificaciones.resenas": nueva}, "$set": {"calificaciones.total_opiniones": len(lista_res), "calificaciones.promedio": prom}}
                )
                page.pop_dialog()
                vista_catalogo()
                mostrar_alerta(f"Reseña agregada en MongoDB para {p['nombre']}")

            specs_wrap = ft.Row(
                [pastilla(f"{k.replace('_', ' ').title()}: {v}", fg=C_TEXT, bg=C_BG) for k, v in specs.items()],
                wrap=True, spacing=8, run_spacing=8
            )

            contenido = ft.Column([
                ft.Text(prod["descripcion"], size=14, color=C_MUTED),
                eyebrow("Atributos (MongoDB)"),
                specs_wrap,
                eyebrow("Disponibilidad (Oracle SQL)"),
                ft.Container(
                    padding=14, bgcolor=C_SOFT, border_radius=14,
                    content=ft.Text(
                        f"cve_articulo '{prod['_id']}' • {info_sql['tienda']} ({info_sql['subdepto']}) • "
                        f"Stock actual: {info_sql['stock']} uds. (mín. {info_sql['min']})",
                        size=13, color=C_TEXT, weight=ft.FontWeight.W_600
                    )
                ),
                eyebrow(f"Opiniones · ★ {calif.get('promedio', 0)} ({calif.get('total_opiniones', 0)})"),
                resenas_col,
                ft.Row([input_resena, boton_primario("Publicar ★5", on_click=enviar_resena, height=44)], spacing=10),
            ], spacing=12, tight=True, scroll=ft.ScrollMode.AUTO, width=560)

            page.show_dialog(ft.AlertDialog(
                modal=False, bgcolor=C_SURFACE, shape=ft.RoundedRectangleBorder(radius=22),
                title=ft.Column([
                    eyebrow(f"{prod.get('marca', '')} · {prod['sku']}"),
                    ft.Text(prod["nombre"], size=22, weight=ft.FontWeight.W_800, color=C_TEXT),
                ], spacing=2, tight=True),
                content=contenido,
                actions=[ft.TextButton("Cerrar", on_click=lambda e: page.pop_dialog())],
            ))

        for idx, prod in enumerate(productos):
            info_sql = infos[prod["_id"]]
            calif = prod.get("calificaciones", {})
            stock_bajo = info_sql["stock"] <= info_sql["min"]
            c1, c2 = PORTADAS[idx % len(PORTADAS)]

            portada = ft.Stack([
                ft.Container(
                    height=150, gradient=ft.LinearGradient(begin=ft.Alignment(-1, -1), end=ft.Alignment(1, 1), colors=[c1, c2]),
                    alignment=ft.Alignment(0, 0),
                    content=ft.Icon(icono_depto(info_sql["depto"]), size=64, color=ft.Colors.with_opacity(0.55, C_PRIMARY_DARK))
                ),
                ft.Container(left=12, top=12, content=pastilla(info_sql["depto"], fg=C_PRIMARY_DARK, bg=ft.Colors.with_opacity(0.8, "#FFFFFF"))),
                ft.Container(right=12, top=12, content=pastilla(f"★ {calif.get('promedio', 0)}", fg=C_WARN, bg=ft.Colors.with_opacity(0.85, "#FFFFFF"))),
            ], height=150)

            cuerpo = ft.Container(
                padding=16,
                content=ft.Column([
                    ft.Text((prod.get("marca") or "").upper(), size=10, color=C_MUTED, weight=ft.FontWeight.W_600,
                            style=ft.TextStyle(letter_spacing=1.4)),
                    ft.Text(prod["nombre"], size=16, weight=ft.FontWeight.W_700, color=C_TEXT, max_lines=2,
                            overflow=ft.TextOverflow.ELLIPSIS),
                    ft.Row([
                        ft.Text(f"${prod['precio_actual']:,.2f}", size=22, weight=ft.FontWeight.W_800, color=C_PRIMARY),
                        ft.IconButton(
                            icon=ft.Icons.ADD, icon_color="#FFFFFF", tooltip="Agregar al carrito",
                            style=ft.ButtonStyle(bgcolor=C_PRIMARY, shape=ft.CircleBorder()),
                            on_click=lambda e, p=prod: agregar_carrito(p)
                        ),
                    ], alignment=ft.MainAxisAlignment.SPACE_BETWEEN, vertical_alignment=ft.CrossAxisAlignment.CENTER),
                    pastilla(
                        f"{info_sql['stock']} uds. · {info_sql['tienda']}",
                        fg=C_WARN if stock_bajo else C_PRIMARY, bg=C_WARN_BG if stock_bajo else C_SOFT,
                        icon=ft.Icons.INVENTORY_2_OUTLINED
                    ),
                    ft.TextButton(
                        "Ver detalles y reseñas",
                        icon=ft.Icons.CHAT_BUBBLE_OUTLINE, style=ft.ButtonStyle(color=C_PRIMARY),
                        on_click=lambda e, p=prod, i=info_sql: abrir_detalle(p, i)
                    ),
                ], spacing=8)
            )

            card = tarjeta(ft.Column([portada, cuerpo], spacing=0), padding=0, width=300,
                           clip_behavior=ft.ClipBehavior.ANTI_ALIAS)
            hay = f"{prod['nombre']} {prod.get('marca', '')} {prod['sku']} {info_sql['depto']}".lower()
            tarjetas.append((card, info_sql["depto"], hay))
            rejilla.controls.append(card)

        main_content.controls.append(rejilla)
        main_content.controls.append(lbl_vacio)
        aplicar_filtro()
        chips["Todos"].bgcolor = C_PRIMARY
        chips["Todos"].content.color = "#FFFFFF"
        page.update()

    def agregar_carrito(prod):
        carrito = usuario_actual.get("carrito", {"articulos": [], "total_articulos": 0, "subtotal": 0.0})
        articulos = carrito.get("articulos", [])

        encontrado = False
        for item in articulos:
            if item["producto_id"] == prod["_id"]:
                item["cantidad"] += 1
                item["subtotal"] = round(item["cantidad"] * float(item["precio_unitario"]), 2)
                encontrado = True
                break

        if not encontrado:
            articulos.append({
                "producto_id": prod["_id"],
                "sku": prod["sku"],
                "nombre": prod["nombre"],
                "cantidad": 1,
                "precio_unitario": float(prod["precio_actual"]),
                "subtotal": float(prod["precio_actual"])
            })

        total_art = sum(i["cantidad"] for i in articulos)
        subtotal = round(sum(i["subtotal"] for i in articulos), 2)

        datos.db.usuarios.update_one(
            {"_id": usuario_actual["_id"]},
            {"$set": {
                "carrito.articulos": articulos,
                "carrito.subtotal": subtotal,
                "carrito.total_articulos": total_art,
                "carrito.fecha_actualizacion": datetime.now(timezone.utc)
            }}
        )
        recargar_usuario()
        mostrar_alerta(f"'{prod['nombre']}' agregado al carrito en MongoDB")

    # ==================== VISTA 2: CARRITO Y CHECKOUT ====================
    def vista_carrito(e=None):
        status_banner.visible = False
        marcar_nav("carrito")
        main_content.controls.clear()
        recargar_usuario()

        main_content.controls.append(encabezado(
            "Checkout híbrido", "Mi carrito",
            "Carrito embebido en MongoDB; al confirmar se registra la venta en PF_VENTA (Oracle)."
        ))

        articulos = usuario_actual.get("carrito", {}).get("articulos", [])
        if not articulos:
            main_content.controls.append(tarjeta(
                ft.Column([
                    ft.Icon(ft.Icons.SHOPPING_BAG_OUTLINED, size=48, color=C_PRIMARY),
                    ft.Text("Tu carrito está vacío actualmente.", size=18, weight=ft.FontWeight.W_700, color=C_TEXT),
                    ft.Text("Explora el catálogo y agrega tus favoritos.", size=13, color=C_MUTED),
                    boton_primario("Ir al catálogo", ft.Icons.STOREFRONT_OUTLINED, vista_catalogo),
                ], horizontal_alignment=ft.CrossAxisAlignment.CENTER, spacing=10),
                padding=40
            ))
            page.update()
            return

        lista = ft.Column(spacing=12, expand=True)
        for item in articulos:
            lista.controls.append(tarjeta(
                ft.Row([
                    ft.Container(
                        width=56, height=56, border_radius=16, bgcolor=C_SOFT, alignment=ft.Alignment(0, 0),
                        content=ft.Icon(ft.Icons.SHOPPING_BAG_OUTLINED, color=C_PRIMARY, size=26)
                    ),
                    ft.Column([
                        ft.Text(item["nombre"], size=16, weight=ft.FontWeight.W_700, color=C_TEXT),
                        ft.Text(f"SKU {item['sku']}  ·  {item['cantidad']} x ${item['precio_unitario']:,.2f}", size=12, color=C_MUTED),
                    ], spacing=2, expand=True),
                    ft.Text(f"${item['subtotal']:,.2f}", size=18, weight=ft.FontWeight.W_800, color=C_PRIMARY),
                ], spacing=16, vertical_alignment=ft.CrossAxisAlignment.CENTER),
                padding=16, radius=18
            ))

        c_entrega = selector("Modalidad de entrega", ["domicilio", "retiro_en_tienda"], "domicilio", expand=True)
        c_sucursal = selector("Sucursal (PF_TIENDA)", datos.sucursales, datos.sucursales[0], expand=True)
        c_pago = selector("Método de pago (PF_METODO_PAGO)", datos.metodos_pago, datos.metodos_pago[2], expand=True)
        c_desc = selector("Campaña (PF_DESCUENTO)", datos.descuentos, datos.descuentos[0], expand=True)

        def vaciar(e):
            datos.db.usuarios.update_one(
                {"_id": usuario_actual["_id"]},
                {"$set": {"carrito.articulos": [], "carrito.subtotal": 0.0, "carrito.total_articulos": 0}}
            )
            recargar_usuario()
            vista_carrito()

        def procesar_compra(e):
            if not articulos:
                return
            subtotal = float(usuario_actual["carrito"]["subtotal"])
            total_arts = int(usuario_actual["carrito"]["total_articulos"])

            cve_pago = int(c_pago.value.split(" - ")[0])
            tipo_pago_str = c_pago.value.split(" - ")[1]
            cve_desc = int(c_desc.value.split(" - ")[0])
            cve_tienda = int(c_sucursal.value.split(" - ")[0])
            nombre_tienda = c_sucursal.value.split(" - ")[1]
            cve_cli = usuario_actual.get("cve_cliente_sql", 1)

            # 1. Registrar en Oracle SQL
            cve_venta = datos.registrar_venta(cve_cli, cve_desc, cve_pago, articulos)

            # 2. Registrar en MongoDB
            folio = f"PED-2026-{cve_venta:04d}"
            pedido = {
                "folio_pedido": folio,
                "fecha_pedido": datetime.now(timezone.utc),
                "estatus": "procesando",
                "cve_venta_sql": cve_venta,
                "cliente": {
                    "cliente_id": usuario_actual["_id"],
                    "cve_cliente_sql": cve_cli,
                    "nombre": usuario_actual["nombre_display"],
                    "correo": usuario_actual["credenciales"]["correo"]
                },
                "tipo_entrega": c_entrega.value,
                "direccion_entrega_resumen": f"Envío/Retiro vía {nombre_tienda}",
                "sucursal_retiro": {"cve_tienda_sql": cve_tienda, "nombre": nombre_tienda},
                "metodo_pago": {
                    "tipo": tipo_pago_str,
                    "cve_metodo_pago_sql": cve_pago,
                    "monto_pagado": subtotal
                },
                "articulos": articulos,
                "seguimiento": [
                    {"etapa": "confirmado", "descripcion": f"Registrado en PF_VENTA (#{cve_venta}) con {tipo_pago_str}", "fecha": datetime.now(timezone.utc), "completado": True},
                    {"etapa": "empaquetado", "descripcion": f"Preparando en almacén de {nombre_tienda}", "fecha": None, "completado": False},
                    {"etapa": "en_camino", "descripcion": "En tránsito", "fecha": None, "completado": False},
                    {"etapa": "entregado", "descripcion": "Entrega final", "fecha": None, "completado": False}
                ],
                "metricas": {
                    "total_articulos": total_arts,
                    "subtotal": subtotal,
                    "descuento_aplicado": 0.0,
                    "total_a_pagar": subtotal
                },
                "version": 1.0
            }
            datos.db.pedidos.insert_one(pedido)

            puntos_ganados = int(subtotal // 20)
            datos.db.usuarios.update_one(
                {"_id": usuario_actual["_id"]},
                {
                    "$set": {"carrito.articulos": [], "carrito.subtotal": 0.0, "carrito.total_articulos": 0},
                    "$inc": {"programa_lealtad.puntos": puntos_ganados}
                }
            )
            recargar_usuario()
            vista_pedidos()
            mostrar_alerta(f"¡Transacción híbrida exitosa! Folio Mongo: {folio} | PF_VENTA Oracle: #{cve_venta} | +{puntos_ganados} pts")

        total_a_pagar = usuario_actual["carrito"]["subtotal"]
        resumen = tarjeta(
            ft.Column([
                ft.Text("Resumen del pedido", size=18, weight=ft.FontWeight.W_800, color=C_TEXT),
                c_entrega, c_sucursal, c_pago, c_desc,
                ft.Divider(color=C_BORDER),
                ft.Row([
                    ft.Text("Artículos", size=14, color=C_MUTED),
                    ft.Text(str(usuario_actual["carrito"]["total_articulos"]), size=14, color=C_TEXT, weight=ft.FontWeight.W_700),
                ], alignment=ft.MainAxisAlignment.SPACE_BETWEEN),
                ft.Row([
                    ft.Text("Total a pagar", size=15, color=C_TEXT, weight=ft.FontWeight.W_700),
                    ft.Text(f"${total_a_pagar:,.2f} MXN", size=24, color=C_PRIMARY, weight=ft.FontWeight.W_800),
                ], alignment=ft.MainAxisAlignment.SPACE_BETWEEN),
                boton_primario("Confirmar compra", ft.Icons.CHECK, procesar_compra, width=10000),
                boton_contorno("Vaciar carrito", ft.Icons.DELETE_OUTLINE, vaciar, width=10000),
            ], spacing=14),
            padding=24, width=400
        )

        main_content.controls.append(ft.Row(
            [lista, resumen], spacing=24, vertical_alignment=ft.CrossAxisAlignment.START
        ))
        page.update()

    # ==================== VISTA 3: PEDIDOS Y TIMELINE ====================
    def vista_pedidos(e=None):
        status_banner.visible = False
        marcar_nav("pedidos")
        main_content.controls.clear()
        es_admin = (usuario_actual.get("rol") == "administrador")
        titulo = "Todos los pedidos" if es_admin else "Mis pedidos"
        sub = "Vista global de la operación." if es_admin else "Rastrea tus entregas paso a paso."
        main_content.controls.append(encabezado("Seguimiento", titulo, sub))

        filtro = {} if es_admin else {"cliente.cliente_id": usuario_actual["_id"]}
        pedidos = list(datos.db.pedidos.find(filtro).sort("fecha_pedido", -1))

        if not pedidos:
            main_content.controls.append(tarjeta(
                ft.Column([
                    ft.Icon(ft.Icons.LOCAL_SHIPPING_OUTLINED, size=44, color=C_PRIMARY),
                    ft.Text("No hay pedidos registrados para este usuario.", size=16, color=C_MUTED),
                ], horizontal_alignment=ft.CrossAxisAlignment.CENTER, spacing=10),
                padding=36
            ))
            page.update()
            return

        for ped in pedidos:
            arts_str = ", ".join([f"{a['cantidad']}x {a['nombre']}" for a in ped.get("articulos", [])])
            pago = ped.get("metodo_pago", {})
            pasos = ft.Row(spacing=12)
            seg = ped.get("seguimiento", [])

            for n, paso in enumerate(seg):
                comp = paso.get("completado", False)
                pasos.controls.append(ft.Container(
                    expand=True, padding=14, border_radius=14,
                    bgcolor=C_SOFT if comp else C_BG,
                    border=ft.Border.all(1, C_PRIMARY if comp else C_BORDER),
                    content=ft.Column([
                        ft.Row([
                            ft.Icon(ft.Icons.CHECK_CIRCLE if comp else ft.Icons.RADIO_BUTTON_UNCHECKED,
                                    color=C_PRIMARY if comp else C_MUTED, size=18),
                            ft.Text(paso["etapa"].replace("_", " ").upper(), size=11, weight=ft.FontWeight.W_800,
                                    color=C_PRIMARY if comp else C_MUTED, style=ft.TextStyle(letter_spacing=1.0)),
                        ], spacing=6),
                        ft.Text(paso.get("descripcion", ""), size=12, color=C_TEXT if comp else C_MUTED),
                    ], spacing=6)
                ))

            entregado = ped["estatus"] == "entregado"
            main_content.controls.append(tarjeta(
                ft.Column([
                    ft.Row([
                        ft.Column([
                            ft.Text(ped["folio_pedido"], size=18, weight=ft.FontWeight.W_800, color=C_TEXT),
                            ft.Text(f"Cliente: {ped['cliente']['nombre']}  ·  PF_VENTA SQL: #{ped.get('cve_venta_sql')}", size=12, color=C_MUTED),
                        ], spacing=2),
                        pastilla(ped["estatus"].upper(), fg=C_PRIMARY if entregado else C_WARN,
                                 bg=C_SOFT if entregado else C_WARN_BG, size=12),
                    ], alignment=ft.MainAxisAlignment.SPACE_BETWEEN),
                    ft.Text(f"Artículos: {arts_str}", size=14, color=C_TEXT),
                    ft.Text(f"Pago SQL (#{pago.get('cve_metodo_pago_sql')}): {pago.get('tipo')}  •  Total: ${ped['metricas']['total_a_pagar']:,.2f} MXN",
                            size=13, color=C_MUTED),
                    pasos,
                ], spacing=12),
                padding=22
            ))
        page.update()

    # ==================== VISTA 4: VISTAS ORACLE (TICKET Y CIERRE_CAJA) ====================
    def vista_reportes_oracle(e=None):
        status_banner.visible = False
        marcar_nav("reportes")
        main_content.controls.clear()
        main_content.controls.append(encabezado(
            "Oracle SQL", "Reportes en vivo",
            "Consultas a las vistas Ticket y Cierre_Caja."
        ))
        en_vivo = datos.oracle_conn is not None
        main_content.controls.append(ft.Row([pastilla(
            f"Oracle: {datos.modo_sql}", fg=C_PRIMARY if en_vivo else C_WARN,
            bg=C_SOFT if en_vivo else C_WARN_BG, icon=ft.Icons.STORAGE_OUTLINED, size=12
        )]))

        tickets, cierres = datos.consultar_vistas_oracle()

        def encabezados(*nombres):
            return [ft.DataColumn(ft.Text(n, size=12, weight=ft.FontWeight.W_800, color=C_PRIMARY_DARK)) for n in nombres]

        def celda(v, bold=False, color=C_TEXT):
            return ft.DataCell(ft.Text(str(v), size=13, color=color, weight=ft.FontWeight.W_700 if bold else None))

        filas_t = [
            ft.DataRow(cells=[
                celda(f"#{t[0]}", True, C_PRIMARY), celda(t[1]), celda(f"{t[2]} {t[3]}"),
                celda(t[4]), celda(t[5]), celda(t[6]), celda(f"${t[7]:,.2f}", True)
            ]) for t in tickets
        ]
        filas_c = [
            ft.DataRow(cells=[
                celda(f"#{c[0]}", True, C_PRIMARY), celda(f"#{c[1]}"), celda(c[2]),
                celda(c[3]), celda(c[4]), celda(f"${c[5]:,.2f}", True)
            ]) for c in cierres
        ]

        def tabla(cols, filas):
            return ft.Row([ft.DataTable(
                columns=cols, rows=filas, heading_row_color=C_SOFT, divider_thickness=0.5,
                data_row_min_height=46, column_spacing=34
            )], scroll=ft.ScrollMode.AUTO)

        main_content.controls.append(tarjeta(ft.Column([
            ft.Row([ft.Icon(ft.Icons.RECEIPT_LONG_OUTLINED, color=C_PRIMARY),
                    ft.Text("SELECT * FROM Ticket", size=17, weight=ft.FontWeight.W_800, color=C_TEXT)], spacing=10),
            tabla(encabezados("Venta", "Fecha", "Cliente", "Estatus", "Producto NoSQL", "Cant.", "Precio vendido"), filas_t),
        ], spacing=12)))
        main_content.controls.append(tarjeta(ft.Column([
            ft.Row([ft.Icon(ft.Icons.POINT_OF_SALE_OUTLINED, color=C_PRIMARY),
                    ft.Text("SELECT * FROM Cierre_Caja", size=17, weight=ft.FontWeight.W_800, color=C_TEXT)], spacing=10),
            tabla(encabezados("Turno", "Caja", "Sucursal", "Cajero", "Inicio", "Monto inicial"), filas_c),
        ], spacing=12)))
        page.update()

    # ==================== VISTA 5: PANEL ADMIN ====================
    def vista_admin(e=None):
        status_banner.visible = False
        marcar_nav("admin")
        main_content.controls.clear()
        main_content.controls.append(encabezado(
            "Administración", "Control logístico de envíos",
            "Avanza las etapas de cada pedido y monitorea la operación."
        ))

        pedidos = list(datos.db.pedidos.find({}))

        def kpi(icono, etiqueta, valor):
            return tarjeta(ft.Row([
                ft.Container(width=46, height=46, border_radius=14, bgcolor=C_SOFT, alignment=ft.Alignment(0, 0),
                             content=ft.Icon(icono, color=C_PRIMARY, size=24)),
                ft.Column([
                    ft.Text(etiqueta, size=12, color=C_MUTED),
                    ft.Text(valor, size=22, weight=ft.FontWeight.W_800, color=C_TEXT),
                ], spacing=0),
            ], spacing=14), padding=18, width=260)

        total_ing = sum(float(p.get("metricas", {}).get("total_a_pagar", 0)) for p in pedidos)
        en_proceso = sum(1 for p in pedidos if p.get("estatus") != "entregado")
        entregados = len(pedidos) - en_proceso
        main_content.controls.append(ft.Row([
            kpi(ft.Icons.INVENTORY_2_OUTLINED, "Pedidos totales", str(len(pedidos))),
            kpi(ft.Icons.LOCAL_SHIPPING_OUTLINED, "En proceso", str(en_proceso)),
            kpi(ft.Icons.CHECK_CIRCLE_OUTLINE, "Entregados", str(entregados)),
            kpi(ft.Icons.PAYMENTS_OUTLINED, "Ventas acumuladas", f"${total_ing:,.2f}"),
        ], wrap=True, spacing=16, run_spacing=16))

        for ped in pedidos:
            def avanzar(e, p=ped):
                seg = p.get("seguimiento", [])
                nuevo_est = p["estatus"]
                for etapa in seg:
                    if not etapa.get("completado"):
                        etapa["completado"] = True
                        etapa["fecha"] = datetime.now(timezone.utc)
                        nuevo_est = etapa["etapa"]
                        break
                datos.db.pedidos.update_one({"_id": p["_id"]}, {"$set": {"seguimiento": seg, "estatus": nuevo_est}})
                vista_admin()
                mostrar_alerta(f"Pedido {p['folio_pedido']} actualizado a etapa: {nuevo_est.upper()}")

            entregado = ped["estatus"] == "entregado"
            controles_fila = [
                ft.Column([
                    ft.Text(ped["folio_pedido"], size=16, weight=ft.FontWeight.W_800, color=C_TEXT),
                    ft.Text(f"{ped['cliente']['nombre']}  ·  Total: ${ped['metricas']['total_a_pagar']:,.2f}", size=13, color=C_MUTED),
                ], spacing=2, expand=True),
                pastilla(ped["estatus"].upper(), fg=C_PRIMARY if entregado else C_WARN,
                         bg=C_SOFT if entregado else C_WARN_BG, size=12),
            ]
            if not entregado:
                controles_fila.append(boton_primario("Avanzar etapa", ft.Icons.ARROW_FORWARD, avanzar, height=42))

            main_content.controls.append(tarjeta(
                ft.Row(controles_fila, spacing=16, vertical_alignment=ft.CrossAxisAlignment.CENTER),
                padding=18, radius=18
            ))
        page.update()

    # ==================== MENÚ LATERAL Y LOGIN ====================
    def cerrar_sesion(e):
        status_banner.visible = False
        page.controls.clear()
        page.add(login_view)
        page.update()

    sidebar = ft.Container(
        width=276, bgcolor=C_SURFACE, padding=22,
        border=ft.Border(right=ft.BorderSide(1, C_BORDER)),
        content=ft.Column([
            logo(),
            ft.Container(height=6),
            ft.Row([
                ft.Container(width=44, height=44, border_radius=22, bgcolor=C_SOFT, alignment=ft.Alignment(0, 0),
                             content=lbl_avatar),
                ft.Column([lbl_user_info, lbl_user_sub], spacing=1, expand=True),
            ], spacing=12),
            tarjeta_lealtad,
            ft.Divider(color=C_BORDER),
            nav_item("catalogo", ft.Icons.STOREFRONT_OUTLINED, "Catálogo híbrido", vista_catalogo),
            nav_item("carrito", ft.Icons.SHOPPING_BAG_OUTLINED, "Mi carrito", vista_carrito, extra=badge_carrito),
            nav_item("pedidos", ft.Icons.LOCAL_SHIPPING_OUTLINED, "Pedidos y rastreo", vista_pedidos),
            nav_item("reportes", ft.Icons.BAR_CHART_OUTLINED, "Vistas Oracle SQL", vista_reportes_oracle),
            nav_item("admin", ft.Icons.ADMIN_PANEL_SETTINGS_OUTLINED, "Control logístico", vista_admin, visible=False),
            ft.Container(expand=True),
            pastilla(f"Oracle: {datos.modo_sql}", fg=C_PRIMARY if datos.oracle_conn else C_WARN,
                     bg=C_SOFT if datos.oracle_conn else C_WARN_BG, icon=ft.Icons.STORAGE_OUTLINED),
            pastilla(f"MongoDB: {datos.db.name}", fg=C_PRIMARY, bg=C_SOFT, icon=ft.Icons.CLOUD_DONE_OUTLINED),
            boton_contorno("Cambiar usuario", ft.Icons.LOGOUT, cerrar_sesion, width=10000),
        ], spacing=8)
    )

    layout_principal = ft.Row([sidebar, main_wrapper], expand=True, spacing=0)

    # ==================== PANTALLA DE LOGIN ====================
    usuarios_demo = list(datos.db.usuarios.find({}))
    opciones_usuarios = [f"{u['nombre_display']} ({u['rol'].upper()}) - {u['credenciales']['correo']}" for u in usuarios_demo]
    rol_login = {"v": "cliente"}

    email_input = campo("Correo", hint_text="nombre@correo.com", prefix_icon=ft.Icons.MAIL_OUTLINE)
    pass_input = campo("Contraseña", password=True, can_reveal_password=True, prefix_icon=ft.Icons.LOCK_OUTLINE)
    lbl_login_err = ft.Text("", color=C_DANGER, size=13)

    def seleccionar_usuario_demo(val_str):
        if not val_str:
            return
        correo = val_str.split(" - ")[-1].strip()
        u = datos.db.usuarios.find_one({"credenciales.correo": correo})
        if u:
            email_input.value = u["credenciales"]["correo"]
            pass_input.value = u["credenciales"]["password_hash"]
            page.update()

    ddl_demo = selector("Selector rápido de usuarios (MongoDB Atlas)", opciones_usuarios, width=None)
    ddl_demo.on_select = lambda e: seleccionar_usuario_demo(ddl_demo.value)

    def login(e):
        correo = (email_input.value or "").strip()
        usr = datos.db.usuarios.find_one({"credenciales.correo": correo})
        if usr:
            nonlocal usuario_actual
            usuario_actual = usr
            lbl_login_err.value = ""
            recargar_usuario()
            page.controls.clear()
            page.add(layout_principal)
            vista_catalogo()
        else:
            lbl_login_err.value = "Credenciales no encontradas en MongoDB."
            page.update()

    email_input.on_submit = login
    pass_input.on_submit = login

    # Selector Cliente / Administrador (filtra los usuarios demo por rol)
    seg_txt = {}
    seg_cont = {}

    def cambiar_rol(rol):
        rol_login["v"] = rol
        for k in seg_cont:
            activo = (k == rol)
            seg_cont[k].bgcolor = C_SURFACE if activo else None
            seg_cont[k].shadow = sombra() if activo else None
            seg_txt[k].color = C_PRIMARY if activo else C_MUTED
        filtradas = [o for o, u in zip(opciones_usuarios, usuarios_demo) if u["rol"] == rol]
        ddl_demo.options = [ft.DropdownOption(o) for o in (filtradas or opciones_usuarios)]
        ddl_demo.value = (filtradas or opciones_usuarios or [None])[0]
        if ddl_demo.value:
            seleccionar_usuario_demo(ddl_demo.value)
        page.update()

    for rol, etiqueta in (("cliente", "Cliente"), ("administrador", "Administrador")):
        seg_txt[rol] = ft.Text(etiqueta, size=14, weight=ft.FontWeight.W_700, color=C_MUTED)
        seg_cont[rol] = ft.Container(
            expand=True, padding=ft.Padding.symmetric(vertical=12), border_radius=14,
            alignment=ft.Alignment(0, 0), content=seg_txt[rol], ink=True,
            on_click=lambda e, r=rol: cambiar_rol(r)
        )
    segmentado = ft.Container(
        padding=5, bgcolor=C_SOFT, border_radius=18, border=ft.Border.all(1, C_BORDER),
        content=ft.Row([seg_cont["cliente"], seg_cont["administrador"]], spacing=4)
    )

    login_card = ft.Container(
        width=470, padding=36, bgcolor=C_SURFACE, border_radius=26,
        border=ft.Border.all(1, C_BORDER), shadow=sombra(),
        content=ft.Column([
            logo(),
            ft.Container(height=4),
            eyebrow("Tu mundo, más cerca"),
            ft.Text("Qué gusto volver a verte.", size=30, weight=ft.FontWeight.W_800, color=C_TEXT),
            ft.Text("Encuentra tus favoritos y disfruta de beneficios pensados para ti.", size=14, color=C_MUTED),
            segmentado,
            ddl_demo,
            email_input,
            pass_input,
            lbl_login_err,
            boton_primario("Ingresar", ft.Icons.ARROW_FORWARD, login, width=10000, height=52),
            ft.Row([
                ft.Icon(ft.Icons.SHIELD_OUTLINED, size=15, color=C_MUTED),
                ft.Text("Arquitectura web híbrida · Oracle SQL + MongoDB", size=12, color=C_MUTED),
            ], alignment=ft.MainAxisAlignment.CENTER, spacing=6),
        ], spacing=14)
    )

    hero = ft.Container(
        expand=5, padding=56,
        gradient=ft.LinearGradient(begin=ft.Alignment(-1, -1), end=ft.Alignment(1, 1),
                                   colors=[C_PRIMARY_DEEP, "#168A5F"]),
        content=ft.Column([
            logo(color_texto="#FFFFFF", size=26),
            ft.Container(expand=True),
            ft.Text("TIENDA DEPARTAMENTAL", size=12, color="#CFE8DA", weight=ft.FontWeight.W_700,
                    style=ft.TextStyle(letter_spacing=2.4)),
            ft.Text("Todo en orden.\nTodo a tu alcance.", size=44, color="#FFFFFF", weight=ft.FontWeight.W_800),
            ft.Text("Catálogo en MongoDB, inventario y ventas en Oracle. Una sola experiencia para clientes y administración.",
                    size=16, color="#CFE8DA"),
            ft.Container(height=8),
            ft.Row([
                pastilla("Catálogo NoSQL", fg="#FFFFFF", bg=ft.Colors.with_opacity(0.18, "#FFFFFF"), icon=ft.Icons.CLOUD_OUTLINED, size=12),
                pastilla("Ventas SQL", fg="#FFFFFF", bg=ft.Colors.with_opacity(0.18, "#FFFFFF"), icon=ft.Icons.STORAGE_OUTLINED, size=12),
                pastilla("Programa VIP", fg="#FFFFFF", bg=ft.Colors.with_opacity(0.18, "#FFFFFF"), icon=ft.Icons.AUTO_AWESOME, size=12),
            ], spacing=8, wrap=True),
            ft.Container(height=24),
        ], spacing=12)
    )

    login_view = ft.Row([
        hero,
        ft.Container(expand=6, alignment=ft.Alignment(0, 0), padding=24, content=login_card),
    ], expand=True, spacing=0)

    if opciones_usuarios:
        ddl_demo.value = opciones_usuarios[0]
        seleccionar_usuario_demo(opciones_usuarios[0])
    cambiar_rol("cliente")
    marcar_nav("catalogo")

    page.add(login_view)


if __name__ == "__main__":
    try:
        ft.run(main, view=ft.AppView.WEB_BROWSER)
    except Exception:
        ft.app(main)
