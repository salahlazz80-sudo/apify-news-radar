"""LHC-Guide: goal-focused BM25 retrieval + compact action plans + domain playbooks + live loop detection.

Static part (chosen in reset): top-k historical trajectories retrieved with BM25 on the task goal
(goal tokens weighted x2, initial observation x1), shown as compact action sequences so that several
examples fit in the budget. Dynamic part (each get_guidance call): short notes computed from the
current episode history only (repeated / invalid actions, visited places, step budget).
No task_id is used for solving; only the public corpus and the current episode inputs are read.
"""
import re
from collections import Counter

from algorithms.base import Guidance, PlanningAlgorithm

WORD = re.compile(r"[a-z0-9]+")
STOP = set("a an the of to in on at for with and or is are be it this that your you some put place".split())

PLAYBOOK = {
    "alfworld": (
        "Household strategy: (1) identify the target object and the destination receptacle from the goal; "
        "(2) search likely places systematically and do not revisit a place already checked; open closed "
        "receptacles (drawer, cabinet, fridge, microwave) before concluding the object is absent; "
        "(3) 'take X from Y', then transform if required: clean -> go to sinkbasin and 'clean X with sinkbasin', "
        "heat -> 'heat X with microwave', cool -> 'cool X with fridge', look under a lamp -> 'use desklamp'; "
        "(4) go to the destination and 'move X to Y' (or 'put X in/on Y'). For 'two X' tasks, place the first "
        "one, then search for the second. Use exact object IDs from the current observation."),
    "webshop": (
        "Shopping strategy: (1) search with the key product type plus the most specific attributes from the "
        "goal (material, size, color, count), without the price; (2) open the first result that matches the "
        "product type and is under the price limit; (3) on the item page select every option required by the "
        "goal (size, color, style, count) before buying; (4) click 'Buy Now'. If no result fits, go back and "
        "search again with fewer words instead of browsing many pages."),
    "hotpotqa": (
        "Question-answering strategy: (1) identify the two entities or the bridge entity in the question; "
        "(2) search each entity separately and read the relevant sentences; (3) for comparison questions "
        "(older, same nationality, both ...) look up both and compare; (4) finish with the shortest exact "
        "answer span (a name, date, number, or yes/no), no explanation, matching the wording used in the "
        "documents."),
}

GENERIC = ("Follow the current goal and real observations. Historical examples are advice only: adapt their "
           "objects, IDs and actions to the current task; their observations are not evidence for this task.")


def toks(text):
    return [w for w in WORD.findall((text or "").lower()) if w not in STOP]


def clip(text, n):
    text = " ".join(str(text).split())
    return text if len(text) <= n else text[: n - 3] + "..."


def hist_action(h):
    for k in ("action", "attempted_action", "act", "tool_call", "command"):
        if isinstance(h.get(k), str):
            return h[k]
    return str(h.get("action", ""))


def hist_valid(h):
    for k in ("valid", "is_valid", "success", "ok"):
        if k in h:
            return bool(h[k])
    return True


def hist_return(h):
    for k in ("observation", "return", "result", "output", "real_return"):
        if isinstance(h.get(k), str):
            return h[k]
    return ""


class LHCGuide(PlanningAlgorithm):
    def __init__(self, top_k=3, max_chars=7000, domain="alfworld"):
        self.top_k = top_k
        self.max_chars = max_chars
        self.domain = domain
        self.corpus = None
        self.index = None
        self.static = Guidance()

    def prepare(self, corpus):
        from rank_bm25 import BM25Okapi
        self.corpus = corpus
        docs = []
        for row in corpus:
            g = toks(row.get("goal", ""))
            o = toks((row.get("observations") or [""])[0])[:120]
            docs.append(g + g + o or ["empty"])
        self.index = BM25Okapi(docs)
        # prefer short, successful-looking trajectories on ties
        self.len_pen = [min(len(row.get("actions") or []), 60) for row in corpus]

    def _domain(self, state):
        d = (getattr(state, "domain", None) or self.domain or "").lower()
        return d if d in PLAYBOOK else self.domain

    def _example(self, row, limit):
        acts = [a for a in (row.get("actions") or []) if isinstance(a, str)]
        obs = row.get("observations") or []
        lines = [f"Example goal: {clip(row.get('goal', ''), 220)}"]
        budget = limit - len(lines[0])
        for i, a in enumerate(acts, 1):
            ret = clip(obs[i], 110) if i < len(obs) else ""
            line = f"{i}. {clip(a, 160)}" + (f"  -> {ret}" if ret else "")
            if len(line) + 1 > budget:
                lines.append("[remaining steps omitted]")
                break
            lines.append(line)
            budget -= len(line) + 1
        return "\n".join(lines)

    def reset(self, initial, corpus):
        try:
            self._reset(initial, corpus)
        except Exception:
            self.dom = self._domain(initial)
            self.static = Guidance(PLAYBOOK.get(self.dom, '') + '\n' + GENERIC, ())

    def _reset(self, initial, corpus):
        if self.corpus is not corpus:
            self.prepare(corpus)
        dom = self._domain(initial)
        q = toks(initial.goal)
        q = q + q + toks(initial.observation)[:120]
        scores = self.index.get_scores(q or ["empty"])
        order = sorted((i for i, r in enumerate(corpus) if r.get("task_id") != initial.task_id),
                       key=lambda i: (-float(scores[i]) + 0.01 * self.len_pen[i], corpus[i].get("task_id", "")))
        chosen = [corpus[i] for i in order[: self.top_k]]
        head = PLAYBOOK.get(dom, "") + "\n" + GENERIC
        per = max(600, (self.max_chars - len(head) - 600) // max(1, len(chosen)))
        body = "\n\n".join(self._example(r, per) for r in chosen)
        self.static = Guidance(head + "\n\nSimilar solved tasks:\n" + body, tuple(r.get("task_id", "") for r in chosen))
        self.dom = dom

    def _dynamic(self, state):
        hist = list(state.history or ())
        if not hist:
            return ""
        notes = []
        acts = [hist_action(h).strip().lower() for h in hist]
        last = acts[-3:]
        if len(last) == 3 and len(set(last)) == 1:
            notes.append(f"You repeated '{clip(last[-1], 80)}' 3 times; do something different.")
        c = Counter(acts)
        loops = [a for a, n in c.items() if n >= 3 and a]
        if loops and not notes:
            notes.append("Avoid repeating: " + "; ".join(clip(a, 60) for a in loops[:3]) + ".")
        bad = [hist_action(h) for h in hist[-4:] if not hist_valid(h)]
        if bad:
            notes.append("Recent invalid action(s): " + "; ".join(clip(b, 60) for b in bad[-2:]) +
                         ". Use the exact syntax and object names shown in the current observation / available actions.")
        nothing = sum(1 for h in hist[-4:] if re.search(r"nothing happens|no results|not found|invalid", hist_return(h), re.I))
        if nothing >= 2:
            notes.append("Several actions had no effect; change strategy.")
        if self.dom == "alfworld":
            visited = []
            for a in acts:
                m = re.match(r"go to (.+)", a)
                if m and m.group(1) not in visited:
                    visited.append(m.group(1))
            if visited:
                notes.append("Already visited: " + ", ".join(visited[-12:]) + ". Prefer places not visited yet.")
        n = len(hist)
        if n >= 35:
            notes.append(f"{n} of 50 actions used: finish the task now with the most likely action"
                         + (" (give your best short answer)." if self.dom == "hotpotqa" else "."))
        return ("Live notes for this episode:\n- " + "\n- ".join(notes)) if notes else ""

    def get_guidance(self, state):
        try:
            dyn = self._dynamic(state)
        except Exception:
            dyn = ''
        if not dyn:
            return self.static
        return Guidance(dyn + "\n\n" + self.static.text, self.static.retrieved_ids)


def create_algorithm(config):
    opts = config.get("options", {}) or {}
    return LHCGuide(top_k=int(config.get("top_k", 3) or 3),
                    max_chars=int(opts.get("max_guidance_chars", 7000)),
                    domain=str(config.get("domain", "alfworld")))
