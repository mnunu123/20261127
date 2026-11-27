"""교재 빌드: src/*.py 콘텐츠 → index.html(인터랙티브) + README.md(깃허브에서 읽는 버전)

사용법:  python3 src/build.py
"""
import json
import pathlib
import random
import re
import sys

HERE = pathlib.Path(__file__).resolve().parent
ROOT = HERE.parent
sys.path.insert(0, str(HERE))

from meta import META, JOKBO, SOURCES  # noqa: E402
from content_a import CHAPTERS_A  # noqa: E402
from content_b import CHAPTERS_B  # noqa: E402

CHAPTERS = CHAPTERS_A + CHAPTERS_B
CLOZE = re.compile(r"\{\{([^{}]+)\}\}")
OPT = "①②③④⑤⑥"


# ── 객관식 정답 위치 고르게 ────────────────────────────────────
NUMERIC = re.compile(r"^\s*\d[\d,.]*\s*(년|일|개|%|원)?\s*$")


def balance_mc():
    """정답이 특정 번호에 몰리지 않게 보기 순서를 바꾼다(오답끼리의 순서는 유지).
    숫자로만 된 보기(3년·5년·7년…)는 순서를 그대로 둔다. 시드가 고정이라 빌드할 때마다 같은 결과가 나온다."""
    mcs = [q for c in CHAPTERS for q in c["questions"] if q["type"] == "mc"]
    targets = ([0, 1, 2, 3] * (len(mcs) // 4 + 1))[:len(mcs)]
    random.Random(20261127).shuffle(targets)
    for q, t in zip(mcs, targets):
        if all(NUMERIC.match(o) for o in q["options"]):
            continue
        correct = q["options"][q["answer"]]
        others = [o for i, o in enumerate(q["options"]) if i != q["answer"]]
        others.insert(t, correct)
        q["options"], q["answer"] = others, t


# ── 검사 ──────────────────────────────────────────────────────
def walk_strings(o):
    if isinstance(o, str):
        yield o
    elif isinstance(o, list):
        for x in o:
            yield from walk_strings(x)
    elif isinstance(o, dict):
        for v in o.values():
            yield from walk_strings(v)


def validate():
    errs = []
    sec_ids, q_ids = set(), set()
    jk_ids = {j["id"] for j in JOKBO}
    used_jk = set()
    for c in CHAPTERS:
        for s in c["sections"]:
            if s["id"] in sec_ids:
                errs.append(f"중복 절 id {s['id']}")
            sec_ids.add(s["id"])
        for q in c["questions"]:
            if q["id"] in q_ids:
                errs.append(f"중복 문제 id {q['id']}")
            q_ids.add(q["id"])
            for j in q["jokbo"]:
                if j not in jk_ids:
                    errs.append(f"{q['id']}: 없는 족보 번호 {j}")
                used_jk.add(j)
            if q["type"] == "mc":
                if len(q["options"]) != 4:
                    errs.append(f"{q['id']}: 보기는 4개여야 함")
                if not 0 <= q["answer"] < len(q["options"]):
                    errs.append(f"{q['id']}: 정답 번호 범위 밖")
            if q["type"] == "short" and not 1 <= q["need"] <= len(q["keys"]):
                errs.append(f"{q['id']}: 합격선이 키워드 수를 넘음")
            if q["type"] == "cloze" and not CLOZE.search(json.dumps(q["blocks"], ensure_ascii=False)):
                errs.append(f"{q['id']}: 빈칸 문제에 빈칸이 없음")
        for s in walk_strings(c):
            if s.count("{{") != s.count("}}"):
                errs.append(f"{c['id']}: 빈칸 괄호 짝이 안 맞음 → {s[:40]}")
    for j in JOKBO:
        if j["id"] not in used_jk:
            errs.append(f"족보 {j['id']}에 연결된 문제가 없음")
        if j["ch"] not in {c["id"] for c in CHAPTERS}:
            errs.append(f"족보 {j['id']}의 장 {j['ch']}이 없음")
    if errs:
        print("\n".join(errs))
        sys.exit(1)


# ── HTML ──────────────────────────────────────────────────────
def build_html():
    data = {"meta": META, "jokbo": JOKBO, "chapters": CHAPTERS, "sources": SOURCES}
    js = json.dumps(data, ensure_ascii=False, separators=(",", ":")).replace("</", "<\\/")
    tpl = (HERE / "template.html").read_text(encoding="utf-8")
    assert "/*__DATA__*/" in tpl
    (ROOT / "index.html").write_text(tpl.replace("/*__DATA__*/", js), encoding="utf-8")


# ── README ────────────────────────────────────────────────────
class Ans:
    """절(또는 문제) 하나 안의 빈칸 정답 모음"""

    def __init__(self):
        self.items = []

    def sub(self, s):
        def rep(m):
            alts = [a.strip() for a in m.group(1).split("|") if a.strip()]
            self.items.append(alts)
            return f"**( {len(self.items)} )**"
        return CLOZE.sub(rep, s)

    def details(self, title="정답"):
        if not self.items:
            return ""
        parts = []
        for i, alts in enumerate(self.items, 1):
            extra = [a for a in alts[1:3]]
            parts.append(f"({i}) {alts[0]}" + (f" — {', '.join(extra)}도 정답" if extra else ""))
        return f"<details><summary>{title}</summary>\n\n" + "  \n".join(parts) + "\n\n</details>\n"


def cell(s, ans):
    return ans.sub(s).replace("|", "\\|").replace("\n", " ")


def md_blocks(blocks, ans):
    out = []
    for b in blocks:
        t = b["t"]
        if t == "p":
            out.append(ans.sub(b["x"]) + "\n")
        elif t in ("ul", "ol"):
            for i, it in enumerate(b["items"], 1):
                out.append((f"{i}. " if t == "ol" else "- ") + ans.sub(it))
            out.append("")
        elif t == "table":
            head = [cell(h, ans) or " " for h in b["head"]]
            out.append("| " + " | ".join(head) + " |")
            out.append("|" + "---|" * len(head))
            for r in b["rows"]:
                out.append("| " + " | ".join(cell(c, ans) for c in r) + " |")
            out.append("")
        elif t == "cols":
            for c in b["cols"]:
                title = ans.sub(c["title"])
                sub = f" — {c['sub']}" if c["sub"] else ""
                note = " (순서 상관없음)" if c["anyorder"] else ""
                out.append(f"- **〇 {title}**{sub}{note}")
                for it in c["items"]:
                    out.append(f"  - {ans.sub(it)}")
            out.append("")
        elif t == "tip":
            out.append(f"> **{b['label']}** {ans.sub(b['x'])}\n")
        elif t == "flow":
            out.append(" → ".join(ans.sub(i) for i in b["items"]) + "\n")
    return out


def md_question(q, label):
    tag = " ".join(f"`족보 {j}{' ' + '★' * next(x['stars'] for x in JOKBO if x['id'] == j) if next(x['stars'] for x in JOKBO if x['id'] == j) else ''}`"
                   for j in q["jokbo"])
    kind = {"mc": "객관식", "ox": "O/X", "short": "약술형", "cloze": "빈칸"}[q["type"]]
    lines = [f"**{label}** ({kind}) {q['q'] if q['type'] != 'cloze' else ''} {tag}".rstrip(), ""]
    if q["type"] == "mc":
        lines.append("  \n".join(f"{OPT[i]} {o}" for i, o in enumerate(q["options"])))
        lines += ["", "<details><summary>정답과 해설</summary>\n", f"**{OPT[q['answer']]}** {q['explain']}\n", "</details>", ""]
    elif q["type"] == "ox":
        lines += ["<details><summary>정답과 해설</summary>\n", f"**{'O' if q['answer'] else 'X'}** {q['explain']}\n", "</details>", ""]
    elif q["type"] == "short":
        model = q["model"].replace("\n", "  \n")
        keys = ", ".join(k[0] for k in q["keys"])
        lines += ["<details><summary>모범답안</summary>\n", model + "\n", f"채점 키워드: {keys} (합격선 {q['need']}개)\n", "</details>", ""]
    elif q["type"] == "cloze":
        ans = Ans()
        lines[0] = f"**{label}** (빈칸) {q['q']} {tag}".rstrip()
        lines += md_blocks(q["blocks"], ans)
        d = ans.details("정답")
        if q["explain"]:
            d = d.replace("\n\n</details>", f"  \n풀이: {q['explain']}\n\n</details>")
        lines += [d]
    return lines


def build_readme():
    L = []
    L.append(f"# {META['course']} 기말 대비 교재\n")
    L.append(f"{META['school']} {META['term']} {META['prof']}의 강의자료와 족보 31문항으로 만든 빈칸 채우기 교재.\n")
    L.append("## 쓰는 법\n")
    L.append("- **인터랙티브 버전(추천)**: `index.html`을 브라우저로 연다. 빈칸에 답을 쓰고 Enter를 누르면 채점되고, "
             "객관식·O/X는 고르는 즉시 채점, 약술형은 모범답안과 키워드로 스스로 채점한다. 족보 풀기·오답노트·모의고사·정답 펼치기를 지원한다.")
    L.append("- **이 README**: 깃허브에서 바로 읽는 버전. 빈칸은 **( 1 )** 처럼 표시하고, 정답은 각 절 아래 접힌 칸을 열면 보인다.")
    L.append("- 받은 족보 세 묶음을 순서대로 **족보 A·B·C**로 불렀다. ★는 족보에 표시된 중요 표시다.\n")

    # 출제 빈도
    cnt = {}
    for j in JOKBO:
        cnt[j["ch"]] = cnt.get(j["ch"], 0) + 1
    L.append("## 족보에서 많이 나온 순서\n")
    L.append("| 장 | 주제 | 족보 문항 수 |")
    L.append("|---|---|---|")
    for c in sorted([c for c in CHAPTERS if c["id"] in cnt], key=lambda c: (-cnt[c["id"]], c["num"])):
        L.append(f"| {c['num']}장 | [{c['title']}](#{c['id']}) | {cnt[c['id']]} |")
    L.append("")

    # 족보 지도
    qref = {}
    for c in CHAPTERS:
        for i, q in enumerate(c["questions"], 1):
            for j in q["jokbo"]:
                qref.setdefault(j, []).append(f"{c['num']}장 {i}번")
    L.append("## 족보 31문항 지도\n")
    L.append("| 족보 | 문제 | 형식 | 교재 위치 |")
    L.append("|---|---|---|---|")
    for j in JOKBO:
        st = " " + "★" * j["stars"] if j["stars"] else ""
        L.append(f"| {j['id']} | {j['text'].replace('|', '/')}{st} | {j['kind']} | {', '.join(qref.get(j['id'], []))} |")
    L.append("")

    # 목차
    L.append("## 목차\n")
    for c in CHAPTERS:
        if c["part"] == "B" and c is CHAPTERS_B[0]:
            L.append("- **강의자료 추가 대비**")
        L.append(f"{'  ' if c['part'] == 'B' else ''}- [{c['num']}장 {c['title']}](#{c['id']})")
    L.append("")

    for c in CHAPTERS:
        if c is CHAPTERS_B[0]:
            L.append("---\n")
            L.append("# 강의자료 추가 대비\n")
            L.append("족보에는 없지만 이번 학기 강의자료에서 객관식·단답으로 나오기 좋은 내용이다.\n")
        L.append(f'<a id="{c["id"]}"></a>\n')
        jk = ""
        cj = [j for j in JOKBO if j["ch"] == c["id"]]
        if cj:
            jk = "족보 " + ", ".join(j["id"] + (" " + "★" * j["stars"] if j["stars"] else "") for j in cj)
        L.append(f"## {c['num']}장. {c['title']}\n")
        if jk:
            L.append(f"_{jk}_\n")
        L.append(f"> **출제 가이드** {c['guide']}\n")
        for i, s in enumerate(c["sections"], 1):
            ans = Ans()
            L.append(f"### {c['num']}.{i} {s['title']}\n")
            L.append(f"<sub>출처: {s['src']}</sub>\n")
            L += md_blocks(s["blocks"], ans)
            d = ans.details()
            if d:
                L.append(d)
        L.append(f"### {c['num']}장 문제\n")
        for i, q in enumerate(c["questions"], 1):
            L += md_question(q, f"{i}.")
        L.append("")

    L.append("---\n")
    L.append("## 참고한 자료\n")
    L.append("기본은 강의자료다. 강의자료에 없는 족보 주제는 아래 자료로 확인해 보충했다.\n")
    for s in SOURCES:
        L.append(f"- [{s['title']}]({s['url']})")
    L.append("")
    L.append("## 고치는 법\n")
    L.append("내용은 `src/content_a.py`(족보 주제), `src/content_b.py`(강의자료 추가 대비), `src/meta.py`(족보 목록·출처)에 있다. "
             "빈칸은 문장 안에 `{{정답|다른 정답}}`으로 쓴다. 고친 뒤 `python3 src/build.py`를 실행하면 `index.html`과 `README.md`가 다시 만들어진다. "
             "객관식 보기 순서는 빌드할 때 정답 번호가 고르게 퍼지도록 자동으로 바뀐다.\n")
    (ROOT / "README.md").write_text("\n".join(L), encoding="utf-8")


def stats():
    nb = sum(len(CLOZE.findall(json.dumps(s["blocks"], ensure_ascii=False))) for c in CHAPTERS for s in c["sections"])
    nq = sum(len(c["questions"]) for c in CHAPTERS)
    by = {}
    for c in CHAPTERS:
        for q in c["questions"]:
            by[q["type"]] = by.get(q["type"], 0) + 1
    pos = {}
    for c in CHAPTERS:
        for q in c["questions"]:
            if q["type"] == "mc":
                pos[OPT[q["answer"]]] = pos.get(OPT[q["answer"]], 0) + 1
    ox = sum(1 for c in CHAPTERS for q in c["questions"] if q["type"] == "ox" and q["answer"])
    print(f"장 {len(CHAPTERS)}개, 절 빈칸 {nb}개, 문제 {nq}개 {by}")
    print(f"객관식 정답 위치 {dict(sorted(pos.items()))}, O/X 중 O {ox}개")


if __name__ == "__main__":
    balance_mc()
    validate()
    build_html()
    build_readme()
    stats()
    print("index.html, README.md 생성 완료")
