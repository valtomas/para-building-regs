"""End-to-end checks with a stand-in model: no real engine or downloaded library needed.

python3 tests/test_app.py
"""
import datetime
import importlib.util
import json
import os
import re
import sqlite3
import struct
import sys
import socket
import tempfile
import threading
import urllib.error
import urllib.request
import zlib

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
TMP = tempfile.mkdtemp()
os.environ["PARA_APP_DIR"] = os.path.join(TMP, "app")
os.environ["PARA_LIBRARY"] = os.path.join(TMP, "regs.sqlite")
os.environ["HOME"] = TMP  # the files folder goes under it

from para.splitter import split  # noqa: E402
from para.store import Store  # noqa: E402

K_TEXT = ["APPROVED DOCUMENT K\nSection 1: Stairs and ladders\n1.1 Stairs should have level steps.\n"
          "1.2 For a private stair the maximum rise is 220 mm and the minimum going is 220 mm.\n3",
          "APPROVED DOCUMENT K\n1.3 Headroom over a stair should be at least 2.0 m.\n4",
          "APPROVED DOCUMENT K\nSection 3: Guarding\n3.2 Guarding to a balcony in a dwelling should be 1100 mm high.\n5"]
lib = Store(os.environ["PARA_LIBRARY"], "r")
lib.add_source("ADK", "Approved Document K: Protection from falling, collision and impact", "ADK",
               "approved-document", split(K_TEXT), url="https://example.gov.uk/adk.pdf", license="OGL v3.0",
               published="2013 edition")
TINY_PNG = bytes.fromhex("89504e470d0a1a0a0000000d4948445200000001000000010806000000"
                         "1f15c4890000000d49444154789c6360000002000105e9a4a10000000049454e44ae426082")
lib.add_figure(lib.passage_rowid("ADK", 0), TINY_PNG, 3)
lib_pid3 = f"r{lib.passage_rowid('ADK', 1)}"
lib.add_figure(lib.passage_rowid("ADK", 1), TINY_PNG, 5, "ADK_Diagram-3.1_p5", "Diagram 3.1",
               "A section through the edge of a balcony with guarding 1100 mm high.")
lib.set_meta(version="2026.11.03", built="test")
lib.close()

from tests import fake_llm  # noqa: E402
from tests.fake_llm import start  # noqa: E402
from para import server  # noqa: E402

fake, fake_url = start()
httpd = server.Server(("127.0.0.1", 0), server.Handler)
server.Handler.hosts = server.local_hosts("127.0.0.1", httpd.server_address[1])  # as main() sets it
threading.Thread(target=httpd.serve_forever, daemon=True).start()
BASE = f"http://127.0.0.1:{httpd.server_address[1]}"


def call(path, body=None, method=None, headers=None, raw=None):
    data = raw if raw is not None else (json.dumps(body).encode() if body is not None else None)
    req = urllib.request.Request(BASE + path, data=data, method=method,
                                 headers=headers or {"Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=30) as r:
        return r.read()


def ask(question, cid=None):
    events = []
    for line in call("/api/ask", {"question": question, "id": cid}).decode().split("\n\n"):
        if line.startswith("data: "):
            events.append(json.loads(line[6:]))
    return events


failures = []


def check(cond, what):
    print(("ok   " if cond else "FAIL ") + what)
    if not cond:
        failures.append(what)


st = json.loads(call("/api/state"))
check(st["library"]["version"] == "2026.11.03" and len(st["library"]["sources"]) == 1, "library loads")
check(st["settings"]["engine"]["mode"] == "", "no engine until set up")
ev = ask("stair rise?")
check(ev[-1]["type"] == "error" and "No AI engine" in ev[-1]["text"], "asks to set up an engine")

call("/api/settings", {"engine": {"mode": "external", "base_url": fake_url, "model": ""}})
st = json.loads(call("/api/state"))
check(st["settings"]["private"] is True, "local engine counts as private")
t = json.loads(call("/api/test-engine", {}))
check(t["ok"] and t["reply"] == "OK" and t["model"] == "fake-model", "test engine picks the first model")

check({h["name"] for h in st["hosted"]} >= {"Anthropic", "Mistral", "OpenAI", "OpenRouter"} and
      all(h["base_url"].startswith("https://") for h in st["hosted"]), "hosted services are offered by address")
models = json.loads(call("/api/models", {"base_url": fake_url}))["models"]
check(models and models[0] == "fake-model", "models are listed by POST, so a typed key never sits in a URL")


def connect_error(url):
    """What Connect says for an address that gives no list of models."""
    try:
        call("/api/models", {"base_url": url})
    except urllib.error.HTTPError as e:
        return json.loads(e.read()).get("error", "")
    return ""


with socket.socket() as s:  # a port nothing listens on
    s.bind(("127.0.0.1", 0))
    closed = s.getsockname()[1]
check("Nothing answered" in connect_error(f"http://127.0.0.1:{closed}/v1"), "Connect: nothing at the address")
check("not an OpenAI-compatible" in connect_error(BASE + "/v1"), "Connect: something else answered (404)")
check("should start with http" in connect_error("192.168.1.5:11434/v1"), "Connect: an address without http://")
check("address first" in connect_error(""), "Connect: no address")


def saved_engine():
    with open(os.path.join(os.environ["PARA_APP_DIR"], "settings.json"), encoding="utf-8") as f:
        return json.load(f)["engine"]


call("/api/settings", {"engine": {"mode": "external", "base_url": fake_url, "api_key": "key-one", "model": ""}})
call("/api/settings", {"engine": {"mode": "external", "base_url": fake_url + "/", "model": ""}})
check(saved_engine()["api_key"] == "key-one", "the saved key stays for the same server")
call("/api/settings", {"engine": {"mode": "external", "base_url": "https://api.mistral.ai/v1", "model": "m"}})
st = json.loads(call("/api/state"))
check(saved_engine()["api_key"] == "" and not st["settings"]["private"],
      "a key saved for one server is never kept for another, and a hosted service isn't private")
call("/api/settings", {"engine": {"mode": "external", "base_url": fake_url, "model": ""}})

hits = json.loads(call("/api/search?q=" + urllib.parse.quote("Part K private stair rise")))["results"]
check(hits and hits[0]["ref"].startswith("1.1"), "direct search finds the paragraph")

ev = ask("What is the maximum rise of a private stair?")
types = [e["type"] for e in ev]
check("search" in types and "read" in types and "thinking" in types, "searches, reads, streams reasoning")
results = [r for e in ev if e["type"] == "search" for r in e["results"]]
check(results and all(r["id"] and r["source"] and "ref" in r and "heading" in r for r in results),
      "search results carry what a citation's label needs while the answer streams")
nearby = [n for e in ev if e["type"] == "read" for n in e.get("nearby", [])]
check(nearby and all(n["id"] and n["source"] and "ref" in n for n in nearby),
      "a read carries the labels of the passages read along with it, which may be cited too")
done = ev[-1]
check(done["type"] == "done", "finishes")
check("220 mm" in done["answer"] and "checking" not in done["answer"], "answer text, <think> split off")
check(len(done["cites"]) == 1 and done["dropped"] == ["r99999"] and "[r99999]" not in done["answer"],
      "keeps the real citation, drops the made-up one")
cid = ev[0]["id"]
chat = json.loads(call("/api/chat?id=" + cid))
check(len(chat["turns"]) == 1 and chat["messages"][-1]["role"] == "assistant", "chat saved")
pid = list(done["cites"])[0]
doc = json.loads(call("/api/passage?id=" + pid))
check(doc["focus"] == pid and len(doc["parts"]) >= 2 and doc["license"] == "OGL v3.0", "reader opens the passage")
fig = doc["parts"][0]["figures"]
check(len(fig) == 1 and fig[0]["width"] == 1, "passages list their figures")
check(call(f"/api/figure?id={fig[0]['id']}") == TINY_PNG, "figure image served")
check(fig[0]["description"] == "", "a figure without a checked description has none")
try:
    call("/api/figure?id=../etc")
    check(False, "bad figure id refused")
except urllib.error.HTTPError as e:
    check(e.code == 404, "bad figure id refused")

ev2 = ask("And headroom?", cid)
check(ev2[-1]["type"] == "done", "follow-up question in the same chat")

ev3 = ask("Answer from memory: what is a higher-risk building?")
check(any(e["type"] == "retry" for e in ev3) and any(e["type"] == "search" for e in ev3) and ev3[-1]["cites"],
      "an answer from memory is sent back to search first")

def _alternates(msgs):
    """Mistral's chat template: after the system message, user and assistant turns alternate; tool calls and their
    results don't count."""
    roles = [m["role"] for m in msgs if m["role"] == "user" or (m["role"] == "assistant" and not m.get("tool_calls"))]
    return all(a != b for a, b in zip(roles, roles[1:]))


sent = [b["messages"] for b in fake_llm.SEEN if any("Note from the app" in str(m.get("content")) for m in b["messages"])]
check(sent and all(_alternates(m) for m in sent),
      "the app's note to the AI goes in the last message, so user and assistant turns still alternate (Ministral)")
check(not any("Note from the app" in str(m.get("content")) for m in json.loads(call("/api/chat?id=" + ev3[0]["id"]))
              .get("messages", [])), "and the note isn't kept in the chat")

# the person's files
data = b"# Fire strategy\n\n2.1 The building has a sprinkler system to BS 9251.\n\n2.2 Travel distance is 7.5 m."
call("/api/files", raw=data, headers={"X-Filename": "Fire%20strategy.md"})
files = json.loads(call("/api/state"))["files"]
check(len(files) == 1 and files[0]["status"] == "ok" and files[0]["passages"] >= 1, "adds a file")
hits = json.loads(call("/api/search?q=sprinkler"))["results"]
check(hits and hits[0]["id"].startswith("f"), "files are searched")


def tiny_pdf(pages):
    """A PDF by hand: pages is [(width, height, text)] in points; pypdf rebuilds the table of offsets."""
    objs, kids = [], []
    for i, (w, h, text) in enumerate(pages):
        kids.append(f"{3 + 2 * i} 0 R")
        stream = f"BT /F1 12 Tf 40 {h - 60} Td ({text}) Tj ET"
        objs.append(f"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 {w} {h}] /Contents {4 + 2 * i} 0 R "
                    "/Resources << /Font << /F1 << /Type /Font /Subtype /Type1 /BaseFont /Helvetica >> >> >> >>")
        objs.append(f"<< /Length {len(stream)} >> stream\n{stream}\nendstream")
    objs = ["<< /Type /Catalog /Pages 2 0 R >>", f"<< /Type /Pages /Kids [{' '.join(kids)}] /Count {len(pages)} >>"] + objs
    return ("%PDF-1.4\n" + "".join(f"{i + 1} 0 obj\n{o}\nendobj\n" for i, o in enumerate(objs)) +
            "trailer << /Root 1 0 R >>\nstartxref\n0\n%%EOF\n").encode("latin-1")


# a CAD plan's text is scraps with no order, so it isn't searched, and the person is told
call("/api/files", raw=tiny_pdf([(2384, 3370, "Stair rise 175 FD30S Bed 2 zebrafruit")]),
     headers={"X-Filename": "A-201%20plan.pdf"})
call("/api/files", raw=tiny_pdf([(595, 842, "2.1 The landing is 900 mm wide."), (2384, 3370, "Section A-A")]),
     headers={"X-Filename": "Mixed.pdf"})
fl = {f["title"]: f for f in json.loads(call("/api/state"))["files"]}
check(fl["A-201 plan"]["status"] == "drawings" and fl["A-201 plan"]["drawing_pages"] == 1
      and fl["A-201 plan"]["passages"] == 0, "a drawing-only PDF is marked as drawings and has no passages")
check(not json.loads(call("/api/search?q=zebrafruit"))["results"], "a drawing's text isn't searched")
check(fl["Mixed"]["status"] == "ok" and (fl["Mixed"]["drawing_pages"], fl["Mixed"]["pages"]) == (1, 2)
      and json.loads(call("/api/search?q=landing"))["results"], "a PDF with one drawing page keeps the rest searchable")
from para import core, myfiles as _mf  # noqa: E402
drawn_prompt = core.system_prompt(server.library, {"project": {"name": "P", "notes": "", "files": 2, "drawings": 1}})
check("1 of its files has drawing sheets you cannot see" in drawn_prompt, "the AI is told the project has drawings it can't see")
check(_mf.is_drawing_page(842, 1191, "") and not _mf.is_drawing_page(595, 842, "Part K requires a handrail.\n" * 30)
      and _mf.is_drawing_page(595, 842, "Drawing No A-101\nScale 1:50"), "drawing pages are told from text pages")
for f in fl.values():
    if f["title"] in ("A-201 plan", "Mixed"):
        call("/api/files?key=" + urllib.parse.quote(f["key"]), method="DELETE")
ids = [h["id"] for h in server.library.search("sprinkler")]
server.myfiles.sync()
check(ids and [h["id"] for h in server.library.search("sprinkler")] == ids,
      "an unchanged file isn't read again, so its passage ids (and citations of them) stay")
try:
    call("/api/files", raw=b"x", headers={"X-Filename": "photo.jpg"})
    check(False, "refuses unsupported files")
except urllib.error.HTTPError as e:
    check(e.code == 400, "refuses unsupported files")

# projects: a folder of files searched only in the project's chats, with its own notes
st = json.loads(call("/api/projects", {"name": "Mill Lane", "notes": "3-storey house, new build"}))
check(st["project"] == "Mill Lane" and st["projects"][0]["notes"] == "3-storey house, new build", "creates a project")
for bad in ("", "../up", "a/b", ".hidden"):
    try:
        call("/api/projects", {"name": bad})
        check(False, f"refuses the project name {bad!r}")
    except urllib.error.HTTPError as e:
        check(e.code == 400, f"refuses the project name {bad!r}")
data = b"# Stair schedule\n\n4.1 The private stair rise is 190 mm in the Part K stair schedule."
call("/api/files", raw=data, headers={"X-Filename": "Stairs.md", "X-Project": "Mill%20Lane"})
st = json.loads(call("/api/state"))
mine = [f for f in st["files"] if f["project"] == "Mill Lane"]
check(len(mine) == 1 and st["projects"][0]["files"] == 1, "adds a file to a project")
check(os.path.dirname(mine[0]["key"]) == os.path.join(TMP, "Para Files", "Mill Lane"), "into the project's folder")
outside = ask("What is the maximum rise of a private stair?")
found_out = [r["id"] for e in outside if e["type"] == "search" for r in e["results"]]
check(not any(i.startswith("f") for i in found_out), "a chat outside the project doesn't search its files")
# the project is set when the chat is created, so ask a new chat with it
evs = []
for line in call("/api/ask", {"question": "What is the maximum rise of a private stair?",
                              "project": "Mill Lane"}).decode().split("\n\n"):
    if line.startswith("data: "):
        evs.append(json.loads(line[6:]))
found = [r["id"] for e in evs if e["type"] == "search" for r in e["results"]]
check(any(i.startswith("f") for i in found), "a project's chat searches its files")
cid_p = evs[0]["id"]
check(json.loads(call("/api/chat?id=" + cid_p))["project"] == "Mill Lane", "the chat belongs to the project")
from para import core  # noqa: E402
prompt = core.system_prompt(server.library, {"project": server.myfiles.project("Mill Lane")})
check('project "Mill Lane"' in prompt and "3-storey house" in prompt, "the project's notes go in the prompt")
check("its 1 file is searched" in prompt, "the prompt says how many files the project has")
empty = core.system_prompt(server.library, {"project": {"name": "Empty", "notes": "", "files": 0}})
check("no files of its own" in empty and "searched with the library" not in empty,
      "a project with no files isn't said to have files searched")
st = json.loads(call("/api/projects/update", {"name": "Mill Lane", "new_name": "Mill Lane 2", "notes": "Flats"}))
moved = [f for f in st["files"] if f["project"] == "Mill Lane 2"]
check(st["project"] == "Mill Lane 2" and moved and moved[0]["note"] == "" and st["projects"][0]["notes"] == "Flats"
      and os.path.exists(moved[0]["key"]), "renames a project, moving its files")
check(json.loads(call("/api/chat?id=" + cid_p))["project"] == "Mill Lane 2", "its chats move with it")
try:
    call("/api/projects?name=" + urllib.parse.quote("Mill Lane 2"), method="DELETE")
    check(False, "won't delete a project that still has files")
except urllib.error.HTTPError as e:
    check(e.code == 400, "won't delete a project that still has files")
call("/api/files?key=" + urllib.parse.quote(moved[0]["key"]), method="DELETE")
st = json.loads(call("/api/projects?name=" + urllib.parse.quote("Mill Lane 2"), method="DELETE"))
check(not st["projects"] and json.loads(call("/api/chat?id=" + cid_p))["project"] == "",
      "deletes an empty project; its chats stay, in no project")

# a page on another site can't drive the app
try:
    call("/api/settings", {"project_notes": "x"}, headers={"Content-Type": "application/json",
                                                           "Origin": "https://evil.example"})
    check(False, "blocks cross-site posts")
except urllib.error.HTTPError as e:
    check(e.code == 403, "blocks cross-site posts")

# nor can a page that points its own domain at this computer (DNS rebinding): the Host isn't the app's
for what, path, body in (("read", "/api/state", None), ("change", "/api/settings", {"project_notes": "x"})):
    try:
        call(path, body, headers={"Content-Type": "application/json", "Host": "evil.example:80",
                                  "Origin": "http://evil.example:80"})
        check(False, f"a page under another name can't {what} anything")
    except urllib.error.HTTPError as e:
        check(e.code == 403, f"a page under another name can't {what} anything")
check(server.local_hosts("0.0.0.0", 80) is None, "shared on the network, the app answers to any name")

# private means an address on this computer or network, not a name that starts like one
from para.llm import is_local  # noqa: E402

check(all(is_local(u) for u in ("http://127.0.0.1:11434/v1", "http://localhost:1234/v1", "http://192.168.1.20/v1",
                                "http://10.0.0.5:8080/v1", "http://172.20.1.1/v1", "http://[::1]:8080/v1",
                                "http://studio.local:1234/v1")), "local and network addresses are private")
check(not any(is_local(u) for u in ("https://10.evil.example/v1", "https://192.168.evil.example/v1",
                                    "https://127.0.0.1.evil.example/v1", "https://api.openai.com/v1",
                                    "https://172.15.0.1/v1", "https://8.8.8.8/v1")),
      "a name that starts like a private address isn't private")

# the person's own instructions keep what the placeholders they left out would have carried
own = core.system_prompt(server.library, {"instructions": "Answer briefly and cite.",
                                          "project_notes": "6-storey block, sprinklered"})
check(own.startswith("Answer briefly and cite.") and "6-storey block, sprinklered" in own and "ADK" in own
      and "Today is" in own, "custom instructions without placeholders keep the notes, library list and date")
own = core.system_prompt(server.library, {"instructions": "Library:\n{library}\nBe brief.{notes}",
                                          "project_notes": "sprinklered"})
check(own.count("sprinklered") == 1 and own.count(server.library.summary()) == 1,
      "placeholders that are there aren't filled in twice")
check("sprinklered" in core.system_prompt(server.library, {"instructions": "Use {braces} freely",
                                                           "project_notes": "sprinklered"}),
      "stray braces in custom instructions don't lose the notes")

# a chat carried over a library update: ids in its old results name other passages now, so they're forgotten
stale = next(e for e in ask("What is the maximum rise for a private stair?") if e["type"] == "chat")["id"]
chat_file = os.path.join(server.chats_dir(), stale + ".json")
with open(chat_file, encoding="utf-8") as f:
    saved = json.load(f)
check(saved["library"] == "2026.11.03" and any(re.search(r"\[r\d+\]", m["content"]) for m in saved["messages"]
                                               if m["role"] == "tool"), "a chat records its library's edition")
check(not any(e["type"] == "notice" for e in ask("And the going?", stale)), "same edition: lookups are kept")
saved["library"] = "2026.10.27"
with open(chat_file, "w", encoding="utf-8") as f:
    json.dump(saved, f)
events = ask("And the pitch?", stale)
with open(chat_file, encoding="utf-8") as f:
    after = json.load(f)
old_results = [m["content"] for m in after["messages"][:len(saved["messages"])] if m["role"] == "tool"]
check(any(e["type"] == "notice" and "changed since" in e["text"] for e in events) and old_results
      and all(c == core.STALE_LOOKUP for c in old_results) and after["library"] == "2026.11.03",
      "after a library update, a chat's old lookups are forgotten and the person is told")
check(any(e["type"] == "done" and e["cites"] for e in events), "and it looks things up afresh, with citations")

# a project's files are chosen before the best matches are taken, not after
many = Store(os.path.join(TMP, "many.sqlite"), "f")
for n in range(210):
    many.add_source(f"/other/{n}.txt", f"Other {n}", f"Other {n}", "file",
                    [{"text": "Balustrade balustrade balustrade: the balustrade schedule."}])
many.add_source("/mine/spec.txt", "Spec", "Spec", "file",
                [{"text": "The stair has an oak handrail on steel posts, with a glass balustrade to the landing "
                          "and a painted softwood string, all as the joiner's drawings and the schedule of finishes."}])
found = many.search("balustrade", source_keys={"/mine/spec.txt"})
check([h["source"] for h in found] == ["Spec"], "a project's file is found among many better matches elsewhere")
check(len(many.search("balustrade")) == 8, "and a search of everything is as before")

# the chat list reads a chat's file again only when it has changed
listed = {c["id"]: c for c in server.list_chats()}
check(stale in listed and listed[stale]["title"].startswith("What is the maximum rise"), "the chat list has each chat")
real_load, reads = server.load_chat, []
server.load_chat = lambda cid: reads.append(cid) or real_load(cid)
server.list_chats()
check(not reads, "an unchanged chat isn't read again for the list")
after["title"] = "Stairs at Mill Lane"
server.save_chat(after)
check({c["id"]: c for c in server.list_chats()}[stale]["title"] == "Stairs at Mill Lane" and reads == [stale],
      "a changed chat is, and only that one")
server.load_chat = real_load
call("/api/chat?id=" + stale, method="DELETE")
check(stale not in {c["id"] for c in server.list_chats()}, "a deleted chat leaves the list")

# the engine's log keeps its end, not everything since the app was installed
from para import engine as eng  # noqa: E402

log_file = os.path.join(TMP, "engine.log")
with open(log_file, "wb") as f:
    f.write(b"old line\n" * 700000 + b"the last thing that went wrong\n")
eng._trim_log(log_file)
with open(log_file, "rb") as f:
    kept = f.read()
check(len(kept) <= eng.LOG_KEEP and kept.endswith(b"the last thing that went wrong\n") and kept.startswith(b"old line"),
      "a long engine log is cut to whole lines at its end")

# downloads: a part left over that can't be carried on is thrown away, not retried for ever
import hashlib  # noqa: E402
import http.server  # noqa: E402

PAYLOAD = bytes(range(256)) * 40


class Files(http.server.BaseHTTPRequestHandler):
    def log_message(self, *a):
        pass

    def do_GET(self):
        start = int((self.headers.get("Range") or "bytes=0-")[6:].rstrip("-"))
        if start >= len(PAYLOAD):
            self.send_response(416)
            self.send_header("Content-Length", "0")
            self.end_headers()
            return
        self.send_response(206 if start else 200)
        self.send_header("Content-Length", str(len(PAYLOAD) - start))
        self.end_headers()
        self.wfile.write(PAYLOAD[start:])


files_srv = http.server.ThreadingHTTPServer(("127.0.0.1", 0), Files)
threading.Thread(target=files_srv.serve_forever, daemon=True).start()
file_url = f"http://127.0.0.1:{files_srv.server_address[1]}/model.gguf"
digest = hashlib.sha256(PAYLOAD).hexdigest()


def fetch(part, **kw):
    dest = os.path.join(TMP, "model.gguf")
    for path in (dest, dest + ".part"):
        if os.path.exists(path):
            os.remove(path)
    if part is not None:
        with open(dest + ".part", "wb") as f:
            f.write(part)
    eng._download(file_url, dest, eng.Job("install", "test"), **kw)
    with open(dest, "rb") as f:
        return f.read() == PAYLOAD


check(fetch(PAYLOAD[:1000], expect_size=len(PAYLOAD), sha256=digest), "a download carries on from where it stopped")
check(fetch(b"x" * (len(PAYLOAD) + 5), expect_size=len(PAYLOAD), sha256=digest),
      "a leftover part bigger than the file is started again")
check(fetch(b"x" * (len(PAYLOAD) + 5)), "so is one the server has nothing more for, when the size isn't known")
check(fetch(PAYLOAD, expect_size=len(PAYLOAD), sha256=digest), "a part that's already whole is only checked")
files_srv.shutdown()

# a service that refuses max_tokens by name gets the limit as max_completion_tokens, and is remembered
from para.llm import Client  # noqa: E402

strict = Client(fake_url, model="strict-model")
said = "".join(e["text"] for e in strict.stream([{"role": "user", "content": "Reply with just: OK"}], max_tokens=50,
                                                 reasoning="off") if e["type"] == "content")
last = fake_llm.SEEN[-1]
check(said == "OK" and last.get("max_completion_tokens") == 50 and "max_tokens" not in last
      and "chat_template_kwargs" not in last, "a refused max_tokens is sent again as max_completion_tokens")
before = len(fake_llm.SEEN)
list(strict.stream([{"role": "user", "content": "Reply with just: OK"}], max_tokens=50, reasoning="off"))
check(len(fake_llm.SEEN) == before + 1, "and the next request is right first time")

# Qwen4's template refuses thinking off beside an effort, with a 500: thinking must still be off in the second request
for model, effort in (("qwen4-model", None), ("fake-model", "low")):
    client = Client(fake_url, model=model)
    for n in (1, 2):
        before = len(fake_llm.SEEN)
        said = "".join(e["text"] for e in client.stream([{"role": "user", "content": "Reply with just: OK"}],
                                                         reasoning="off") if e["type"] == "content")
        last = fake_llm.SEEN[-1]
        check(said == "OK" and last.get("chat_template_kwargs") == {"enable_thinking": False}
              and last.get("reasoning_effort") == effort, f"{model}: thinking is off (request {n})")
    check(len(fake_llm.SEEN) == before + 1, f"{model}: the second request is right first time")

# which CUDA build an NVIDIA card can run, from nvidia-smi's driver version and compute capability
check(eng.cuda_kind("580.95.05, 8.9\n") == "cuda-13", "a recent driver and card: CUDA 13")
check(eng.cuda_kind("580.95.05, 6.1") == "cuda-12", "a card from before 2018 stays on CUDA 12, whatever the driver")
check(eng.cuda_kind("550.54.14, 8.6") == "cuda-12", "a driver before 580: CUDA 12")
check(eng.cuda_kind("470.256.02, 7.5") is None and eng.cuda_kind("") is None, "an old driver, or none: no CUDA")
check(eng.cuda_kind("590.10, 8.9\n590.10, 6.1\n") == "cuda-12", "with two cards the older one decides")
check(eng.cuda_kind("581.15, [N/A]") == "cuda-12", "a card that doesn't say its capability: CUDA 12")
machine = eng.platform.machine
eng.platform.machine = lambda: "aarch64"
if sys.platform.startswith("linux"):
    check(eng.platform_key(True) == "linux-arm64-gpu" and eng.platform_key(False) == "linux-arm64-cpu"
          and all(k in eng.catalog()["llama_cpp"]["assets"] for k in ("linux-arm64-gpu", "linux-arm64-cpu")),
          "an ARM Linux computer gets the ARM builds")
eng.platform.machine = machine

# the built-in engine is a build that was tested, not whichever is newest
check(eng.catalog()["llama_cpp"]["tag"] != "latest", "the llama.cpp build is pinned")

# updating the built-in engine: offered, never taken unasked; the old build stays until the new one has started
if os.name != "nt":  # the stand-in llama-server is a script with a shebang
    import gzip  # noqa: E402
    import io  # noqa: E402
    import tarfile  # noqa: E402
    import time  # noqa: E402
    import shutil  # noqa: E402

    bundled = server.engine.bundled
    pin_model = next(m for m in eng.catalog()["models"] if len(eng.model_files(m)) == 1)  # one file to fake
    shipped = eng.catalog()
    SCRIPT = """#!{py}
import sys
MODE = "{mode}"
if "--version" in sys.argv:
    print("version: stand-in", MODE)
    sys.exit(1 if MODE == "novers" else 0)
if MODE == "wontrun":  # a program that can't start at all (a library missing): no output, a failure code
    sys.exit(127)
if "--list-devices" in sys.argv:  # a CUDA build lists the NVIDIA card only where it can use it
    print("Available devices:")
    print("  " + ("CUDA0: stand-in (8192 MiB)" if MODE in ("cuda", "diescuda") else "(none)"))
    sys.exit(0)
if MODE.startswith("dies"):
    sys.exit(1)
import http.server
sys.path.insert(0, {root!r})
from tests import fake_llm


class H(fake_llm.Handler):
    def do_GET(self):
        if self.path == "/health":
            self.send_response(200)
            self.send_header("Content-Length", "0")
            self.end_headers()
        else:
            super().do_GET()


http.server.ThreadingHTTPServer(("127.0.0.1", int(sys.argv[sys.argv.index("--port") + 1])), H).serve_forever()
"""

    def script(mode):
        return SCRIPT.format(py=sys.executable, mode=mode, root=ROOT)

    def put_build(tag, mode):
        """A build as the app unpacks one: engine/<tag>/build/bin/llama-server."""
        path = os.path.join(bundled.engine_dir, tag, "build", "bin", "llama-server")
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "w") as f:
            f.write(script(mode))
        os.chmod(path, 0o755)

    def targz(name, raw, mode=0o644):
        """A .tar.gz of one file, the same bytes every time: gzip's header holds the time, and an archive made again
        for the download a second later than the one its checksum was taken from would fail the check."""
        buf = io.BytesIO()
        with tarfile.open(fileobj=buf, mode="w") as t:
            info = tarfile.TarInfo(name)
            info.size, info.mode = len(raw), mode
            t.addfile(info, io.BytesIO(raw))
        return gzip.compress(buf.getvalue(), mtime=0)

    def archive(mode):
        return targz("build/bin/llama-server", script(mode).encode(), 0o755)

    RELEASES = {}  # tag -> (how its llama-server behaves, whether its checksum is wrong)
    CUDA = {}  # tag -> how its CUDA build's llama-server behaves

    def blob(tag, kind):
        """The archive of a release file: the general build, the CUDA build, or the CUDA runtime ("rt"), which on
        Linux comes in a folder of its own."""
        if kind != "rt":
            return archive(CUDA[tag] if kind == "cuda" else RELEASES[tag][0])
        return targz(f"cudart-llama-{tag}/libcudart.so.12", b"lib")

    class Releases(http.server.BaseHTTPRequestHandler):
        def log_message(self, *a):
            pass

        def do_GET(self):
            data = blob(*self.path.strip("/").split("/"))
            self.send_response(200)
            self.send_header("Content-Length", str(len(data)))
            self.end_headers()
            self.wfile.write(data)

    releases_srv = http.server.ThreadingHTTPServer(("127.0.0.1", 0), Releases)
    threading.Thread(target=releases_srv.serve_forever, daemon=True).start()

    asked = []  # the asset patterns releases were searched with

    def fake_find_release(repo, tag, pattern):
        asked.append(pattern)
        kind = "rt" if pattern.startswith("^cudart") else "cuda" if "cuda" in pattern else "gen"
        data, bad = blob(tag, kind), kind == "gen" and RELEASES[tag][1]
        url = f"http://127.0.0.1:{releases_srv.server_address[1]}/{tag}/{kind}"
        return ({"tag_name": tag}, {"name": f"llama-{tag}-{kind}.tar.gz", "size": len(data),
                                    "browser_download_url": url,
                                    "digest": "sha256:" + ("0" * 64 if bad else hashlib.sha256(data).hexdigest())})

    def pin(tag, **extra):
        """The model list an update check saved, pinning another build."""
        with open(os.path.join(os.environ["PARA_APP_DIR"], "models.json"), "w") as f:
            json.dump({**shipped, "llama_cpp": {**shipped["llama_cpp"], "tag": tag, **extra}}, f)

    def check_engine_update():
        return json.loads(call("/api/updates/check", {}))["engine"]

    def update_job():
        try:
            call("/api/updates/engine", {})
        except urllib.error.HTTPError as e:
            return {"state": "refused", "error": json.load(e)["error"]}
        for _ in range(300):
            j = json.loads(call("/api/jobs"))["bundled"]["jobs"].get("engine")
            if j and j["state"] != "running":
                return j
            time.sleep(0.1)
        return {"state": "running"}

    def builds():
        return sorted(d for d in os.listdir(bundled.engine_dir) if os.path.isdir(os.path.join(bundled.engine_dir, d)))

    def stray():  # an archive or partial download left in the engine folder
        return [f for f in os.listdir(bundled.engine_dir) if f.endswith((".gz", ".zip", ".part", ".tmp"))]

    real = (server._gh, eng._find_release, eng.available_ram_gb, eng.free_vram_gb, eng.nvidia_cuda)
    eng.nvidia_cuda = lambda: None  # the tests above are of the general build, whatever card runs them
    server._gh = lambda path: {"tag_name": "v0.0.1", "assets": []}
    eng._find_release = fake_find_release
    eng.available_ram_gb = lambda: None
    previous_engine = saved_engine()
    os.makedirs(bundled.models_dir, exist_ok=True)
    with open(bundled.model_path(pin_model), "wb") as f:
        f.write(b"x")
    RELEASES.update(b2=("dies", False), b3=("ok", False), b4=("ok", True), b5=("novers", False), b6=("dies", False))

    # an install made before current.json: its engine is found, and it is offered the update
    put_build("b1", "ok")
    pin("b1")
    check(bundled.server_path().endswith(os.path.join("b1", "build", "bin", "llama-server"))
          and bundled.installed_tag() == "b1" and not os.path.exists(bundled.state_path),
          "an install with no current.json still finds its engine")
    check(check_engine_update() is None, "the same build as the pin: no engine update offered")
    pin("b2")
    offer = check_engine_update()
    check(offer and offer["tag"] == "b2" and offer["size"] > 0, "a different pin is offered, with its size")
    check(json.loads(call("/api/state"))["updates"]["engine"]["tag"] == "b2" and builds() == ["b1"],
          "the offer reaches the page, and nothing was downloaded for it")
    # the same kind of build as the one installed: CPU stays CPU (its owner unticked the graphics card for a reason)
    kinds = shipped["llama_cpp"]["assets"]
    if sys.platform != "darwin":  # the Mac has one kind
        check(bundled._gpu() is False and asked[-1] == kinds[eng.platform_key(False)],
              "an install from before current.json with no Vulkan library is updated with the CPU build")
        lib = os.path.join(bundled.engine_dir, "b1", "build", "bin", "libggml-vulkan.so")
        open(lib, "w").close()
        check_engine_update()
        check(bundled._gpu() is True and asked[-1] == kinds[eng.platform_key(True)],
              "and one with a Vulkan library with the graphics-card build")
        os.remove(lib)
        bundled._save_state({"tag": "b1", "gpu": True})
        check(bundled._gpu() is True, "what current.json records comes before the files")
        os.remove(bundled.state_path)
    pin("b2", min_app="9.0.0")
    check(check_engine_update() is None, "a pin that needs a later app than this one is not offered")
    pin("b2", min_app="0.1.0")
    check(check_engine_update()["tag"] == "b2", "one that needs an earlier app is")
    real_key = bundled._build_key
    bundled._build_key = lambda gpu: "darwin-x86_64"  # an Intel Mac: llama.cpp publishes nothing for it after b13171
    check(check_engine_update() is None, "a computer with no build in the pin is offered no update, and keeps its own")
    try:
        bundled._fetch_build(eng.Job("engine", "test"), "darwin-x86_64")
        said = ""
    except eng.EngineError as e:
        said = str(e)
    check("isn't available for this computer" in said and "online AI service" in said,
          "and a first install there says to use another engine")
    bundled._build_key = real_key
    pin("latest")
    check(check_engine_update() is None, "'latest' is never compared with the build installed")
    pin("b2")
    bundled._save_state({"tag": "b1", "failed": ["b2"]})
    check(check_engine_update() is None, "a tag that failed on this computer isn't offered again")
    os.remove(bundled.state_path)

    # an update that can't be used leaves the build in use alone and no partial folder
    pin("b4")
    j = update_job()
    check(j["state"] == "error" and "checksum" in j["error"] and builds() == ["b1"] and not stray()
          and not os.path.exists(bundled.state_path) and bundled.installed_tag() == "b1",
          "a download that fails its checksum leaves the old build in use and nothing behind")
    pin("b5")
    j = update_job()
    check(j["state"] == "error" and "won't run" in j["error"] and builds() == ["b1"] and not stray()
          and not os.path.exists(bundled.state_path) and bundled.installed_tag() == "b1",
          "a binary that won't run leaves the old build in use and no folder")
    bundled.jobs["install"] = eng.Job("install", "a model")
    check(update_job()["state"] == "refused", "no engine update while another download runs")
    del bundled.jobs["install"]

    # the update is installed beside the old build and used from the next start
    call("/api/settings", {"engine": {"mode": "bundled", "bundled_model": pin_model["id"]}})
    pin("b2")
    j = update_job()
    state = bundled._state()
    check(j["state"] == "done" and "next question" in j["note"] and builds() == ["b1", "b2"]
          and bundled.server_path().endswith(os.path.join("b2", "build", "bin", "llama-server"))
          and state["tag"] == "b2" and state["previous"] == "b1" and state["proven"] is False,
          "after an update the new build is the one in use, with the old one kept beside it")
    check(json.loads(call("/api/state"))["updates"]["engine"] is None, "and it is no longer offered")

    # the first start on a build that dies: back on the old one, remembered, and the question still answered
    ev = ask("stair rise?")
    state = bundled._state()
    check(ev[-1]["type"] == "done" and "220 mm" in ev[-1]["answer"] and state["tag"] == "b1"
          and state["failed"] == ["b2"] and builds() == ["b1"] and not state.get("previous"),
          "the first start on a build that exits goes back to the old build, which answers")
    check(json.loads(call("/api/state"))["bundled"]["engine_fell_back"]["tag"] == "b2"
          and check_engine_update() is None, "the page is told, and the failed build isn't offered again")

    # the engine is in use: the switch waits for the answer to end; the first healthy start clears the old build
    pin("b3")
    check(bundled.proc and bundled.proc.poll() is None, "the engine is running before the update")
    waiting = {}
    bundled.begin()  # a question is being answered
    bundled.last_used = 0  # and the model has sent nothing for a long time: reading a long prompt
    threading.Thread(target=lambda: waiting.update(job=update_job()), daemon=True).start()
    time.sleep(3)
    check(bundled.proc.poll() is None and bundled._state()["tag"] == "b1" and "job" not in waiting,
          "an engine in the middle of an answer isn't stopped for an update, however long it has been silent")
    bundled.end()
    for _ in range(100):
        if "job" in waiting:
            break
        time.sleep(0.1)
    check(waiting.get("job", {}).get("state") == "done" and bundled._state()["tag"] == "b3"
          and builds() == ["b1", "b3"] and bundled.users == 0, "once the answer has ended the switch is made")
    ev = ask("stair rise?")
    state = bundled._state()
    check(ev[-1]["type"] == "done" and state["tag"] == "b3" and state["proven"] is True
          and "previous" not in state and builds() == ["b3"] and state["failed"] == ["b2"],
          "the first healthy start on the new build removes the old one")

    # a model that won't load blames the engine only on the first start after an update, and only if the old one works
    bundled.stop()
    put_build("b3", "dies")
    ev = ask("stair rise?")
    check(ev[-1]["type"] == "error" and bundled._state()["tag"] == "b3" and builds() == ["b3"]
          and bundled._state()["failed"] == ["b2"], "a build that has started before isn't blamed when it exits")
    pin("b6")
    bundled.stop()
    check(update_job()["state"] == "done" and builds() == ["b3", "b6"], "an update over a build that no longer runs")
    ev = ask("stair rise?")
    state = bundled._state()
    check(ev[-1]["type"] == "error" and state["tag"] == "b6" and state["previous"] == "b3"
          and state["failed"] == ["b2"] and builds() == ["b3", "b6"],
          "if the old build fails too the model is at fault, and nothing is changed")

    # an NVIDIA card gets the CUDA build, with the general one kept until the CUDA one has loaded a model
    if eng.platform_key(True) == "linux-gpu":  # the stand-ins are Linux archives
        def fresh(tag, cuda, general="ok"):
            """An app that has no engine yet, with the catalogue pinning `tag`; install it as a first model would."""
            bundled.stop()
            shutil.rmtree(bundled.engine_dir, ignore_errors=True)
            RELEASES[tag], CUDA[tag] = (general, False), cuda
            pin(tag)
            job = eng.Job("install", "a model")
            bundled._install_server(job, True)
            return job

        eng.nvidia_cuda = lambda: "cuda-12"
        fresh("b7", "cuda")
        state, server_bin = bundled._state(), bundled.server_path()
        check(builds() == ["b7", "b7-cuda"] and state["tag"] == "b7-cuda" and state["previous"] == "b7"
              and state["proven"] is False and state["build"] == "linux-cuda-12" and not stray()
              and bundled.installed_tag() == "b7" and json.loads(call("/api/state"))["bundled"]["engine_cuda"],
              "an NVIDIA card gets the CUDA build, with the general one beside it")
        check(os.path.exists(os.path.join(os.path.dirname(server_bin), "libcudart.so.12")),
              "the CUDA runtime's libraries are put beside llama-server")
        check(asked[-3:] == [kinds["linux-cuda-12"][0], kinds["linux-cuda-12"][1], kinds["linux-gpu"]],
              "the CUDA build and its runtime come from the release, then the general build")
        ev = ask("stair rise?")
        check(ev[-1]["type"] == "done" and builds() == ["b7-cuda"] and bundled._state()["proven"] is True,
              "once the CUDA build has loaded a model the general one is removed")
        check(bundled._build_key(False) == "linux-cpu", "someone who chose the processor never gets CUDA")

        # an update of a CUDA install is a CUDA build, and one that won't load goes back to the earlier CUDA build
        RELEASES["b8"], CUDA["b8"] = ("ok", False), "diescuda"
        pin("b8")
        offer = check_engine_update()
        check(offer["tag"] == "b8" and offer["cuda"] is True and offer["size"] > len(blob("b8", "cuda")),
              "an update for NVIDIA is offered as such, with the runtime counted in its size")
        check(update_job()["state"] == "done" and builds() == ["b7-cuda", "b8-cuda"], "the CUDA update is installed")
        ev = ask("stair rise?")
        state = bundled._state()
        check(ev[-1]["type"] == "done" and state["tag"] == "b7-cuda" and "b8-cuda" in state["failed"]
              and not state.get("no_cuda") and state["fell_back"]["cuda"] is False,
              "a CUDA update that won't load goes back to the CUDA build before it, and CUDA stays in use")

        # a CUDA build that runs but won't load a model on the first start: the general build, from then on
        fresh("b9", "diescuda")
        ev = ask("stair rise?")
        state = bundled._state()
        check(ev[-1]["type"] == "done" and "220 mm" in ev[-1]["answer"] and state["tag"] == "b9"
              and state["no_cuda"] is True and "b9-cuda" in state["failed"] and builds() == ["b9"],
              "a CUDA build that won't load a model on its first start: the general build answers, and is kept")
        check(json.loads(call("/api/state"))["bundled"]["engine_fell_back"]["cuda"] is True,
              "the page is told it was the NVIDIA build that didn't work")
        RELEASES["b10"], CUDA["b10"] = ("ok", False), "cuda"
        pin("b10")
        check(check_engine_update()["cuda"] is False and update_job()["state"] == "done"
              and builds() == ["b10", "b9"] and asked[-1] == kinds["linux-gpu"],
              "after that, updates are of the general build")

        # a CUDA build that doesn't find the card (no driver it can use): the general build alone
        fresh("b11", "nocuda")
        state = bundled._state()
        check(builds() == ["b11"] and state["tag"] == "b11" and state["no_cuda"] is True and state["proven"] is True
              and not stray(), "a CUDA build that doesn't find the card is replaced by the general build")
        with open(bundled.log_path, encoding="utf-8", errors="replace") as f:
            check("NVIDIA (CUDA) build" in f.read(), "and the engine log says why")

        # a CUDA build that won't even start (the Visual C++ runtime missing on a new Windows PC) says nothing about
        # the card: the general build is used now, and CUDA isn't ruled out for the next install
        fresh("b11w", "wontrun")
        state = bundled._state()
        check(builds() == ["b11w"] and state["tag"] == "b11w" and not state.get("no_cuda") and not stray(),
              "a CUDA build that won't start is replaced for now, without ruling out CUDA on this computer")
        with open(bundled.log_path, encoding="utf-8", errors="replace") as f:
            check("won't start" in f.read(), "and the engine log says it didn't start")
        check(eng.Bundled._build_key(bundled, True) == "linux-cuda-12", "so the next install tries the CUDA build again")

        # someone on the general build with an NVIDIA card is updated to CUDA where it works, else stays general
        bundled.stop()
        shutil.rmtree(bundled.engine_dir, ignore_errors=True)
        put_build("b12", "ok")
        bundled._save_state({"tag": "b12", "gpu": True})
        RELEASES["b13"], CUDA["b13"] = ("ok", False), "nocuda"
        pin("b13")
        state = (update_job(), bundled._state())[1]
        check(state["tag"] == "b13" and state["previous"] == "b12" and state["no_cuda"] is True
              and builds() == ["b12", "b13"] and not stray(),
              "an update whose CUDA build doesn't find the card installs the general build in the same go")

    # a download asked for while another runs waits its turn, in order, once each; Cancel clears what waits
    first, second, third = [m["id"] for m in eng.catalog()["models"][:3]]
    gate, order = threading.Event(), []

    def slow_install(job, model, gpu):  # stands in for Bundled._install: holds until the gate opens, then drains
        order.append(model["id"])
        gate.wait(10)
        job.state = "done"
        bundled._drain()

    def settle():
        for _ in range(100):
            if not bundled._downloading() and not bundled.queue:
                return
            time.sleep(0.05)

    bundled.jobs.clear()
    bundled._install = slow_install
    check(bundled.install(first)["state"] == "running", "a download starts at once when nothing else is running")
    check(bundled.install(second)["state"] == "queued" and [q["id"] for q in bundled.status()["queued"]] == [second],
          "a second one asked for while it runs is queued, not refused")
    bundled.install(second)
    bundled.install(first)
    bundled.install(third)
    check([q["id"] for q in bundled.status()["queued"]] == [second, third],
          "asking again for one that is running or waiting adds nothing, and the rest keep their order")
    gate.set()
    settle()
    check(order == [first, second, third] and bundled.status()["queued"] == [],
          "the queue runs one after another, in order")
    gate.clear()
    order.clear()
    bundled.install(first)
    bundled.install(second)
    bundled.cancel()
    check(bundled.status()["queued"] == [], "Cancel also clears what was waiting")
    gate.set()
    settle()
    check(order == [first], "and what was cleared never starts")
    del bundled._install
    bundled.jobs.clear()

    bundled.stop()
    releases_srv.shutdown()
    server._gh, eng._find_release, eng.available_ram_gb, eng.free_vram_gb, eng.nvidia_cuda = real
    os.remove(os.path.join(os.environ["PARA_APP_DIR"], "models.json"))
    os.remove(bundled.model_path(pin_model))
    shutil.rmtree(bundled.engine_dir, ignore_errors=True)
    call("/api/settings", {"engine": {"mode": "external", "base_url": fake_url, "model": ""}})
    check(eng.catalog()["llama_cpp"]["tag"] != "latest", "the pin is still not 'latest' once the stand-ins are gone")

# ----- what a chat keeps of a passage, and what's said about a citation -----
events = ask("What is the maximum rise for a private stair?")
kept = next(e for e in events if e["type"] == "chat")["id"]
done = next(e for e in events if e["type"] == "done")
cited = next(iter(done["cites"].values()))
check(cited["key"] == "ADK" and len(cited["hash"]) == 16 and cited["url"].endswith("adk.pdf"),
      "a citation is kept with its document's key, a fingerprint of its text and its address")
check(cited["read"] is True and done["figures"] == [], "a passage that was read, with its figures in it, isn't flagged")
kept_chat = json.loads(call("/api/chat?id=" + kept))
check(kept_chat["turns"][0]["library"] == "2026.11.03" and kept_chat["turns"][0]["from"] == 0,
      "a turn records its library's edition and where its messages start")


class Library_of:
    """A store standing in for the library, for checks that need only its text and anchors."""

    def __init__(self, store):
        self.text, self.anchors = store.text, lambda pid, key=None, short=None: store.anchors(key, short)


class Scripted:
    """An engine that searches once, then answers citing the first result without reading it."""
    model = "scripted"

    def stream(self, messages, **_):
        found = [m for m in messages if m["role"] == "tool"]
        if not found:
            yield {"type": "tool_calls", "calls": [{"id": "c1", "type": "function", "function": {
                "name": "search_library", "arguments": json.dumps({"query": "guarding balcony dwelling"})}}]}
        else:
            pid = re.search(r"\[(r\d+)\]", found[0]["content"]).group(1)
            yield {"type": "content", "text": f"Guarding to a balcony should be 1100 mm high [{pid}], or 1.1 m.\n\n"
                                              f"ADK gives these [{pid}]:\n- 900 mm on stairs\n- 1100 mm on balconies\n\n"
                                              f"For your 17 m block that means 1100 mm [{pid}] within 30 minutes [{pid}]."}
        yield {"type": "end", "finish": "stop", "usage": {}}


done = [e for e in core.chat_events(Scripted(), server.library, [], "Guarding height? My block is 17 m.", {})][-1]
cited = next(iter(done["cites"].values()))
check(cited["read"] is False, "a passage cited from a search result's extract alone is marked as not read")
check([f["figure"] for f in done["figures"]] == ["900 mm", "30 minutes"] and done["figures"][0]["ids"] == [cited["id"]],
      "figures that aren't in the passage cited are flagged; ones that are, in other units, or the person's own aren't")

# a paragraph that leaves its figure to a diagram ("the height shown in Diagram 3.1") bears that figure out
drawn = Store(os.path.join(TMP, "drawn.sqlite"), "r")
drawn.add_source("ADK", "Approved Document K", "ADK", "approved-document", [
    {"ref": "3.2", "text": "3.2 Ensure that guarding is, as a minimum, the height shown in Diagram 3.1."},
    {"ref": "Diagram 3.1", "text": "Diagram 3.1 Guarding design. Text in the drawing: 900mm; 1100mm"},
    {"ref": "Diagram 3.2", "text": "Diagram 3.2 Barriers. Text in the drawing: 375mm"}])
para = drawn.describe("r1")
check([f["figure"] for f in core.check_figures("Guarding should be 1100 mm, not 375 mm [r1].", {"r1": para}, Library_of(drawn))]
      == ["375 mm"], "a figure in the diagram a paragraph names counts as in the paragraph; another diagram's doesn't")
drawn.add_source("ADM2", "Approved Document M volume 2", "ADM2", "approved-document", [
    {"ref": "Table 1", "text": "Table 1 Limits for ramp gradients. 5m | 1:15. Interpolate: 1:14 for a 4m going (see Diagram 3)."},
    {"ref": "Diagram 3", "text": "Diagram 3 Relationship of ramp gradient to the going of a flight"}])
graph = next(pid for pid, ref, _h, _d in drawn.anchors("ADM2") if ref == "Diagram 3")
check([f["figure"] for f in core.check_figures(f"1:14 for a 4 m going, or 7 m [{graph}].", {graph: drawn.describe(graph)},
                                               Library_of(drawn))] == ["7 m"],
      "a figure cited to a diagram counts if the passage that names the diagram holds it")
check(core.check_figures("Between 900\u202fmm and 1\u202f100\u202fmm [r1].", {"r1": para}, Library_of(drawn)) == [],
      "a thousand written with a narrow space (1 100 mm) is one figure, not \"100 mm\"")
drawn.close()

# a paragraph that a new edition sets in a run with its neighbour is found there, and said to have changed
from para import anchors  # noqa: E402


class Regrouped:
    def anchors(self, _pid, _key, _short=None):
        return [("r7", "1.24", "", "h1"), ("r8", "1.25–1.26", "", "h2"), ("r9", "1.27", "", "h3")]


check(anchors.locate(Regrouped(), {"id": "r3", "key": "adm2", "ref": "1.26", "hash": "gone"}, {}) == ("r8", False) and
      anchors.locate(Regrouped(), {"id": "r3", "key": "adm2", "ref": "1.26–1.28", "hash": "gone"}, {}) == ("r8", False) and
      anchors.locate(Regrouped(), {"id": "r3", "key": "adm2", "ref": "1.30", "hash": "gone"}, {}) == (None, False),
      "a citation to a paragraph now in a run with its neighbour opens that run, marked changed")

# a saved citation is found again when its id has changed, by its fingerprint, then by its reference
rows = {ref: (pid, digest) for pid, ref, _, digest in server.library.regs.anchors("ADK")}
stairs, guarding = rows["1.1–1.3"], rows["3.2"]


def saved(pid, **kw):
    return {"id": pid, "source": "ADK", "title": "Approved Document K", "kind": "approved-document", **kw}


moved_turn = {"question": "q", "library": "2026.10.27", "events": [], "read": [], "seen": [], "dropped": [],
              "answer": "Rise [r901]. Guarding [r902]. Pitch [r903]. Headroom [r904].",
              "figures": [{"figure": "5 mm", "ids": ["r901"]}],
              "cites": {"r901": saved("r901", key="ADK", hash=stairs[1], ref="1.1–1.3", heading="Section 1: Stairs and ladders"),
                        "r902": saved("r902", key="ADK", hash="0" * 16, ref="3.2", heading="Section 3: Guarding"),
                        "r903": saved("r903", key="ADK", hash="1" * 16, ref="1.9", heading="Pitch"),
                        "r904": saved("r904", ref="1.1–1.3", heading="Section 1: Stairs and ladders")}}  # before keys
server.save_chat({"id": "moved", "title": "Moved", "messages": [], "turns": [moved_turn], "project": "", "library": "x"})
turn = json.loads(call("/api/chat?id=moved"))["turns"][0]
check(turn["answer"] == f"Rise [{stairs[0]}]. Guarding [{guarding[0]}]. Pitch [gr903]. Headroom [{stairs[0]}]."
      and turn["library"] == "2026.11.03", "an old chat's citations point at where their passages are now")
check(not turn["cites"][stairs[0]].get("changed") and turn["cites"][guarding[0]].get("changed") is True
      and turn["cites"]["gr903"].get("gone") is True and turn["figures"][0]["ids"] == [stairs[0]],
      "a reworded paragraph is said to have changed, and one that's gone is said to be gone")
with open(os.path.join(server.chats_dir(), "moved.json"), encoding="utf-8") as f:
    check(json.load(f)["turns"][0]["answer"] == turn["answer"], "and the chat is saved that way, so it's worked out once")
check(json.loads(call("/api/chat?id=moved"))["turns"][0] == turn, "a chat that's up to date is left as it is")
call("/api/chat?id=moved", method="DELETE")

# chats: rename, find, and asking the last question again
chats = json.loads(call("/api/chat/rename", {"id": kept, "title": "  Stairs   at Mill Lane "}))["chats"]
check({c["id"]: c["title"] for c in chats}[kept] == "Stairs at Mill Lane", "renames a chat")
try:
    call("/api/chat/rename", {"id": kept, "title": " "})
    check(False, "a chat can't be given an empty name")
except urllib.error.HTTPError as e:
    check(e.code == 400, "a chat can't be given an empty name")
hits = json.loads(call("/api/chats/search?q=MILL+lane"))["chats"]
check([h["id"] for h in hits] == [kept], "finds a chat by its name")
hits = json.loads(call("/api/chats/search?q=" + urllib.parse.quote("220 mm (ADK")))["chats"]
check(kept in [h["id"] for h in hits] and "[r" not in hits[0]["snippet"] and "*" not in hits[0]["snippet"],
      "finds a chat by words in an answer, shown as they read on the page")
check(json.loads(call("/api/chats/search?q=headroom&project=Nowhere"))["chats"] == [], "only in the chosen project")
call("/api/ask", {"question": "And the going?", "id": kept})
before = json.loads(call("/api/chat?id=" + kept))
call("/api/ask", {"question": "And the going?", "id": kept, "again": True})
again = json.loads(call("/api/chat?id=" + kept))
check(len(before["turns"]) == 2 and len(again["turns"]) == 2 and len(again["messages"]) == len(before["messages"])
      and [m["content"] for m in again["messages"] if m["role"] == "user"].count("And the going?") == 1,
      "asking again replaces the last answer, in the chat and in what the AI reads next time")
call("/api/chat?id=" + kept, method="DELETE")

# what differs between two editions of the library, paragraph by paragraph
from para import changes  # noqa: E402


def edition(name, version, docs):
    store = Store(os.path.join(TMP, name), "r")
    for key, published, paras in docs:
        store.add_source(key, f"Approved Document {key[-1]}", key, "approved-document",
                         [{"ref": ref, "heading": "Section 1", "text": text} for ref, text in paras], published=published)
    store.set_meta(version=version)
    return store


older = edition("older.sqlite", "2026.10.27", [
    ("ADK", "2013 edition", [("1.1", "Steps should be level."), ("1.2", "Rise 220 mm."), ("1.3", "Headroom 2.0 m.")]),
    ("ADN", "2013 edition", [("1.1", "Glazing.")]), ("ADX", "", [("1.1", "Withdrawn.")])])
newer = edition("newer.sqlite", "2026.11.03", [
    ("ADK", "2026 edition", [("1.1", "Steps  should be level."), ("1.2", "Rise 200 mm."), ("1.4", "Pitch 42°.")]),
    ("ADN", "2013 edition", [("1.1", "Glazing.")]), ("ADT", "", [("1.1", "Toilets.")])])
compared = changes.diff(older, newer)
by_doc = {d["short"]: d for d in compared["documents"]}
check(set(by_doc) == {"ADK", "ADT"} and by_doc["ADT"]["new"] and [d["short"] for d in compared["removed"]] == ["ADX"],
      "the comparison lists only documents that differ, with new and removed ones")
k = by_doc["ADK"]
check([p["ref"] for p in k["changed"]] == ["1.2"] and [p["ref"] for p in k["added"]] == ["1.4"]
      and [p["ref"] for p in k["removed"]] == ["1.3"] and k["was"] == "2013 edition"
      and k["changed"][0]["id"].startswith("r") and k["removed"][0]["id"] is None,
      "and in each, the paragraphs changed, added and removed (spacing alone isn't a change)")
changes.save(compared)
check(json.loads(call("/api/state"))["library_changes"]["from"] == "2026.10.27"
      and changes.load("2026.12.01") is None, "the page gets the comparison only while it's of the library in use")
st = json.loads(call("/api/state"))
check(st["library_changes"]["installed"] == datetime.date.today().isoformat() and st["settings"]["changes_seen"] == "",
      "with the day it was installed, so the empty chat mentions it only on that day")
check(json.loads(call("/api/settings", {"changes_seen": "2026.12.01"}))["settings"]["changes_seen"] == "2026.12.01",
      "closing the note is kept in settings (the page's own storage goes with each start's new port)")
older.close()
newer.close()

# updating the app itself: only a copy that can replace itself is offered it, with GitHub's checksum
from para import updater  # noqa: E402

check(updater.kind() is None, "running from source, the app doesn't update itself")

# links and files opened from the packaged Linux app: the browser mustn't be handed the app's own libraries
if sys.platform.startswith("linux"):
    import shutil  # noqa: E402
    started = []
    real_popen, real_which, kept = server.subprocess.Popen, shutil.which, dict(os.environ)
    server.subprocess.Popen = lambda cmd, **kw: started.append((cmd, kw.get("env")))
    shutil.which = lambda name: "/usr/bin/" + name
    os.environ.pop("BROWSER", None)
    os.environ.update(LD_LIBRARY_PATH="/opt/para/_internal", LD_LIBRARY_PATH_ORIG="/usr/local/lib")
    try:
        server.open_url("https://www.gov.uk/x.pdf#page=3")
        server.open_path("/tmp/a folder")
    finally:
        server.subprocess.Popen, shutil.which = real_popen, real_which
        os.environ.clear()
        os.environ.update(kept)
    check([c for c, _ in started] == [["xdg-open", "https://www.gov.uk/x.pdf#page=3"], ["xdg-open", "/tmp/a folder"]]
          and all(env and env.get("LD_LIBRARY_PATH") == "/usr/local/lib" for _, env in started),
          "a link or folder is opened with the system's libraries, not the packaged app's")
release = {"Para-linux.AppImage": {"browser_download_url": "https://example.org/Para-linux.AppImage", "size": 9,
                                   "digest": "sha256:" + "ab" * 32}}
check(updater.offer(release) is None, "no update offered to a copy that can't replace itself")
real_kind, updater.kind = updater.kind, lambda: "appimage"
offered = updater.offer(release)
updater.kind = real_kind
check(offered == {"kind": "appimage", "url": "https://example.org/Para-linux.AppImage", "size": 9,
                  "sha256": "ab" * 32}, "an AppImage is offered the new AppImage and its checksum")
image = os.path.join(TMP, "Para.AppImage")
for path, text in ((image, "old"), (image + ".new", "new")):
    with open(path, "w") as f:
        f.write(text)
updater.swap_appimage(image + ".new", image)
with open(image) as f:
    check(f.read() == "new" and os.access(image, os.X_OK) and not os.path.exists(image + ".new"),
          "the new AppImage takes the old one's place, ready to run")
try:
    call("/api/updates/app", {})
    check(False, "won't update a copy that can't replace itself")
except urllib.error.HTTPError as e:
    check(e.code == 502 and "can't update itself" in json.load(e)["error"],
          "won't update a copy that can't replace itself")
check("app_job" in json.loads(call("/api/jobs")), "the page can follow an update's download")

# engines without tools: excerpts attached
from para import core  # noqa: E402
from para.library import Library  # noqa: E402
from para.llm import Client  # noqa: E402

out = list(core.chat_events(Client(fake_url, "", "fake-model"), Library(), [], "private stair rise",
                            server.settings.load(), supports_tools=False))
check(out[-1]["type"] == "done" and out[-1]["cites"], "no-tools mode cites attached excerpts")

# citations written with the model's own words, or as a range, still link; unseen ids still go
class StubLibrary:
    def describe(self, pid):
        return {"id": pid, "source": "BR 2010", "ref": "reg 11G"}


text, cites, dropped = core._check_citations("Competence [BR 2010, reg 11G(1), r12]. Duties (r20–r22). Not [r99].",
                                             {"r12", "r20", "r22"}, StubLibrary())
check(text == "Competence (BR 2010, reg 11G(1)) [r12]. Duties [r20][r22]. Not." and set(cites) == {"r12", "r20", "r22"}
      and dropped == ["r99"], "citations inside the model's own brackets link; made-up ones still dropped")
text, cites, dropped = core._check_citations("Within 10 days.【r12】 And more 【r20†L4-L9】. Not 【r99】.", {"r12", "r20"},
                                             StubLibrary())
check(text == "Within 10 days.[r12] And more [r20]. Not." and set(cites) == {"r12", "r20"} and dropped == ["r99"],
      "citations in gpt-oss's brackets link; made-up ones still dropped")



class RefLibrary:
    PASSAGES = {"r1": ("ADB1", "Table 3.1"), "r2": ("ADB1", "3.20–3.22"), "r3": ("ADK", "Diagram 3.1")}

    def describe(self, pid):
        if pid not in self.PASSAGES:
            return None
        source, ref = self.PASSAGES[pid]
        return {"id": pid, "source": source, "title": "", "ref": ref}


text, cites, _ = core._check_citations("A [ADB1, Table 3.1]. B (ADB Vol 1, para 3.21). C [ADK, Diagram 3.1]. "
                                       "D [ADB1, Table 3.2]. E (ADB1, para 3.20d).", {"r1", "r2"}, RefLibrary())
check(text == "A [r1]. B (ADB Vol 1, para 3.21) [r2]. C [ADK, Diagram 3.1]. D [ADB1, Table 3.2]. "
      "E (ADB1, para 3.20d) [r2]." and
      set(cites) == {"r1", "r2"}, "references written in words link only to passages the model saw")

# splitting: cross-references wrapped onto a new line are not captions; index pages are skipped
from para.splitter import skipped_pages  # noqa: E402

refs = [p["ref"] for p in split(["4.1 Provide barriers where vehicles have access, as shown in\nDiagram 4.1).\n\n"
                                 "Diagram 4.1 Barrier siting\n\n4.2 Barriers should be provided in accordance with "
                                 "all of the following.\n\nTable 1.1. e. Comply with paragraph 1.9b."])]
check("Diagram 4.1" in refs and refs.count("Diagram 4.1") == 1 and "Table 1.1" not in refs,
      "cross-references don't start figure passages")
index = "Index\n" + "\n".join(f"Topic {i} 1.{i}, Diagram {i}.1" for i in range(12))
more = "\n".join(f"Other topic {i} Table {i}.2; 3.{i}" for i in range(12))
check(skipped_pages(["1.1 Text.", index, more, "2.1 Body text again."]) == {2, 3}, "index pages skipped")

# page furniture: a footer padded across the page, a header with the section's tab beside it (on left-hand pages only)
from para.splitter import clean_pages  # noqa: E402

footer = "Building Regulations 2010" + " " * 70 + "Approved Document B Volume 1, 2019 edition" + " " * 20 + "{}"
tabs = ["B1", "B2", "B3", "B4", "B5"]
words = "stairs ramps guarding doors windows walls floors roofs lifts lobbies".split()
pages = [(f"{tabs[n // 4]}      ONLINE VERSION\n" if n % 2 else "ONLINE VERSION\n") + f"{n}.1 Paragraph about "
         f"{words[n % 10]} and {words[n // 2]}.\n" + footer.format(n) for n in range(20)]
pages[3] = "CONTENTS      ONLINE VERSION\n" + pages[3]
cleaned = clean_pages(pages)
check(all("ONLINE" not in p.replace("CONTENTS      ONLINE VERSION", "") and "edition" not in p for p in cleaned)
      and "CONTENTS" in cleaned[3] and all(f"{n}.1 Paragraph about" in p for n, p in enumerate(cleaned)),
      "page headers and footers are removed, page text and a Contents heading stay")

# descriptions of drawings: written by a model from the image, in the library only once a person has checked them
sys.path.insert(0, os.path.join(ROOT, "library"))
import describe  # noqa: E402

doc3 = json.loads(call("/api/passage?id=" + lib_pid3))
check(doc3["parts"][next(i for i, p in enumerate(doc3["parts"]) if p["id"] == lib_pid3)]["figures"][0]["description"]
      .startswith("A section through"), "the reader gets a figure's checked description")
with open(os.path.join(ROOT, "para", "static", "app.js"), encoding="utf-8") as f:
    app_js = f.read()
check(describe.LABEL == "Description of the drawing (written by AI from the image, checked by a person):"
      and f'"{describe.LABEL}"' in app_js, "descriptions are labelled as AI-written and checked, the same in the reader")
check(describe.figure_key("ADB1", "Diagram 3.8", 40) == "ADB1_Diagram-3.8_p40" and
      describe.figure_key("ADM amendments 2024", "Diagram 1.2", 5) == "ADM-amendments-2024_Diagram-1.2_p5",
      "figure keys name the document, the figure and the page")
describe.DESC_DIR = os.path.join(TMP, "descriptions")


def grey_png(w, h, shade=lambda x, y: 255):
    """A greyscale PNG, so the tests need no image library."""
    rows = b"".join(b"\x00" + bytes(shade(x, y) for x in range(w)) for y in range(h))

    def chunk(kind, data):
        return struct.pack(">I", len(data)) + kind + data + struct.pack(">I", zlib.crc32(kind + data))
    return (b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", w, h, 8, 0, 0, 0, 0))
            + chunk(b"IDAT", zlib.compress(rows)) + chunk(b"IEND", b""))


other_png = grey_png(3, 2)
h = describe.image_hash(TINY_PNG)
describe.save({"key": "K_Diagram-1_p1", "image_sha256": h, "reviewed": False, "description": "A plan."})
rec = describe.load("K_Diagram-1_p1")
check(not describe.needs_writing(rec, TINY_PNG) and describe.needs_writing(rec, other_png)
      and describe.needs_writing(None, TINY_PNG), "a description is written again only when its image changed")
check(describe.usable("K_Diagram-1_p1", TINY_PNG) is None, "an unreviewed description stays out of the library")
fig1 = {"key": "K_Diagram-1_p1", "png": TINY_PNG}
describe.approve(fig1, "A plan of a flat.")
rec = describe.load("K_Diagram-1_p1")
check(rec["reviewed"] and rec["description"] == "A plan of a flat." and rec["model_description"] == "A plan."
      and describe.usable("K_Diagram-1_p1", TINY_PNG) == "A plan of a flat.",
      "approving keeps the person's correction and what the model wrote")
check(not describe.needs_writing(rec, other_png) and describe.stale(rec, other_png)
      and describe.usable("K_Diagram-1_p1", other_png) is None,
      "a reviewed description is never overwritten, and leaves the library if its image changes")

describe.save({"key": "K_Diagram-2_p2", "image_sha256": h, "reviewed": False, "description": "Running text."})
describe.approve({"key": "K_Diagram-2_p2", "png": TINY_PNG}, None, approved=True, rejected=True)
rec = describe.load("K_Diagram-2_p2")
check(rec["rejected"] and not rec["reviewed"] and describe.usable("K_Diagram-2_p2", TINY_PNG) is None
      and not describe.needs_writing(rec, TINY_PNG) and describe.needs_writing(rec, other_png),
      "a rejected description stays out, and is written again only for a new image")
model_text = describe.write_description(
    Client(fake_url, "", "fake-model"),
    {"source": "ADK", "caption": "Diagram 1.1 Rise and going", "drawing_text": "Rise; Going", "png": TINY_PNG})
check(model_text.startswith("A drawing"), "a description is written from the image through the engine's API")

# descriptions: the same picture rendered by another PDF renderer still matches; a different crop doesn't
if importlib.util.find_spec("PIL"):
    drawing = grey_png(60, 40, lambda x, y: 0 if 10 < x < 50 and y in (10, 30) else 255)
    shaded = grey_png(60, 40, lambda x, y: 0 if 10 < x < 50 and y in (10, 30) else 250 if y in (9, 11) else 255)
    taller = grey_png(60, 48, lambda x, y: 0 if 10 < x < 50 and y in (10, 30) else 255)
    rec = {"image_sha256": describe.image_hash(drawing), "image_sig": describe.image_sig(drawing)}
    check(describe.same_image(rec, shaded) and not describe.same_image(rec, taller),
          "a description follows its drawing across PDF renderers, but not to a different crop")
else:
    print("skip renderer tolerance (no Pillow)")

states = {}
for key, rec, png in [("K_Diagram-3_p3", None, TINY_PNG),
                      ("K_Diagram-4_p4", {"image_sha256": h, "reviewed": False, "description": "x"}, TINY_PNG),
                      ("K_Diagram-5_p5", {"image_sha256": h, "reviewed": False, "description": "x"}, other_png),
                      ("K_Diagram-6_p6", {"image_sha256": h, "reviewed": True, "description": "x"}, other_png),
                      ("K_Diagram-7_p7", {"image_sha256": h, "reviewed": True, "description": "x"}, TINY_PNG)]:
    if rec:
        describe.save({"key": key, **rec})
    states[key] = (describe.state(describe.load(key), png), png)
figs = [{"key": k, "kind": "diagram", "source": "ADK", "label": "Diagram " + k.split("-")[1].split("_")[0],
         "page": 1, "png": png}
        for k, (_st, png) in states.items()]
pend = describe.pending(figs)
md = describe.pending_markdown(pend, len(figs))
check([s for s, _ in states.values()] == ["missing", "draft", "redraft", "changed", "reviewed"]
      and [p["state"] for p in pend] == ["missing", "draft", "redraft", "changed"]
      and "4 of the 5 diagrams and tables" in md and "**ADK**: Diagram 6 (p 1)" in md,
      "the drawings needing a model or a person are listed for the issue, reviewed ones left out")

ramp = {"source": "ADM2", "caption": "Diagram 3 Ramp gradient", "drawing_text": "", "png": TINY_PNG}
fake_client = Client(fake_url, "", "fake-model")
check(describe.correct_description(fake_client, ramp, "The second point is at 4m.") == "The second point is at 5m."
      and describe.correct_description(fake_client, ramp, "At 5m.") == "At 5m.",
      "a second reading puts right what the image doesn't bear out, and leaves the rest")
describe.save({"key": "K_Diagram-8_p8", "image_sha256": h, "reviewed": False, "description": "At 4m."})
first = describe.needs_second_reading(describe.load("K_Diagram-8_p8"), TINY_PNG)
describe.save({**describe.load("K_Diagram-8_p8"), "first_draft": "At 4m.", "description": "At 5m."})
after = describe.needs_second_reading(describe.load("K_Diagram-8_p8"), TINY_PNG)
end = describe.deadline("05:30")
check(end.strftime("%H:%M") == "05:30" and datetime.timedelta(0) < end - datetime.datetime.now()
      <= datetime.timedelta(days=1) and describe.out_of_time(datetime.datetime.now() + datetime.timedelta(minutes=5))
      and not describe.out_of_time(datetime.datetime.now() + datetime.timedelta(hours=1))
      and not describe.out_of_time(None), "a night's run stops in time to finish by the hour given")

lib = os.path.join(TMP, "describe-lib.sqlite")
db = sqlite3.connect(lib)
db.executescript("CREATE TABLE sources (id INTEGER PRIMARY KEY, short TEXT);"
                 "CREATE TABLE passages (id INTEGER PRIMARY KEY, source_id INT, text TEXT);"
                 "CREATE TABLE figures (id INTEGER PRIMARY KEY, passage_id INT, key TEXT, label TEXT, page INT, png BLOB);"
                 "INSERT INTO sources VALUES (1, 'ADM2');"
                 "INSERT INTO passages VALUES (1, 1, 'Diagram 3 Ramp gradient'), (2, 1, 'Diagram 4 Steps');")
db.executemany("INSERT INTO figures (passage_id, key, label, page, png) VALUES (?, ?, ?, 2, ?)",
               [(1, "ADM2_Diagram-3_p2", "Diagram 3", grey_png(4, 4)), (2, "ADM2_Diagram-4_p2", "Diagram 4", grey_png(5, 4))])
db.commit()
db.close()
describe.save({"key": "ADM2_Diagram-4_p2", "image_sha256": describe.image_hash(grey_png(5, 4)), "reviewed": True,
               "description": "Steps."})
describe.main(["--library", lib, "run", "--base-url", fake_url, "--model", "fake-model"])
drafted, kept = describe.load("ADM2_Diagram-3_p2"), describe.load("ADM2_Diagram-4_p2")
check(drafted["description"].startswith("A drawing") and not drafted["reviewed"] and "first_draft" in drafted
      and kept["description"] == "Steps." and "first_draft" not in kept,
      "an overnight run drafts what's missing and reads each draft again, and leaves approved descriptions alone")

db = sqlite3.connect(lib)
db.execute("INSERT INTO passages VALUES (3, 1, 'Table 1 Ramps | 1:12 | 1:15'), (4, 1, 'Table 2 Uses | \uf0fc | \uf0fc')")
db.executemany("INSERT INTO figures (passage_id, key, label, page, png) VALUES (?, ?, ?, 2, ?)",
               [(3, "ADM2_Table-1_p2", "Table 1", grey_png(6, 4)), (4, "ADM2_Table-2_p2", "Table 2", grey_png(7, 4))])
db.commit()
db.close()
describe.main(["--library", lib, "run", "--base-url", fake_url, "--model", "fake-model"])
plain, ticks = describe.load("ADM2_Table-1_p2"), describe.load("ADM2_Table-2_p2")
figs_now = {f["key"]: f for f in describe.figures_in(lib)}
check(plain["not_needed"] and "description" not in plain and ticks["description"].startswith("A drawing")
      and describe.state(plain, figs_now["ADM2_Table-1_p2"]["png"], table=True) == "not needed"
      and describe.state(None, b"", table=True) == "unsorted"
      and [i["key"] for i in describe.review_items(figs_now) if i["key"].startswith("ADM2_Table")] == ["ADM2_Table-2_p2"],
      "tables whose text says it all are set aside; a table of ticks is described and reviewed like a drawing")

db = sqlite3.connect(lib)
db.execute("INSERT INTO passages VALUES (5, 1, 'Diagram 5 Handrail')")
db.execute("INSERT INTO figures (passage_id, key, label, page, png) VALUES (5, 'ADM2_Diagram-5_p2', 'Diagram 5', 2, ?)",
           (grey_png(8, 4),))
db.commit()
db.close()
cut = describe.figures_in(lib, "ADM2_Diagram-5")[0]
describe.mark_crop(cut, True)
describe.main(["--library", lib, "run", "--base-url", fake_url, "--model", "fake-model"])
recut = {**cut, "png": grey_png(8, 12)}
crops_now = {c["key"]: c for c in describe.crop_items({cut["key"]: cut})}
check(describe.load("ADM2_Diagram-5_p2") is None and crops_now["ADM2_Diagram-5_p2"]["bad"]
      and [p["state"] for p in describe.pending([cut])] == ["bad crop"]
      and describe.crop_items({cut["key"]: recut})[0]["recut"] and not describe.bad_crop(describe.crop_marks(), recut),
      "a crop marked bad isn't described until it's recut, and then shows for a person to look at again")
describe.mark_crop(cut, False)
check("ADM2_Diagram-5_p2" not in describe.crop_marks(), "a crop mark can be taken back")

check(first and not after and not describe.load("K_Diagram-8_p8")["reviewed"],
      "a draft is read again once, and the second reading never approves it")

# figures: a drawing's text is smaller than the running text, so a long label doesn't cut the drawing short
import figures  # noqa: E402

body = figures.Line(57, 100, 540, 114, "2.9 A non-powered manually operated entrance door, fitted with a closer", 0)
label = figures.Line(141, 254, 405, 263, "The central door may be omitted if maximum travel distance is not more", 1)
part = figures.Line(141, 118, 264, 127, "a. Corridor access without dead ends", 2)
check(figures._is_body(body, 483, 57, 14) and not figures._is_body(label, 483, 57, 14)
      and not figures._is_body(part, 483, 57, 14), "a drawing's labels are not running text")

# figures: on a page in two columns, a figure in one column isn't cut short by the text beside it (ADM2 Diagram 3)
L = figures.Line
cap = [L(332, 388, 512, 402, "Diagram 3 Relationship of ramp", 22), L(393, 402, 527, 416, "gradient to the going", 22)]
beside = [L(71, 380 + 14 * i, 298, 394 + 14 * i, "to negotiate a ramp than a stair. In addition, adverse", 10)
          for i in range(4)]
table_head = [L(300, 395, 520, 406, "Minimum fire resistance of doorset in terms of integrity", 17)]
check(figures._column(cap, cap + beside, 595, 842, 14) == (326, 535)
      and figures._column([L(65, 394, 248, 408, "Table C1 Provisions for fire doorsets", 15)],
                          table_head, 595, 842, 14) is None,
      "a figure set in one column of two is cropped to that column; a table across the page is not")

# figures: a caption's title in a block of its own beside the label keeps all its lines (ADB1 Diagram 3.5)
cap_label = L(65, 388, 120, 402, "Diagram 3.5", 20)
cap_title = [L(132, 388, 491, 402, "Multi-storey flat with alternative exits from each habitable room, except at", 23),
             L(133, 402, 199, 416, "entrance level", 23)]
far = L(62, 462, 103, 472, "See para 3.21", 23)
check(figures._caption_lines(cap_label, [cap_label, *cap_title, far]) == [cap_label, *cap_title],
      "a caption's title set beside its label keeps its second line, and nothing further down")

# figures: a heading at the margin ends a figure; one set in from it is inside the drawing (Manual Figure 7.1)
page_lines = [L(71, 100 + 14 * i, 520, 114 + 14 * i, "the guidance then explains one or more ways to show", 1)
              for i in range(10)]
inner, outer = L(97, 366, 451, 389, "Requirement K4: Protection against impact", 2), L(71, 700, 300, 714,
                                                                                     "Section 2 Stairs", 3)
_, starts = figures._bounds(page_lines + [inner, outer], 14, 60, 780)
check(outer in starts and inner not in starts, "a heading set in from the margin doesn't cut a figure short")
check(figures._is_caption(L(65, 58, 400, 72, "Diagram 1\u2002\x07 Size and proportion of buildings", 4))
      and not figures._is_caption(L(182, 108, 260, 120, "Figure 2 Diagram 6 and", 5)),
      "a caption is a caption at the top of a page; a list of references in a table cell isn't")
row = [L(60, 358, 75, 370, "B3", 20), L(164, 358, 197, 370, "Table B2", 21),
       L(230, 358, 400, 370, "Minimum periods of fire resistance", 22)]
bare = L(228, 125, 254, 133, "Table 11", 3)
said = [L(37, 365, 262, 377, "G10 Corrosion resistance classes are set out in", 32),
        L(37, 377, 262, 389, "Table G3 – this is fuel dependant and expressed", 32)]
titled = [L(65, 388, 120, 402, "Diagram 3.5", 20), L(132, 388, 491, 402, "Multi-storey flat with alternative exits", 23)]
check(not figures._is_caption(row[1], row) and not figures._is_caption(bare, [bare])
      and not figures._is_caption(said[1], said) and figures._is_caption(titled[0], titled)
      and not figures._is_caption(L(291, 596, 352, 604, "Table 11 Column (B)", 8)),
      "a mention of a figure in a table row, a drawing or a sentence isn't its caption")
right_cap = [L(332, 555, 481, 569, "Diagram 2.17 Wall type 2.3", 30)]
check(figures._column(right_cap, right_cap, 595, 842, 12) is not None,
      "a figure captioned past the middle of the page is set in the right column")

# figures: a crop is narrowed to the drawing's ink, so a paragraph swallowed below the drawing is left out
page = bytearray(b"\xff" * 200 * 300)
for y in list(range(20, 120)) + list(range(200, 212)):  # a drawing, then a line of running text
    page[y * 200 + 30:y * 200 + 170] = b"\x00" * 140
para = L(30, 200, 170, 212, "The next paragraph, which doesn't start with a paragraph number", 9)
caption = L(30, 8, 120, 18, "Diagram 1 A drawing", 1)
tight = figures.ink_box((200, 300, page), (10, 5, 190, 290), [para], [caption])
check(tight is not None and 115 <= tight[3] <= 130 and tight[1] <= 8,
      "a figure's crop stops where its drawing does, not at the next numbered paragraph")

# built-in engine: llama.cpp's "latest" release can have no binaries; builds are pre-releases
from para import engine  # noqa: E402

releases = [{"tag_name": "v0.8.0", "assets": [{"name": "nightly-tag.txt"}]},
            {"tag_name": "b2", "prerelease": True, "assets": [{"name": "llama-b2-bin-ubuntu-x64.tar.gz"}]}]
engine._json = lambda url: releases
rel, asset = engine._find_release("ggml-org/llama.cpp", "latest", r"bin-ubuntu-x64\.(zip|tar\.gz)$")
check(rel["tag_name"] == "b2" and asset["name"].startswith("llama-b2"), "finds the newest llama.cpp build")

# the suggested model: the biggest that fits, but never one a smaller model beat in our tests
picks = {ram: (engine.recommend(ram=ram, card=0) or {}).get("id") for ram in (4, 8, 12, 16, 24, 32, 64)}
check(picks[4] is None and picks[16] == picks[24] == "granite-4.2-8b"
      and picks[32] == "muse-glimmer-1.5-30b" and picks[64] == "qwen4-35b-a3b",
      "the suggested model is the biggest that fits this computer's memory")
check(picks[8] == picks[12] == "granite-4.2-3b", "a model that a smaller one beat is never suggested")
mac = engine.for_platform({"models": [dict(m) for m in engine.catalog()["models"]]}, mac=True)["models"]
mac_picks = {ram: (engine.recommend(mac, ram=ram, card=0) or {}).get("id") for ram in (8, 12, 16)}
check(all(m["min_ram_gb"] >= 16 for m in mac) and mac_picks[8] is None and mac_picks[12] is None
      and mac_picks[16] == "granite-4.2-8b", f"on a Mac no model is offered below 16 GB of memory {mac_picks}")

# a graphics card comes first: 128 GB of system memory doesn't make a model that spills off a 12 GB card the pick
cards = {gb: (engine.recommend(ram=128, card=engine.card_memory_gb([{"total_gb": gb}])) or {}).get("id")
         for gb in (6, 8, 12, 16, 24, 32)}
check(cards[6] == cards[8] == "granite-4.2-3b" and cards[12] == cards[16] == "granite-4.2-8b"
      and cards[24] == cards[32] == "qwen4-35b-a3b",
      f"with a graphics card, the suggested model is the biggest that fits on the card {cards}")
check(all(engine.recommend(ram=128, card=engine.card_memory_gb([{"total_gb": gb}]))["id"] == want
          for gb, want in ((10, "granite-4.2-3b"), (11, "granite-4.2-8b"), (20, "muse-glimmer-1.5-30b"), (24, "qwen4-35b-a3b"))),
      "the 8B is suggested from an 11 GB card (a 2080 Ti), not from a 10 GB one, and never from the 8 GB of a Quadro RTX 4000")
check(engine.recommend(ram=16, card=engine.card_memory_gb([{"total_gb": 2}])) is not None and
      not engine.fits_card({"size_gb": 2.2}, 2 - engine.CARD_RESERVE_GB),
      "a card too small for any model falls back to system memory")
# models only a later app can download (in parts, or with a draft model): older apps that fetch this catalogue see them
# as retired, and an app new enough offers and suggests them
raw = json.load(open(engine.CATALOG_PATH, encoding="utf-8"))
later = [m["id"] for m in raw["models"] if m.get("min_app")]
old_app = engine.for_platform(json.loads(json.dumps(raw)), mac=False, version="0.2.13")["models"]
new_app = engine.for_platform(json.loads(json.dumps(raw)), mac=False, version=raw["models"][0]["min_app"])["models"]
check(later and all(m.get("retired") and m.get("suggest") is False for m in raw["models"] if m["id"] in later)
      and all(len(engine.model_files(m)) == 1 for m in raw["models"] if not m.get("min_app")),
      "every model in more than one file is marked retired for the apps that would download only its first file")
check(all(m.get("retired") for m in old_app if m["id"] in later)
      and not any(m.get("retired") for m in new_app if m["id"] in later), "an app new enough takes them as offered")
old_picks = {ram: (engine.recommend(old_app, ram=ram, card=0) or {}).get("id") for ram in (16, 32, 64)}
old_cards = {gb: (engine.recommend(old_app, ram=128, card=engine.card_memory_gb([{"total_gb": gb}])) or {}).get("id")
             for gb in (16, 20, 24, 32)}
check(old_picks == {16: "granite-4.2-8b", 32: "inkling-2-mini", 64: "nemotron-3.5-lightning-30b"}
      and old_cards == {16: "granite-4.2-8b", 20: "granite-4.2-8b", 24: "inkling-2-mini",
                        32: "nemotron-3.5-lightning-30b"},
      f"an app before 0.2.14 goes on suggesting what it can download {old_picks} {old_cards}")
new_picks = {ram: (engine.recommend(new_app, ram=ram, card=0) or {}).get("id") for ram in (16, 32, 64)}
new_cards = {gb: (engine.recommend(new_app, ram=128, card=engine.card_memory_gb([{"total_gb": gb}])) or {}).get("id")
             for gb in (16, 20, 24, 32)}
check(new_picks == {16: "granite-4.2-8b", 32: "muse-glimmer-1.5-30b", 64: "qwen4-35b-a3b"}
      and new_cards == {16: "granite-4.2-8b", 20: "muse-glimmer-1.5-30b", 24: "qwen4-35b-a3b", 32: "qwen4-35b-a3b"},
      f"then Glimmer is suggested from 32 GB or a 20 GB card, Qwen4 from 48 GB or a 24 GB card {new_picks} {new_cards}")
strix = [{"name": "AMD graphics", "vendor": "AMD", "total_gb": 0.5, "free_gb": 0.3}]
with_card = strix + [{"name": "NVIDIA GeForce RTX 4070", "vendor": "NVIDIA", "total_gb": 12, "free_gb": 11}]
check(engine.shared_graphics(strix, apple=False) == "AMD graphics" and
      engine.shared_graphics(with_card, apple=False) is None and
      engine.shared_graphics([], apple=True) == "Apple silicon" and engine.shared_graphics([], apple=False) is None and
      engine.graphics_cards(with_card) == with_card[1:],
      "graphics built into the processor are named only when there's no graphics card to run models instead")
b = json.loads(call("/api/state"))["bundled"]
check("shared_gpu" in b and b["build_for_card"] and "engine_build" in b,
      "the state says which engine version this computer gets, and any built-in graphics")
log = os.path.join(TMP, "llama.log")
with open(log, "wb") as f:
    f.write(b"old run\nload_tensors: offloaded 10/49 layers to GPU\nnew run\n")
    start = f.tell()
    f.write(b"load_tensors: offloaded 49/49 layers to GPU\nserver is listening\n")
check(engine._offloaded(log, start) == [49, 49] and engine._offloaded(log, os.path.getsize(log)) is None,
      "reads where this run's layers went from llama.cpp's log")
with open(log, "wb") as f:
    f.write(b"load_tensors: offloaded 20/53 layers to GPU\nload_tensors: offloaded 6/6 layers to GPU\n")
check(engine._offloaded(log, 0) == [20, 53], "with a draft model, the layers counted are the model's, not the draft's")

# downloaded models: every model file is listed with its size, and only those can be deleted
models_dir = engine.Bundled().models_dir
os.makedirs(models_dir, exist_ok=True)
listed_model = next(m for m in engine.catalog()["models"] if len(engine.model_files(m)) == 1)
for name, size in ((listed_model["file"], 3000), ("dropped-model.gguf", 2000), (listed_model["file"] + ".part", 1000),
                   ("notes.txt", 10)):
    with open(os.path.join(models_dir, name), "wb") as f:
        f.write(b"\0" * size)
down = {d["file"]: d for d in json.loads(call("/api/state"))["bundled"]["downloaded"]}
check(set(down) == {listed_model["file"], "dropped-model.gguf", listed_model["file"] + ".part"} and
      down[listed_model["file"]]["id"] == listed_model["id"] and down["dropped-model.gguf"]["id"] is None and
      down[listed_model["file"] + ".part"]["partial"], "lists every downloaded model, unlisted and unfinished ones too")
try:
    call("/api/bundled/remove", {"file": "../settings.json"})
    outside = True
except urllib.error.HTTPError:
    outside = False
check(not outside and os.path.exists(os.path.join(os.environ["PARA_APP_DIR"], "settings.json")),
      "only a file in the downloaded list can be deleted")
left = {d["file"] for d in json.loads(call("/api/bundled/remove", {"file": "dropped-model.gguf"}))["downloaded"]}
left = {d["file"] for d in json.loads(call("/api/bundled/remove", {"file": listed_model["file"] + ".part"}))["downloaded"]}
check(left == {listed_model["file"]} and os.path.exists(os.path.join(models_dir, "notes.txt")),
      "deletes a model no longer offered and an unfinished download")
for name in (listed_model["file"], "notes.txt"):
    os.remove(os.path.join(models_dir, name))
# a model in parts, with a draft model: every file is downloaded with its own checksum, under one progress bar, is
# listed as one model and deleted together
in_parts = {"id": "split-model", "name": "Split model", "repo": "someone/split-GGUF", "folder": "Q4",
         "file": "split-00001-of-00002.gguf", "parts": ["split-00002-of-00002.gguf"], "draft": "draft-split.gguf",
         "args": ["--spec-type", "draft-dflash2"], "size_gb": 0}
fetched, seen = [], []
real_catalog, real_info, real_dl = engine.catalog, engine._hf_file_info, engine._download
engine.catalog = lambda: {"models": [in_parts], "llama_cpp": {}}
engine._hf_file_info = lambda repo, path: (1000, "ab" * 32)


def fake_download(url, dest, job, expect_size=None, sha256=None):
    seen.append(job.view()["done"])
    fetched.append((url, os.path.basename(dest), expect_size, sha256))
    with open(dest, "wb") as f:
        f.write(b"\0" * expect_size)


engine._download = fake_download
splitter_b = engine.Bundled()
splitter_b.server_path = lambda: "llama-server"  # the engine is here: only the model is downloaded
with open(os.path.join(models_dir, "split-00001-of-00002.gguf"), "wb") as f:
    f.write(b"\0" * 1000)  # the first part is here from a download that stopped after it
check(not splitter_b.has_model(in_parts) and "split-model" not in splitter_b.installed_models(),
      "a model with a part missing isn't installed")
job = engine.Job("install", "Split model")
splitter_b._install(job, in_parts, True)
check(job.state == "done" and [f[1] for f in fetched] == ["split-00002-of-00002.gguf", "draft-split.gguf"]
      and all(f[0].startswith("https://huggingface.co/someone/split-GGUF/resolve/main/Q4/") and f[2] == 1000 and f[3]
              for f in fetched) and seen == [1000, 2000] and job.view()["total"] == 3000,
      f"downloads only the files not yet here, from the repository's folder, each checked, on one bar {fetched} {seen}")
rows = [d for d in splitter_b.downloaded() if d["id"] == "split-model"]
check(splitter_b.has_model(in_parts) and len(rows) == 1 and len(rows[0]["files"]) == 3,
      "and once all are here it is installed, and listed as one model")
check(engine.model_files(in_parts)[0] == ("Q4/split-00001-of-00002.gguf", "split-00001-of-00002.gguf"),
      "the first file is the one the engine is given: llama.cpp finds the other parts beside it")
if os.name != "nt":  # what the engine is started with: the first part, the draft model, then the model's options
    argv = os.path.join(TMP, "argv.txt")
    fake_args = os.path.join(TMP, "llama-server-args")
    with open(fake_args, "w") as f:
        f.write(f"#!/bin/sh\nprintf '%s\\n' \"$@\" > {argv}\n")
    os.chmod(fake_args, 0o755)
    try:
        splitter_b._launch(fake_args, in_parts, 32768)
    except engine.EngineError:  # it exits at once, as an engine that can't load would
        pass
    args = open(argv).read().split("\n")
    check(args[args.index("-m") + 1] == os.path.join(models_dir, "split-00001-of-00002.gguf")
          and args[args.index("-md") + 1] == os.path.join(models_dir, "draft-split.gguf")
          and args[args.index("--spec-type") + 1] == "draft-dflash2" and "-ngl" not in args,
          f"the engine is given the first part, the draft model and the model's own options {args}")
splitter_b.remove_file(rows[0]["file"])
check(not any(os.path.exists(os.path.join(models_dir, n)) for _p, n in engine.model_files(in_parts)),
      "deleting it deletes every file of it")
engine.catalog, engine._hf_file_info, engine._download = real_catalog, real_info, real_dl
retired =[m for m in engine.catalog()["models"] if m.get("retired")]
check(retired and all(m["id"] not in picks.values() for m in retired),
      "a retired model stays in the catalogue, for copies already downloaded, and is never suggested")
check(all(m.get("tested") for m in engine.catalog()["models"]), "every listed model says how it did in our tests")

# built-in engine memory: no load that won't fit, no engine left behind, none kept running idle
if os.name != "nt":
    import subprocess  # noqa: E402
    import time  # noqa: E402

    bundled = engine.Bundled()
    fake_dir = os.path.join(bundled.engine_dir, "b0")
    os.makedirs(fake_dir, exist_ok=True)
    fake_server = os.path.join(fake_dir, "llama-server")
    with open(fake_server, "w") as f:
        f.write("#!/bin/sh\nsleep 60\n")  # not exec: its command line must still say llama-server
    os.chmod(fake_server, 0o755)
    small = engine.catalog()["models"][-1]
    os.makedirs(bundled.models_dir, exist_ok=True)
    open(bundled.model_path(small), "wb").close()
    os.remove(bundled.model_path(small))
    try:
        bundled.start(small["id"])
        said = ""
    except engine.EngineError as e:
        said = str(e)
    check(small["name"] in said and "isn't downloaded yet" in said and str(small["size_gb"]) in said,
          "a chosen model that isn't downloaded is named, with its size")
    open(bundled.model_path(small), "wb").close()
    real_ram, real_vram = engine.available_ram_gb, engine.free_vram_gb
    engine.available_ram_gb, engine.free_vram_gb = (lambda: 1.0), (lambda: 0.0)
    try:
        bundled.start(small["id"])
        refused = ""
    except engine.EngineError as e:
        refused = str(e)
    check("Not enough free memory" in refused and bundled.proc is None, "a model that won't fit isn't loaded")
    engine.free_vram_gb = lambda: 64.0  # a graphics card's own memory counts too
    with open(fake_server, "w") as f:
        f.write("#!/bin/sh\nexit 1\n")  # past the memory check, the stand-in stops at once
    try:
        bundled.start(small["id"])
        started = ""
    except engine.EngineError as e:
        started = str(e)
    check("stopped while loading" in started, "free memory on a graphics card counts towards a model")
    with open(fake_server, "w") as f:
        f.write("#!/bin/sh\nsleep 60\n")  # not exec: its command line must still say llama-server
    engine.available_ram_gb, engine.free_vram_gb = real_ram, real_vram

    left = subprocess.Popen([fake_server])  # an engine an earlier run left behind
    with open(bundled.pid_path, "w") as f:
        f.write(f"{left.pid} {fake_server}\n")
    engine.Bundled()
    try:
        left.wait(10)
    except subprocess.TimeoutExpired:
        left.kill()
    check(left.returncode is not None and left.returncode != 0 and not os.path.exists(bundled.pid_path),
          "an engine left behind by an earlier run is stopped")

    # the app killed outright runs none of its own code, so the engine has to be stopped from outside it
    app = subprocess.Popen([sys.executable, "-c", (
        "import subprocess, sys, time; from para import engine\n"
        "p = subprocess.Popen(['sleep', '60']); g = engine.guard(p)\n"
        "print(p.pid, flush=True); time.sleep(60)")], stdout=subprocess.PIPE, text=True, cwd=ROOT)
    orphan = int(app.stdout.readline())
    app.kill()
    app.wait()
    for _ in range(50):
        if "sleep" not in engine._process_command(orphan):
            break
        time.sleep(0.1)
    check("sleep" not in engine._process_command(orphan), "an engine doesn't outlive an app that was killed outright")
    kept = subprocess.Popen(["sleep", "60"])
    engine.unguard(engine.guard(kept))
    time.sleep(0.3)
    check(kept.poll() is None, "a guard taken off after a normal stop leaves the process alone")
    kept.kill()

    bundled.proc = subprocess.Popen([fake_server])
    bundled.last_used = time.time()
    busy = bundled.stop_if_idle(minutes=1)
    bundled.last_used = time.time() - 120
    check(not busy and bundled.stop_if_idle(minutes=1) and bundled.proc is None, "an idle engine is stopped")

# two columns whose lines sit at different heights come out of pdftotext on alternate lines; a table as wide as the
# page on such a page keeps its rows
from para.splitter import unweave_columns  # noqa: E402

words = "walls floors stairs doors roofs drains flues ramps lifts rooms halls yards".split()
left = [f"the left column goes on about {w} at length" for w in words]
right = [f"while the right one deals with {w} instead" for w in words]
page = ["Table 1 Sound insulation values for walls and floors, as wide as the whole page",
        "Walls" + " " * 70 + "40", "Floors" + " " * 69 + "45", "", ""]
for one, two in zip(left, right):
    page += [one, " " * 52 + two]
unwoven = [ln.strip() for ln in unweave_columns("\n".join(page)).split("\n") if ln.strip()]
check(unwoven[3:15] == left and unwoven[15:] == right, "staggered columns are read one after the other")
check(unwoven[1:3] == ["Walls" + " " * 70 + "40", "Floors" + " " * 69 + "45"], "a page-wide table above them keeps its rows")
single = "\n".join(f"{n}.1 A page of one column, whose lines run most of the way across the page, {n}" for n in range(30))
check(unweave_columns(single) == single, "a page of one column is left as it is")

# a page partly in step and partly not, with a list set in from the right column's edge: more lines start at the
# list's indent than at the column, and that isn't the gutter (ADC page 26)
mixed = [f"the left column goes on about {w} at length".ljust(52) + f"while the right one deals with {w}" for w in words[:6]]
mixed += [f"and the left carries on alone about {w}" for w in words]
mixed += [" " * 52 + "a. an item of a list in the right column", " " * 55 + "set in under its letter, and running on",
          " " * 55 + "for a third line of the same item here", " " * 55 + "and a fourth line to finish the item off"] * 5
unmixed = [ln.strip() for ln in unweave_columns("\n".join(mixed)).split("\n") if ln.strip()]
check(unmixed[:18] == [ln[:52].strip() for ln in mixed[:6]] + mixed[6:18] and unmixed[18] == "while the right one deals with walls",
      "a page partly in step is read a column at a time, not cut at a list's indent")

# a cross-reference wrapped to the start of a line isn't the start of that paragraph (ADH 1.8: "(See paragraphs /
# 1.11 and 1.30.)"), so the paragraphs after it keep their own numbers
wrapped = split(["1.1 If the appliances are on the ground floor the pipe may discharge to a stub stack. (See paragraphs\n"
                 "1.3 and 1.30.)\n" + "It goes on for a while about stacks and gullies and drains. " * 8 + "\n\n"
                 "1.2 A branch pipe from a ground floor closet should only discharge directly to a drain if the depth "
                 "is 1.3m or less. " + "And more about closets and drains to fill the passage out. " * 8])
check([p["ref"] for p in wrapped] == ["1.1", "1.2"], "a cross-reference wrapped to a new line doesn't start a paragraph")

# a table row that ends "…as in / Diagram 23." doesn't start Diagram 23: the rest of the table stays in the table
# (ADJ Table 1, whose vent sizes were filed under the diagram)
rows = split(["Table 1 Air supply to solid fuel appliances\n"
              "Type of appliance                           Type and amount of ventilation\n"
              "Open appliance, such as an open fire with   Permanently open air vents of at least 50% of the\n"
              "no throat, e.g. a fire under a canopy as in cross sectional area of the flue.\n"
              "Diagram 23.\n\n"
              "Other appliance, such as a stove            300mm2/kW for the first 5kW of rated output\n"])
check([p["ref"] for p in rows] == ["Table 1"] and "300mm2/kW" in rows[0]["text"],
      "a label alone at the end of a sentence isn't a caption")

# Approved Documents: which requirement a passage is under, from the document's own "deals with the following
# requirement" openings, also when one is run into the end of the section before
reqs = Store(os.path.join(TMP, "requirements.sqlite"), "r")
reqs.add_source("ADZ", "Approved Document Z", "ADZ", "approved-document", split([
    "APPROVED DOCUMENT Z\nRequirement Z1: Walls\nThis approved document deals with the following requirement from "
    "Part Z of Schedule 1 to the Building Regulations 2010.\nSection 1: Walls\n1.1 Walls should stand up.\n"
    "1.2 Walls should keep the wind out.\n3",
    "APPROVED DOCUMENT Z\nRequirement Z2: Roofs\nThis approved document deals with the following requirement from "
    "Part Z of Schedule 1 to the Building Regulations 2010.\nSection 2: Roofs\n2.1 Roofs should keep the rain out."
    "\n4"]))
walls = reqs.read(f"r{reqs.passage_rowid('ADZ', 1)}")
check(walls["requirement"] == "Requirement Z1: Walls" and "1.1 Walls" in walls["text"],
      "a read says which requirement its passage is under")
check("2.1 Roofs" not in walls["text"] and walls["next_id"] == f"r{reqs.passage_rowid('ADZ', 2)}",
      "a read stops where the next requirement starts")
check(reqs.read(f"r{reqs.passage_rowid('ADZ', 2)}")["requirement"] == "Requirement Z2: Roofs",
      "a requirement run into the section before starts at its own section")

# ligatures lost from a PDF's text are put back; a real word that only looks like another is left alone
import build as library_build  # noqa: E402

mend = library_build.ligature_fixer([
    ["See fgure 3. The fgure shows an overfow pipe."],                                  # a document that lost them
    ["Figure 1 and figure 2 show it; see the figure. An overflow, overflow, overflow."] * 2,
    ["A frefghting shaft; su°ciently far; class A1fl; heated to 250°C. A defect."],
    ["A defect in the work. Another defect."],
    ["firefighting " * 6 + "sufficiently " * 3 + "fill " * 30 + "deflect " * 4]])
check(mend("The fgure, an overfow, a frefghting lift, su°ciently") == "The figure, an overflow, a firefighting lift, sufficiently",
      "lost ligatures are put back, two in a word and where a sign stands for one")
check(mend("class A1fl, 250°C, a defect") == "class A1fl, 250°C, a defect", "a floor class, a temperature and a real word are left alone")

# a page is read a column at a time from where its lines are (library/columns.py): the gutter, and what is set
# across it
import columns  # noqa: E402
from figures import Line  # noqa: E402

W, H = 600, 840
left_col = [Line(40, 100 + 14 * n, 280, 110 + 14 * n, "left", 0) for n in range(20)]
right_col = [Line(320, 105 + 14 * n, 560, 115 + 14 * n, "right", 1) for n in range(9)]  # shorter, and out of step
two = left_col + right_col + [Line(40, 20, 560, 30, "RUNNING HEADER", 2), Line(40, 810, 560, 820, "footer 12", 3)]
x = columns.gutter(W, H, two)
check(x is not None and 280 < x < 320, "the gutter of a page with one short column, its lines out of step, is found")
check(columns.gutter(W, H, [Line(40, 100 + 14 * n, 560, 110 + 14 * n, "across", 0) for n in range(30)]) is None,
      "a page of one column has no gutter")
check([b[0] for b in columns.bands(W, H, two, x)] == [True, False, True],
      "the header and footer are read across the page, the columns between them one at a time")
table = [Line(40, 400 + 14 * n, 150, 410 + 14 * n, "Walls", 4) for n in range(3)] + \
        [Line(450, 400 + 14 * n, 470, 410 + 14 * n, "40", 5) for n in range(3)]
above = [ln for ln in left_col + right_col if ln.y1 < 390]
page = above + table + [Line(40, 500 + 14 * n, 280, 510 + 14 * n, "left", 0) for n in range(8)] + \
    [Line(320, 500 + 14 * n, 560, 510 + 14 * n, "right", 1) for n in range(8)]
wide, narrow = (30, 395, 570, 445), (30, 395, 290, 445)
x = columns.gutter(W, H, page, [wide])
check(x is not None and [b[0] for b in columns.bands(W, H, page, x, [wide])] == [False, True, False],
      "a table as wide as the page is read across, with the columns above and below it")
check([b[0] for b in columns.bands(W, H, page, x, [narrow])] == [False],
      "a table in one column is read with its column")

# the box found for a table can take in the page's text below it (ADE Table 0.2): the columns are still read one at a
# time, and the table's own rows across
swallowed = (30, 390, 570, 800)
numbered = [ln for ln in page if ln.y0 >= 400] + [Line(40, 500, 60, 510, "0.3", 6), Line(320, 598, 340, 608, "0.7", 7)]
x = columns.gutter(W, H, numbered, [swallowed])
check(x is not None and [b[0] for b in columns.bands(W, H, numbered, x, [swallowed])] == [True, False],
      "a table's box that took in the columns under it doesn't make the page one table")
check(columns.gutter(W, H, table * 4 + two[-2:], [wide]) is None, "a page that is all table has no gutter")
# text down one column and a table in the other (ADC page 15)
beside = left_col + [Line(330 + 120 * (n % 2), 100 + 14 * (n // 2), 380 + 120 * (n % 2), 110 + 14 * (n // 2), "cell", 8)
                     for n in range(30)]
x = columns.gutter(W, H, beside, [(320, 95, 570, 320)])
check(x is not None and 280 < x < 320, "text in one column beside a table in the other is two columns")

# a wide box that runs into a figure keeping to one column isn't wide (ADH page 25: three tables side by side)
both = left_col + right_col
x = columns.gutter(W, H, both)
check([b[0] for b in columns.bands(W, H, both, x, [(30, 200, 570, 300), (320, 150, 570, 260)])] == [False],
      "a table's box that runs into a table in one column isn't read across the page")

# a number that ends a caption or a cross-reference isn't the next paragraph's ("Diagram 2.37 Wall type 4.1", then a
# heading; "…of a type 3.1 or 3.2 / separating wall": ADE lost Sections 2 and 3's numbers to these)
ends = split(["2.1 A wall of this type should be built as shown, with ties, in\nDiagram 2.37 Wall type 4.1\n"
              "Junction requirements for the wall, which go on for long enough. " * 6 + "\n\n"
              "2.2 The floor should not be continuous under the core of a type 3.1 or 3.2\n"
              "separating wall if the floor is heavy. " + "And more about floors and walls to fill it out. " * 8])
check(not [p["ref"] for p in ends if p["ref"] in ("4.1", "3.2")], "a number ending a caption or a sentence isn't a paragraph's")

# a numbered paragraph's passage ends where the document turns to its next requirement (ADF1 3.32 ran on into
# regulation 39)
turns = split(["1.1 If an extractor fan is replaced and it uses the existing cabling, this does not need to be notified.\n\n"
               "This section deals with the requirements of Part F1(2) of Schedule 1 and regulations 39, 42 and 44.\n\n"
               "Information about ventilation. " + "The person carrying out the work shall give information. " * 8])
check(len(turns) == 2 and turns[0]["ref"] == "1.1" and "regulations 39" not in turns[0]["text"] and turns[1]["ref"] == "",
      "a numbered paragraph ends where the next requirement opens")

# "…as described under / paragraph 5.2 for framed…" doesn't start paragraph 5.2 (ADA 5.1d)
crossref = split(["5.1 The requirement will be met by providing ties as described in the Standards listed under\n"
                  "paragraph 5.2 for framed construction. " + "And more about ties and key elements to fill it. " * 9 +
                  "\n\n5.2 Details of the ties are given in the following Standards. " + "A standard, and another. " * 16])
check([p["ref"] for p in crossref] == ["5.1", "5.2"], "a cross-reference in words at the start of a line isn't a paragraph")

print(f"\n{len(failures)} failed" if failures else "\nall passed")
sys.exit(1 if failures else 0)
