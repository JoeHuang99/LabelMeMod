# Sharpening Slider Feature Design

**Date:** 2026-05-24
**Status:** Approved

## Overview

Add a Sharpness slider to the existing `BrightnessContrastDialog`, consistent with the Brightness, Contrast, and Grayscale sliders already present. The adjustment affects canvas display only — it does not modify the saved image file.

## Architecture

No new files or classes. The change is confined to two existing files:

- `widgets/brightness_contrast_dialog.py` — add the slider widget and apply logic
- `app.py` — extend the stored tuple from 3 to 4 values and wire up the new slider

## Component: BrightnessContrastDialog

**New slider:** `self.slider_sharpness`

- Range: `0` to `3 * _base_value` (0–150), default `_base_value` (50) → factor 1.0 (no change)
- Label: `"Sharpness:"`, fixed width 75px (same as other labels)
- Value label displays `slider.value() / _base_value` to 2 decimal places
- Placed after the Grayscale row, before the Reset button

**`apply()` change:** Add sharpness to the enhancer list alongside Brightness and Contrast:

```python
(self.slider_sharpness.value() / self._base_value, PIL.ImageEnhance.Sharpness)
```

**`_reset()` change:** Add `self.slider_sharpness.setValue(self._base_value)`

## Component: app.py

**`_brightness_contrast_values` type:** `dict[str, tuple[int | None, int | None, int | None, int | None]]`

**`open_brightness_contrast_dialog`:**
- Unpack: `brightness, contrast, grayscale, sharpness = self._brightness_contrast_values.get(self._image_path, (None, None, None, None))`
- Set slider on open: `if sharpness is not None: dialog.slider_sharpness.setValue(sharpness)`
- Read back after exec: `sharpness = dialog.slider_sharpness.value()`
- Store: `self._brightness_contrast_values[self._image_path] = (brightness, contrast, grayscale, sharpness)`
- Logger debug: extend message with `sharpness={}`

**`keep_prev_brightness_contrast` path:** Same 4-value unpack from `_prev_image_path`.

## Behavior

| Factor | Effect |
|--------|--------|
| 0.0    | Fully blurred (PIL Sharpness minimum) |
| 1.0    | Original image (default) |
| 3.0    | Strongly sharpened (PIL Sharpness maximum in this range) |

Slider at default (50) → factor 1.0 → no change to display. Behavior is identical to Brightness and Contrast sliders.

## Out of Scope

- No changes to saved label files or exported images
- No changes to config keys
- No changes to the `keep_prev_brightness_contrast` logic (already propagated by the 4-tuple)
