"""The pictures of the window: what they show can be read, and every colour is the theme's."""

from __future__ import annotations

import json
import re
import subprocess
import sys
import xml.etree.ElementTree as ET
from collections.abc import Iterator
from pathlib import Path
from types import SimpleNamespace
from typing import Any

import pytest

from skein_editor import generate, themes, windows
from skein_editor.server import completion
from tests.conftest import ROOT
from tests.test_themes import contrast, mixed

SVG = "{http://www.w3.org/2000/svg}"
COLOUR = re.compile(r"#[0-9a-f]{6}(?:[0-9a-f]{2})?\b")
EVERY = [(name, kind) for name in windows.PICTURES for kind in themes.LABELS]
RUN = windows.run(ROOT)
every_picture = pytest.mark.parametrize(("name", "kind"), EVERY)


def theme(kind: str) -> dict[str, Any]:
    value: dict[str, Any] = json.loads((ROOT / themes.path(kind)).read_text(encoding="utf-8"))
    return value


def grammar() -> str:
    return (ROOT / "grammars" / "skein.tmLanguage.json").read_text(encoding="utf-8")


def text(name: str, kind: str) -> str:
    return (ROOT / windows.path(name, kind)).read_text(encoding="utf-8")


def parts(name: str, kind: str) -> list[ET.Element]:
    """What is drawn inside the window, the lowest first."""
    group = ET.fromstring(text(name, kind)).find(f"{SVG}g")
    assert group is not None
    return list(group)


def number(part: ET.Element, key: str) -> float:
    return float(part.get(key, "0"))


def ground(below: list[ET.Element], x: float, y: float) -> str:
    """The colour that is seen at a point, from the shapes that lie there."""
    seen = ""
    for part in below:
        fill = part.get("fill", "none")
        if part.tag != f"{SVG}rect" or fill == "none":
            continue
        left, top = number(part, "x"), number(part, "y")
        if left <= x < left + number(part, "width") and top <= y < top + number(part, "height"):
            seen = mixed(fill, seen or "#000000")
    return seen


def drawn(name: str, kind: str) -> Iterator[tuple[str, str, str, str]]:
    """Every word and every sign: what it is, its words, its colour and the ground it stands on.
    The ground is found from the places in the picture and not from what the drawing meant."""
    shapes = parts(name, kind)
    for at, part in enumerate(shapes):
        if part.tag == f"{SVG}text":
            x, y = number(part, "x"), number(part, "y") - 4
            anchor, width = part.get("text-anchor"), number(part, "textLength")
            x += {"end": -4, "middle": 0}.get(anchor or "", width / 2 or 4)
            back = ground(shapes[:at], x, y)
            for words in [part] if part.text else list(part):
                what = "number" if (part.text or "").isdigit() and 272 < x < 316 else "word"
                yield what, words.text or "", words.get("fill", ""), back
        elif part.tag == f"{SVG}path":
            place = part.get("transform") or part.get("d", "")
            x, y = (float(value) for value in re.findall(r"[\d.]+", place)[:2])
            yield "sign", place, part.get("stroke", ""), ground(shapes[:at], x + 4, y + 4)


def test_the_ground_of_a_point_is_the_highest_shape_there() -> None:
    low = ET.fromstring(f'<rect xmlns="{SVG[1:-1]}" width="9" height="9" fill="#ffffff"/>')
    high = ET.fromstring(f'<rect xmlns="{SVG[1:-1]}" width="4" height="4" fill="#00000080"/>')
    assert ground([low, high], 8, 8) == "#ffffff"
    assert ground([low, high], 1, 1) == "#7f7f7f"


@every_picture
def test_a_picture_is_up_to_date(name: str, kind: str) -> None:
    made = windows.picture(name, json.dumps(theme(kind)), grammar(), RUN)
    assert text(name, kind) == made
    assert generate.files()[windows.path(name, kind)] == made


@every_picture
def test_everything_in_a_picture_can_be_read(name: str, kind: str) -> None:
    """Every pair of a word and its ground, and of a sign and its ground, that the picture has. The
    number of a line is a shape, as in `test_themes.py`."""
    found = list(drawn(name, kind))
    assert len(found) > 150 and {what for what, *_ in found} == {"word", "sign", "number"}
    low = [
        (words, front, back, round(contrast(front, back), 2))
        for what, words, front, back in found
        if contrast(front, back) < (4.5 if what == "word" else 3)
    ]
    assert low == []


@every_picture
def test_a_picture_has_only_colours_of_its_theme(name: str, kind: str) -> None:
    used = set(COLOUR.findall(text(name, kind)))
    assert used <= set(COLOUR.findall(json.dumps(theme(kind))))


FRAME = (
    "activityBar.background",
    "editor.background",
    "editorGroupHeader.tabsBorder",
    "panel.border",
    "sideBar.border",
    "statusBar.border",
)
SHOWN = {
    "window": (*FRAME, "editor.lineHighlightBackground", "terminal.ansiBrightBlack"),
    "commands": (*FRAME, "quickInput.background", "quickInputList.focusBackground", "focusBorder"),
    "states": (
        *FRAME,
        "editor.findMatchBackground",
        "editor.findMatchHighlightBackground",
        "editor.selectionBackground",
        "editorError.foreground",
        "editorSuggestWidget.background",
        "editorSuggestWidget.selectedBackground",
        "focusBorder",
        "input.border",
        "list.activeSelectionBackground",
        "list.focusOutline",
        "list.hoverBackground",
    ),
}


@pytest.mark.parametrize(("name", "part"), [(n, p) for n, found in SHOWN.items() for p in found])
def test_a_picture_reads_a_part_by_its_name(name: str, part: str) -> None:
    """Only this part gets another colour. The picture must show it, and nothing else may move."""
    changed = theme("light")
    changed["colors"][part] = "#010203"
    made = windows.picture(name, json.dumps(changed), grammar(), RUN)
    before, after = text(name, "light").splitlines(), made.splitlines()
    assert "#010203" in made and len(before) == len(after)
    moved = [new for old, new in zip(before, after, strict=True) if old != new]
    assert all("#010203" in line for line in moved)


@every_picture
def test_four_lines_part_the_window(name: str, kind: str) -> None:
    line = theme(kind)["colors"]["panel.border"]
    thin = [
        (number(part, "x"), number(part, "width"), number(part, "height"))
        for part in parts(name, kind)
        if part.get("fill") == line and 1 in (number(part, "width"), number(part, "height"))
    ]
    right = windows.WIDTH - windows.EDITOR
    assert [(x, w) for x, w, h in thin if h == 1] == [
        (windows.EDITOR, right),
        (windows.EDITOR, right),
        (0, windows.WIDTH),
    ]
    assert [x for x, w, _ in thin if w == 1] == [windows.EDITOR - 1]


@every_picture
def test_the_letters_have_two_sizes_and_none_is_small(name: str, kind: str) -> None:
    sizes = re.findall(r'font-size="(\d+)"', text(name, kind))
    assert set(sizes) == {"12", "13"}


LOOKS = {"1": "bold", "2": "dim", "32": "green"}


def kept_run() -> list[str]:
    """The lines of the copy of the run, without the line that names where it is from."""
    origin, *lines = (ROOT / windows.KEPT).read_text(encoding="utf-8").splitlines()
    assert windows.RUN.as_posix() in origin
    return lines


def words_of_the_core() -> list[tuple[int, int, str, set[str]]]:
    """The row, the column, the word and its looks, read here and not by the drawing."""
    found = []
    for row, line in enumerate(kept_run()):
        column, looks = 0, set[str]()
        for piece in re.split(r"(\x1b\[\d+m)", line):
            if code := re.fullmatch(r"\x1b\[(\d+)m", piece):
                looks = set() if code[1] == "0" else looks | {LOOKS[code[1]]}
                continue
            for word in re.finditer(r"\S+", piece):
                found.append((row, column + word.start(), word[0], looks))
            column += len(piece)
    return found


@pytest.mark.parametrize("kind", themes.LABELS)
@pytest.mark.parametrize("name", ["window", "commands"])
def test_the_terminal_shows_the_run_of_the_core(name: str, kind: str) -> None:
    """Every word of the kept run of the core has its place, its weight and its colour. The file is
    read here and not by the drawing."""
    colours = theme(kind)["colors"]
    looks = {
        colours["terminal.foreground"]: set[str](),
        colours["terminal.ansiBrightBlack"]: {"dim"},
        colours["terminal.ansiGreen"]: {"green"},
    }
    first = windows.PANEL + windows.BAR + windows.LINE * 1.5 + 5  # under the line of the command
    shown = [
        (
            round((number(part, "y") - first) / windows.LINE),
            round((number(part, "x") - windows.EDITOR - 16) / windows.LETTER),
            part.text or "",
            looks[part.get("fill", "")] | ({"bold"} if part.get("font-weight") else set()),
        )
        for part in parts(name, kind)
        if part.get("class") == "code" and number(part, "y") >= first
    ]
    assert shown == words_of_the_core()
    rows: dict[int, str] = {}
    for row, column, word, _ in shown:
        rows[row] = rows.get(row, "").ljust(column) + word
    plain = [windows.CODES.sub("", line) for line in kept_run()]
    assert rows == {row: line for row, line in enumerate(plain) if line}
    assert max(map(len, plain)) <= 80


def core_beside(folder: Path, plain: str = "ok  one\n") -> Path:
    """A workspace with a run of the core, and in it a repository."""
    file = folder / windows.RUN
    file.parent.mkdir(parents=True)
    file.write_text("\x1b[32mok\x1b[0m  one\n", encoding="utf-8")
    file.with_suffix(".txt").write_text(plain, encoding="utf-8")
    root = folder / "Editor"
    (root / windows.KEPT).parent.mkdir(parents=True)
    return root


def test_the_run_is_taken_from_the_core(tmp_path: Path) -> None:
    root = core_beside(tmp_path)
    windows.take_run(root)
    assert windows.run(root) == "\x1b[32mok\x1b[0m  one\n"
    assert windows.RUN.as_posix() in (root / windows.KEPT).read_text("utf-8").splitlines()[0]


def test_the_two_files_of_the_run_must_agree(tmp_path: Path) -> None:
    root = core_beside(tmp_path, "ok  two\n")
    with pytest.raises(ValueError, match="differ"):
        windows.take_run(root)
    assert not (root / windows.KEPT).exists()


def test_no_run_is_taken_where_there_is_no_core(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    (tmp_path / "pyproject.toml").touch()
    with pytest.raises(SystemExit):
        generate.main(["--root", str(tmp_path), "--take-run"])
    assert "run-80.ansi" in capsys.readouterr().err
    assert [path.name for path in tmp_path.iterdir()] == ["pyproject.toml"]


def test_take_run_copies_and_makes_the_pictures(tmp_path: Path) -> None:
    root = core_beside(tmp_path)
    (root / "pyproject.toml").touch()
    assert generate.main(["--root", str(root), "--take-run"]) == 0
    assert generate.main(["--root", str(root), "--check"]) == 0
    assert ">one</text>" in (root / windows.path("window", "light")).read_text("utf-8")


def test_a_repository_without_the_core_makes_its_pictures(tmp_path: Path) -> None:
    made = generate.files(tmp_path)
    for name, kind in EVERY:
        assert made[windows.path(name, kind)] == text(name, kind)


@every_picture
def test_a_chosen_row_of_what_floats_has_no_line(name: str, kind: str) -> None:
    """The command list and the suggestions show their chosen row in one way: a ground."""
    row = {"commands": windows.FIELD, "states": windows.LINE}.get(name)
    ground = theme(kind)["colors"]["quickInputList.focusBackground"]
    shapes = [part for part in parts(name, kind) if part.tag == f"{SVG}rect"]
    chosen = [
        at
        for at, part in enumerate(shapes)
        if part.get("fill") == ground
        and number(part, "height") == row
        and number(part, "x") > 272
        and number(part, "width") > 200
    ]
    assert len(chosen) == (0 if row is None else 1)
    for at in chosen:
        x, y = number(shapes[at], "x"), number(shapes[at], "y")
        lines = [part for part in shapes if part.get("stroke")]
        assert not [
            p
            for p in lines
            if (number(p, "x"), number(p, "y")) == (x + 0.5, y + 0.5)
            and number(p, "height") == number(shapes[at], "height") - 1
        ]


def test_the_command_list_ends_between_two_lines_and_lists_what_matches() -> None:
    colours = theme("light")["colors"]
    box = next(
        part
        for part in parts("commands", "light")
        if part.get("rx") == "8" and part.get("fill") == colours["quickInput.background"]
    )
    assert number(box, "y") >= windows.TITLE
    end = number(box, "y") + number(box, "height")
    assert (end - windows.TOP) % windows.LINE == 0
    assert all(windows.QUERY in name.lower() for name in windows.COMMANDS)


def check(folder: Path, flow: str) -> list[dict[str, Any]]:
    """What `skein check` says about the flow, with the steps it needs."""
    (folder / "steps").mkdir()
    (folder / "flows").mkdir()
    (folder / "skein.toml").write_text('[use]\nsteps = ["steps/"]\n', encoding="utf-8")
    (folder / "flows" / "orders.skein").write_text(flow, encoding="utf-8")
    (folder / "steps" / "shop.py").write_text(
        """from skein import Result, given, then, when


@given("the orders of {file:file}", outputs={"count": int, "names": list})
def orders(ctx, file):
    \"\"\"Read the names.\"\"\"
    return Result(0)


@when("the total of {count:int} orders is made", outputs={"total": int}, codes={3: "large"})
def total(ctx, count):
    \"\"\"Ten for each order.\"\"\"
    return Result(0)


@then("the letter to {name} is written", outputs={"letter": str})
def letter(ctx, name):
    \"\"\"Write one letter.\"\"\"
    return Result(0)
""",
        encoding="utf-8",
    )
    command = [str(Path(sys.executable).with_name("skein")), "check", "--json"]
    done = subprocess.run(command, cwd=folder, capture_output=True, text=True, timeout=60)
    problems: list[dict[str, Any]] = json.loads(done.stdout)["problems"]
    return problems


def test_the_flow_is_right_and_the_wrong_one_has_the_marked_mistake(tmp_path: Path) -> None:
    for name in ("right", "wrong"):
        (tmp_path / name).mkdir()
    assert check(tmp_path / "right", windows.FLOW) == []
    wrong = windows.FLOW.replace(windows.RIGHT, windows.WRONG)
    (problem,) = check(tmp_path / "wrong", wrong)
    keys = ("line", "column", "end_column", "message", "code")
    assert tuple(problem[key] for key in keys) == windows.ERROR
    assert problem["hint"] == windows.HINT


def shown(name: str, kind: str) -> list[str]:
    return [words for _, words, _, _ in drawn(name, kind)]


@pytest.mark.parametrize("kind", themes.LABELS)
def test_the_problems_are_those_of_the_open_flow(kind: str) -> None:
    words = shown("states", kind)
    assert windows.ERROR[3] in words and windows.HINT in words
    assert any("skein(D001)" in word for word in words) and "1 error" in words
    assert not [word for word in words if "R009" in word or "loaded twice" in word]


@pytest.mark.parametrize("kind", themes.LABELS)
def test_a_file_with_a_problem_has_a_count_beside_its_name(kind: str) -> None:
    (count,) = [
        part
        for part in parts("states", kind)
        if part.tag == f"{SVG}text" and "".join(part.itertext()) == "1" and number(part, "x") < 272
    ]
    (row,) = [
        part
        for part in parts("states", kind)
        if part.tag == f"{SVG}text"
        and "".join(part.itertext()) == windows.OPEN
        and number(part, "x") < 272
    ]
    assert number(count, "y") == number(row, "y")


def test_the_suggestions_are_the_names_that_skein_offers(tmp_path: Path) -> None:
    wrong = windows.FLOW.replace(windows.RIGHT, windows.WRONG)
    check(tmp_path, wrong)
    line, mark = windows.TYPED
    column = wrong.splitlines()[line - 1].index(mark) + 2
    command = [str(Path(sys.executable).with_name("skein")), "scope", "--json"]
    command += ["flows/orders.skein", f"{line}:{column}"]
    done = subprocess.run(command, cwd=tmp_path, capture_output=True, text=True, timeout=60)
    where: Any = SimpleNamespace(
        flow=SimpleNamespace(range=lambda *_: None), number=0, start=0, end=0, close=""
    )
    offered = completion.names(where, json.loads(done.stdout))
    assert [(item["label"], item["detail"]) for item in offered] == list(windows.SUGGESTED)


@pytest.mark.parametrize("kind", themes.LABELS)
def test_every_found_word_has_a_line_around_it(kind: str) -> None:
    colours = theme(kind)["colors"]
    lines = [part.get("stroke") for part in parts("states", kind)]
    others = len(re.findall(windows.FOUND, windows.FLOW, re.IGNORECASE)) - 1
    assert lines.count(colours["editor.findMatchHighlightBorder"]) >= others
