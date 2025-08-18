import sqlite3
import os

# Constrói o caminho relativo ao arquivo atual
DB_PATH = os.path.join(os.path.dirname(__file__), "../base_datos/usuarios.db")
# Normaliza o caminho
DB_PATH = os.path.normpath(DB_PATH)



def obtener_usuarios():

    """
    Função para obter a lista de usuários do banco de dados SQLite.
    Retorna uma lista de nomes de usuário ou uma lista vazia em caso de erro.
    """

    try:
        # Conecta ao banco de dados
        conn = sqlite3.connect(DB_PATH)
        cursor = conn.cursor()

        # Executa a consulta para buscar todos os usernames
        cursor.execute("SELECT username FROM usuarios")
        usuarios = cursor.fetchall()
        conn.close()

        # Retorna apenas os nomes (primeira coluna de cada tupla)
        return [u[0] for u in usuarios]
    except sqlite3.Error as e:
        print(f"Erro ao acessar o banco de dados: {e}")
        return []