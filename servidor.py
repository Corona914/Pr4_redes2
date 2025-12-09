import socket
import threading
import os
import urllib.parse
import mimetypes
from datetime import datetime

# ==========================================
# Clase equivalente a Mime.java
# ==========================================
class Mime:
    def __init__(self):
        self.mime_types = {
            "doc": "application/msword",
            "pdf": "application/pdf",
            "rar": "application/x-rar-compressed",
            "mp3": "audio/mpeg",
            "jpg": "image/jpeg",
            "jpeg": "image/jpeg",
            "png": "image/png",
            "html": "text/html",
            "htm": "text/html",
            "c": "text/plain",
            "txt": "text/plain",
            "java": "text/plain",
            "mp4": "video/mp4",
            "xlsx": "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
            "docx": "application/vnd.openxmlformats-officedocument.wordprocessingml.document"
        }

    def get_type(self, extension):
        return self.mime_types.get(extension, "application/octet-stream")

# ==========================================
# Clase equivalente a Manejador.java
# ==========================================
class Manejador(threading.Thread):
    def __init__(self, client_socket):
        super().__init__()
        self.client_socket = client_socket
        self.mime = Mime()
        # Creamos wrappers tipo archivo para leer/escribir más fácil
        self.rfile = self.client_socket.makefile('rb', buffering=0)
        self.wfile = self.client_socket.makefile('wb', buffering=0)

    def run(self):
        try:
            # Leer la primera línea (Request Line)
            line = self.rfile.readline().decode('utf-8', errors='ignore').strip()
            
            if not line:
                return

            print(f"\n------> Petición: {line}")
            
            method, path, protocol = line.split(' ')
            
            # Leer cabeceras
            headers = {}
            while True:
                header_line = self.rfile.readline().decode('utf-8', errors='ignore').strip()
                if not header_line:
                    break
                if ':' in header_line:
                    key, value = header_line.split(':', 1)
                    headers[key.strip()] = value.strip()

            # Lógica según el método HTTP
            if method == 'GET':
                if '?' in path:
                    self.handle_params(path, headers, method)
                else:
                    self.enviar_recurso(path, headers, is_head=False)
            
            elif method == 'HEAD':
                if '?' in path:
                    # HEAD para parámetros solo envía headers
                    response_headers = self.get_base_headers() + "\n"
                    self.wfile.write(response_headers.encode('utf-8'))
                else:
                    self.enviar_recurso(path, headers, is_head=True)

            elif method == 'POST':
                content_length = int(headers.get('Content-Length', 0))
                body = self.rfile.read(content_length).decode('utf-8', errors='ignore')
                self.handle_params_post(body, headers)

            elif method == 'DELETE':
                self.eliminar_recurso(path)

            elif method == 'PUT':
                self.guardar_recurso(path, headers)

            else:
                self.enviar_error_501(method)

        except Exception as e:
            print(f"Error en el manejador: {e}")
            # self.enviar_error_500() # Opcional: implementar envío de error
        finally:
            try:
                self.rfile.close()
                self.wfile.close()
                self.client_socket.close()
            except:
                pass

    def get_base_headers(self, status="200 OK", content_type="text/html"):
        date_str = datetime.now().strftime("%a, %d %b %Y %H:%M:%S GMT")
        return (f"HTTP/1.1 {status}\r\n"
                f"Date: {date_str}\r\n"
                f"Server: Python Server/1.0\r\n"
                f"Content-Type: {content_type}\r\n")

    def obtener_nombre_recurso(self, path):
        # Elimina el / inicial
        if path.startswith('/'):
            path = path[1:]
        
        # Si está vacío, es index.html
        if not path or path == "":
            return "index.html"
        return path

    def enviar_recurso(self, path, headers, is_head):
        filename = self.obtener_nombre_recurso(path)
        
        # Seguridad básica: evitar salir del directorio
        if '..' in filename:
            self.enviar_error_404(filename)
            return

        if not os.path.exists(filename):
            self.enviar_error_404(filename)
            return

        if os.path.isdir(filename):
            # En Java devolvías 403.html
            self.enviar_response_html("403 Forbidden", "<h1>Acceso Denegado</h1>", "403 Forbidden")
            return

        try:
            filesize = os.path.getsize(filename)
            extension = filename.split('.')[-1] if '.' in filename else ""
            mime_type = self.mime.get_type(extension)

            header = self.get_base_headers("200 OK", mime_type)
            header += f"Content-Length: {filesize}\r\n\r\n"
            
            self.wfile.write(header.encode('utf-8'))

            if not is_head:
                with open(filename, 'rb') as f:
                    while True:
                        chunk = f.read(8192)
                        if not chunk:
                            break
                        self.wfile.write(chunk)
            
            print(f"Recurso enviado: {filename}")

        except Exception as e:
            print(f"Error enviando archivo: {e}")

    def handle_params(self, path, headers, method):
        # Extraer query string
        parsed_url = urllib.parse.urlparse(path)
        query_params = urllib.parse.parse_qs(parsed_url.query)
        self.generar_html_parametros(query_params, method)

    def handle_params_post(self, body, headers):
        # Parsear cuerpo x-www-form-urlencoded
        query_params = urllib.parse.parse_qs(body)
        self.generar_html_parametros(query_params, "POST")

    def generar_html_parametros(self, params_dict, method):
        # Construcción del HTML idéntica a tu Java
        rows = ""
        if params_dict:
            for key, values in params_dict.items():
                val = values[0] # Tomamos el primer valor
                rows += f"<tr><td><strong>{key}</strong></td><td>{val}</td></tr>\n"
        else:
            rows = "<tr><td colspan='2' style='text-align: center;'>No se recibieron parámetros</td></tr>"

        color = "#2ecc71" if method == "GET" else "#e67e22"
        
        html = f"""
        <!DOCTYPE html>
        <html>
        <head>
            <meta charset='UTF-8'>
            <title>Método {method}</title>
            <style>
                body {{ font-family: 'Segoe UI', Tahoma, Geneva, Verdana, sans-serif; background-color: #f0f8ff; margin: 0; padding: 20px; }}
                .container {{ max-width: 800px; margin: 30px auto; background: white; padding: 30px; border-radius: 10px; box-shadow: 0 4px 8px rgba(0,0,0,0.1); }}
                h2 {{ color: #2c3e50; text-align: center; margin-bottom: 30px; }}
                table {{ width: 100%; border-collapse: collapse; margin: 20px 0; }}
                th {{ background-color: #3498db; color: white; padding: 12px; text-align: left; }}
                td {{ padding: 10px; border-bottom: 1px solid #ddd; }}
                tr:nth-child(even) {{ background-color: #f2f2f2; }}
                tr:hover {{ background-color: #e6f7ff; }}
                .method-tag {{ display: inline-block; background-color: {color}; color: white; padding: 5px 10px; border-radius: 4px; font-weight: bold; }}
            </style>
        </head>
        <body>
            <div class='container'>
                <h2>Parámetros obtenidos por medio de <span class='method-tag'>{method}</span></h2>
                <table>
                    <thead><tr><th>Parámetro</th><th>Valor</th></tr></thead>
                    <tbody>{rows}</tbody>
                </table>
            </div>
        </body>
        </html>
        """
        
        response = self.get_base_headers() + "\r\n" + html
        self.wfile.write(response.encode('utf-8'))

    def guardar_recurso(self, path, headers):
        filename = self.obtener_nombre_recurso(path)
        # Asegurar que va a la carpeta resources si no se especificó
        if not filename.startswith("resources/"):
            filename = "resources/" + filename
        
        # Crear directorio si no existe
        os.makedirs(os.path.dirname(filename), exist_ok=True)
        
        try:
            content_length = int(headers.get('Content-Length', 0))
            
            # Ver si el archivo existe para el código de estado
            file_existed = os.path.exists(filename)
            
            # Leer binario exacto
            bytes_read = 0
            with open(filename, 'wb') as f:
                while bytes_read < content_length:
                    chunk_size = min(8192, content_length - bytes_read)
                    chunk = self.rfile.read(chunk_size)
                    if not chunk: break
                    f.write(chunk)
                    bytes_read += len(chunk)
            
            print(f"Archivo {filename} {'actualizado' if file_existed else 'creado'}")

            # Redirección 303 See Other
            simple_name = os.path.basename(filename)
            encoded_name = urllib.parse.quote(simple_name)
            status_code = "200" if file_existed else "201"
            action = "update" if file_existed else "create"

            redirect = (f"HTTP/1.1 303 See Other\r\n"
                        f"Location: /?status={status_code}&action={action}&file={encoded_name}\r\n\r\n")
            
            self.wfile.write(redirect.encode('utf-8'))

        except Exception as e:
            print(f"Error PUT: {e}")
            self.enviar_error_500()

    def eliminar_recurso(self, path):
        filename = self.obtener_nombre_recurso(path)
        if not filename.startswith("resources/"):
            filename = "resources/" + filename

        if os.path.exists(filename):
            try:
                os.remove(filename)
                print(f"Archivo eliminado: {filename}")
                
                simple_name = os.path.basename(filename)
                encoded_name = urllib.parse.quote(simple_name)
                
                redirect = (f"HTTP/1.1 303 See Other\r\n"
                            f"Location: /?status=202&action=delete&file={encoded_name}\r\n\r\n")
                self.wfile.write(redirect.encode('utf-8'))
            except Exception as e:
                print(f"No se pudo eliminar: {e}")
                self.enviar_error_500()
        else:
            self.enviar_error_404(filename)

    # =================
    # Páginas de Error
    # =================
    def enviar_error_404(self, resource):
        html = f"""
        <!DOCTYPE html><html><head><meta charset='UTF-8'><title>404 Not Found</title>
        <style>
        body {{ font-family: Arial, sans-serif; background-color: #f5f5f5; margin: 0; padding: 20px; }}
        .container {{ max-width: 800px; margin: 50px auto; background: white; padding: 30px; border-radius: 8px; }}
        h1 {{ color: #e74c3c; }}
        </style></head><body><div class='container'><h1>404 Not Found</h1>
        <p>El archivo <strong>{resource}</strong> no existe.</p></div></body></html>
        """
        self.enviar_response_html("404 Not Found", html, "404 Not Found")

    def enviar_error_501(self, method):
        html = f"""
        <!DOCTYPE html><html><body><h1>Error 501</h1><p>Método {method} no implementado.</p></body></html>
        """
        self.enviar_response_html("501 Not Implemented", html, "501 Not Implemented")
    
    def enviar_error_500(self):
        html = "<h1>500 Internal Server Error</h1>"
        self.enviar_response_html("500 Internal Server Error", html, "500 Internal Server Error")

    def enviar_response_html(self, status, html_body, title):
        response = (f"HTTP/1.1 {status}\r\n"
                    f"Date: {datetime.now()}\r\n"
                    f"Server: Python Server/1.0\r\n"
                    f"Content-Type: text/html\r\n"
                    f"Content-Length: {len(html_body.encode('utf-8'))}\r\n\r\n"
                    f"{html_body}")
        self.wfile.write(response.encode('utf-8'))


# ==========================================
# Main / ServidorWeb.java
# ==========================================
def main():
    # Configuración inicial
    try:
        pto = int(input("Puerto: "))
        # En Python, el threading se maneja dinámicamente, pero podemos limitar
        # las conexiones simultáneas con un Semaphore si quisiéramos ser estrictos como el Pool.
        # Por ahora usaremos hilos por demanda que es lo estándar en Python básico.
        print(f"\n-----> Iniciando Servidor en puerto {pto}...")
        
        # Asegurar que existe carpeta resources
        if not os.path.exists("resources"):
            os.makedirs("resources")
            print("Carpeta 'resources' creada.")

        server_socket = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        # REUSEADDR permite reiniciar el servidor rápidamente sin esperar timeout del puerto
        server_socket.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        server_socket.bind(('0.0.0.0', pto))
        server_socket.listen(50) # Backlog de conexiones

        print(f"Servidor iniciado: http://localhost:{pto}/ --- OK")
        print("Esperando a Cliente....")

        while True:
            client_sock, addr = server_socket.accept()
            print(f"\n------> Cliente Conectado desde: {addr[0]}:{addr[1]}")
            
            # Crear y arrancar el hilo (Manejador)
            handler = Manejador(client_sock)
            handler.start()

    except KeyboardInterrupt:
        print("\nServidor detenido.")
    except Exception as e:
        print(f"Error fatal: {e}")

if __name__ == "__main__":
    main()