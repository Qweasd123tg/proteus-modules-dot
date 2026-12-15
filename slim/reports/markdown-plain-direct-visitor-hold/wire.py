"""Byte-level and visible plain text/links oracle for the real Markdown worker."""
import argparse, hashlib, itertools, json, subprocess
from pathlib import Path
from html.parser import HTMLParser


def packet(data):
    return json.dumps(data, ensure_ascii=False, separators=(",", ":")).encode()+b"\n"


class Plain(HTMLParser):
    def __init__(self, code):
        super().__init__(convert_charrefs=True)
        self.data = []
        self.links = []
        self.stack = []
        self.feed(code)
        self.close()
        assert not self.stack, self.stack

    def handle_starttag(self, tag, attrs):
        if not self.stack:
            assert (tag, attrs) == ("div", [("style", "white-space: pre-wrap")]), (tag, attrs)
        else:
            assert self.stack == ["div"] and tag == "a", (self.stack, tag)
            assert len(attrs) == 1 and attrs[0][0] == "href", attrs
            url = attrs[0][1]
            assert url.startswith(("http://", "https://")), url
            self.links.append([url, ""])
        self.stack.append(tag)

    def handle_endtag(self, tag):
        assert self.stack.pop() == tag, tag
        if tag == "a":
            assert self.links[-1][0] == self.links[-1][1], self.links[-1]

    def handle_data(self, s):
        self.data.append(s)
        if self.stack[-1:] == ["a"]:
            self.links[-1][1] += s


def render(view, source, revision, lang="text/plain"):
    return {"type":"render","context":"fixture","view":view,"session_dir":"/fixture/plain-visitor",
            "surface":"content","content":{"language":lang,"source":source,"source_revision":revision,
                                           "context":{"languages":["mermaid","latex"]}}}


HELLO={"type":"hello","protocol":1,"features":["widgets.rich_text.v1","surfaces.content.v1",
            "surfaces.preview.v1","widgets.content.v1","widgets.code_embedded.v1"]}


def drive(binary, inputs):
    run=subprocess.run([binary],input=packet(HELLO)+b"".join(packet(i) for i in inputs),
                       stdout=subprocess.PIPE,stderr=subprocess.PIPE,timeout=40)
    assert run.returncode==0 and not run.stderr,run.stderr
    return run.stdout


def fixtures():
    cases = [
        ("",[]), ("  Привет 🧪\r\n\nещё строка  ",[]),
        ('literal " \' <b>&ldquo;</b> **bold** [caption] <space>',[]),
        ("HTTP://example.invalid HTTPs://example.invalid note://example.invalid",[]),
        ("www.example.invalid actor@example.invalid",[]),
        ("🍎 https://a.example/a?q=1&b=2 (http://b.example/path).",
         ["https://a.example/a?q=1&b=2", "http://b.example/path"]),
        ("https://a.example/a http://b.example/b https://a.example/a",
         ["https://a.example/a","http://b.example/b","https://a.example/a"]),
        ("[text](https://a.example/a) <i>\n\nhttp://b.example/b.",None)]
    for before, after, surrounding in itertools.product(
            ["","\n\n","\r\n\r\n","\n\r\n","\r\n", "\r\r","\r","\n"],
            ["","\n\n","\r\n\r\n","\n\r\n","\r\n", "\r\r"],
            ["","\ufeff","🌊 ","\u00a0", " \\ "]):
        cases.append((f"Prefix{before}{surrounding}https://a.example/α?q=1&b=2).\r\n"
                      f"plain & <b>x</b>{after}http://b.example/path!\r\nXX",None))
    for join,n,scheme in itertools.product(["\r\n\r\n","\n\n","\n\r\n"],
                                           [8190,8191,8192,8193,8250],
                                           ["other://b", "https://c.example/c?q=x&z=y", "plain://λ"]):
        gap="x"*(n-16)+" β 🇦🇶 literal"
        cases.append((join.join(("https://a.example/a",gap,scheme,gap,
                                "http://z.example/end")), None))
    dense=" ".join("https://a.example/a?i=%d&yes=1" % i for i in range(2048))
    cases.append((dense, dense.split(" ")))
    return cases


def main():
    ap=argparse.ArgumentParser()
    ap.add_argument("binary",type=lambda path:Path(path).resolve())
    args=ap.parse_args()
    cases=fixtures()
    inputs=[]
    expected=[]
    # Reuse the same view across changing revisions to catch retained source.
    for i,(source,links) in enumerate(cases,1):
        view=f"editor-{i%3}"
        inputs.append(render(view,source,i))
        expected.append((view,i,source,links))
    view="rebound"
    inputs.extend([render(view,"**styled**",1,"text/markdown"),
                   render(view,"Plain **stars**",2),{"type":"close","view":view},
                   render(view,"http://a.example/a",3),
                   {"type":"render","context":"fixture","view":view,"session_dir":"/fixture/plain-visitor",
                    "surface":"preview"},
                   render(view,"After demo",4)])
    expected.extend([(view,1,None,None),(view,2,"Plain **stars**",[]),
                     (view,3,"http://a.example/a",["http://a.example/a"]),
                     (view,None,None,None),(view,4,"After demo",[])])
    result=drive(args.binary,inputs)
    rows=result.splitlines()
    assert len(rows)==len(expected),(len(rows),len(expected))
    checked=links_checked=emitted_links=0
    for row,(view,rev,source,expected_links) in zip(rows,expected):
        frame=json.loads(row)
        assert (frame["type"],frame["view"],frame.get("source_revision"))==("view",view,rev),frame
        if source is None:
            continue
        assert frame["root"]["type"]=="rich_text",frame["root"]
        html=Plain(frame["root"]["html"])
        assert "".join(html.data)==source,(source[:500],html.data[:10])
        checked+=1
        if expected_links is not None:
            assert [item[0] for item in html.links]==expected_links,(source[:500],html.links[:10])
            links_checked+=1
        emitted_links+=len(html.links)
    print(json.dumps({"inputs":len(inputs),"frames":len(rows),"literal_checks":checked,
                      "explicit_link_checks":links_checked,"emitted_links":emitted_links,
                      "bytes":len(result),"sha256":hashlib.sha256(result).hexdigest()},sort_keys=True))


if __name__=="__main__":
    main()
