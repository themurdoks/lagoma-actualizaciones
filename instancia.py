"""
Una sola ventana del programa: si ya está abierto y se hace doble clic en otro PDF,
el archivo se manda a la ventana existente (se abre en una pestaña nueva).
"""
import hmac
import json
import socket
import threading

import seguridad

PUERTO = 52817


def reservar():
    """Intenta quedarse con el puerto de «ventana única» (instantáneo).
    Si lo consigue, no hay otra ventana abierta y ya no hace falta preguntar por la red:
    en Windows, preguntarle a un puerto cerrado tarda 1–2 segundos (reintenta la conexión),
    y eso era casi todo el tiempo que tardaba en aparecer la ventana."""
    s = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    try:
        s.bind(("127.0.0.1", PUERTO))
        s.listen(5)
        return s
    except OSError:
        s.close()
        return None


def version_abierta():
    """Versión de la ventana que ya está abierta: None si no hay ninguna, "anterior" si es una versión vieja."""
    try:
        with socket.create_connection(("127.0.0.1", PUERTO), timeout=1.5) as s:
            s.sendall(json.dumps({"app": "LectorPDFLaGoma", "pregunta": "version",
                                  "clave": seguridad.clave_local()}).encode("utf-8") + b"\n")
            s.settimeout(2)
            r = s.recv(64).decode("utf-8", "replace")
            return r[3:].strip() if r.startswith("ok ") else "anterior"
    except OSError:
        return None


def enviar_a_existente(rutas, version=None, t0=None):
    """Si ya hay una ventana abierta (de la misma versión), le manda los archivos y devuelve True.
    t0: hora en que se dio doble clic (para medir cuánto tardó en aparecer la ventana)."""
    abierta = version_abierta()
    if abierta is None or (version and abierta != version):
        return False
    try:
        with socket.create_connection(("127.0.0.1", PUERTO), timeout=1.5) as s:
            s.sendall(json.dumps({"app": "LectorPDFLaGoma", "rutas": rutas, "t0": t0,
                                  "clave": seguridad.clave_local()}).encode("utf-8") + b"\n")
            s.settimeout(2)
            return s.recv(16).startswith(b"ok")
    except OSError:
        return False


def pedir_salir(espera=6.0):
    """10.7.2: le pide a la ventana abierta que se cierre sola (para actualizar sin cerrarla a la fuerza).
    Devuelve True si al final ya no hay ninguna ventana escuchando."""
    import time
    try:
        with socket.create_connection(("127.0.0.1", PUERTO), timeout=1.5) as s:
            s.sendall(json.dumps({"app": "LectorPDFLaGoma", "pedido": "salir",
                                  "clave": seguridad.clave_local()}).encode("utf-8") + b"\n")
            s.settimeout(2)
            s.recv(16)
    except OSError:
        return version_abierta() is None
    fin = time.time() + espera
    while time.time() < fin:
        if version_abierta() is None:
            time.sleep(1.0)                        # que termine de soltar sus archivos
            return True
        time.sleep(0.4)
    return False


class Servidor:
    def __init__(self, al_recibir, version="", sock=None, al_salir=None):
        self.al_recibir, self.version, self.al_salir = al_recibir, version, al_salir
        self.sock = sock
        # solo quien puede leer la carpeta de este usuario (el mismo programa) conoce la clave
        self.clave = seguridad.clave_local(crear=True)
        try:
            if self.sock is None:
                self.sock = reservar()
            if self.sock is not None:
                threading.Thread(target=self._bucle, daemon=True).start()
        except OSError:
            self.sock = None

    def activo(self):
        return self.sock is not None

    def _bucle(self):
        while self.sock:
            try:
                con, _ = self.sock.accept()
            except OSError:
                return
            try:
                con.settimeout(2)
                datos = b""
                while not datos.endswith(b"\n") and len(datos) < 65536:
                    trozo = con.recv(4096)
                    if not trozo:
                        break
                    datos += trozo
                msg = json.loads(datos.decode("utf-8"))
                if msg.get("app") == "LectorPDFLaGoma" and \
                        hmac.compare_digest(str(msg.get("clave", "")), self.clave):
                    if msg.get("pregunta") == "version":
                        con.sendall(f"ok {self.version}".encode("utf-8"))
                        continue
                    if msg.get("pedido") == "salir":
                        con.sendall(b"ok" if self.al_salir else b"no")
                        if self.al_salir:
                            self.al_salir()
                        continue
                    con.sendall(b"ok")
                    self.ultimo_t0 = msg.get("t0")
                    rutas = [r for r in (msg.get("rutas") or []) if isinstance(r, str)][:50]
                    self.al_recibir(rutas)
            except Exception:
                pass
            finally:
                con.close()

    def cerrar(self):
        s, self.sock = self.sock, None
        if s:
            try:
                s.shutdown(socket.SHUT_RDWR)
            except OSError:
                pass
            try:
                s.close()
            except OSError:
                pass
