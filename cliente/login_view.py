import flet as ft
from home_view import HomeView

class LoginView:
    def __init__(self, page: ft.Page, user):

        # Página principal da aplicação (objeto Flet)
        self.page = page

        # Cliente que será usado para comunicação com o servidor
        self.cliente = user

        # Campo de texto para o nome de usuário
        self.usuario = ft.TextField(label="Usuário", autofocus=True, color=ft.Colors.BLACK)

        # Campo de texto para a senha (oculto com password=True)
        self.clave = ft.TextField(label="Senha", password=True, color=ft.Colors.BLACK)

        # Texto para mensagens de status (erros, avisos, sucesso)
        self.mensaje = ft.Text("", color=ft.Colors.BLACK)

        # Permite que a janela seja fechada normalmente
        self.page.window.prevent_close = False

    def animar_mensaje_login(self, base="Procesando"):

        """
        Exibe uma animação simples no texto de mensagem
        enquanto o login está em andamento (pontos e ícones de relógio).
        Executa em uma thread separada para não travar a interface.
        """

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

        # Roda a animação em paralelo
        threading.Thread(target=animar, daemon=True).start()


    def procesar_login(self, e):

        """
        Valida os campos de entrada e envia os dados de login ao servidor.
        Mostra mensagens de sucesso ou erro.
        """

        nome_usuario = self.usuario.value.strip()
        password = self.clave.value.strip()

        # Verifica se ambos os campos foram preenchidos
        if not nome_usuario or not password:
            self.mensaje.value = "Usuário e senha são obrigatórios"
            self.page.update()
            return

        # Ativa animação enquanto o login é processado
        self._animar_texto = True
        self.animar_mensaje_login("Iniciando sessão")

        def tarea():
            try:
                # Inicia login no cliente
                self.cliente.login(nome_usuario)

                # Envia mensagem de login ao servidor
                resp = self.cliente._enviar_mensaje(f"LOGIN|{nome_usuario}|{password}")

                # Verifica a resposta do servidor
                if resp == "LOGIN_OK":
                    self._animar_texto = False
                    self.mensaje.value = "Acesso concedido"
                    self.page.clean()

                    # Redireciona para a tela inicial (HomeView)
                    HomeView(self.page, self.cliente, self.usuario.value).mostrar()
                else:
                    self._animar_texto = False
                    self.mensaje.value = f"❌ {resp}"

                self.page.update()
            except Exception as ex:
                self._animar_texto = False
                self.mensaje.value = f"❌ Erro: {str(ex)}"
                self.page.update()

        # Executa a tarefa em uma thread (para não congelar a interface)
        self.page.run_thread(tarea)

    # Abre a tela de registro de novo usuário.
    def procesar_registro(self, e):

        from register_view import RegisterView
        RegisterView(self.page, self.cliente).mostrar()

    # Monta e exibe a interface gráfica da tela de login.
    def mostrar(self):
        self.page.title = "MyFTP - Login"
        self.page.vertical_alignment = ft.MainAxisAlignment.CENTER
        self.page.horizontal_alignment = ft.CrossAxisAlignment.CENTER

        # Limpa a página antes de adicionar novos componentes
        self.page.controls.clear()

        # Cabeçalho estilizado
        titulo = ft.Text(
            "🔐 Bienvenido a MyFTP",
            size=28,
            weight="bold",
            color=ft.Colors.BLUE_GREY_900,
            text_align=ft.TextAlign.CENTER
        )

        # Botão de login
        boton_login = ft.ElevatedButton(
            text="Iniciar sesión",
            on_click=self.procesar_login,
            bgcolor=ft.Colors.BLUE,
            color=ft.Colors.WHITE
        )

        # Botão de registro
        boton_registro = ft.ElevatedButton(
            text="Registrarse",
            on_click=self.procesar_registro,
            bgcolor=ft.Colors.GREEN,
            color=ft.Colors.WHITE
        )

        # Contêiner principal com layout centralizado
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

        # # Adiciona o container na página e atualiza a UI
        self.page.add(contenedor)
        self.page.update()

