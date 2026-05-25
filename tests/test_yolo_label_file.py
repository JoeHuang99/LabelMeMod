from __future__ import annotations

from pathlib import Path

import pytest

from labelme._label_file import LabelData
from labelme._label_file import read_yolo_label_file
from labelme._label_file import write_yolo_label_file


def test_read_yolo_basic(tmp_path: Path) -> None:
    """讀取正常 YOLO bbox txt + map.txt，應回傳對應的 rectangle shapes。"""
    map_txt = tmp_path / "map.txt"
    map_txt.write_text("good\nwafer_edg#1\n", encoding="utf-8")

    ann_txt = tmp_path / "img.txt"
    ann_txt.write_text(
        "0 0.5 0.5 0.4 0.6\n"   # class_id=0 -> "good"
        "1 0.2 0.3 0.1 0.2\n",  # class_id=1 -> "wafer_edg#1"
        encoding="utf-8",
    )

    result = read_yolo_label_file(
        txt_path=str(ann_txt),
        map_path=str(map_txt),
        image_width=100,
        image_height=100,
    )

    assert isinstance(result, LabelData)
    assert len(result.shapes) == 2

    s0 = result.shapes[0]
    assert s0["label"] == "good"
    assert s0["shape_type"] == "rectangle"
    # x1 = (0.5 - 0.4/2)*100 = 30, y1 = (0.5 - 0.6/2)*100 = 20
    # x2 = (0.5 + 0.4/2)*100 = 70, y2 = (0.5 + 0.6/2)*100 = 80
    assert s0["points"][0] == pytest.approx([30.0, 20.0])
    assert s0["points"][1] == pytest.approx([70.0, 80.0])

    s1 = result.shapes[1]
    assert s1["label"] == "wafer_edg#1"
    assert s1["shape_type"] == "rectangle"


def test_read_yolo_no_map_txt(tmp_path: Path) -> None:
    """map.txt 不存在時，class_id 以數字字串作為 label。"""
    ann_txt = tmp_path / "img.txt"
    ann_txt.write_text("2 0.5 0.5 0.2 0.2\n", encoding="utf-8")

    result = read_yolo_label_file(
        txt_path=str(ann_txt),
        map_path=str(tmp_path / "map.txt"),  # 不存在
        image_width=100,
        image_height=100,
    )

    assert len(result.shapes) == 1
    assert result.shapes[0]["label"] == "2"


def test_read_yolo_class_id_out_of_range(tmp_path: Path) -> None:
    """class_id 超出 map.txt 範圍時，略過該行。"""
    (tmp_path / "map.txt").write_text("good\n", encoding="utf-8")
    ann_txt = tmp_path / "img.txt"
    ann_txt.write_text(
        "0 0.5 0.5 0.1 0.1\n"
        "5 0.1 0.1 0.1 0.1\n",  # class_id=5 超出範圍
        encoding="utf-8",
    )

    result = read_yolo_label_file(
        txt_path=str(ann_txt),
        map_path=str(tmp_path / "map.txt"),
        image_width=100,
        image_height=100,
    )

    assert len(result.shapes) == 1
    assert result.shapes[0]["label"] == "good"


def test_write_yolo_basic(tmp_path: Path) -> None:
    """寫入 rectangle shapes，應產生正確的 YOLO txt 與 map.txt。"""
    shapes = [
        {
            "label": "good",
            "shape_type": "rectangle",
            "points": [[30.0, 20.0], [70.0, 80.0]],
            "flags": {},
            "description": "",
            "group_id": None,
            "mask": None,
        }
    ]

    txt_path = tmp_path / "img.txt"
    map_path = tmp_path / "map.txt"

    write_yolo_label_file(
        txt_path=str(txt_path),
        map_path=str(map_path),
        shapes=shapes,
        image_width=100,
        image_height=100,
        label_names=["good", "wafer_edg#1"],
    )

    lines = txt_path.read_text(encoding="utf-8").strip().splitlines()
    assert len(lines) == 1
    parts = lines[0].split()
    assert parts[0] == "0"  # class_id of "good"
    assert float(parts[1]) == pytest.approx(0.5)   # x_center
    assert float(parts[2]) == pytest.approx(0.5)   # y_center
    assert float(parts[3]) == pytest.approx(0.4)   # width
    assert float(parts[4]) == pytest.approx(0.6)   # height

    map_lines = map_path.read_text(encoding="utf-8").strip().splitlines()
    assert map_lines == ["good", "wafer_edg#1"]


def test_write_yolo_skips_non_rectangle(tmp_path: Path) -> None:
    """非 rectangle 形狀寫入時應被略過。"""
    shapes = [
        {
            "label": "good",
            "shape_type": "polygon",
            "points": [[0.0, 0.0], [10.0, 0.0], [10.0, 10.0]],
            "flags": {},
            "description": "",
            "group_id": None,
            "mask": None,
        }
    ]

    txt_path = tmp_path / "img.txt"
    write_yolo_label_file(
        txt_path=str(txt_path),
        map_path=str(tmp_path / "map.txt"),
        shapes=shapes,
        image_width=100,
        image_height=100,
        label_names=["good"],
    )

    assert txt_path.read_text(encoding="utf-8").strip() == ""


def test_write_yolo_skips_unknown_label(tmp_path: Path) -> None:
    """label 不在 label_names 中時應被略過。"""
    shapes = [
        {
            "label": "unknown",
            "shape_type": "rectangle",
            "points": [[10.0, 10.0], [50.0, 50.0]],
            "flags": {},
            "description": "",
            "group_id": None,
            "mask": None,
        }
    ]

    txt_path = tmp_path / "img.txt"
    write_yolo_label_file(
        txt_path=str(txt_path),
        map_path=str(tmp_path / "map.txt"),
        shapes=shapes,
        image_width=100,
        image_height=100,
        label_names=["good"],
    )

    assert txt_path.read_text(encoding="utf-8").strip() == ""


def test_read_yolo_malformed_line_skipped(tmp_path: Path) -> None:
    """非數字欄位的行應被略過，前後合法行仍正常解析。"""
    (tmp_path / "map.txt").write_text("good\nbad\n", encoding="utf-8")
    ann_txt = tmp_path / "img.txt"
    ann_txt.write_text(
        "0 0.5 0.5 0.1 0.1\n"        # valid — "good"
        "abc 0.5 0.5 0.1 0.1\n"      # malformed class_id — must be skipped
        "1 0.2 0.2 0.1 0.1\n",       # valid — "bad"
        encoding="utf-8",
    )

    result = read_yolo_label_file(
        txt_path=str(ann_txt),
        map_path=str(tmp_path / "map.txt"),
        image_width=100,
        image_height=100,
    )

    assert len(result.shapes) == 2
    assert result.shapes[0]["label"] == "good"
    assert result.shapes[1]["label"] == "bad"


def test_read_yolo_negative_class_id_skipped(tmp_path: Path) -> None:
    """class_id 為負數時應被略過，不應以 Python 負索引取 class_names 末尾元素。"""
    (tmp_path / "map.txt").write_text("good\nbad\n", encoding="utf-8")
    ann_txt = tmp_path / "img.txt"
    ann_txt.write_text(
        "0 0.5 0.5 0.1 0.1\n"       # valid — "good"
        "-1 0.3 0.3 0.1 0.1\n",     # negative class_id — must be skipped
        encoding="utf-8",
    )

    result = read_yolo_label_file(
        txt_path=str(ann_txt),
        map_path=str(tmp_path / "map.txt"),
        image_width=100,
        image_height=100,
    )

    assert len(result.shapes) == 1
    assert result.shapes[0]["label"] == "good"
