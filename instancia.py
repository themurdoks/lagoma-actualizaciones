"""
Una sola ventana del programa: si ya está abierto y se hace doble clic en otro PDF,
el archivo se manda a la ventana existente (se abre en una pestaña nueva).
"""
import json
import socket
import threading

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
            s.sendall(json.dumps({"app": "LectorPDFLaGoma", "pregunta": "version"}).encode("utf-8") + b"\n")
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
            s.sendall(json.dumps({"app": "LectorPDFLaGoma", "rutas": rutas, "t0": t0}).encode("utf-8") + b"\n")
            s.settimeout(2)
            return s.recv(16).startswith(b"ok")
    except OSError:
        return False


class Servidor:
    def __init__(self, al_recibir, version="", sock=None):
        self.al_recibir, self.version = al_recibir, version
        self.sock = sock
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
                if msg.get("app") == "LectorPDFLaGoma":
                    if msg.get("pregunta") == "version":
                        con.sendall(f"ok {self.version}".encode("utf-8"))
                        continue
                    con.sendall(b"ok")
                    self.ultimo_t0 = msg.get("t0")
                    self.al_recibir(msg.get("rutas") or [])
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
