"""교재 콘텐츠를 짧게 쓰기 위한 헬퍼.

빈칸 문법: 문장 안에 {{정답|다른 정답|또 다른 정답}} 처럼 쓴다.
첫 번째 값이 화면에 보여 줄 대표 정답이고, 나머지는 같이 인정할 답이다.
채점할 때 띄어쓰기, 가운뎃점, 괄호, 하이픈, 대소문자는 무시한다.
"""


def P(x):
    return {"t": "p", "x": x}


def UL(*items):
    return {"t": "ul", "items": list(items)}


def OL(*items):
    return {"t": "ol", "items": list(items)}


def TABLE(head, *rows):
    return {"t": "table", "head": list(head), "rows": [list(r) for r in rows]}


def COL(title, *items, sub="", anyorder=False):
    """동그라미 그림의 한 칸. anyorder=True면 칸 안 빈칸은 순서 상관없이 채점한다."""
    return {"title": title, "sub": sub, "items": list(items), "anyorder": anyorder}


def COLS(*cols):
    return {"t": "cols", "cols": list(cols)}


def TIP(label, x):
    return {"t": "tip", "label": label, "x": x}


def FLOW(*items):
    return {"t": "flow", "items": list(items)}


def SEC(id, title, src, *blocks):
    return {"id": id, "title": title, "src": src, "blocks": list(blocks)}


def MC(id, q, options, answer, explain, jokbo=()):
    return {"id": id, "type": "mc", "q": q, "options": list(options),
            "answer": answer, "explain": explain, "jokbo": list(jokbo)}


def OX(id, q, answer, explain, jokbo=()):
    return {"id": id, "type": "ox", "q": q, "answer": bool(answer),
            "explain": explain, "jokbo": list(jokbo)}


def SHORT(id, q, model, keys, need=None, jokbo=()):
    keys = [list(k) for k in keys]
    if need is None:
        need = max(1, round(len(keys) * 0.7))
    return {"id": id, "type": "short", "q": q, "model": model, "keys": keys,
            "need": need, "jokbo": list(jokbo)}


def CLOZE(id, q, blocks, explain="", jokbo=()):
    return {"id": id, "type": "cloze", "q": q, "blocks": list(blocks),
            "explain": explain, "jokbo": list(jokbo)}


def CH(id, num, part, title, short, guide, sections, questions):
    return {"id": id, "num": num, "part": part, "title": title, "short": short,
            "guide": guide, "sections": list(sections), "questions": list(questions)}
