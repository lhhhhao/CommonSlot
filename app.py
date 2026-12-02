"""Local-only browser interface for CommonSlot."""
import argparse
import json
from datetime import date
from html import escape
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path
from string import Template
from urllib.parse import parse_qs
import webbrowser

from planner import best_starts, clock, minute, parse_people

ROOT = Path(__file__).resolve().parent
PAGE = Template((ROOT / "page.html").read_text(encoding="utf-8"))
DEMO = (ROOT / "examples/demo.txt").read_text(encoding="utf-8").strip()


def render(form):
    fields = dict(day=date.today().isoformat(), start="09:00", end="18:00",
                  duration="90", people=DEMO)
    fields.update({k: form[k] for k in fields if k in form})
    state = {}
    try:
        day = date.fromisoformat(fields["day"])
        people = parse_people(fields["people"])
        if not fields["duration"].isascii() or not fields["duration"].isdigit():
            raise ValueError("活动时长请填写整数分钟。")
        duration = int(fields["duration"])
        options = best_starts(people, minute(fields["start"]), minute(fields["end"]), duration)
        state = dict(people=list(people.items()), start=minute(fields["start"]), end=minute(fields["end"]), duration=duration)
        count = len(options[0].names) if options else 0
        title = "全员可参加" if count == len(people) else ("最多可到场" if count else "无人能全程参加")
        info = f"{day.isoformat()} · {duration} 分钟 · {len(people)} 位参与者"
        rows = []
        for opt in options:
            starts = f"{clock(opt.first)} 开始"
            if opt.first != opt.last:
                starts = f"可在 {clock(opt.first)} 至 {clock(opt.last)} 之间开始"
            rows.append(
                f'<button type="button" class="option" data-first="{opt.first}">'
                f'<strong>{starts}</strong>'
                f'<span>选 {clock(opt.first)} 开始，{clock(opt.first + duration)} 结束</span>'
                f'<span>可全程参加：{escape("、".join(opt.names))}</span></button>')
        result = (f'<div class="meta">{info}</div><h2>{title} · {count}/{len(people)}</h2>'
                  + ("".join(rows) or "<p>可缩短活动时长，或扩大查询范围后重试。</p>")
                  + '<div id="overview" class="overview"></div>')
    except ValueError as exc:
        message = str(exc)
        if message.startswith("Invalid isoformat"):
            message = "日期格式应为 YYYY-MM-DD。"
        result = f'<h2>请检查输入</h2><p role="alert">{escape(message)}</p>'
    return PAGE.substitute(**{k: escape(v, quote=True) for k, v in fields.items()}, result=result,
                           state=escape(json.dumps(state, ensure_ascii=False), quote=True))


class Handler(BaseHTTPRequestHandler):
    def send_page(self, form):
        body = render(form).encode("utf-8")
        self.send_response(200)
        self.send_header("Content-Type", "text/html; charset=utf-8")
        self.send_header("Cache-Control", "no-store")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        assets = {"/style.css": "text/css", "/schedule.js": "text/javascript"}
        if self.path in assets:
            body = (ROOT / self.path[1:]).read_bytes()
            self.send_response(200)
            self.send_header("Content-Type", assets[self.path] + "; charset=utf-8")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)
        elif self.path == "/":
            self.send_page({})
        else:
            self.send_error(404)

    def do_POST(self):
        if self.path != "/":
            return self.send_error(404)
        try:
            size = int(self.headers.get("Content-Length", "0"))
            if not 0 < size <= 200_000:
                return self.send_error(413)
            params = parse_qs(self.rfile.read(size).decode(), keep_blank_values=True)
        except ValueError:
            return self.send_error(400)
        self.send_page({k: v[0] for k, v in params.items()})


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--no-browser", action="store_true")
    args = parser.parse_args()
    with HTTPServer(("127.0.0.1", 0), Handler) as server:
        url = f"http://127.0.0.1:{server.server_port}/"
        print(f"CommonSlot  {url}   Ctrl+C to stop", flush=True)
        if not args.no_browser:
            webbrowser.open(url)
        try:
            server.serve_forever()
        except KeyboardInterrupt:
            pass

