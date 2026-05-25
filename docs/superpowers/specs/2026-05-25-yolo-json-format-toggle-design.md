# Design: YOLO / JSON Format Toggle

**Date:** 2026-05-25
**Status:** Approved

---

## 需求摘要

在 labelme 的頂部 toolbar 新增一個 YOLO / JSON 格式切換按鈕。切換後，標注檔的讀取與寫入都改用對應格式，並立即重新載入當前圖片的標注。

---

## 功能範圍

- **支援形狀：** 只有 `rectangle`（bounding box）。YOLO 模式下 polygon 等其他形狀寫入時略過並顯示警告。
- **YOLO 子格式：** bounding box only（`class_id x_center y_center width height`，座標歸一化 0~1）
- **移除功能：** 不實作「載入 labels.txt 初始化 label 清單」按鈕

---

## 檔案路徑規則

| 情境 | 標注檔路徑 | map.txt 路徑 |
|---|---|---|
| 已設定 output_dir | `{output_dir}/{image_stem}.txt` | `{output_dir}/map.txt` |
| 未設定 output_dir | `{image_dir}/{image_stem}.txt` | `{image_dir}/map.txt` |

JSON 模式維持原有路徑邏輯（`.json`）不變。

---

## class_id ↔ label_name 對映

### map.txt 格式

每行一個類別名稱，行號（0-based）為 class_id：

```
good
wafer_edg#1
scratch
```

### 讀取時

1. 讀取 `map.txt`，建立 `{class_id: label_name}` 字典
2. 若 `map.txt` 不存在 → 顯示警告，class_id 直接以數字字串（`"0"`, `"1"`）作為 label name
3. 解析 YOLO `.txt`，class_id 超出 `map.txt` 範圍 → 顯示錯誤，略過該行

### 寫入時

1. 以當前 `unique_label_list` 順序覆寫 `map.txt`
2. shape 的 label_name 對照 `unique_label_list` 取得 index 作為 class_id
3. label_name 不在清單中 → 顯示錯誤，略過該 shape

---

## 資料轉換

### YOLO → Shape（讀取）

```
class_id x_center y_center w h  (歸一化)
↓
x1 = (x_center - w/2) * image_width
y1 = (y_center - h/2) * image_height
x2 = (x_center + w/2) * image_width
y2 = (y_center + h/2) * image_height
→ rectangle Shape，label = map.txt[class_id]
```

### Shape → YOLO（寫入）

```
rectangle Shape 的 4 個角點
↓
x_center = (x1 + x2) / 2 / image_width
y_center = (y1 + y2) / 2 / image_height
w = (x2 - x1) / image_width
h = (y2 - y1) / image_height
→ f"{class_id} {x_center:.6f} {y_center:.6f} {w:.6f} {h:.6f}"
```

---

## UI 設計

- Toolbar（Tools，`app.py:929`）加入 checkable QAction
- 顯示文字：未勾選 = `JSON`，勾選 = `YOLO`
- 位置：緊鄰 Save 按鈕

### 切換流程

1. 使用者點擊切換按鈕
2. 若有未儲存變更 → `_can_continue()` 提示確認
3. 更新 `self._annotation_format`（`"json"` 或 `"yolo"`）
4. 若當前有開啟圖片 → 呼叫 `_load_file(self._image_path)` 重新載入

---

## 程式架構

### `_label_file.py` — 新增函式

```python
def read_yolo_label_file(
    txt_path: str,
    map_path: str,
    image_width: int,
    image_height: int,
) -> LabelData: ...

def write_yolo_label_file(
    txt_path: str,
    map_path: str,
    shapes: list[dict],
    image_width: int,
    image_height: int,
) -> None: ...
```

現有 JSON 函式與 `LabelData` 資料結構不變。

### `app.py` — 改動清單

| 改動位置 | 內容 |
|---|---|
| `_Actions` NamedTuple | 新增 `toggle_yolo_format: QAction` |
| `_setup_actions()` | 建立 checkable action，slot = `_toggle_annotation_format` |
| `_setup_toolbars()` | 插入 toggle action 至 Tools toolbar（Save 旁） |
| `MainWindow.__init__` | 初始化 `self._annotation_format: Literal["json", "yolo"] = "json"` |
| `_load_file()` | 根據 `_annotation_format` 分支讀取 |
| `save_labels()` | 根據 `_annotation_format` 分支寫入；YOLO 時 label_path 副檔名為 `.txt` |
| 新增 `_toggle_annotation_format()` | 切換邏輯：`_can_continue()` → 更新狀態 → 重載 |
| 新增 `_resolve_yolo_paths()` | 計算 `txt_path` / `map_path`（output_dir 優先） |

### 不改動

- `_label_file.py` 現有 JSON 函式
- `LabelData`、`ShapeDict` 資料結構
- `_shape_to_dict()`
- 所有 widget 檔案

---

## 錯誤處理

| 情境 | 行為 |
|---|---|
| `map.txt` 不存在（讀取） | 警告訊息，class_id 以數字字串顯示 |
| class_id 超出 `map.txt` 範圍 | 錯誤訊息，略過該行 |
| label_name 不在 `unique_label_list` | 錯誤訊息，略過該 shape |
| YOLO `.txt` 不存在 | 以空標注載入（同 JSON 模式找不到 `.json` 的行為） |
| 非 rectangle shape 寫入 YOLO | 警告訊息，略過該 shape |
