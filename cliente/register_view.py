import flet as ft
import threading
import time

class RegisterView:
    def __init__(self, page: ft.Page, cliente):

        # Página principal da aplicação (objeto Flet)
        self.page = page

        # Cliente para comunicação com o servidor
        self.cliente = cliente

        # Campos de entrada de usuário e senha
        self.usuario = ft.TextField(label="Novo usuário", autofocus=True, color=ft.Colors.BLACK)
        self.clave = ft.TextField(label="Nova senha", password=True, color=ft.Colors.BLACK)

        # Campo de texto para exibir mensagens de status
        self.mensaje = ft.Text("", text_align=ft.TextAlign.CENTER, color=ft.Colors.BLACK)

        # Permite que a janela seja fechada normalmente
        self.page.window.prevent_close = False

    def animar_mensaje_registro(self, mensaje_base):

        """
        Anima o texto da mensagem exibindo pontos e ícones de relógio
        para indicar que o registro está em andamento.
        """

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
        """
        Envia os dados de registro ao servidor e exibe o resultado.
        """
        username = self.usuario.value
        password = self.clave.value

        # Validação simples: usuário e senha devem ter pelo menos 5 caracteres
        if len(username) < 5 or len(password) < 5:
            self.mensaje.value = "O usuário e a senha devem ter pelo menos 5 caracteres."
            self.page.update()
            return

        # Inicia a animação de processamento
        self._animar_texto = True
        threading.Thread(target=self.animar_mensaje_registro, args=("Registrando usuario",), daemon=True).start()

        def tarea():
            try:
                # Envia comando de registro para o servidor
                resp = self.cliente._enviar_mensaje(f"REGISTER|{username}|{password}")
                self._animar_texto = False
                time.sleep(0.3)

                # Trata resposta recebida
                if resp == "REGISTER_OK":
                    self.mensaje.value = "✅ Registro concluído. Redirecionando para login..."
                    self.page.update()
                    time.sleep(1.5)
                    self.volver_login(None)  # # Vai direto para a tela de login
                else:
                    self.mensaje.value = f"❌ {resp}"
                self.page.update()
            except Exception as ex:
                # Exibe erros inesperados
                self._animar_texto = False
                self.mensaje.value = f"❌ Error: {str(ex)}"
                self.page.update()

        # Executa tarefa em thread separada
        threading.Thread(target=tarea, daemon=True).start()

    def volver_login(self, e):
        """
        Volta para a tela de login.
        """
        from login_view import LoginView
        LoginView(self.page, self.cliente).mostrar()

    def mostrar(self):
        """
        Monta e exibe a interface gráfica de registro de usuário.
        """
        self.page.title = "MyFTP - Registro"
        self.page.vertical_alignment = ft.MainAxisAlignment.CENTER
        self.page.horizontal_alignment = ft.CrossAxisAlignment.CENTER
        self.page.controls.clear()

        titulo = ft.Text(
            "📝 Registro de novo usuário",
            size=28,
            weight="bold",
            color=ft.Colors.BLUE_GREY_900,
            text_align=ft.TextAlign.CENTER
        )

        # Botão de registrar
        boton_registrar = ft.ElevatedButton(
            text="Registrar",
            on_click=self.registrar,
            bgcolor=ft.Colors.GREEN,
            color=ft.Colors.WHITE
        )

        # Botão de voltar ao login
        boton_volver = ft.TextButton(
            text="Voltar ao login",
            on_click=self.volver_login
        )

        # Layout centralizado com colunas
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

