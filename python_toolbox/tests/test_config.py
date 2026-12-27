"""설정의 흐름 - 기본값, 파일과 CLI override, 참조 resolve, 노드 build, 저장

자원 파일 없음
"""
from __future__ import annotations

from dataclasses import field
from pathlib import Path
from typing import Any

import pytest

from python_toolbox.file import Read_from, Write_to
from python_toolbox.runtime.meta.meta import Meta
from python_toolbox.runtime.node.config import Config


class _Optim(Config):
    lr: float = 0.1
    decay: float = 0.01


class _Loader(Config):
    batch: int = 1
    half: int = 1
    args: dict[str, Any] = field(default_factory=dict)


class _Named(Config):
    known: dict[str, _Optim] = field(default_factory=lambda: {"a": _Optim()})
    empty: dict[str, _Optim] = field(default_factory=dict)


class _Learning(Config):
    name: str = ""
    model: dict[str, Any] = field(default_factory=dict)
    optim: _Optim = field(default_factory=_Optim)
    train: _Loader = field(default_factory=_Loader)
    valid: _Loader = field(default_factory=_Loader)


_LEARNING = """
model: ${file@./model.yaml}
optim: {lr: 0.5}
train:
  batch: 4
  half: ${.batch}
  args: {classes: "${model.classes}", decay: "${optim.decay}", text: "$${raw}", all: "${model}"}
valid:
  batch: ${..train.batch}
"""


def _Written(folder: Path, data: dict[str, Any]) -> Meta:
    """`data` 를 파일에 쓰고 읽은 meta"""
    Write_to(folder / "written.yaml", data).Unwrap()
    _meta = Meta()
    _meta.Load(folder / "written.yaml")
    return _meta


def test_config(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    (tmp_path / "learning.yaml").write_text(_LEARNING)
    (tmp_path / "model.yaml").write_text("classes: 3\nwidth: 8\n")
    monkeypatch.chdir(tmp_path)

    # step : declare - a setting without a default fails
    with pytest.raises(TypeError, match="'a' has no default"):
        type("_Bad", (Config,), {"__annotations__": {"a": "int"}})

    # step : defaults, file, references - value not written in the file can be pointed at
    _meta = Meta(_Learning().To_dict())
    _meta.Load("learning.yaml")
    _config = _Learning(**_meta.Get())
    assert (_config.optim.lr, _config.optim.decay) == (0.5, 0.01), "file: only the written keys"
    assert _config.train.args == {
        "classes": 3, "decay": 0.01, "text": "${raw}",
        "all": {"classes": 3, "width": 8}
    }, f"reference: {_config.train.args}"
    assert _config.train.half == 4, "reference: same level"
    assert _config.valid.batch == 4, "reference: one level up"

    # step : files behind files - from the folder of the file that has the text, other text stays
    (tmp_path / "in" / "deep").mkdir(parents=True)
    (tmp_path / "top.yaml").write_text(
        "model: ${file@./in/model.yaml}\n"
        "image: ./in/a.png\n"
        "rows: [\"${file@in/a.csv}\"]\n"
    )
    (tmp_path / "in" / "model.yaml").write_text("head: ${file@./deep/head.json}\n")
    (tmp_path / "in" / "deep" / "head.json").write_text('{"n": 3}')
    (tmp_path / "in" / "a.csv").write_text("k\n1\n")
    _files = Meta()
    _files.Load(tmp_path / "top.yaml")
    _want = {"model": {"head": {"n": 3}}, "image": "./in/a.png", "rows": [[{"k": "1"}]]}
    assert _files.Get() == _want, f"files: {_files.Get()}"
    (tmp_path / "in" / "deep" / "head.json").unlink()
    with pytest.raises(FileNotFoundError, match="head.json"):
        _files.Load(tmp_path / "top.yaml")
    assert _files.Get("model.head.n") == 3, "files: unchanged after a failure"
    (tmp_path / "loop.yaml").write_text("a: ${file@./loop.yaml}\n")
    with pytest.raises(ValueError, match="refers back"):
        _files.Load(tmp_path / "loop.yaml")

    # step : cover by CLI texts - places that point follow, a reference in a text works
    _meta.Override([
        "model.classes=20", "optim={decay: 1}", "train.batch=${model.width}",
        "name=run"
    ])
    _config = _Learning(**_meta.Get())
    assert _config.train.args["classes"] == 20, "cli: reference followed"
    assert _config.train.half == 8, "cli: reference in a text"
    assert _config.name == "run", "cli: plain value"
    assert (_config.optim.lr, _config.optim.decay) == (0.5, 1), "cli: only the given keys"

    # step : elements of a dict - known by the defaults, the file may write a part
    (tmp_path / "named.yaml").write_text("known: {a: {lr: 0.5}}\nempty: {b: {lr: 0.5}}\n")
    _dict = Meta(_Named().To_dict())
    _dict.Load("named.yaml")
    _dict.Override(["known.a.decay=1"])
    assert _Named(**_dict.Get()).known["a"] == _Optim(lr=0.5, decay=1), "dict: omitted field"
    with pytest.raises(ValueError, match="empty.b.decay: no such address"):
        _dict.Override(["empty.b.decay=1"])

    # step : cover by a file - from the folder of the run
    (tmp_path / "small.yaml").write_text("classes: 2\ndepth: 1\n")
    _meta.Override(["model=${file@./small.yaml}"])
    _want = {"classes": 2, "width": 8, "depth": 1}
    assert _meta.Get("model") == _want, "cli: file over the old value"

    # step : take a part - its own copy
    _part = _meta.Get("train")
    _part["batch"] = 99
    assert _part["args"]["classes"] == 2, "part: resolved"
    assert _meta.Get("train.batch") == 8, "part: not shared"

    # step : wrong text - nothing is covered, not even the right ones before it
    for _text in ("model.zzz=1", "optim={zzz: 1}", "zzz.lr=1", "optim", "name=[1"):
        with pytest.raises(ValueError):
            _meta.Override(["name=changed", _text])
    assert _meta.Get("name") == "run", "wrong text: unchanged"

    # step : a text as it is - `$` twice, also inside a longer text
    for _text, _want in (
        ("$${HOME}/out", "${HOME}/out"), ("a/$${b}/$${c}", "a/${b}/${c}"),
        ("$$${b}", "$${b}"), ("$${file@x}", "${file@x}"),
        ("file@x", "file@x"), ("$5 {b}", "$5 {b}")
    ):
        assert _Written(tmp_path, {"a": _text, "b": 1}).Get("a") == _want, f"as it is: {_text}"

    # step : defaults are values - a reference only from a file or a CLI text
    _values = {"a": "${b}", "b": 1, "c": ["${file@./none.yaml}", "$${b}"]}
    _meta_of = Meta(_values)
    assert _meta_of.Get() == _values, "defaults: as they are"
    _meta_of.Override(["a=${b}"])
    assert _meta_of.Get("a") == 1, "defaults: a CLI text points"
    _meta_of.Override(["a=2026-01-02"])
    assert _meta_of.Get("a") == "2026-01-02", "cli: a date is a text"

    # step : wrong references - message has the place
    for _data, _message in (
        ({"a": "${b.c}"}, "a: cannot resolve"), ({"a": "${..x}"}, "above the top"),
        ({"a": "x/${b}", "b": 1}, "whole value"), ({"a": "${b}", "b": "${a}"}, "back to itself"),
        ({"a": {"b": "${a}"}}, "back to itself")
    ):
        with pytest.raises(ValueError, match=_message):
            _Written(tmp_path, _data).Get()

    # step : value the node does not accept - found when building
    _meta.Override(["train.batch=many"])
    with pytest.raises(TypeError, match="train: batch"):
        _Learning(**_meta.Get())
    assert Meta({"zzz": 1}).Get() == {"zzz": 1}, "meta does not know the node"

    # step : argument of an object, record of the run in one file
    assert _config.Get_arg()["optim"] is _config.optim, "argument: objects as they are"
    Write_to(tmp_path / "run" / "config.yaml", _config.To_dict()).Unwrap()
    _again = _Learning(**Read_from(tmp_path / "run" / "config.yaml").Unwrap())
    assert _again.optim == _config.optim, "record: member node"
    assert _again.model == _config.model, "record: resolved values"
    assert _again.train.args["text"] == "${raw}", "record: a plain text stays"
