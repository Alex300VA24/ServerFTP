import flet as ft
from login_view import LoginView
from client_ftp import FTPClient  # classe de comunicação

# Endereço IP e porta do servidor FTP
SERVER_IP = "192.168.3.38"
SERVER_PORT = 2121

def main(page: ft.Page):
    # Define dimensões iniciais da janela
    page.window_width = 500
    page.window_height = 400

    # Cria uma instância do cliente FTP
    cliente = FTPClient(SERVER_IP, SERVER_PORT)

    # Inicializa a tela de login, passando a página e o cliente
    LoginView(page, cliente).mostrar()

# Inicia a aplicação Flet chamando a função main
ft.app(target=main)
