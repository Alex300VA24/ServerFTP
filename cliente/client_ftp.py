# Importacao de bibliotecas
import os
import socket
import threading
import base64

class FTPClient:
    def __init__(self, server_ip: str, server_port: int, buffer_size: int = 4096):
        # Inicializa cliente UDP com IP, porta e tamanho do buffer
        self.server_ip = server_ip
        self.server_port = server_port
        self.buffer_size = buffer_size
        self.reintentos = 5  # número máximo de tentativas em caso de timeout
        self.sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        self.sock.settimeout(5)  # timeout para receber resposta do servidor
        self.seq_actual = 0  # contador de sequência de mensagens
        self.username = None
        self.ruta_actual = []  # histórico de diretórios atuais
        self.listeners = []  # callbacks para receber mensagens do servidor

        # Thread para escutar mensagens do servidor em background
        threading.Thread(target=self._loop_escucha, daemon=True).start()

    def login(self, username: str):
        # Define o usuário atual
        self.username = username

    def _loop_escucha(self):
        # Loop infinito que escuta mensagens do servidor
        while True:
            try:
                data, _ = self.sock.recvfrom(self.buffer_size)
                mensaje = data.decode()
                # Chama todos os callbacks registrados
                for f in self.listeners:
                    f(mensaje)
            except:
                pass  # ignora erros de timeout ou socket

    def _enviar_mensaje(self, mensaje: str) -> str:
        # Envia mensagem com SEQ e espera resposta
        intentos = 0
        while intentos < self.reintentos:
            mensaje_completo = f"SEQ={self.seq_actual}|{mensaje}"
            try:
                self.sock.sendto(mensaje_completo.encode(), (self.server_ip, self.server_port))
                respuesta, _ = self.sock.recvfrom(self.buffer_size)
                respuesta_str = respuesta.decode()

                # Verifica SEQ_ACK
                if respuesta_str.startswith(f"SEQ_ACK={self.seq_actual}|"):
                    self.seq_actual += 1
                    return respuesta_str.split("|", 1)[1]
            except socket.timeout:
                # Trunca mensagem longa para log
                max_len = 10
                partes = mensaje_completo.split("|")
                if len(partes[-1]) > max_len:
                    partes[-1] = partes[-1][:max_len] + "..."
                mensaje_truncado = "|".join(partes)
                print(f"[INTENTO {intentos+1}] Timeout ao enviar: {mensaje_truncado}")

            intentos += 1
        return "ERROR|Timeout"

    def obtener_ruta_actual(self):
        # Retorna a rota atual como string
        return "/" + "/".join(self.ruta_actual) if self.ruta_actual else "/"

    def cambiar_directorio(self, subcarpeta: str) -> bool:
        # Envia comando CD ao servidor e atualiza histórico local
        resp = self._enviar_mensaje(f"CD|{self.username}|{subcarpeta}")
        if resp.startswith("CD_OK|"):
            if subcarpeta == ".." and self.ruta_actual:
                self.ruta_actual.pop()
            else:
                self.ruta_actual.append(subcarpeta)
            return True
        return False

    def listar_directorio(self):
        # Lista arquivos e pastas do diretório atual
        respuesta = self._enviar_mensaje(f"LS|{self.username}")
        if respuesta.startswith("LS|"):
            archivos = respuesta.split("|")[1:]
            archivos = [a for a in archivos if a.strip()]
            # Ajusta a presença de ".." conforme posição no diretório
            if not self.ruta_actual:
                archivos = [a for a in archivos if a != ".."]
            elif ".." not in archivos:
                archivos.insert(0, "..")
            return archivos
        return []
    
    
    def carpeta_vacia(self, nombre_carpeta: str) -> bool:
        try:
            # Entre no diretorio
            self.cambiar_directorio(nombre_carpeta)
            contenido = self.listar_directorio()
            contenido = [x for x in contenido if x != ".."]
            return len(contenido) == 0
        except Exception as ex:
            print(f"Erro ao verificar carpeta: {ex}")
            return False
        finally:
            # Sempre volte para o pai
            try:
                self.cambiar_directorio("..")
            except Exception as ex:
                print(f"Erro ao voltar: {ex}")



    def crear_directorio(self, nombre):
        # Envia comando MKDIR
        return self._enviar_mensaje(f"MKDIR|{self.username}|{nombre}")

    def eliminar_directorio(self, nombre):
        # Envia comando RMDIR
        return self._enviar_mensaje(f"RMDIR|{self.username}|{nombre}")

    def eliminar_archivo(self, nombre):
        # Envia comando RM
        return self._enviar_mensaje(f"RM|{self.username}|{nombre}")

    def subir_archivo(self, path_local, nombre_remoto=None):
        # Lê arquivo local e divide em blocos de 1024 bytes
        with open(path_local, "rb") as f:
            data = f.read()

        nombre = nombre_remoto if nombre_remoto else os.path.basename(path_local)
        bloques = [data[i:i+1024] for i in range(0, len(data), 1024)]

        # Envia comandos PUT_START, PUT_BLOCK e PUT_END
        self._enviar_mensaje(f"PUT_START|{self.username}|{nombre}|{len(bloques)}")
        for i, bloque in enumerate(bloques):
            data_b64 = base64.b64encode(bloque).decode()
            self._enviar_mensaje(f"PUT_BLOCK|{self.username}|{nombre}|{i}|{data_b64}")
        return self._enviar_mensaje(f"PUT_END|{self.username}|{nombre}")

    def descargar_archivo(self, nombre, destino):
        # Inicia download e recebe blocos do servidor
        respuesta = self._enviar_mensaje(f"GET_START|{self.username}|{nombre}")
        if not respuesta.startswith("GET_READY"):
            raise Exception("Erro ao iniciar download")
        _, _, total_str = respuesta.split("|")
        total_bloques = int(total_str)
        bloques = {}

        for i in range(total_bloques):
            for intento in range(5):
                resp = self._enviar_mensaje(f"GET_ACK|{self.username}|{nombre}|{i}")
                if resp.startswith("GET_BLOCK|"):
                    _, _, id_str, data_b64 = resp.split("|", 3)
                    if int(id_str) == i:
                        bloques[i] = base64.b64decode(data_b64)
                        break
            else:
                raise Exception(f"Bloco {i} não recebido")

        # Reconstrói arquivo no destino
        with open(destino, "wb") as f:
            for i in range(total_bloques):
                f.write(bloques.get(i, b""))

    def iniciar_escucha(self, callback):
        # Adiciona callback para receber mensagens do servidor
        if callback not in self.listeners:
            self.listeners.append(callback)
