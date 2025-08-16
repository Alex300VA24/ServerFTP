import flet as ft
import os
import sys
import re
import time
from pathlib import Path
import webbrowser
import threading
import functools

# Agrega el path del directorio raíz del proyecto
sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))
from servidor import auth


def es_nombre_valido(nombre: str) -> tuple[bool, str]:
        # Quitar espacios al inicio/fin
        nombre = nombre.strip()

        if not nombre:
            return False, "El nombre no puede estar vacío."

        # Verificar caracteres inválidos
        if re.search(r'[\\/:*?"<>|]', nombre):
            return False, "El nombre contiene caracteres no permitidos."

        return True, ""

class HomeView:
    def __init__(self, page: ft.Page, user, nome):
        self.page = page
        self.user = user
        self.nome = nome
        self.lista_directorio = ft.Column(spacing=5)
        self.output_text = ft.Text("", size=18)
        self.ruta_label = ft.Text("", size=13, italic=True, color=ft.Colors.BLUE_GREY)
        self.input_box = ft.TextField(label="Comando FTP", width=400)
        self.processing = False

        self.home_path = Path(__file__).resolve().parents[1] / "home"
        self.home_path.mkdir(exist_ok=True)
        self.last_snapshot = set()

        self.page.window.prevent_close = True

        self._animar_texto = False  # Controlador del bucle de puntos
        self.ruta_actual = self.home_path  # Carpeta actual mostrada


    def animar_output_texto(self, texto_base="Subiendo archivo"):
        relojes = ["🕛", "🕒", "🕔", "🕕", "🕗", "🕘", "🕙", "🕚"]
        puntos = [".", "..", "..."]

        def animacion():
            i = 0
            while self._animar_texto:
                puntos_actuales = puntos[i % len(puntos)]
                reloj_actual = relojes[i % len(relojes)]
                self.output_text.value = f"{texto_base} {puntos_actuales} {reloj_actual}"
                self.page.update()
                time.sleep(0.5)
                i += 1

        self.page.run_thread(animacion)

    def mostrar(self):
        self.user.iniciar_escucha(self.recibir_mensaje_home)

        self.page.title = "MyFTP - Panel Principal"
        self.page.window_width = 900
        self.page.window_height = 600
        self.page.scroll = ft.ScrollMode.AUTO

        self.lista_home = ft.ListView(expand=True, spacing=5, padding=10)
        self._render_home()

        columna_izquierda = ft.Container(
            content=ft.Column(
                [
                    ft.Row([
                        ft.Text("Carpeta Home", weight=ft.FontWeight.BOLD),
                        ft.IconButton(
                            icon=ft.Icons.REFRESH,
                            tooltip="Recargar",
                            on_click=lambda e: self._render_home(self.home_path, actualizar_ruta_label=False)
                        )



                    ]),
                    ft.Divider(),
                    self.lista_home
                ],
                expand=True
            ),
            width=400,
            bgcolor=self.page.bgcolor,
            padding=10
        )

        barra_herramientas = ft.Row([
            ft.IconButton(icon=ft.Icons.CREATE_NEW_FOLDER, tooltip="Crear carpeta", on_click=self.crear_carpeta),
            ft.IconButton(icon=ft.Icons.DELETE, tooltip="Eliminar", on_click=self.eliminar_item),
            ft.IconButton(icon=ft.Icons.UPLOAD_FILE, tooltip="Subir archivo", on_click=self.subir_archivo_desde_dialogo),
            ft.IconButton(icon=ft.Icons.DOWNLOAD, tooltip="Descargar archivo", on_click=self.descargar_archivo_dialogo),
            ft.IconButton(
                icon=ft.Icons.REFRESH,
                tooltip="Recargar",
                on_click=lambda e: self.cargar_directorio()  # Llama directamente a la función
            )

        ], alignment=ft.MainAxisAlignment.START)

        panel_contenido = ft.Column([
            barra_herramientas,
            self.ruta_label,
            self.lista_directorio,
            ft.Divider(),
            self.output_text
        ], expand=True)

        columna_derecha = ft.Container(
            content=panel_contenido,
            padding=10,
            expand=True,
            bgcolor=self.page.bgcolor
        )

        layout = ft.Row([
            columna_izquierda,
            ft.VerticalDivider(width=1),
            columna_derecha
        ], expand=True)

        self.page.controls.clear()
        self.page.add(layout, ft.Button("Cerrar Sesión", on_click=self.logout))
        self.cargar_directorio()
        self.page.update()

        # Monitoreo en segundo plano
        threading.Thread(target=self._monitorear_cambios, daemon=True).start()

    def _render_home(self, ruta=None, actualizar_ruta_label=True):
        """Renderiza el contenido de la carpeta actual o de otra ruta"""
        if ruta is None:
            ruta = self.ruta_actual

        self.lista_home.controls.clear()

        # Botón para subir un nivel si no estamos en home
        if ruta != self.home_path and ruta == self.ruta_actual:
            self.lista_home.controls.append(
                ft.ListTile(
                    title=ft.Text(".. (Subir)"),
                    leading=ft.Icon(ft.Icons.ARROW_BACK),
                    on_click=lambda e: self.navegar_local(self.ruta_actual.parent),
                    hover_color=ft.Colors.with_opacity(0.1, ft.Colors.PRIMARY),
                )
            )

        for item in sorted(ruta.iterdir()):
            # Selección de icono según tipo de archivo
            if item.is_dir():
                icono = ft.Icons.FOLDER
                color_icono = ft.Colors.AMBER_300
            else:
                ext = item.suffix.lower()
                color_icono = ft.Colors.BLUE_300
                if ext == ".csv":
                    icono = ft.Icons.TABLE_CHART
                elif ext == ".java":
                    icono = ft.Icons.COFFEE
                elif ext in [".doc", ".docx"]:
                    icono = ft.Icons.DESCRIPTION
                elif ext == ".txt":
                    icono = ft.Icons.NOTES
                elif ext == ".html":
                    icono = ft.Icons.CODE
                else:
                    icono = ft.Icons.INSERT_DRIVE_FILE

            # Crear ListTile con evento seguro
            handler = lambda e, it=item: self.navegar_local(it)

            self.lista_home.controls.append(
                ft.ListTile(
                    title=ft.Text(item.name, overflow=ft.TextOverflow.ELLIPSIS),
                    leading=ft.Icon(icono, color=color_icono),
                    on_click=handler,
                    dense=True,
                    hover_color=ft.Colors.with_opacity(0.1, ft.Colors.PRIMARY),
                )
            )

        self.page.update()


    def navegar_local(self, item):
        """Navegar a una carpeta local o abrir un archivo"""
        if item.is_dir():
            self.ruta_actual = item
            self._render_home(item)
        else:
            webbrowser.open(str(item))
        self.page.update()

    def recibir_mensaje_home(self, mensaje: str):
        if mensaje.startswith("NOTIFY|"):
            remitente = self.user.procesar_notify(mensaje)
            if remitente:
                self.mostrar_dialogo_notify(remitente)


    def cargar_directorio(self):
        def tarea():
            self._animar_texto = True
            self.animar_output_texto("Cargando directorio")

            try:
                items = self.user.listar_directorio()
                self.lista_directorio.controls.clear()

                if not items:
                    self.lista_directorio.controls.append(
                        ft.Text("Directorio vacío", color=ft.Colors.GREY_400)
                    )
                else:
                    for item in items:
                        if item == "..":
                            self.lista_directorio.controls.append(
                                ft.ListTile(
                                    title=ft.Text(".."),
                                    leading=ft.Icon(ft.Icons.FOLDER_OPEN),
                                    on_click=lambda e, x="..": self.navegar(x),
                                )
                            )
                            continue

                        is_folder = "." not in item
                        icono = ft.Icons.FOLDER if is_folder else ft.Icons.INSERT_DRIVE_FILE
                        color_icono = ft.Colors.AMBER_300 if is_folder else ft.Colors.BLUE_300

                        self.lista_directorio.controls.append(
                            ft.ListTile(
                                title=ft.Text(item, overflow=ft.TextOverflow.ELLIPSIS),
                                leading=ft.Icon(icono, color=color_icono),
                                on_click=lambda e, x=item: self.navegar(x),
                                dense=True,
                                hover_color=ft.Colors.with_opacity(0.1, ft.Colors.PRIMARY),
                            )
                        )

                self.ruta_label.value = f"📂 Ruta: {self.user.obtener_ruta_actual()}"

            except Exception as ex:
                self.output_text.value = f"❌ Error cargando directorio: {str(ex)}"
            finally:
                self.output_text.value = ""
                self._animar_texto = False
                self.page.update()

        self.page.run_thread(tarea)


    def navegar(self, nombre):
        if self.processing:
            return
        self.processing = True
        try:
            if nombre == "..":
                if self.user.cambiar_directorio(".."):
                    self.output_text.value = "Subiste un nivel."
                    self.cargar_directorio()
            elif "." not in nombre:
                if self.user.cambiar_directorio(nombre):
                    self.output_text.value = f"Entraste a '{nombre}'"
                    self.cargar_directorio()
                else:
                    self.output_text.value = f"Error al entrar a '{nombre}'"
            else:
                self.output_text.value = f"'{nombre}' es un archivo."
            self.page.update()
        finally:
            self.processing = False

    def logout(self, e):
        self._animar_texto = True
        self.animar_output_texto("Cerrando sesión")

        def tarea():
            try:
                self.user._enviar_mensaje(f"LOGOUT|{self.nome}")
            except Exception as ex:
                self.output_text.value = f"❌ Error al cerrar sesión: {str(ex)}"
                return
            finally:
                self._animar_texto = False

            from login_view import LoginView
            self.page.controls.clear()

            # Restablecer alineación al centro
            self.page.vertical_alignment = ft.MainAxisAlignment.CENTER
            self.page.horizontal_alignment = ft.CrossAxisAlignment.CENTER

            LoginView(self.page, self.user).mostrar()

        self.page.run_thread(tarea)


    def crear_carpeta(self, e):
        # Crear controles del diálogo
        input_nombre = ft.TextField(
            label="Nome do directorio",
            autofocus=True,
            hint_text="Ej: MiProyecto",
            border_color=ft.Colors.PRIMARY
        )
        # Funciones de manejo
        def cerrar_dialogo(e=None):
            main_dialog.open = False
            self.page.update()
        
        def confirmar_creacion(e):
            nombre = input_nombre.value.strip().lower()  # normalizamos a minúsculas
            print(f'Intento de creación: "{nombre}"')

            # Validar caracteres y nombre
            valido, error = es_nombre_valido(nombre)
            if not valido:
                error_dialog = ft.AlertDialog(
                    title=ft.Text("Error", color=ft.Colors.ERROR),
                    content=ft.Text(error),
                    actions=[
                        ft.TextButton("Entendido", on_click=lambda e: (setattr(error_dialog, 'open', False), self.page.update()))
                    ],
                    shape=ft.RoundedRectangleBorder(radius=8)
                )
                self.page.overlay.append(error_dialog)
                error_dialog.open = True
                self.page.update()
                return

            # Validar existencia en el FTP (ignorar mayúsculas/minúsculas)
            carpetas_existentes = [c.lower() for c in self.user.listar_directorio()]
            print("Carpetas en el servidor:", carpetas_existentes)
            
            if nombre in carpetas_existentes:
                error_dialog = ft.AlertDialog(
                    title=ft.Text("Error", color=ft.Colors.ERROR),
                    content=ft.Text(f"La carpeta '{nombre}' ya existe."),
                    actions=[
                        ft.TextButton("Entendido", on_click=lambda e: (setattr(error_dialog, 'open', False), self.page.update()))
                    ],
                    shape=ft.RoundedRectangleBorder(radius=8)
                )
                self.page.overlay.append(error_dialog)
                error_dialog.open = True
                self.page.update()
                return

            try:
                # Crear carpeta en el FTP
                resp = self.user.crear_directorio(nombre)
                if resp.startswith("MKDIR_OK"):  
                    # Si el servidor devuelve nombre final, se puede mostrar correctamente
                    if "|" in resp:
                        _, nombre_creado = resp.split("|", 1)
                    else:
                        nombre_creado = nombre
                    respuesta = f"Carpeta '{nombre_creado}' creada correctamente."
                else:
                    raise Exception(resp)
                
                # Actualizar interfaz
                self.output_text.value = respuesta
                self.cargar_directorio()
                cerrar_dialogo()
                
                # Mostrar notificación
                self.page.snack_bar = ft.SnackBar(
                    content=ft.Text(f"Carpeta '{nombre_creado}' creada", color=ft.Colors.ON_PRIMARY),
                    bgcolor=ft.Colors.PRIMARY
                )
                self.page.snack_bar.open = True
                self.page.update()
                
            except Exception as ex:
                print(f"Error al crear carpeta: {ex}")
                self.output_text.value = f"Error: {str(ex)}"
                self.page.update()


        # 4. Configurar diálogo principal
        main_dialog = ft.AlertDialog(
            title=ft.Text("Nueva Carpeta", weight=ft.FontWeight.BOLD),
            content=ft.Column([
                input_nombre,
                ft.Text("Ingrese un nombre sin caracteres especiales", size=12, color=ft.Colors.GREY)
            ], tight=True),
            actions=[
                ft.TextButton("Cancelar", 
                    style=ft.ButtonStyle(color=ft.Colors.ERROR),
                    on_click=cerrar_dialogo
                ),
                ft.FilledButton("Crear",
                    icon=ft.Icons.CREATE_NEW_FOLDER,
                    on_click=confirmar_creacion
                )
            ],
            actions_alignment=ft.MainAxisAlignment.END,
            modal=True,
            shape=ft.RoundedRectangleBorder(radius=10)
        )
        
        # 5. Mostrar diálogo
        self.page.overlay.clear()
        self.page.overlay.append(main_dialog)
        main_dialog.open = True
        self.page.update()

    def eliminar_item(self, e):
        # Crear controles del diálogo
        input_nombre = ft.TextField(
            label="Nombre del archivo/carpeta",
            autofocus=True,
            hint_text="Ej: documento.txt",
            suffix_icon=ft.Icons.WARNING_AMBER,
            border_color=ft.Colors.ERROR
        )
        
        # 3. Funciones de manejo
        def cerrar_dialogo(e=None):
            delete_dialog.open = False
            self.page.update()
        
        def confirmar_eliminacion(e):
            nombre = input_nombre.value.strip()
            print(f"Intentando eliminar: {nombre}")  # Debug

            if not nombre:
                input_nombre.error_text = "¡Debe especificar un nombre!"
                delete_dialog.update()
                return

            # ✅ Validar existencia en el FTP
            elementos_existentes = [x.lower() for x in self.user.listar_directorio()]
            if nombre.lower() not in elementos_existentes:
                error_dialog = ft.AlertDialog(
                    title=ft.Text("Error", color=ft.Colors.ERROR),
                    content=ft.Text(f"No existe el elemento '{nombre}' en el directorio actual."),
                    actions=[
                        ft.TextButton("Entendido",
                            on_click=lambda e: (setattr(error_dialog, 'open', False), self.page.update()))
                    ],
                    shape=ft.RoundedRectangleBorder(radius=8)
                )
                self.page.overlay.append(error_dialog)
                error_dialog.open = True
                self.page.update()
                return

            self._animar_texto = True
            self.animar_output_texto("Eliminando")

            def tarea():
                try:
                    # Detectar si es archivo o carpeta
                    if "." in nombre:
                        respuesta = self.user.eliminar_archivo(nombre)
                    else:
                        respuesta = self.user.eliminar_directorio(nombre)

                    print(f"Respuesta del servidor: {respuesta}")  # Debug
                    self.output_text.value = respuesta
                    self.cargar_directorio()
                    cerrar_dialogo()

                    # Mostrar SnackBar
                    self.page.snack_bar = ft.SnackBar(
                        content=ft.Text(f"'{nombre}' eliminado", color=ft.Colors.ON_ERROR_CONTAINER),
                        bgcolor=ft.Colors.ERROR_CONTAINER,
                        duration=2000
                    )
                    self.page.snack_bar.open = True
                except Exception as ex:
                    print(f"Error al eliminar: {ex}")
                    self.output_text.value = f"Error: {str(ex)}"
                finally:
                    self._animar_texto = False
                    self.page.update()

            self.page.run_thread(tarea)


        # 4. Configurar diálogo de eliminación
        delete_dialog = ft.AlertDialog(
            title=ft.Text("Confirmar Eliminación", color=ft.Colors.ERROR),
            content=ft.Column([
                ft.Text("Esta acción no se puede deshacer", color=ft.Colors.ERROR),
                input_nombre,
                ft.Text("Ingrese el nombre exacto del elemento", size=12, color=ft.Colors.GREY)
            ], spacing=10),
            actions=[
                ft.TextButton("Cancelar",
                    style=ft.ButtonStyle(color=ft.Colors.PRIMARY),
                    on_click=cerrar_dialogo
                ),
                ft.FilledButton("Eliminar",
                    icon=ft.Icons.DELETE_FOREVER,
                    style=ft.ButtonStyle(bgcolor=ft.Colors.ERROR),
                    on_click=confirmar_eliminacion
                )
            ],
            actions_alignment=ft.MainAxisAlignment.END,
            modal=True,
            shape=ft.RoundedRectangleBorder(radius=10)
        )
        
        # Mostrar diálogo 
        self.page.overlay.clear()
        self.page.overlay.append(delete_dialog)
        delete_dialog.open = True
        self.page.update()

    def subir_archivo_desde_dialogo(self, e):
        def manejar_archivo_seleccionado(result):
            if not result.files:
                return
            archivo_local = result.files[0].path
            nombre_original = os.path.basename(archivo_local)
            nombre_final = nombre_original

            # Verificar existencia en el FTP
            existentes = self.user.listar_directorio()
            base, ext = os.path.splitext(nombre_original)
            contador = 1

            # Si ya existe, generar nombres con _1, _2, _3, ...
            while nombre_final in existentes:
                nombre_final = f"{base}_{contador}{ext}"
                contador += 1

            print(f"Nombre final para subir: {nombre_final}")

            self._animar_texto = True
            self.animar_output_texto("Subiendo archivo")

            def tarea():
                try:
                    # ✅ Subir con el nombre único
                    self.user.subir_archivo(archivo_local, nombre_final)
                    self._animar_texto = False
                    time.sleep(0.6)
                    self.output_text.value = f"✅ Archivo '{nombre_final}' subido con éxito."
                    self.cargar_directorio()
                except Exception as ex:
                    self._animar_texto = False
                    time.sleep(0.6)
                    self.output_text.value = f"❌ Error al subir: {str(ex)}"
                finally:
                    self.page.update()

            self.page.run_thread(tarea)

        file_picker = ft.FilePicker(on_result=manejar_archivo_seleccionado)
        self.page.overlay.append(file_picker)
        self.page.update()

        # Usar en FilePicker
        file_picker.pick_files(
            allow_multiple=False,
            initial_directory=self.home_path
        )

        

    def descargar_archivo_dialogo(self, e):
        input_nombre = ft.TextField(
            label="Nombre del archivo a descargar",
            hint_text="Ej: notas.txt",
            autofocus=True
        )

        def cerrar_dialogo(e=None):
            dialog.open = False
            self.page.update()

        def confirmar_descarga(e):
            nombre_archivo = input_nombre.value.strip()
            if not nombre_archivo:
                input_nombre.error_text = "Ingrese un nombre válido"
                dialog.update()
                return

            # ✅ Validar existencia en el FTP
            elementos_existentes = [x.lower() for x in self.user.listar_directorio()]
            if nombre_archivo.lower() not in elementos_existentes:
                error_dialog = ft.AlertDialog(
                    title=ft.Text("Error", color=ft.Colors.ERROR),
                    content=ft.Text(f"No existe el archivo '{nombre_archivo}' en el directorio actual."),
                    actions=[
                        ft.TextButton("Entendido",
                            on_click=lambda e: (setattr(error_dialog, 'open', False), self.page.update()))
                    ],
                    shape=ft.RoundedRectangleBorder(radius=8)
                )
                self.page.overlay.append(error_dialog)
                error_dialog.open = True
                self.page.update()
                return

            # ✅ Validar que no sea un directorio
            if "." not in nombre_archivo:  # asumimos que los archivos tienen extensión
                error_dialog = ft.AlertDialog(
                    title=ft.Text("Error", color=ft.Colors.ERROR),
                    content=ft.Text("Por favor, escriba el nombre de un archivo, no de una carpeta."),
                    actions=[
                        ft.TextButton("Entendido",
                            on_click=lambda e: (setattr(error_dialog, 'open', False), self.page.update()))
                    ],
                    shape=ft.RoundedRectangleBorder(radius=8)
                )
                self.page.overlay.append(error_dialog)
                error_dialog.open = True
                self.page.update()
                return

            self._animar_texto = True
            self.animar_output_texto("Descargando archivo")

            def tarea():
                try:
                    from pathlib import Path
                    carpeta_home = Path(self.home_path).resolve()
                    destino = carpeta_home / nombre_archivo

                    # Si el archivo ya existe, crear uno nuevo con sufijo
                    if destino.exists():
                        stem = destino.stem
                        suffix = destino.suffix
                        contador = 1
                        while True:
                            nuevo_destino = carpeta_home / f"{stem}_nuevo{contador}{suffix}"
                            if not nuevo_destino.exists():
                                destino = nuevo_destino
                                break
                            contador += 1

                    # Descargar usando tu método de usuario
                    self.user.descargar_archivo(nombre_archivo, str(destino))

                    self.output_text.value = f"✅ Archivo '{nombre_archivo}' descargado con éxito"
                    cerrar_dialogo()
                except Exception as ex:
                    self.output_text.value = f"❌ Error al descargar: {str(ex)}"
                finally:
                    self._animar_texto = False
                    self.page.update()

            self.page.run_thread(tarea)


        dialog = ft.AlertDialog(
            title=ft.Text("Descargar archivo"),
            content=input_nombre,
            actions=[
                ft.TextButton("Cancelar", on_click=cerrar_dialogo),
                ft.FilledButton("Descargar", icon=ft.Icons.DOWNLOAD, on_click=confirmar_descarga)
            ],
            modal=True
        )

        self.page.overlay.clear()
        self.page.overlay.append(dialog)
        dialog.open = True
        self.page.update()


