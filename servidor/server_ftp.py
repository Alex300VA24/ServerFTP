# Importacao de bibliotecas
import socket
import threading
import os
import math
import base64
from auth import inicializar_bd, registrar_usuario, verificar_credenciales, activar_usuario, desactivar_usuario
from utils import inicializar_directorios, directorios_actuales


# Class ServerChatFTP
class ServerFTP:
    # Inicializa o servidor UDP, cria socket, lock e estruturas de controle
    def __init__(self, ip="192.168.3.38", port=2121, buffer_size=4096):
        self.ip = ip
        self.port = port
        self.buffer_size = buffer_size
        self.sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        self.lock = threading.Lock() # usa threading.Lock() para evitar conflitos entre threads

        self.clientes_conectados = {}  
        self.archivos_en_recepcion = {}
        self.archivos_en_envio = {}
        self.cache_respuestas = {}
        self.directorios_actuales = {}

    # Inicia o servidor UDP, banco de dados e diretórios
    def start(self):
        inicializar_bd()
        inicializar_directorios()

        self.sock.bind((self.ip, self.port))
        print(f"Servidor UDP escutando {self.ip}:{self.port}")

        while True:
            try:
                data, addr = self.sock.recvfrom(self.buffer_size)
                # usa threads daemon para processar cada mensagem em paralelo
                threading.Thread(target=self.handle_message, args=(data, addr), daemon=True).start()
            except Exception as e:
                print("Erro do servidor:", e)


    # Trata uma mensagem recebida de um cliente
    def handle_message(self, data, addr):
        try:
            mensaje_completo = data.decode()
            if not mensaje_completo.startswith("SEQ="):
                self.send(addr, "ERROR | Número de sequência ausente (SEQ)", seq=None)
                return

            try:
                encabezado, mensaje = mensaje_completo.split("|", 1)
                seq = int(encabezado.split("=")[1])
            except:
                self.send(addr, "ERROR|Formato SEQ inválido", seq=0)
                return

            # Reintento
            ultimo_seq, ultima_respuesta = self.cache_respuestas.get(addr, (-1, None))
            if seq == ultimo_seq:
                # implementa confiabilidade no UDP usando números de sequência (SEQ)
                print(f"[REPETIR] Reenviando SEQ={seq} a {addr}")
                self.send(addr, ultima_respuesta, seq)
                return

            # Registrar nuevo SEQ
            print(f"[RECEBIDO] {addr} → {mensaje}")
            respuesta = self.dispatch_command(mensaje, addr, seq)
            self.cache_respuestas[addr] = (seq, respuesta)

            if respuesta:
                self.send(addr, respuesta, seq)
        except Exception as e:
            print("[ERRO] em handle_message:", e)

    # Envia mensagem ao cliente, incluindo confirmação de sequência (SEQ_ACK)
    def send(self, addr, mensaje, seq):
        if seq is not None:
            mensaje = f"SEQ_ACK={seq}|{mensaje}"
        self.sock.sendto(mensaje.encode(), addr)

        # Encaminha (despacha) o comando recebido para a função correspondente
    def dispatch_command(self, mensaje, addr, seq):
        if mensaje.startswith("REGISTER|"):
            # Registro de um novo usuário
            return self.cmd_register(mensaje)
        elif mensaje.startswith("LOGIN|"):
            # Login do usuário (associa IP/porta ao usuário)
            return self.cmd_login(mensaje, addr)
        elif mensaje.startswith("LOGOUT|"):
            # Logout do usuário (encerra sessão)
            return self.cmd_logout(mensaje)
        elif mensaje.startswith("LS|"):
            # Lista os arquivos/diretórios do diretório atual
            return self.cmd_ls(mensaje)
        elif mensaje.startswith("CD|"):
            # Troca o diretório atual
            return self.cmd_cd(mensaje)
        elif mensaje.startswith("PUT_START|"):
            # Inicia processo de upload de arquivo
            return self.cmd_put_start(mensaje, addr)
        elif mensaje.startswith("PUT_BLOCK|"):
            # Recebe um bloco de dados do upload
            return self.cmd_put_block(mensaje, addr)
        elif mensaje.startswith("PUT_END|"):
            # Finaliza upload do arquivo
            return self.cmd_put_end(addr)
        elif mensaje.startswith("MKDIR|"):
            # Cria um novo diretório
            return self.cmd_mkdir(mensaje)
        elif mensaje.startswith("RMDIR|"):
            # Remove um diretório existente
            return self.cmd_rmdir(mensaje)
        elif mensaje.startswith("RM|"):
            # Remove um arquivo
            return self.cmd_rm(mensaje)
        elif mensaje.startswith("GET_START|"):
            # Inicia processo de download de arquivo (envio ao cliente)
            return self.cmd_get_start(mensaje, addr, seq)
        elif mensaje.startswith("GET_ACK|"):
            # Recebe confirmação (ACK) do cliente durante download
            return self.cmd_get_ack(mensaje, addr, seq)
        else:
            # Comando inválido ou desconhecido
            return "ERROR|Comando inválido"

    # Implementação dos comandos FTP/Chat

    def cmd_register(self, mensaje):
        # Divide a mensagem em partes: "REGISTER|usuario|senha"
        _, username, password = mensaje.split("|")

        # Registra o usuário no sistema
        return registrar_usuario(username, password)

    def cmd_login(self, mensaje, addr):
        # Divide a mensagem em partes: "LOGIN|usuario|senha"
        _, username, password = mensaje.split("|")

        # Verifica se as credenciais são válidas
        if verificar_credenciales(username, password):
            # Ativa o usuário no banco de dados
            activar_usuario(username)

            # Guarda o endereço do cliente (IP, porta) de forma concorrente
            with self.lock:
                self.clientes_conectados[username] = addr

            # Cria o diretório do usuário, caso não exista
            ruta = os.path.join("usuarios", username)
            if not os.path.exists(ruta):
                os.makedirs(ruta)

            # Define o diretório atual do usuário
            self.directorios_actuales[username] = os.path.abspath(ruta)
            return "LOGIN_OK"
        # Se a verificação falhar, retorna erro
        return "ERROR|Credenciales inválidas"

    def cmd_logout(self, mensaje):
        # Divide a mensagem: "LOGOUT|usuario"
        _, username = mensaje.split("|")

        # Marca o usuário como inativo no banco de dados
        desactivar_usuario(username)

        # Remove o cliente das listas de conectados e diretórios ativos
        with self.lock:
            self.clientes_conectados.pop(username, None)
            self.directorios_actuales.pop(username, None)
        return "LOGOUT_OK"

    def cmd_ls(self, mensaje):
        # Divide a mensagem: "LS|usuario"
        _, usuario = mensaje.split("|")

        # Obtém o diretório atual do usuário
        ruta = self.directorios_actuales.get(usuario)
        if not ruta or not os.path.exists(ruta):
            return "ERROR|Directorio no encontrado."
        
        # Lista os arquivos e pastas no diretório
        archivos = os.listdir(ruta)
        base = os.path.abspath(os.path.join("usuarios", usuario))
        respuesta = "LS"

        # Se não estamos no diretório base, adiciona opção de voltar (..)
        if os.path.abspath(ruta) != base:
            respuesta += "|.."

        # Adiciona os arquivos e pastas à resposta
        if archivos:
            respuesta += "|" + "|".join(archivos)
        return respuesta

    def cmd_cd(self, mensaje):
        # Divide a mensagem: "CD|usuario|diretorio_relativo"
        _, usuario, ruta_rel = mensaje.split("|")
        base = os.path.abspath(os.path.join("usuarios", usuario))
        actual = self.directorios_actuales.get(usuario, base)

        # Calcula a nova rota absoluta a partir da atual
        nueva = os.path.abspath(os.path.join(actual, ruta_rel))

        # Verifica se a nova rota ainda está dentro da pasta base do usuário
        if os.path.commonpath([base]) != os.path.commonpath([base, nueva]):
            return "ERROR|Não é permitido subir além do diretório raiz."
        
        # Verifica se a nova rota é um diretório válido
        if not os.path.isdir(nueva):
            return "ERROR|Diretório não existe."
        
        # Atualiza o diretório atual do usuário
        self.directorios_actuales[usuario] = nueva

        # Retorna o caminho relativo para exibir no cliente
        relpath = os.path.relpath(nueva, base)
        return f"CD_OK|{relpath}"

    
    def cmd_get_start(self, mensaje, addr, seq):
        # Extrai os parâmetros da mensagem (comando, usuário e nome do arquivo)
        _, usuario, nombre = mensaje.split("|")
        
        # Obtém o diretório atual do usuário
        actual = self.directorios_actuales.get(usuario)
        ruta_archivo = os.path.join(actual, nombre)

        # Verifica se o arquivo existe no servidor
        if not os.path.exists(ruta_archivo):
            respuesta = "ERROR|Arquivo não encontrado"
            # Armazena a resposta em cache para retransmissão se necessário
            self.cache_respuestas[addr] = (seq, respuesta)
            return respuesta

        # Lê o conteúdo do arquivo em modo binário
        with open(ruta_archivo, 'rb') as f:
            contenido = f.read()

        # Divide o arquivo em blocos de 1024 bytes
        bloques = [contenido[i:i+1024] for i in range(0, len(contenido), 1024)]

        # Salva as informações de envio para esse cliente
        self.archivos_en_envio[addr] = {
            "nombre": nombre,
            "bloques": bloques,
            "total": len(bloques),
            "actual": 0  # próximo bloco a ser enviado
        }

        # Responde ao cliente indicando que está pronto para enviar
        respuesta = f"GET_READY|{nombre}|{len(bloques)}"
        return respuesta


    def cmd_get_ack(self, mensaje, addr, seq):
        # Extrai informações do ACK (usuário, nome do arquivo, id do bloco)
        _, usuario, nombre, bloque_id_str = mensaje.split("|")
        bloque_id = int(bloque_id_str)

        # Obtém informações do arquivo que está sendo enviado para esse cliente
        info = self.archivos_en_envio.get(addr)

        # Verifica se o arquivo corresponde ao pedido
        if info and info['nombre'] == nombre:
            # Se o cliente pediu exatamente o bloco esperado
            if bloque_id == info['actual']:
                bloque = info['bloques'][bloque_id]
                data_b64 = base64.b64encode(bloque).decode()
                respuesta = f"GET_BLOCK|{nombre}|{bloque_id}|{data_b64}"
                self.cache_respuestas[addr] = (seq, respuesta)

                # Avança para o próximo bloco
                info["actual"] += 1

                # Se todos os blocos já foram enviados, envia mensagem de finalização
                if info["actual"] == info["total"]:
                    fin = f"GET_END|{nombre}"
                    self.cache_respuestas[addr] = (seq, fin)
                    return fin

                return respuesta

            # Caso o cliente esteja pedindo retransmissão do último bloco
            elif bloque_id == info['actual'] - 1:
                bloque = info["bloques"][bloque_id]
                data_b64 = base64.b64encode(bloque).decode()
                respuesta = f"GET_BLOCK|{nombre}|{bloque_id}|{data_b64}"
                self.cache_respuestas[addr] = (seq, respuesta)
                return respuesta


    def cmd_put_start(self, mensaje, addr):
        # Extrai parâmetros da mensagem (usuário, nome do arquivo e total de blocos)
        _, usuario, nombre, total = mensaje.split("|")

        # Define o caminho do arquivo no diretório atual do usuário
        ruta = os.path.join(self.directorios_actuales[usuario], nombre)

        # Cria registro do arquivo que será recebido
        self.archivos_en_recepcion[addr] = {
            "ruta": ruta, "total": int(total), "recibidos": {}, "ack": -1
        }

        # Responde ao cliente que está pronto para receber
        return "PUT_READY"


    def cmd_put_block(self, mensaje, addr):
        # Extrai dados do bloco (usuário, nome, id do bloco e conteúdo codificado em base64)
        _, usuario, nombre, bloque_id, data_b64 = mensaje.split("|", 4)
        bloque_id = int(bloque_id)
        data = base64.b64decode(data_b64)

        # Obtém informações de recepção para este cliente
        info = self.archivos_en_recepcion.get(addr)
        if info:
            # Armazena o bloco recebido
            info["recibidos"][bloque_id] = data
            # Atualiza o último ACK
            info["ack"] = bloque_id
            # Envia confirmação de recebimento ao cliente
            self.sock.sendto(f"ACK|{bloque_id}".encode(), addr)

        return None


    def cmd_put_end(self, addr):
        # Remove as informações do arquivo da lista de recepção
        info = self.archivos_en_recepcion.pop(addr, None)

        # Se não há registro, indica erro
        if not info:
            return "ERROR|Transferência incompleta"

        # Reconstrói o arquivo unindo os blocos recebidos
        with open(info["ruta"], "wb") as f:
            for i in range(info["total"]):
                f.write(info["recibidos"].get(i, b""))

        # Informa ao cliente que a transferência foi concluída com sucesso
        return "PUT_OK"


    def cmd_mkdir(self, mensaje):
        # Extrai usuário e nome do diretório a criar
        _, usuario, nombre = mensaje.split("|")
        base_path = self.directorios_actuales[usuario]

        # Normaliza o nome para minúsculas para evitar conflitos no Windows
        nombre_original = nombre.strip()
        nombre_base = nombre_original
        contador = 1

        # Lista os diretórios existentes no caminho base (em minúsculas)
        carpetas_existentes = [c.lower() for c in os.listdir(base_path) if os.path.isdir(os.path.join(base_path, c))]

        # Garante que o nome do diretório seja único, adicionando sufixo numérico se necessário
        nombre_final = nombre_base
        while nombre_final.lower() in carpetas_existentes:
            nombre_final = f"{nombre_base}_{contador}"
            contador += 1

        # Cria o diretório
        ruta = os.path.join(base_path, nombre_final)
        try:
            os.mkdir(ruta)
            return f"MKDIR_OK|{nombre_final}"
        except Exception as e:
            return f"ERROR|{str(e)}"


    def cmd_rmdir(self, mensaje):
        # Extrai usuário e nome do diretório a remover
        _, usuario, nombre = mensaje.split("|")
        ruta = os.path.join(self.directorios_actuales[usuario], nombre)
        try:
            # Remove o diretório (somente vazio)
            os.rmdir(ruta)
            return "RMDIR_OK"
        except Exception as e:
            return f"ERROR|{str(e)}"


    def cmd_rm(self, mensaje):
        # Extrai usuário e nome do arquivo a remover
        _, usuario, nombre = mensaje.split("|")
        ruta = os.path.join(self.directorios_actuales[usuario], nombre)
        try:
            # Remove o arquivo
            os.remove(ruta)
            return "RM_OK"
        except Exception as e:
            return f"ERROR|{str(e)}"


    def enviar_lista_conectados(self, addr):
        # Monta lista de usuários conectados
        lista = ",".join(self.clientes_conectados.keys())
        b = f"CONNECTED|{lista}".encode()
        # Envia a lista para todos os clientes conectados
        for addr in self.clientes_conectados.values():
            self.sock.sendto(b, addr)


if __name__ == "__main__":
    # Cria e inicia o servidor FTP
    server = ServerFTP()
    server.start()
