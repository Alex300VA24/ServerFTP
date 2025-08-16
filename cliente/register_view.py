import flet as ft
import threading
import time

class RegisterView:
    def __init__(self, page: ft.Page, cliente):
        self.page = page
        self.cliente = cliente

        self.usuario = ft.TextField(label="Nuevo usuario", autofocus=True, color=ft.Colors.BLACK)
        self.clave = ft.TextField(label="Nueva contraseña", password=True, color=ft.Colors.BLACK)
        self.mensaje = ft.Text("", text_align=ft.TextAlign.CENTER, color=ft.Colors.BLACK)

        self.page.window.prevent_close = False

    def animar_mensaje_registro(self, mensaje_base):
        relojes = ["🕛", "🕐", "🕑", "🕒", "🕓", "🕔", "🕕", "🕖", "🕗", "🕘", "🕙", "🕚"]
        puntos = ["", ".", "..", "..."]
        i = 0
        j = 0
        while getattr(self, "_animar_texto", False):
            texto = f"{mensaje_base} {puntos[i % len(puntos)]} {relojes[j % len(relojes)]}"
            self.mensaje.value = texto
            self.page.update()
            time.sleep(0.4)
            i += 1
            j += 1

    def registrar(self, e):
        username = self.usuario.value
        password = self.clave.value

        if len(username) < 5 or len(password) < 5:
            self.mensaje.value = "❌ El usuario y la contraseña deben tener al menos 5 caracteres."
            self.page.update()
            return

        self._animar_texto = True
        threading.Thread(target=self.animar_mensaje_registro, args=("Registrando usuario",), daemon=True).start()

        def tarea():
            try:
                resp = self.cliente._enviar_mensaje(f"REGISTER|{username}|{password}")
                self._animar_texto = False
                time.sleep(0.3)
                if resp == "REGISTER_OK":
                    self.mensaje.value = "✅ Registro exitoso. Redirigiendo al inicio de sesión..."
                    self.page.update()
                    time.sleep(1.5)
                    self.volver_login(None)  # Ir directamente al login
                else:
                    self.mensaje.value = f"❌ {resp}"
                self.page.update()
            except Exception as ex:
                self._animar_texto = False
                self.mensaje.value = f"❌ Error: {str(ex)}"
                self.page.update()

        threading.Thread(target=tarea, daemon=True).start()

    def volver_login(self, e):
        from login_view import LoginView
        LoginView(self.page, self.cliente).mostrar()

    def mostrar(self):
        self.page.title = "MyFTP - Registro"
        self.page.vertical_alignment = ft.MainAxisAlignment.CENTER
        self.page.horizontal_alignment = ft.CrossAxisAlignment.CENTER
        self.page.controls.clear()

        titulo = ft.Text(
            "📝 Registro de nuevo usuario",
            size=28,
            weight="bold",
            color=ft.Colors.BLUE_GREY_900,
            text_align=ft.TextAlign.CENTER
        )

        boton_registrar = ft.ElevatedButton(
            text="Registrar",
            on_click=self.registrar,
            bgcolor=ft.Colors.GREEN,
            color=ft.Colors.WHITE
        )
        boton_volver = ft.TextButton(
            text="Volver al inicio de sesión",
            on_click=self.volver_login
        )

        contenedor = ft.Container(
            content=ft.Column(
                controls=[
                    titulo,
                    self.usuario,
                    self.clave,
                    ft.Row(
                        controls=[boton_registrar, boton_volver],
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

