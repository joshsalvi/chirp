"""AI-written entries come out in plain words (services/personality.py)."""
from app.services.personality import PLAIN_WRITING, write_plainly


def run(*answers):
    seen, left = [], list(answers)

    def call(provider, key, system, user, **kw):
        seen.append((system, user))
        a = left.pop(0)
        if isinstance(a, Exception):
            raise a
        return a
    return write_plainly(call, "ollama", "", "Write a note.", "Data", max_tokens=9), seen


def test_plain_text_is_kept():
    text, seen = run("The titmice started before seven.")
    assert text == "The titmice started before seven." and len(seen) == 1
    assert seen[0][0].endswith(PLAIN_WRITING)


def test_brochure_text_is_rewritten_once():
    text, seen = run("It's interesting how today's acoustic signature is a rich tapestry.", "A rich tapestry again.")
    assert text == "A rich tapestry again." and len(seen) == 2


def test_a_failed_rewrite_keeps_the_draft():
    text, _ = run("A symphony of robins \u2014 all morning.", RuntimeError("busy"))
    assert text == "A symphony of robins, all morning."
