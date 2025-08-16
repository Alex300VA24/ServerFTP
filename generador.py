# -*- coding: utf-8 -*-
def texto_a_binario(texto: str, encoding: str = "utf-8", sep: str = " ") -> str:
    datos = texto.encode(encoding)
    bits = [format(b, "08b") for b in datos]
    return sep.join(bits)

def _limpiar_bits(bits: str) -> str:
    limpio = "".join(bits.split())
    if any(c not in "01" for c in limpio):
        raise ValueError("La cadena binaria contiene caracteres no válidos (solo '0' y '1').")
    return limpio

def _chunk(iterable, n):
    s = "".join(iterable)
    if len(s) % n != 0:
        raise ValueError(f"La longitud del binario ({len(s)}) no es múltiplo de {n}.")
    for i in range(0, len(s), n):
        yield s[i:i+n]

def binario_a_texto(bits: str, encoding: str = "utf-8") -> str:
    limpio = _limpiar_bits(bits)
    bytes_vals = bytes(int(b, 2) for b in _chunk(limpio, 8))
    return bytes_vals.decode(encoding)

# ------------------ INTERFAZ ------------------
if __name__ == "__main__":
    print("Elige la opción:")
    print("1 - Convertir TEXTO a BINARIO")
    print("2 - Convertir BINARIO a TEXTO")
    opcion = input("Opción (1 o 2): ").strip()

    if opcion == "1":
        texto = input("Ingresa el texto: ")
        binario = texto_a_binario(texto)
        print("→ Binario: ", binario)
    elif opcion == "2":
        binario = input("Ingresa el binario (puede tener espacios): ")
        try:
            texto = binario_a_texto(binario)
            print("→ Texto: ", texto)
        except ValueError as e:
            print("Error:", e)
    else:
        print("Opción inválida. Debes ingresar 1 o 2.")
