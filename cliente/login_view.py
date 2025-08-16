import flet as ft
from home_view import HomeView

class LoginView:
    def __init__(self, page: ft.Page, user):
        self.page = page
        self.cliente = user

        self.usuario = ft.TextField(label="Usuario", autofocus=True, color=ft.Colors.BLACK)
        self.clave = ft.TextField(label="Contraseña", password=True, color=ft.Colors.BLACK)
        self.mensaje = ft.Text("", color=ft.Colors.BLACK)

        self.page.window.prevent_close = False

    def animar_mensaje_login(self, base="Procesando"):
        import threading, time

        def animar():
            puntos = [".", "..", "..."]
            relojes = ["🕛", "🕐", "🕑"]
            i = 0
            while self._animar_texto:
                self.mensaje.value = f"{base} {puntos[i % 3]} {relojes[i % 3]}"
                self.page.update()
                time.sleep(0.5)
                i += 1

        threading.Thread(target=animar, daemon=True).start()


    def procesar_login(self, e):
        nome_usuario = self.usuario.value.strip()
        password = self.clave.value.strip()

        if not nome_usuario or not password:
            self.mensaje.value = "⚠️ Usuario y contraseña requeridos"
            self.page.update()
            return

        self._animar_texto = True
        self.animar_mensaje_login("Iniciando sesión")

        def tarea():
            try:
                self.cliente.login(nome_usuario)
                resp = self.cliente._enviar_mensaje(f"LOGIN|{nome_usuario}|{password}")

                if resp == "LOGIN_OK":
                    self._animar_texto = False
                    self.mensaje.value = "✅ Acceso concedido"
                    self.page.clean()
                    HomeView(self.page, self.cliente, self.usuario.value).mostrar()
                else:
                    self._animar_texto = False
                    self.mensaje.value = f"❌ {resp}"

                self.page.update()
            except Exception as ex:
                self._animar_texto = False
                self.mensaje.value = f"❌ Error: {str(ex)}"
                self.page.update()

        self.page.run_thread(tarea)


    def procesar_registro(self, e):
        from register_view import RegisterView
        RegisterView(self.page, self.cliente).mostrar()

    def mostrar(self):
        self.page.title = "MyFTP - Login"
        self.page.vertical_alignment = ft.MainAxisAlignment.CENTER
        self.page.horizontal_alignment = ft.CrossAxisAlignment.CENTER

        # Limpiar la página
        self.page.controls.clear()

        # Encabezado estilizado
        titulo = ft.Text(
            "🔐 Bienvenido a MyFTP",
            size=28,
            weight="bold",
            color=ft.Colors.BLUE_GREY_900,
            text_align=ft.TextAlign.CENTER
        )

        # Botones estilizados
        boton_login = ft.ElevatedButton(
            text="Iniciar sesión",
            on_click=self.procesar_login,
            bgcolor=ft.Colors.BLUE,
            color=ft.Colors.WHITE
        )
        boton_registro = ft.ElevatedButton(
            text="Registrarse",
            on_click=self.procesar_registro,
            bgcolor=ft.Colors.GREEN,
            color=ft.Colors.WHITE
        )

        # Contenedor principal centrado
        contenedor = ft.Container(
            content=ft.Column(
                controls=[
                    titulo,
                    self.usuario,
                    self.clave,
                    ft.Row(
                        controls=[boton_login, boton_registro],
                        alignment=ft.MainAxisAlignment.CENTER,
                        spacing=20
                    ),
                    self.mensaje
                ],
                alignment=ft.MainAxisAlignment.CENTER,
                horizontal_alignment=ft.CrossAxisAlignment.CENTER,
                spacing=20
            ),
            width=400,
            padding=20,
            border_radius=10,
            bgcolor=ft.Colors.WHITE,
            shadow=ft.BoxShadow(
                spread_radius=1,
                blur_radius=10,
                color=ft.Colors.BLUE_GREY_200
            )
        )

        self.page.add(contenedor)
        self.page.update()

