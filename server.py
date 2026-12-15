"""Local, single-operator API bridge. Run: python3 server.py"""
import fcntl, json, os, secrets, threading, urllib.request
from pathlib import Path
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from company_runtime import Company

HOST = "127.0.0.1:8741"

TIERS = {"mini": "gpt-4.1-mini", "pro": "gpt-4.1"}
TOKEN = secrets.token_urlsafe(32)
LOCK = threading.Lock()
used = False

def draft(tier, salary, send):
    if tier not in TIERS or salary not in (1024,2048,4096):
        raise ValueError
    body = {"model": TIERS[tier], "max_output_tokens": salary, "store": False,
            "input": "You are Lin, product manager. In Chinese, draft a compact release acceptance checklist for a fictional PokémonGPT card price history feature. Include exact edition selection, dated USD quotes, missing data and no predictions. Include concrete given/when/then cases. Do not claim tests were run."}
    data = send(body)
    if data["status"] != "completed":
        raise ValueError
    output = "\n".join(c["text"] for item in data["output"] for c in item.get("content",[]) if c.get("type")=="output_text")
    if not output.strip(): raise ValueError
    return {"text": output, "usage":data["usage"]}

def api(body):
    request = urllib.request.Request("https://api.openai.com/v1/responses", json.dumps(body).encode(),
        {"Authorization":"Bearer "+os.environ["OPENAI_API_KEY"],"Content-Type":"application/json"})
    with urllib.request.urlopen(request,timeout=55) as response:
        return json.load(response)

class Handler(BaseHTTPRequestHandler):
    def reply(self, code, data, mime="application/json"):
        self.send_response(code)
        self.send_header("Content-Type",mime+"; charset=utf-8")
        self.send_header("Cache-Control","no-store")
        self.send_header("X-Frame-Options","DENY")
        self.send_header("X-Content-Type-Options","nosniff")
        self.send_header("Referrer-Policy","no-referrer")
        self.end_headers()
        self.wfile.write(data.encode())
    def do_GET(self):
        if self.headers.get("Host") != HOST:
            return self.reply(404, "{}")
        name = self.path.split("?", 1)[0]
        if name == "/api/company":
            return self.reply(200, json.dumps(self.server.company.snapshot()))
        if name == "/api/history":
            return self.reply(200, json.dumps(self.server.company.history()))
        if name.startswith("/api/history/") and name.split("/")[-1]:
            result = self.server.company.history(name.split("/")[-1])
            return self.reply(200 if result else 404, json.dumps(result or {}))
        files = {"/": ("live.html", "text/html"),
                 "/live.html": ("live.html", "text/html"),
                 "/live.css": ("live.css", "text/css"),
                 "/live.js": ("live.js", "application/javascript"),
                 "/demo": ("index.html", "text/html"),
                 "/index.html": ("index.html", "text/html"),
                 "/hire.html": ("hire.html", "text/html"),
                 "/office.css": ("office.css", "text/css"),
                 "/office-rooms.js": ("office-rooms.js", "application/javascript"),
                 "/office.js": ("office.js", "application/javascript"),
                 "/release.html": ("release.html", "text/html"),
                 "/company-flow.js": ("company-flow.js", "application/javascript")}
        if name not in files:
            return self.reply(404, "{}")
        filename, mime = files[name]
        page = Path(__file__).with_name(filename).read_text(encoding="utf8")
        if filename == "hire.html":
            with LOCK:
                key = TOKEN if os.getenv("OPENAI_API_KEY") and not used else ""
            page = page.replace("__SESSION__", key)
        self.reply(200, page, mime)
    def do_POST(self):
        global used
        if self.path.startswith("/api/company/"):
            return self.company_post()
        if (self.path != "/draft" or self.headers.get("Host")!=HOST or self.headers.get("Origin")!="http://"+HOST
            or self.headers.get("X-Approval")!=TOKEN or not os.getenv("OPENAI_API_KEY")):
            return self.reply(403,"{}")
        try:
            size=int(self.headers["Content-Length"])
            if not 0<size<=500: raise ValueError
            data=json.loads(self.rfile.read(size))
            if data["approve"] is not True: raise ValueError
        except Exception: return self.reply(400,"{}")
        with LOCK:
            if used: return self.reply(409,"{}")
            used=True
        try: result=draft(data["tier"],data["salary"],api)
        except Exception: return self.reply(502,"{}")
        self.reply(200,json.dumps(result))

    def company_post(self):
        if (self.headers.get("Host") != HOST or self.headers.get("Origin") != "http://"+HOST
                or self.headers.get("Content-Type") != "application/json"):
            return self.reply(403,'{"error":"只接受本机同源请求"}')
        routes = {"/api/company/start": ("start", {"goal", "key", "budget"}, {"staffing"}),
                  "/api/company/sample": ("sample", set(), set()),
                  "/api/company/control": ("control", {"action"}, {"key"}),
                  "/api/company/decision": ("decide", {"id_", "approve"}, {"comment", "custom"})}
        if self.path not in routes:
            return self.reply(404, "{}")
        try:
            size = int(self.headers.get("Content-Length", "0"))
            if not 0 < size <= 30000 or self.headers.get("Transfer-Encoding"):
                raise ValueError
            data = json.loads(self.rfile.read(size))
            if not isinstance(data, dict):
                raise ValueError
            method, required, optional = routes[self.path]
            if method == "decide" and "id" in data and "id_" not in data:
                data["id_"] = data.pop("id")
            if not required <= data.keys() <= required | optional:
                raise ValueError
        except (ValueError, UnicodeError):
            return self.reply(400, '{"error":"请求格式无效"}')
        try:
            getattr(self.server.company, method)(**data)
        except ValueError as exc:
            return self.reply(409, json.dumps({"error": str(exc)}))
        return self.reply(200, '{"ok":true}')


if __name__=="__main__":
    import sys
    import webbrowser

    # Local single-user app. Prevent two schedulers writing the same database.
    db = os.environ.get("COMPANY_DB", str(Path(__file__).with_name("company.sqlite3")))
    with os.fdopen(os.open(db+".lock", os.O_CREAT | os.O_RDWR, 0o600), "a") as lock:
        try:
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            raise SystemExit("Another Company runtime is using this database")
        with ThreadingHTTPServer(("127.0.0.1",8741), Handler) as server:
            server.company = Company(db)
            print("OpenCompany • http://"+HOST,flush=True)
            if "--open" in sys.argv:
                webbrowser.open("http://" + HOST + "/")
            try:
                server.serve_forever()
            except KeyboardInterrupt:
                print("OpenCompany 已停止。")
