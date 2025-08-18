
import sqlite3
import os

# Caminho mais robusto para o banco de dados
DB_PATH = os.path.join(os.path.dirname(__file__), "..", "base_datos", "usuarios.db")

# Cria os diretórios necessários caso não existam
os.makedirs(os.path.dirname(DB_PATH), exist_ok=True) 

# Cria a tabela de usuários no banco de dados caso ainda não exista.
def inicializar_bd():
    conn = sqlite3.connect(DB_PATH)
    c = conn.cursor()
    c.execute('''
        CREATE TABLE IF NOT EXISTS usuarios (
            username TEXT PRIMARY KEY,
            password TEXT NOT NULL,
            activo INTEGER DEFAULT 0
        )
    ''')
    conn.commit()
    conn.close()


# Ativa um usuário no banco (coloca ativo = 1).
def activar_usuario(username):
    conn = sqlite3.connect(DB_PATH)
    c = conn.cursor()
    c.execute("UPDATE usuarios SET activo = 1 WHERE username = ?", (username,))
    conn.commit()
    conn.close()

# Desativa um usuário no banco (coloca ativo = 0).
def desactivar_usuario(username):
    conn = sqlite3.connect(DB_PATH)
    c = conn.cursor()
    c.execute("UPDATE usuarios SET activo = 0 WHERE username = ?", (username,))
    conn.commit()
    conn.close()


# Registra um novo usuário no banco.
# Retorna mensagem de sucesso ou erro se já existir.
def registrar_usuario(username, password):
    try:
        conn = sqlite3.connect(DB_PATH)
        cursor = conn.cursor()
        cursor.execute("INSERT INTO usuarios (username, password) VALUES (?, ?)", (username, password))
        conn.commit()
        return "REGISTER_OK"
    except sqlite3.IntegrityError:
        return "REGISTER_ERROR: Usuario ya existe"
    finally:
        conn.close()

# Verifica se as credenciais de login (usuário e senha) são válidas.
def verificar_credenciales(username, password):
    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()
    cursor.execute("SELECT * FROM usuarios WHERE username=? AND password=?", (username, password))
    resultado = cursor.fetchone()
    conn.close()
    return resultado is not None

