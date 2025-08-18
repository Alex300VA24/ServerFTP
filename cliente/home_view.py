# Importacao de bibliotecas
import flet as ft
import os
import sys
import re
import time
from pathlib import Path
import webbrowser
import threading

# Agrega o path do diretório raiz do projeto ao sys.path
sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))
from servidor import auth


def es_nombre_valido(nombre: str) -> tuple[bool, str]:
    # Remove espaços no início e no fim
    nombre = nombre.strip()

    # Verifica se o nome está vazio
    if not nombre:
        return False, "O nome não pode estar vazio."

    # Verifica caracteres inválidos no nome
    if re.search(r'[\\/:*?"<>|]', nombre):
        return False, "O nome contém caracteres ilegais."

    return True, ""  # Nome válido

class HomeView:
    def __init__(self, page: ft.Page, user, nome):
        # Inicializa a interface da página FTP
        self.page = page
        self.user = user
        self.nome = nome

        # Coluna para exibir a lista de arquivos e pastas
        self.lista_directorio = ft.Column(spacing=5)

        # Texto de saída para logs ou mensagens
        self.output_text = ft.Text("", size=18)

        # Label mostrando o caminho atual
        self.ruta_label = ft.Text("", size=13, italic=True, color=ft.Colors.BLUE_GREY)

        # Caixa de texto para enviar comandos FTP
        self.input_box = ft.TextField(label="Comando FTP", width=400)

        # Flag para indicar se algum processo está em andamento
        self.processing = False

        # Define o caminho da pasta "home" do projeto e garante que exista
        self.home_path = Path(__file__).resolve().parents[1] / "home"
        self.home_path.mkdir(exist_ok=True)

        # Snapshot da última lista de arquivos/pastas, para detecção de mudanças
        self.last_snapshot = set()

        # Impede fechamento da janela pelo usuário
        self.page.window.prevent_close = True

        # Controlador para animar pontos de processamento
        self._animar_texto = False

        # Pasta atual mostrada na interface (inicialmente a home)
        self.ruta_actual = self.home_path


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
        # Inicia a escuta de mensagens do servidor para atualizar a home
        self.user.iniciar_escucha(self.recibir_mensaje_home)

        # Configura título e tamanho da janela
        self.page.title = "MyFTP - Panel Principal"
        self.page.window_width = 900
        self.page.window_height = 600
        self.page.scroll = ft.ScrollMode.AUTO

        # Lista principal da home com espaçamento e padding
        self.lista_home = ft.ListView(expand=True, spacing=5, padding=10)
        self._render_home()  # Renderiza os arquivos/pastas da home inicialmente

        # Coluna da esquerda (painel de pastas)
        columna_izquierda = ft.Container(
            content=ft.Column(
                [
                    ft.Row([
                        ft.Text("Carpeta Home", weight=ft.FontWeight.BOLD),
                        ft.IconButton(
                            icon=ft.Icons.REFRESH,
                            tooltip="Recargar",
                            # Botão para recarregar a home sem atualizar o label do caminho
                            on_click=lambda e: self._render_home(self.home_path, actualizar_ruta_label=False)
                        )
                    ]),
                    ft.Divider(),
                    self.lista_home  # Lista de arquivos/pastas da home
                ],
                expand=True
            ),
            width=400,
            bgcolor=self.page.bgcolor,
            padding=10
        )

        # Barra de ferramentas com botões de ações
        barra_herramientas = ft.Row([
            ft.IconButton(icon=ft.Icons.CREATE_NEW_FOLDER, tooltip="Criar diretorio", on_click=self.crear_carpeta),
            ft.IconButton(icon=ft.Icons.DELETE, tooltip="Excluir", on_click=self.eliminar_item),
            ft.IconButton(icon=ft.Icons.UPLOAD_FILE, tooltip="Carregar arquivo", on_click=self.subir_archivo_desde_dialogo),
            ft.IconButton(icon=ft.Icons.DOWNLOAD, tooltip="Baixar arquivo", on_click=self.descargar_archivo_dialogo),
            ft.IconButton(
                icon=ft.Icons.REFRESH,
                tooltip="Recargar",
                on_click=lambda e: self.cargar_directorio()  # Recarrega o diretório atual
            )
        ], alignment=ft.MainAxisAlignment.START)

        # Painel de conteúdo à direita (barra ferramentas + lista de arquivos + saída)
        panel_contenido = ft.Column([
            barra_herramientas,
            self.ruta_label,       # Label do caminho atual
            self.lista_directorio, # Lista de arquivos/pastas do diretório atual
            ft.Divider(),
            self.output_text       # Área de saída para logs/mensagens
        ], expand=True)

        # Container da direita
        columna_derecha = ft.Container(
            content=panel_contenido,
            padding=10,
            expand=True,
            bgcolor=self.page.bgcolor
        )

        # Layout principal: esquerda + separador + direita
        layout = ft.Row([
            columna_izquierda,
            ft.VerticalDivider(width=1),
            columna_derecha
        ], expand=True)

        # Limpa controles atuais da página e adiciona o layout
        self.page.controls.clear()
        self.page.add(layout, ft.Button("Cerrar Sesión", on_click=self.logout))

        # Carrega o diretório atual na interface
        self.cargar_directorio()
        self.page.update()

        # Monitora alterações de arquivos/pastas em segundo plano
        threading.Thread(target=self._monitorear_cambios, daemon=True).start()


    def _render_home(self, ruta=None, actualizar_ruta_label=True):
        """Renderiza el contenido de la carpeta actual o de otra ruta"""
        if ruta is None:
            ruta = self.ruta_actual

        # Limpa a lista de itens da home
        self.lista_home.controls.clear()

        # Botão para subir um nível se não estivermos na home
        if ruta != self.home_path and ruta == self.ruta_actual:
            self.lista_home.controls.append(
                ft.ListTile(
                    title=ft.Text(".. (Subir)"),
                    leading=ft.Icon(ft.Icons.ARROW_BACK),
                    on_click=lambda e: self.navegar_local(self.ruta_actual.parent),
                    hover_color=ft.Colors.with_opacity(0.1, ft.Colors.PRIMARY),
                )
            )

        # Itera sobre cada item na pasta e cria ListTile correspondente
        for item in sorted(ruta.iterdir()):
            # Seleção de ícone e cor baseado no tipo de arquivo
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

            # Cria handler seguro para clique
            handler = lambda e, it=item: self.navegar_local(it)

            # Adiciona o item à lista da home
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
            self._render_home(item) # Atualiza a lista de arquivos da nova pasta
        else:
            webbrowser.open(str(item)) # Abre arquivos no navegador ou programa padrão
        self.page.update()

    def recibir_mensaje_home(self, mensaje: str):
        """Processa mensagens de notificação recebidas do servidor"""
        if mensaje.startswith("NOTIFY|"):
            remitente = self.user.procesar_notify(mensaje)
            if remitente:
                self.mostrar_dialogo_notify(remitente) # Mostra diálogo de notificação


    def cargar_directorio(self):
        """Carrega o conteúdo do diretório remoto do usuário"""
        def tarea():
            self._animar_texto = True
            self.animar_output_texto("Carregando diretorio") # Mostra animação de carregamento

            try:
                # Obtém a lista de itens do diretório remoto
                items = self.user.listar_directorio()
                self.lista_directorio.controls.clear()

                if not items:
                    # Caso o diretório esteja vazio, mostra mensagem
                    self.lista_directorio.controls.append(
                        ft.Text("Diretorio vacío", color=ft.Colors.GREY_400)
                    )
                else:
                    # Itera sobre os itens do diretório e adiciona à lista
                    for item in items:
                        # Botão para subir um nível
                        if item == "..":
                            self.lista_directorio.controls.append(
                                ft.ListTile(
                                    title=ft.Text(".."),
                                    leading=ft.Icon(ft.Icons.FOLDER_OPEN),
                                    on_click=lambda e, x="..": self.navegar(x),
                                )
                            )
                            continue
                        
                        # Define ícone e cor baseado no tipo
                        is_folder = "." not in item
                        icono = ft.Icons.FOLDER if is_folder else ft.Icons.INSERT_DRIVE_FILE
                        color_icono = ft.Colors.AMBER_300 if is_folder else ft.Colors.BLUE_300
                        
                        # Adiciona item à lista de diretório
                        self.lista_directorio.controls.append(
                            ft.ListTile(
                                title=ft.Text(item, overflow=ft.TextOverflow.ELLIPSIS),
                                leading=ft.Icon(icono, color=color_icono),
                                on_click=lambda e, x=item: self.navegar(x),
                                dense=True,
                                hover_color=ft.Colors.with_opacity(0.1, ft.Colors.PRIMARY),
                            )
                        )
                # Atualiza label de caminho
                self.ruta_label.value = f"📂 Ruta: {self.user.obtener_ruta_actual()}"

            except Exception as ex:
                self.output_text.value = f"❌ Erro caregando diretorio: {str(ex)}"
            finally:
                self.output_text.value = ""
                self._animar_texto = False
                self.page.update()

        # Executa a tarefa em thread separada para não travar a interface
        self.page.run_thread(tarea)


    def navegar(self, nombre):
        """Navega para pasta ou identifica arquivo remoto"""
        if self.processing:
            return  # Evita navegação simultânea
        self.processing = True
        try:
            if nombre == "..":
                # Sobe um nível no diretório remoto
                if self.user.cambiar_directorio(".."):
                    self.output_text.value = "Subiu um nivel."
                    self.cargar_directorio()
            elif "." not in nombre:
                # Entra em uma subpasta
                if self.user.cambiar_directorio(nombre):
                    self.output_text.value = f"Entrou a '{nombre}'"
                    self.cargar_directorio()
                else:
                    self.output_text.value = f"Erro ao entrar a '{nombre}'"
            else:
                # Caso seja arquivo
                self.output_text.value = f"'{nombre}' é um arquivo."
            self.page.update()
        finally:
            self.processing = False

    def logout(self, e):
        """Fecha a sessão do usuário e retorna para a tela de login"""
        self._animar_texto = True
        self.animar_output_texto("Fechando sesión")  # Mostra animação de saída

        def tarea():
            try:
                # Envia comando LOGOUT para o servidor
                self.user._enviar_mensaje(f"LOGOUT|{self.nome}")
            except Exception as ex:
                self.output_text.value = f"❌ Erro ao fechar sesión: {str(ex)}"
                return
            finally:
                self._animar_texto = False

            from login_view import LoginView
            self.page.controls.clear()  # Limpa todos os controles da página

            # Restabelece alinhamento central
            self.page.vertical_alignment = ft.MainAxisAlignment.CENTER
            self.page.horizontal_alignment = ft.CrossAxisAlignment.CENTER

            # Mostra a tela de login
            LoginView(self.page, self.user).mostrar()

        # Executa em thread separada
        self.page.run_thread(tarea)


    def crear_carpeta(self, e):
        """Cria uma nova pasta no servidor FTP com validação de nome"""
        input_nombre = ft.TextField(
            label="Nome do directorio",
            autofocus=True,
            hint_text="Ex: MiProyecto",
            border_color=ft.Colors.PRIMARY
        )
        # Função para fechar diálogo
        def cerrar_dialogo(e=None):
            main_dialog.open = False
            self.page.update()
        
        def confirmar_creacion(e):
            nombre = input_nombre.value.strip().lower()  # normalizamos a minúsculas
            print(f'Intento de creación: "{nombre}"')

            # Valida caracteres e nome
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

            # Verifica existência da pasta no servidor (ignorando maiúsculas/minúsculas)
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
                # Cria a pasta no servidor
                resp = self.user.crear_directorio(nombre)
                if resp.startswith("MKDIR_OK"):  
                    # Obtém o nome final retornado pelo servidor
                    if "|" in resp:
                        _, nombre_creado = resp.split("|", 1)
                    else:
                        nombre_creado = nombre
                    respuesta = f"Carpeta '{nombre_creado}' creada correctamente."
                else:
                    raise Exception(resp)
                
                # Atualiza interface e lista de diretório
                self.output_text.value = respuesta
                self.cargar_directorio()
                cerrar_dialogo()
                
                # Mostra notificação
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


        # Configura diálogo principal
        main_dialog = ft.AlertDialog(
            title=ft.Text("Novo Diretorio", weight=ft.FontWeight.BOLD),
            content=ft.Column([
                input_nombre,
                ft.Text("Digite um nome sem caracteres especiais", size=12, color=ft.Colors.GREY)
            ], tight=True),
            actions=[
                ft.TextButton("Cancelar", 
                    style=ft.ButtonStyle(color=ft.Colors.ERROR),
                    on_click=cerrar_dialogo
                ),
                ft.FilledButton("Criar",
                    icon=ft.Icons.CREATE_NEW_FOLDER,
                    on_click=confirmar_creacion
                )
            ],
            actions_alignment=ft.MainAxisAlignment.END,
            modal=True,
            shape=ft.RoundedRectangleBorder(radius=10)
        )
        
        # Mostra o diálogo na tela
        self.page.overlay.clear()
        self.page.overlay.append(main_dialog)
        main_dialog.open = True
        self.page.update()


    def eliminar_item(self, e):
        """Abre um diálogo para eliminar arquivos ou pastas do servidor FTP"""
        input_nombre = ft.TextField(
            label="Nome do arquivo/diretorio",
            autofocus=True,
            hint_text="Ex: documento.txt",
            suffix_icon=ft.Icons.WARNING_AMBER,
            border_color=ft.Colors.ERROR
        )
        
        # Função para fechar o diálogo
        def cerrar_dialogo(e=None):
            delete_dialog.open = False
            self.page.update()
        
        def confirmar_eliminacion(e):
            nombre = input_nombre.value.strip()
            print(f"Tentando eliminar: {nombre}")  # Debug

            if not nombre:
                input_nombre.error_text = "¡Você deve especificar um nome!"
                delete_dialog.update()
                return

            # Validar existência do item no FTP
            elementos_existentes = [x.lower() for x in self.user.listar_directorio()]
            if nombre.lower() not in elementos_existentes:
                error_dialog = ft.AlertDialog(
                    title=ft.Text("Error", color=ft.Colors.ERROR),
                    content=ft.Text(f"O elemento não existe '{nombre}' no diretório atual."),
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
            
            # Sim é diretorio, validar si é vacía
            if "." not in nombre:  # é diretorio
                if not self.user.carpeta_vacia(nombre):
                    error_dialog = ft.AlertDialog(
                        title=ft.Text("Carpeta não vazia", color=ft.Colors.ERROR),
                        content=ft.Text(f"A pasta '{nombre}' contém itens. Elimine-os primeiro."),
                        actions=[ft.TextButton("Ok",
                            on_click=lambda e: (setattr(error_dialog, 'open', False), self.page.update()))],
                        shape=ft.RoundedRectangleBorder(radius=8)
                    )
                    self.page.overlay.append(error_dialog)
                    error_dialog.open = True
                    self.page.update()
                    return


            # Mostrar animação de processo
            self._animar_texto = True
            self.animar_output_texto("Eliminando")
            
            # Função em thread para não travar interface
            def tarea():
                try:
                    # Detecta se é arquivo ou pasta pelo nome
                    if "." in nombre:
                        respuesta = self.user.eliminar_archivo(nombre)
                    else:
                        respuesta = self.user.eliminar_directorio(nombre)

                    print(f"Respuesta do servidor: {respuesta}")  # Debug
                    self.output_text.value = respuesta
                    self.cargar_directorio() # Atualiza lista de diretório
                    cerrar_dialogo()

                    # Mostra SnackBar de sucesso
                    self.page.snack_bar = ft.SnackBar(
                        content=ft.Text(f"'{nombre}' excluido", color=ft.Colors.ON_ERROR_CONTAINER),
                        bgcolor=ft.Colors.ERROR_CONTAINER,
                        duration=2000
                    )
                    self.page.snack_bar.open = True
                except Exception as ex:
                    print(f"Error al eliminar: {ex}")
                    self.output_text.value = f"Erro: {str(ex)}"
                finally:
                    self._animar_texto = False
                    self.page.update()

            self.page.run_thread(tarea)


        # Configura diálogo de confirmação de exclusão
        delete_dialog = ft.AlertDialog(
            title=ft.Text("Confirmar exclusão", color=ft.Colors.ERROR),
            content=ft.Column([
                ft.Text("Esta ação não pode ser desfeita", color=ft.Colors.ERROR),
                input_nombre,
                ft.Text("Digite o nome exato do item", size=12, color=ft.Colors.GREY)
            ], spacing=10),
            actions=[
                ft.TextButton("Cancelar",
                    style=ft.ButtonStyle(color=ft.Colors.PRIMARY),
                    on_click=cerrar_dialogo
                ),
                ft.FilledButton("Excluir",
                    icon=ft.Icons.DELETE_FOREVER,
                    style=ft.ButtonStyle(bgcolor=ft.Colors.ERROR),
                    on_click=confirmar_eliminacion
                )
            ],
            actions_alignment=ft.MainAxisAlignment.END,
            modal=True,
            shape=ft.RoundedRectangleBorder(radius=10)
        )
        
        # Mostra o diálogo na tela 
        self.page.overlay.clear()
        self.page.overlay.append(delete_dialog)
        delete_dialog.open = True
        self.page.update()

    def subir_archivo_desde_dialogo(self, e):
        """Abre un diálogo para seleccionar un archivo local y subirlo al servidor FTP"""
        def manejar_archivo_seleccionado(result):
            if not result.files:
                return # No se seleccionó archivo
            archivo_local = result.files[0].path
            nombre_original = os.path.basename(archivo_local)
            nombre_final = nombre_original

            # Obter lista de arquivos/diretorio em FTP
            existentes = self.user.listar_directorio()
            base, ext = os.path.splitext(nombre_original)
            contador = 1

            # Se já existir, gere nomes com _1, _2, _3, ...
            while nombre_final in existentes:
                nombre_final = f"{base}_{contador}{ext}"
                contador += 1

            print(f"Nome final para upload: {nombre_final}")

            self._animar_texto = True
            self.animar_output_texto("Carregando arquivo")

            # Função encadeada para carregar arquivo sem bloquear a IU
            def tarea():
                try:
                    self.user.subir_archivo(archivo_local, nombre_final)
                    self._animar_texto = False
                    time.sleep(0.6)
                    self.output_text.value = f"✅ Arquivo '{nombre_final}' carregado com éxito."
                    self.cargar_directorio() # Refrescar lista del directorio
                except Exception as ex:
                    self._animar_texto = False
                    time.sleep(0.6)
                    self.output_text.value = f"❌ Erro ao carregar: {str(ex)}"
                finally:
                    self.page.update()

            self.page.run_thread(tarea) # Execute a tarefa em segundo plano

        # Abra o FilePicker para selecionar o arquivo
        file_picker = ft.FilePicker(on_result=manejar_archivo_seleccionado)
        self.page.overlay.append(file_picker)
        self.page.update()

        # Usar en FilePicker
        file_picker.pick_files(
            allow_multiple=False,
            initial_directory=self.home_path
        )

        

    def descargar_archivo_dialogo(self, e):
        """Abre un diálogo para ingresar el nombre de un archivo en el FTP y descargarlo"""

        input_nombre = ft.TextField(
            label="Nome do arquivo para baixar",
            hint_text="Ej: notas.txt",
            autofocus=True
        )

        # Función para cerrar el diálogo
        def cerrar_dialogo(e=None):
            dialog.open = False
            self.page.update()

        # Función para confirmar la descarga
        def confirmar_descarga(e):
            nombre_archivo = input_nombre.value.strip()
            if not nombre_archivo:
                input_nombre.error_text = "Por favor, insira um nome válido"
                dialog.update()
                return

            # Validar que el archivo exista en el FTP
            elementos_existentes = [x.lower() for x in self.user.listar_directorio()]
            if nombre_archivo.lower() not in elementos_existentes:
                error_dialog = ft.AlertDialog(
                    title=ft.Text("Error", color=ft.Colors.ERROR),
                    content=ft.Text(f"O arquivo não existe '{nombre_archivo}' no diretório atual."),
                    actions=[ft.TextButton("Entendido",
                        on_click=lambda e: (setattr(error_dialog, 'open', False), self.page.update()))
                    ],
                    shape=ft.RoundedRectangleBorder(radius=8)
                )
                self.page.overlay.append(error_dialog)
                error_dialog.open = True
                self.page.update()
                return

            # Validar que no sea una carpeta
            if "." not in nombre_archivo:
                error_dialog = ft.AlertDialog(
                    title=ft.Text("Error", color=ft.Colors.ERROR),
                    content=ft.Text("Por favor, digite o nome de um arquivo, não de uma pasta."),
                    actions=[ft.TextButton("Entendido",
                        on_click=lambda e: (setattr(error_dialog, 'open', False), self.page.update()))
                    ],
                    shape=ft.RoundedRectangleBorder(radius=8)
                )
                self.page.overlay.append(error_dialog)
                error_dialog.open = True
                self.page.update()
                return

            # Animación de progreso
            self._animar_texto = True
            self.animar_output_texto("Baixando arquivo")

            # Función en thread para descargar sin bloquear UI
            def tarea():
                try:
                    from pathlib import Path
                    carpeta_home = Path(self.home_path).resolve()
                    destino = carpeta_home / nombre_archivo

                    # Si ya existe un archivo con el mismo nombre, agregar sufijo (_nuevo1, _nuevo2, ...)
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

                    # Descargar usando la función del cliente FTP
                    self.user.descargar_archivo(nombre_archivo, str(destino))

                    self.output_text.value = f"✅ Arquivo '{nombre_archivo}' baixado com éxito"
                    cerrar_dialogo()
                except Exception as ex:
                    self.output_text.value = f"❌ Erro ao baixar: {str(ex)}"
                finally:
                    self._animar_texto = False
                    self.page.update()

            self.page.run_thread(tarea)

        # Configurar diálogo
        dialog = ft.AlertDialog(
            title=ft.Text("Baixar arquivo"),
            content=input_nombre,
            actions=[
                ft.TextButton("Cancelar", on_click=cerrar_dialogo),
                ft.FilledButton("Baixar", icon=ft.Icons.DOWNLOAD, on_click=confirmar_descarga)
            ],
            modal=True
        )

        self.page.overlay.clear()
        self.page.overlay.append(dialog)
        dialog.open = True
        self.page.update()


