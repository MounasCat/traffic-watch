"""Serve static dashboard assets with a separately mounted replay directory."""

from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import urlsplit


class DashboardHandler(SimpleHTTPRequestHandler):
    def __init__(self, *args, directory, output, **kwargs):
        self.output = output
        super().__init__(*args, directory=directory, **kwargs)

    def translate_path(self, path):
        route = urlsplit(path).path
        if route.startswith("/data/"):
            path_in_web = super().translate_path(route[len("/data") :])
            from pathlib import Path

            return str(self.output / Path(path_in_web).relative_to(self.directory))
        return super().translate_path(path)

    def list_directory(self, path):
        self.send_error(404)
        return None

    def end_headers(self):
        self.send_header("Cache-Control", "no-cache")
        super().end_headers()


def run_server(host, port, web, output):
    if not (output / "index.json").is_file():
        raise ValueError(f"Missing replay manifest in {output}. Run evaluate first.")
    handler = partial(DashboardHandler, directory=str(web), output=output)
    with ThreadingHTTPServer((host, port), handler) as server:
        print(f"Dashboard http://{host}:{server.server_port}", flush=True)
        server.serve_forever()
