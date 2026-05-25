# YOLO / JSON Format Toggle Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** 在 labelme 頂部 toolbar 新增 YOLO/JSON 格式切換按鈕；切換後讀寫標注檔改用對應格式（YOLO bbox `.txt` + `map.txt` 對照表），並立即重新載入當前圖片標注。

**Architecture:** 在 `_label_file.py` 新增 `read_yolo_label_file` / `write_yolo_label_file` 兩個純函式；在 `app.py` 加 `_annotation_format` 狀態、toolbar toggle action、`_toggle_annotation_format()` slot，以及對 `_load_file()` / `save_labels()` 的最小分支。JSON 路徑邏輯完全不動。

**Tech Stack:** Python 3.12, PyQt5, pytest（`_label_file.py` 的單元測試）

---

## 檔案異動清單

| 動作 | 路徑 | 說明 |
|---|---|---|
| 新增 | `tests/test_yolo_label_file.py` | YOLO I/O 的單元測試 |
| 修改 | `_label_file.py` | 新增 `read_yolo_label_file` / `write_yolo_label_file` |
| 修改 | `app.py` | 狀態、action、toolbar、`_load_file`、`save_labels` |

---

## Task 1：YOLO I/O 函式（`_label_file.py`）

**Files:**
- Modify: `_label_file.py`
- Create: `tests/test_yolo_label_file.py`

- [ ] **Step 1：建立測試檔，寫讀取的 failing test**

建立 `tests/test_yolo_label_file.py`：

```python
from __future__ import annotations

import textwrap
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
    assert s0["points"] == pytest.approx([[30.0, 20.0], [70.0, 80.0]])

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
```

- [ ] **Step 2：確認測試失敗**

```
pytest tests/test_yolo_label_file.py -v
```

預期：`ImportError: cannot import name 'read_yolo_label_file'`

- [ ] **Step 3：在 `_label_file.py` 末尾實作兩個函式**

開啟 `_label_file.py`，在最後一行（`_normalize_to_uint8` 函式）之後新增：

```python
def read_yolo_label_file(
    txt_path: str,
    map_path: str,
    image_width: int,
    image_height: int,
) -> LabelData:
    class_names: list[str] = []
    if Path(map_path).exists():
        with open(map_path, encoding="utf-8") as f:
            class_names = [ln.strip() for ln in f if ln.strip()]
    else:
        logger.warning("map.txt not found: {!r}, using numeric class ids", map_path)

    shapes: list[ShapeDict] = []
    try:
        with open(txt_path, encoding="utf-8") as f:
            for lineno, raw in enumerate(f, 1):
                line = raw.strip()
                if not line:
                    continue
                parts = line.split()
                if len(parts) != 5:
                    logger.warning(
                        "YOLO line {}: expected 5 fields, got {}, skipping",
                        lineno, len(parts),
                    )
                    continue
                class_id = int(parts[0])
                xc, yc, w, h = (
                    float(parts[1]), float(parts[2]),
                    float(parts[3]), float(parts[4]),
                )
                if class_names:
                    if class_id >= len(class_names):
                        logger.error(
                            "YOLO line {}: class_id {} >= {} (map.txt entries), skipping",
                            lineno, class_id, len(class_names),
                        )
                        continue
                    label = class_names[class_id]
                else:
                    label = str(class_id)
                x1 = (xc - w / 2) * image_width
                y1 = (yc - h / 2) * image_height
                x2 = (xc + w / 2) * image_width
                y2 = (yc + h / 2) * image_height
                shapes.append(
                    ShapeDict(
                        label=label,
                        points=[[x1, y1], [x2, y2]],
                        shape_type="rectangle",
                        flags={},
                        description="",
                        group_id=None,
                        mask=None,
                        other_data={},
                    )
                )
    except OSError as e:
        raise LabelFileReadError(f"failed to load {txt_path!r}: {e}") from e
    return LabelData(
        image_path="",
        image_data=b"",
        shapes=shapes,
        flags={},
        other_data={},
    )


def write_yolo_label_file(
    txt_path: str,
    map_path: str,
    shapes: list[dict[str, Any]],
    image_width: int,
    image_height: int,
    label_names: list[str],
) -> None:
    label_index: dict[str, int] = {name: i for i, name in enumerate(label_names)}
    lines: list[str] = []
    for shape in shapes:
        if shape.get("shape_type") != "rectangle":
            logger.warning(
                "YOLO write: skipping non-rectangle shape (label=%r, shape_type=%r)",
                shape.get("label"), shape.get("shape_type"),
            )
            continue
        label: str = shape.get("label", "")
        if label not in label_index:
            logger.error(
                "YOLO write: label %r not in label_names, skipping", label
            )
            continue
        class_id = label_index[label]
        pts = shape["points"]
        xs = [p[0] for p in pts]
        ys = [p[1] for p in pts]
        x1, x2 = min(xs), max(xs)
        y1, y2 = min(ys), max(ys)
        xc = (x1 + x2) / 2 / image_width
        yc = (y1 + y2) / 2 / image_height
        w = (x2 - x1) / image_width
        h = (y2 - y1) / image_height
        lines.append(f"{class_id} {xc:.6f} {yc:.6f} {w:.6f} {h:.6f}")
    try:
        with open(txt_path, "w", encoding="utf-8") as f:
            f.write("\n".join(lines) + ("\n" if lines else ""))
        with open(map_path, "w", encoding="utf-8") as f:
            f.write("\n".join(label_names) + "\n")
    except OSError as e:
        raise LabelFileWriteError(f"failed to write {txt_path!r}: {e}") from e
```

- [ ] **Step 4：確認測試全部通過**

```
pytest tests/test_yolo_label_file.py -v
```

預期：6 tests PASSED

- [ ] **Step 5：Commit**

```
git add _label_file.py tests/test_yolo_label_file.py
git commit -m "feat: add read_yolo_label_file and write_yolo_label_file"
```

---

## Task 2：格式狀態、Action、Toolbar、Helper（`app.py`）

**Files:**
- Modify: `app.py:113-165` (`_Actions` NamedTuple)
- Modify: `app.py:286` (`_setup_actions`)
- Modify: `app.py:922` (`_setup_toolbars`)
- Modify: `app.py:206-281` (`MainWindow.__init__`)

- [ ] **Step 1：在 `_Actions` NamedTuple 新增欄位**

找到 `app.py:160`（`edit_menu` 欄位之後），在 NamedTuple 最後加一個欄位：

原始結尾：
```python
    edit_menu: tuple[QtWidgets.QAction | None, ...]
```

改為：
```python
    edit_menu: tuple[QtWidgets.QAction | None, ...]
    toggle_yolo_format: QtWidgets.QAction
```

- [ ] **Step 2：在 `MainWindow.__init__` 初始化格式狀態**

找到 `app.py` 中 `self._shape_clipboard = ShapeClipboard(self)` 這行（約 line 239），在它**之前**插入：

```python
        self._annotation_format: Literal["json", "yolo"] = "json"
```

- [ ] **Step 3：在 `_setup_actions()` 建立 toggle action**

找到 `_setup_actions()` 方法末尾，在 `return _Actions(` 之前新增：

```python
        toggle_yolo_format = action(
            text=self.tr("YOLO\n"),
            slot=self._toggle_annotation_format,
            tip=self.tr("Toggle between JSON and YOLO annotation format"),
            checkable=True,
            checked=False,
        )
```

然後在 `return _Actions(` 的最後一個參數後加上：

```python
            toggle_yolo_format=toggle_yolo_format,
```

- [ ] **Step 4：把 toggle action 加入 toolbar**

找到 `_setup_toolbars()` 中 Tools toolbar 的 actions 清單（`app.py:933`），在 `self._actions.save,` 後面加入：

```python
                    self._actions.toggle_yolo_format,
```

結果如下（節選）：
```python
            actions=[
                self._actions.open,
                self._actions.open_dir,
                self._actions.open_prev_img,
                self._actions.open_next_img,
                self._actions.save,
                self._actions.toggle_yolo_format,   # <-- 新增
                self._actions.delete_file,
                ...
            ],
```

- [ ] **Step 5：新增 `_resolve_yolo_paths()` 與 `_toggle_annotation_format()` 方法**

在 `app.py` 的 `_save_label_file` 方法之前，插入以下兩個方法（找 `def _save_label_file` 所在位置，約 line 2294）：

```python
    def _resolve_yolo_paths(self, image_path: str) -> tuple[str, str]:
        img = Path(image_path)
        parent = self._output_dir if self._output_dir is not None else img.parent
        return str(parent / f"{img.stem}.txt"), str(parent / "map.txt")

    def _toggle_annotation_format(self, checked: bool) -> None:
        if not self._can_continue():
            self._actions.toggle_yolo_format.setChecked(not checked)
            return
        self._annotation_format = "yolo" if checked else "json"
        if self._image_path is not None:
            self._load_file(self._image_path)
```

- [ ] **Step 6：更新 `app.py` import — 加入新函式**

找到 `app.py` 頂部的 `_label_file` imports（約 line 38-45）：

原始：
```python
from labelme._label_file import read_label_file
from labelme._label_file import write_label_file
```

改為：
```python
from labelme._label_file import read_label_file
from labelme._label_file import read_yolo_label_file
from labelme._label_file import write_label_file
from labelme._label_file import write_yolo_label_file
```

- [ ] **Step 7：確認 app 可以啟動、toolbar 出現 YOLO 按鈕**

```
python -m labelme
```

預期：toolbar 上出現 `YOLO` 按鈕（可 toggle），點選時無 crash。

- [ ] **Step 8：Commit**

```
git add app.py
git commit -m "feat: add YOLO format toggle action and toolbar button"
```

---

## Task 3：`_load_file()` 支援 YOLO 模式

**Files:**
- Modify: `app.py:2062-2074` (`_load_file` 的 I/O 分支段落)

- [ ] **Step 1：修改 `_load_file()` 的 I/O 分支**

找到 `_load_file()` 中以下這段（約 line 2062-2074）：

```python
        t0_load_file = time.time()
        label_path: str = _resolve_label_path(
            image_or_label_path=image_or_label_path,
            output_dir=self._output_dir,
        )
        label_data: LabelData | None = None
        if QtCore.QFile.exists(label_path):
            label_data = self._open_label_file_into_state(label_path=label_path)
            if label_data is None:
                return
        else:
            if not self._open_image_into_state(image_path=image_or_label_path):
                return
```

替換為：

```python
        t0_load_file = time.time()
        label_data: LabelData | None = None
        if self._annotation_format == "yolo":
            if not self._open_image_into_state(image_path=image_or_label_path):
                return
        else:
            label_path: str = _resolve_label_path(
                image_or_label_path=image_or_label_path,
                output_dir=self._output_dir,
            )
            if QtCore.QFile.exists(label_path):
                label_data = self._open_label_file_into_state(label_path=label_path)
                if label_data is None:
                    return
            else:
                if not self._open_image_into_state(image_path=image_or_label_path):
                    return
```

- [ ] **Step 2：在 `self._image = image` 之後插入 YOLO 標注讀取**

找到 `_load_file()` 中的以下這行（約 line 2092）：

```python
        self._image = image
```

在這行的**之後**（`self._canvas_widgets.canvas.load_pixmap(...)` 之前），插入：

```python
        if self._annotation_format == "yolo":
            txt_path, map_path = self._resolve_yolo_paths(image_or_label_path)
            if Path(txt_path).exists():
                try:
                    label_data = read_yolo_label_file(
                        txt_path=txt_path,
                        map_path=map_path,
                        image_width=image.width(),
                        image_height=image.height(),
                    )
                    self._label_file_path = txt_path
                except LabelFileError as e:
                    self._show_file_open_error(
                        path=txt_path, file_kind="label", exc=e
                    )
                    return
```

- [ ] **Step 3：手動驗證 YOLO 讀取**

1. 啟動 labelme：`python -m labelme`
2. 切換到 YOLO 模式（點 toolbar YOLO 按鈕）
3. 在某張圖片旁建立測試用 `.txt`：

```
0 0.5 0.5 0.4 0.3
```

以及 `map.txt`：

```
test_class
```

4. 開啟該圖片，確認 canvas 上出現對應的 rectangle，label 為 `test_class`。

- [ ] **Step 4：Commit**

```
git add app.py
git commit -m "feat: wire _load_file to read YOLO annotations in YOLO mode"
```

---

## Task 4：`save_labels()` 支援 YOLO 模式

**Files:**
- Modify: `app.py:1673` (`save_labels`)
- Modify: `app.py:2294` (`_save_label_file`)

- [ ] **Step 1：新增 `_save_yolo_labels()` 方法**

在 `save_labels()` 方法**之前**（約 line 1673）插入新方法：

```python
    def _save_yolo_labels(self) -> bool:
        assert self._image_path is not None
        shapes = [
            _shape_to_dict(s)
            for item in self._docks.label_list
            if (s := item.shape()) is not None
        ]
        txt_path, map_path = self._resolve_yolo_paths(self._image_path)
        label_names: list[str] = [
            self._docks.unique_label_list.item(i).data(Qt.UserRole)
            for i in range(self._docks.unique_label_list.count())
        ]
        try:
            Path(txt_path).parent.mkdir(parents=True, exist_ok=True)
            write_yolo_label_file(
                txt_path=txt_path,
                map_path=map_path,
                shapes=shapes,
                image_width=self._image.width(),
                image_height=self._image.height(),
                label_names=label_names,
            )
            self._label_file_path = txt_path
            items = self._docks.file_list.findItems(
                self._image_path, Qt.MatchExactly
            )
            if items:
                items[0].setCheckState(Qt.Checked)
            return True
        except LabelFileError as e:
            self.show_error_message(
                self.tr("Error saving label data"), self.tr("<b>%s</b>") % e
            )
            return False
```

- [ ] **Step 2：在 `_save_label_file()` 中加入 YOLO 分支**

找到 `_save_label_file()` 方法（約 line 2294），在 `assert not self._image.isNull()` 之後、`label_path: str | None = None` 之前，插入：

```python
        if self._annotation_format == "yolo":
            if self._save_yolo_labels():
                self.mark_clean()
            return
```

結果：
```python
    def _save_label_file(self, *, save_as: bool = False) -> None:
        assert not self._image.isNull(), "cannot save empty image"

        if self._annotation_format == "yolo":
            if self._save_yolo_labels():
                self.mark_clean()
            return

        label_path: str | None = None
        ...
```

- [ ] **Step 3：手動驗證 YOLO 寫入**

1. 啟動 labelme：`python -m labelme`
2. 先用 JSON 模式開啟一張圖片，畫幾個 rectangle，存檔
3. 切換到 YOLO 模式
4. 在 Label List dock 確認 label 名稱存在（如 `test_class`）
5. 按 Save（Ctrl+S）
6. 確認同目錄出現 `{stem}.txt`（內容為 YOLO bbox 格式）與 `map.txt`（內容為 label 名稱清單）
7. 關閉圖片，重新開啟，確認 rectangle 位置正確

- [ ] **Step 4：Commit**

```
git add app.py
git commit -m "feat: wire save_labels to write YOLO annotations in YOLO mode"
```

---

## 已知限制（out of scope）

- **File list checkmarks**：切換到 YOLO 模式後，`_load_file_list_images()` 仍以 `.json` 是否存在決定打勾。若需修正，需讓 `_load_file_list_images` 也根據 `_annotation_format` 改用 `.txt` 路徑判斷。
- **Delete file**：`delete_file()` 與 `has_label_file()` 內部呼叫 `current_label_file_path()` 回傳 `.json` 路徑，YOLO 模式下行為不正確。
- **Save As**：YOLO 模式下不支援 Save As（路徑固定由 image stem 決定）。
