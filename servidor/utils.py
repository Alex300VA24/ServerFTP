# servidor/utils.py
import os
from db import obtener_usuarios # função para buscar os usuários do banco

# Dicionário global para armazenar os diretórios criados
directorios_actuales = {}

def inicializar_directorios():
    # Obtém a lista de usuários do banco
    usuarios = obtener_usuarios()

    # Cria o diretório principal "usuarios" caso não exista
    os.makedirs("usuarios", exist_ok=True)

    # Caso não haja usuários cadastrados
    if not usuarios:
        print("Não há usuários registrados. Nenhum diretório será criado.")
        return

    errores = []


    # Para cada usuário recuperado do banco
    for username in usuarios:
        # Monta o caminho do diretório do usuário
        ruta = os.path.join("usuarios", username)
        try:
            # Cria o diretório do usuário (se já existir, não gera erro)
            os.makedirs(ruta, exist_ok=True)

            # Verifica se o diretório foi realmente criado
            if not os.path.isdir(ruta):
                raise OSError(f"Não foi possível verificar o diretório: {ruta}")
            
            # Armazena no dicionário global o diretório do usuário
            directorios_actuales[username] = ruta
        except Exception as e:
            # Se houve erro, adiciona à lista de erros
            errores.append(f"Erro com '{username}': {e}")

    # Exibe os resultados
    if errores:
        print("❌ Foram encontrados erros ao criar diretórios:")
        for err in errores:
            print("  -", err)
    else:
        print(f"Directorios criados para {len(usuarios)} usuario(s): ")
