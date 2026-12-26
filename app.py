"""Local-only browser interface for CommonSlot."""
import argparse
import json
from datetime import date
from html import escape
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from string import Template
from urllib.parse import parse_qs
import webbrowser

from planner import best_starts, clock, longest_common_gap, minute, parse_people

ROOT = Path(__file__).resolve().parent
PAGE = Template((ROOT / "page.html").read_text(encoding="utf-8"))
DEMO = (ROOT / "examples/demo.txt").read_text(encoding="utf-8").strip()


def render_results(people, start, end, duration, options):
    count = len(options[0].names) if options else 0
    title = "全员可参加" if count == len(people) else "最多可到场"
    if not count:
        title = "无人能全程参加"
    rows = [f'<h2>{title} · {count}/{len(people)}</h2>']
    if count < len(people):
        gap = longest_common_gap(people, start, end)
        if gap:
            a, b = gap
            rows.append(
                f'<div class="alternative"><span>全员最长可约 <b>{b-a} 分钟</b>'
                f'　{clock(a)}–{clock(b)}</span>'
                f'<button type="button" id="shorten" data-duration="{b-a}">'
                f'改为 {b-a} 分钟</button></div>')
        else:
            rows.append('<p class="alternative">此范围内没有全员空档，请扩大查询范围或另选日期。</p>')
    if options:
        rows.append('<div class="choices">')
        for opt in options:
            starts = f"{clock(opt.first)} 开始"
            if opt.first != opt.last:
                starts = f"可在 {clock(opt.first)} 至 {clock(opt.last)} 之间开始"
            rows.append(
                f'<button type="button" class="option" data-first="{opt.first}" '
                f'data-last="{opt.last}"><strong>{starts}</strong>'
                f'<span class="example">选 {clock(opt.first)} 开始，{clock(opt.first + duration)} 结束</span>'
                f'<span>可全程参加：{escape("、".join(opt.names))}</span></button>')
        rows.append('</div>')
    rows.append('<div id="overview" class="overview"></div>')
    return "".join(rows)


def render(form):
    fields = dict(day=date.today().isoformat(), start="09:00", end="18:00",
                  duration="90", people=DEMO)
    fields.update({k: form[k] for k in fields if k in form})
    state = {}
    try:
        people = parse_people(fields["people"])
        state["people"] = list(people.items())
        try:
            day = date.fromisoformat(fields["day"])
        except ValueError as exc:
            raise ValueError("请填写有效日期，格式为 YYYY-MM-DD。") from exc
        start, end = minute(fields["start"]), minute(fields["end"])
        value = fields["duration"]
        if not (value.isascii() and value.isdigit() and len(value) <= 4):
            raise ValueError("活动时长请填写 1 至 1440 之间的整数分钟。")
        duration = int(value)
        options = best_starts(people, start, end, duration)
        state.update(start=start, end=end, duration=duration, day=day.isoformat())
        result = render_results(people, start, end, duration, options)
    except ValueError as exc:
        result = f'<h2>请检查输入</h2><p role="alert">{escape(str(exc))}</p>'
    return PAGE.substitute(**{k: escape(v, quote=True) for k, v in fields.items()},
                           result=result, state=escape(json.dumps(state, ensure_ascii=False)))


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
    # One thread per connection, so an idle connection cannot block the page.
    with ThreadingHTTPServer(("127.0.0.1", 0), Handler) as server:
        url = f"http://127.0.0.1:{server.server_port}/"
        print(f"CommonSlot  {url}   Ctrl+C to stop", flush=True)
        if not args.no_browser:
            webbrowser.open(url)
        try:
            server.serve_forever()
        except KeyboardInterrupt:
            pass

